"""One bounded retry for the curated ClubHub chat routes, before any output."""

import json
import logging
from collections.abc import AsyncGenerator, Awaitable, Callable
from copy import deepcopy

from fastapi import HTTPException
from starlette.responses import JSONResponse, Response, StreamingResponse

log = logging.getLogger(__name__)

# Search must retain web citations. Prefer another model at the same provider.
FALLBACKS = {
    'gpt-6.2-sol': 'gpt-6-luna',
    'gpt-6-luna': 'gemini-3.5-flash-lite',
    'claude-sonnet-5-5': 'claude-haiku-4-5',
    'claude-haiku-4-5': 'gemini-3.5-flash-lite',
    'gemini-4-hydrogen': 'gemini-3.5-flash-lite',
    'gemini-3.5-flash-lite': 'gpt-6-luna',
    'grok-4.3': 'gemini-3.5-flash-lite',
    'deepseek-flash': 'gemini-3.5-flash-lite',
    'sonar-pro': 'sonar',
    'sonar': 'sonar-pro',
    'llama-4-scout': 'qwen-3.8-flash',
    'mistral-large-4': 'qwen-3.8-flash',
    'kimi-k2.6': 'qwen-3.8-flash',
    'qwen-3.8-flash': 'llama-4-scout',
    'glm-5.3-flash': 'qwen-3.8-flash',
    'muse-spark-1.3': 'qwen-3.8-flash',
}
UNAVAILABLE = 'O modelo está indisponível no momento. Escolha outro modelo ou tente novamente em instantes.'


def _error(status: int) -> JSONResponse:
    message = UNAVAILABLE
    if status in (400, 413, 422):
        message = 'O modelo não conseguiu processar este pedido. Revise a mensagem e os anexos e tente novamente.'
    elif status == 429:
        message = 'O limite de uso foi atingido. Aguarde um pouco e tente novamente.'
    return JSONResponse({'error': {'message': message}}, status_code=status)


def _retryable(status: int, body: str) -> bool:
    if status in (404, 410, 502, 503, 504):
        return True
    missing = ('model_not_found', 'invalid model name', 'not a valid model id', 'has been deprecated')
    return status == 400 and any(marker in body.lower() for marker in missing)


def _provider_error(error):
    code = str(error.get('code') or error.get('status_code')) if isinstance(error, dict) else ''
    status = int(code) if code.isdecimal() and len(code) == 3 and 400 <= int(code) <= 599 else 400
    return _error(status), _retryable(status, str(error))


def _stream_error(chunk) -> dict | None:
    line = chunk if isinstance(chunk, str) else bytes(chunk).decode('utf-8', 'replace')
    if '"error"' not in line:
        return None
    try:
        data = json.loads(line.removeprefix('data:').strip())
    except json.JSONDecodeError:
        return None
    error = data.get('error') if isinstance(data, dict) else None
    if not error:
        return None
    return error if isinstance(error, dict) else {'message': error}


async def _first_event(iterator):
    # LiteLLM may send blank lines or keep-alive comments before the first event.
    async for chunk in iterator:
        raw = chunk.encode() if isinstance(chunk, str) else bytes(chunk)
        if raw.strip() and not raw.startswith(b':'):
            return chunk
    return None


async def _safe_stream(iterator, first, selected):
    try:
        if selected:
            yield f'data: {json.dumps({"selected_model_id": selected})}\n\n'.encode()
        yield first
        async for chunk in iterator:
            if _stream_error(chunk):
                yield f'data: {json.dumps({"error": {"message": UNAVAILABLE}})}\n\n'.encode()
                return
            yield chunk
    finally:
        if isinstance(iterator, AsyncGenerator):
            await iterator.aclose()


async def _stream_attempt(result: StreamingResponse, selected: str | None):
    iterator = aiter(result.body_iterator)
    first = await _first_event(iterator)
    if first is None:
        return _error(503), True
    error = _stream_error(first)
    if error:
        if isinstance(iterator, AsyncGenerator):
            await iterator.aclose()
        return _provider_error(error)
    result.body_iterator = _safe_stream(iterator, first, selected)
    return result, False


async def _attempt(complete, data: dict, selected: str | None):
    try:
        result = await complete(form_data=data)
    except HTTPException as exc:
        if exc.status_code in (401, 403):
            raise
        return _error(exc.status_code), _retryable(exc.status_code, str(exc.detail))
    if isinstance(result, StreamingResponse):
        return await _stream_attempt(result, selected)
    if isinstance(result, Response) and result.status_code >= 400:
        status = result.status_code
        return _error(status), _retryable(status, bytes(result.body).decode('utf-8', 'replace'))
    if isinstance(result, dict):
        if result.get('error'):
            return _provider_error(result['error'])
        if selected:
            result['selected_model_id'] = selected
    return result, False


async def _notify(metadata: dict, name: str, get_event_emitter):
    if not metadata.get('chat_id') or not metadata.get('message_id') or metadata.get('task'):
        return
    try:
        emit = await get_event_emitter(metadata)
        if emit:
            await emit(
                {
                    'type': 'notification',
                    'data': {'type': 'info', 'content': f'O modelo escolhido está indisponível. Usando {name}.'},
                }
            )
    except (ConnectionError, TimeoutError):
        log.warning('Could not deliver the model switch notification')


async def complete_with_fallback(
    form_data: dict,
    models: dict,
    complete: Callable[..., Awaitable],
    get_event_emitter: Callable[..., Awaitable],
    *,
    report_model: bool = False,
):
    requested = form_data['model']
    info = models[requested].get('info') or {}
    base = info.get('base_model_id') or requested
    # During the transition, a stale proxy may still advertise the old Nano.
    target = FALLBACKS.get(base, 'gpt-6-luna' if base == 'gpt-5-nano' else None)
    if not target:
        return await complete(form_data=form_data)

    legacy = base != requested and (info.get('meta') or {}).get('hidden')
    selected = base if legacy or report_model else None
    # The OpenAI handler modifies messages when inserting the model's system prompt.
    original = {**form_data, 'messages': deepcopy(form_data.get('messages', []))}
    result, retry = await _attempt(complete, original, selected)
    if retry and target in models:
        log.warning('ClubHub model unavailable: %s, trying %s', base, target)
        # Re-enter the same handler, including its model ACL and parameter checks.
        result, _ = await _attempt(complete, {**form_data, 'model': target}, target)
        selected = target
    if selected and report_model and isinstance(result, StreamingResponse):
        result.headers['x-clubhub-model'] = selected
    if not selected or selected == requested or (isinstance(result, Response) and result.status_code >= 400):
        return result

    name = models.get(selected, {}).get('name') or selected
    await _notify(form_data.get('metadata') or {}, name, get_event_emitter)
    return result
