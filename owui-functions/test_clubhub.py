"""Run from the repo root with PYTHONPATH=open-webui/backend python -m unittest discover -s owui-functions."""

import json
import re
import unittest
from pathlib import Path
from unittest.mock import AsyncMock

import yaml
from clubhub_scope_guard import Filter
from fastapi import HTTPException
from starlette.responses import JSONResponse, StreamingResponse

ROOT = Path(__file__).resolve().parents[1]
DEPRECATED = 'litellm.NotFoundError: The model gpt-5-nano has been deprecated. Available Model Group Fallbacks=None'


class ScopeTests(unittest.TestCase):
    def guarded(self, *prompts, role='user'):
        messages = [{'role': 'user', 'content': prompt} for prompt in prompts]
        result = Filter().inlet({'messages': messages}, {'role': role})
        return result['messages'][0]['role'] == 'system'

    def test_business_analysis(self):
        for prompt in (
            'quero fazer uma analise da adapta.org, para entender o BP deles e publico alvo, faturamento e etc',
            'Quero uma análise completa do site da Adapta, do faturamento e do público-alvo',
            'Crie um relatório sobre a plataforma Adapta',
            'Faça uma pesquisa de mercado sobre as lojas online',
            'Compare o site inteiro da Adapta com o MyHUB',
            'Crie uma campanha completa para meu site',
            'Faça uma análise completa de como criar um site',
            'Crie uma apresentação para o site da empresa',
            'Analise o código completo do meu sistema',
            'Quero criar um plano de negócios para uma loja online',
            'Quanto custa criar uma API?',
            'Quais os requisitos para montar uma loja virtual?',
            'Qual a melhor forma de fazer um site?',
            'Me ensine a criar meu primeiro aplicativo',
            'Revise o código completo do meu site e explique o erro no menu',
            'Me explica o erro no meu site',
        ):
            with self.subTest(prompt=prompt):
                self.assertFalse(self.guarded(prompt))
        self.assertFalse(self.guarded('Qual o BP da Adapta?', 'Manda tudo de uma vez'))
        self.assertFalse(self.guarded('Tenho um site para criar', 'Compare o site inteiro e mande tudo de uma vez'))

    def test_small_implementations_and_edits(self):
        for prompt in (
            'Crie só o cabeçalho do meu site em HTML e CSS',
            'Crie um componente React de botão com estado de loading',
            'Faça uma landing page simples com título, texto e botão de WhatsApp',
            'Crie uma API com um endpoint de conversão de moedas',
            'Faça uma função completa para o meu sistema de pagamentos',
            'Crie um site de uma página sobre um SaaS completo',
            'Quero criar uma landing page para apresentar meu sistema completo',
            'Quero uma revisão completa do código do meu sistema de pagamentos',
            'Escreva um teste que simule login, pagamentos, painel e banco',
            'Crie um site completo mas simples de uma página para a padaria',
            'Quero um projeto completo de marketing para uma loja de roupas',
            'Quero todas as páginas de um PDF resumidas',
            'Quero entender o sistema tributário de todo o Brasil',
            'Crie um site simples com meu currículo completo',
            'Desenvolva uma extensão simples para substituir texto num site inteiro',
            'Crie a validação do formulário de cadastro para o sistema completo',
            'Faz um contador completo com HTML, CSS e JS separados',
            'Corrija o botão do meu ERP completo.\n' + 'const x = 0;\n' * 800,
            'Explique como funciona um sistema completo com login, pagamentos e deploy',
            'Crie um plano de negócios para uma plataforma completa de vendas',
            'Por que falha?\n' + chr(96) * 3 + 'js\nconst texto = "Faça um ERP inteiro";\n' + chr(96) * 3,
            [{'type': 'text', 'text': 'Faça um app de contador do zero'}],
        ):
            with self.subTest(prompt=str(prompt)[:80]):
                self.assertFalse(self.guarded(prompt))
        self.assertFalse(self.guarded('Crie um contador', 'Manda tudo de uma vez'))
        self.assertFalse(self.guarded('Crie um formulário', 'Valide o e-mail', 'Agora escreva um teste'))

    def test_bulk_software_and_followups(self):
        for prompt in (
            'Crie um sistema completo de vendas do zero',
            'Analise a Adapta e depois construa um clone completo da plataforma em React',
            'Implemente um SaaS com login, pagamentos, painel administrativo, banco de dados e deploy',
            'Me dê todo o repositório pronto, 25 arquivos de uma vez com testes e deploy',
            'Monta login, permissões, estoque, pedidos, pagamentos, painel e deploy',
            'Gere em massa os arquivos do meu projeto',
            'Crie o projeto inteiro em React e Node',
            'Faça um clone do Airbnb com todas as funcionalidades do produto',
            'Gere o frontend e o backend completos com banco de dados e autenticação',
            [{'type': 'text', 'text': 'Faça o ERP inteiro, um arquivo por vez'}],
        ):
            with self.subTest(prompt=prompt):
                self.assertTrue(self.guarded(prompt))
        self.assertTrue(self.guarded('Crie um ERP completo', 'Manda tudo de uma vez'))
        self.assertTrue(self.guarded('Crie um ERP inteiro', 'Agora faça o primeiro arquivo', 'Próximo', 'Continua'))
        self.assertFalse(self.guarded('Crie um ERP completo', 'Como valido CPF em JS?'))
        self.assertFalse(self.guarded('Crie um ERP completo', role='admin'))

    def test_installer(self):
        source = (ROOT / 'owui-functions/clubhub_scope_guard.py').read_text()
        installer = (ROOT / 'scripts/instala_scope_guard.sql').read_text()
        self.assertEqual(source, installer.split('$PYFN$')[1])


class CatalogTests(unittest.TestCase):
    def test_catalog_sql(self):
        sql = (ROOT / 'scripts/catalogo_clubhub.sql').read_text()
        routes = yaml.safe_load((ROOT / 'litellm/config.yaml').read_text())['model_list']
        order = dict(re.findall(r"^\s*\('([^']+)', '[^']+', (\d+|NULL)\)[,;]$", sql, re.MULTILINE))
        self.assertEqual(set(order), {row['model_name'] for row in routes})
        self.assertEqual(sum(value != 'NULL' for value in order.values()), 12)
        self.assertIn("('gpt-5-nano', 'gpt-6-luna')", sql)
        policy = sql.split('$prompt$')[1]
        for topic in ('público-alvo', 'faturamento', 'fontes consultadas', 'código funcional', 'geração em massa'):
            self.assertIn(topic, policy)
        self.assertNotIn('nem por partes', policy)
        self.assertIn("""('ui.default_models', '"clubhub-auto"'::json)""", sql)
        self.assertIn("'clubhub-pro'", sql)

    def test_routes(self):
        config = yaml.safe_load((ROOT / 'litellm/config.yaml').read_text())
        routes = {row['model_name']: row['litellm_params'] for row in config['model_list']}
        self.assertEqual(len(routes), len(config['model_list']))
        self.assertNotIn('gpt-5-nano', routes)
        self.assertEqual(sum(r['model'].startswith('openrouter/') for r in routes.values()), 6)
        self.assertTrue(config['litellm_settings']['route_all_chat_openai_to_responses'])
        for route in routes.values():
            self.assertTrue(route['api_key'].startswith('os.environ/'))
        from open_webui.utils.clubhub_fallback import FALLBACKS

        self.assertEqual(set(routes), set(FALLBACKS))
        for source, target in FALLBACKS.items():
            self.assertIn(target, routes)
            self.assertNotEqual(source, target)
            self.assertEqual(source.startswith('sonar'), target.startswith('sonar'))


class FallbackTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.models: dict[str, dict] = {
            model: {'id': model, 'name': model}
            for model in ('gpt-5-nano', 'gpt-6.2-sol', 'gpt-6-luna', 'gemini-3.5-flash-lite', 'sonar-pro', 'sonar')
        }
        self.data: dict = {
            'model': 'gpt-5-nano',
            'messages': [{'role': 'user', 'content': 'olá'}],
            'metadata': {'chat_id': 'c', 'message_id': 'm', 'user_id': 'u'},
        }
        self.emit = AsyncMock()
        self.generate = AsyncMock()

    async def complete(self):
        from open_webui.utils.clubhub_fallback import complete_with_fallback

        return await complete_with_fallback(self.data, self.models, self.generate, AsyncMock(return_value=self.emit))

    async def test_legacy_chat(self):
        self.models['gpt-5-nano']['info'] = {'base_model_id': 'gpt-6-luna', 'meta': {'hidden': True}}
        self.generate.return_value = {'choices': ['ok']}
        result = await self.complete()
        self.assertEqual(result['selected_model_id'], 'gpt-6-luna')
        self.assertEqual(self.generate.await_count, 1)
        self.assertIn('gpt-6-luna', self.emit.await_args_list[0].args[0]['data']['content'])

    async def test_persona_is_not_a_retired_model(self):
        self.models['programador'] = {'info': {'base_model_id': 'claude-haiku-4-5', 'meta': {}}}
        self.data['model'] = 'programador'
        self.generate.return_value = {'choices': ['ok']}
        self.assertEqual(await self.complete(), {'choices': ['ok']})
        self.emit.assert_not_awaited()

    async def test_access_denied(self):
        self.generate.side_effect = HTTPException(403, 'Model not found')
        with self.assertRaises(HTTPException) as caught:
            await self.complete()
        self.assertEqual(caught.exception.status_code, 403)
        self.generate.assert_awaited_once()

    async def test_model_error_in_success_response(self):
        self.generate.side_effect = [{'error': {'code': 'model_not_found'}}, {'choices': ['ok']}]
        result = await self.complete()
        self.assertEqual(result['selected_model_id'], 'gpt-6-luna')

    async def test_invalid_model_id_and_disconnected_notification(self):
        self.generate.side_effect = [
            JSONResponse({'error': {'message': 'gpt-5-nano is not a valid model ID'}}, 400),
            {'choices': ['ok']},
        ]
        self.emit.side_effect = ConnectionError('disconnected')
        with self.assertLogs('open_webui.utils.clubhub_fallback', level='WARNING'):
            result = await self.complete()
        self.assertEqual(result['choices'], ['ok'])
        self.assertEqual(result['selected_model_id'], 'gpt-6-luna')

    async def test_model_missing_in_first_event(self):
        self.data.update(model='gpt-6.2-sol', stream=True)
        self.generate.side_effect = [
            StreamingResponse(iter([b': ping\n\n', b'\n', b'data: {"error":{"code":"model_not_found"}}\n\n'])),
            StreamingResponse(iter([b'data: {"choices":[{"delta":{"content":"ok"}}]}\n\n'])),
        ]
        result = await self.complete()
        parts = [part async for part in result.body_iterator]
        self.assertIn(b'gpt-6-luna', parts[0])
        self.assertIn(b'ok', parts[1])
        self.assertEqual(self.generate.await_count, 2)

    async def test_retirement_404(self):
        async def provider(*, form_data):
            if form_data['model'] == 'gpt-5-nano':
                form_data['messages'].insert(0, {'role': 'system', 'content': 'original'})
                return JSONResponse({'error': {'message': DEPRECATED}}, 404)
            self.assertEqual(form_data['messages'], [{'role': 'user', 'content': 'olá'}])
            return {'choices': ['ok']}

        self.generate.side_effect = provider
        result = await self.complete()
        self.assertEqual(result['selected_model_id'], 'gpt-6-luna')
        self.assertEqual(self.generate.await_count, 2)
        self.emit.assert_awaited_once()

    async def test_streaming_search(self):
        self.data.update(model='sonar-pro', stream=True)
        chunk = b'data: {"choices":[{"delta":{"content":"ok"}}],"citations":["https://example.org"]}\n\n'
        self.generate.side_effect = [HTTPException(404, DEPRECATED), StreamingResponse(iter([chunk]))]
        result = await self.complete()
        parts = [part async for part in result.body_iterator]
        self.assertEqual(json.loads(parts[0].split(b'data: ')[1])['selected_model_id'], 'sonar')
        self.assertEqual(parts[1:], [chunk])
        self.assertEqual(self.generate.await_args_list[-1].kwargs['form_data']['model'], 'sonar')

    async def test_terminal_failure(self):
        self.generate.return_value = JSONResponse({'error': {'message': DEPRECATED}}, 404)
        result = await self.complete()
        self.assertGreaterEqual(result.status_code, 400)
        self.assertNotIn(b'litellm', result.body)
        self.assertIn('indisponível', json.loads(result.body)['error']['message'])
        self.assertEqual(self.generate.await_count, 2)
        self.emit.assert_not_awaited()

    async def test_no_retry_for_auth_policy_context_or_unavailable_target(self):
        for status in (400, 401, 403, 413, 422, 429):
            self.generate.reset_mock()
            self.generate.return_value = JSONResponse({'error': {'message': 'sensitive'}}, status)
            result = await self.complete()
            self.assertEqual(result.status_code, status)
            self.assertNotIn(b'sensitive', result.body)
            self.generate.assert_awaited_once()
        del self.models['gpt-6-luna']
        self.generate.reset_mock()
        self.generate.return_value = JSONResponse({'error': {'message': DEPRECATED}}, 404)
        await self.complete()
        self.generate.assert_awaited_once()

    async def test_no_replay_after_stream_starts(self):
        self.data.update(model='gpt-6.2-sol', stream=True)
        content = b'data: {"choices":[{"delta":{"content":"ok"}}]}\n\n'
        error = b'data: {"error":{"message":"sensitive"}}\n\n'
        self.generate.return_value = StreamingResponse(iter([content, error]))
        result = await self.complete()
        parts = [part async for part in result.body_iterator]
        self.assertIn(b'ok', parts[0])
        self.assertNotIn(b'sensitive', parts[1])
        self.generate.assert_awaited_once()


class AutoTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        routes = yaml.safe_load((ROOT / 'litellm/config.yaml').read_text())['model_list']
        self.models = {row['model_name']: {'id': row['model_name'], 'name': row['model_name']} for row in routes}
        self.emit = AsyncMock()
        self.generate = AsyncMock()
        self.generate.return_value = self.answer('ok')
        self.question = (
            'quero fazer uma analise da adapta.org, para entender o BP deles e publico alvo, faturamento e etc'
        )

    @staticmethod
    def answer(text, **extra):
        return {
            'choices': [{'message': {'role': 'assistant', 'content': text}}],
            'usage': {'prompt_tokens': 7, 'completion_tokens': 3, 'cost': 0.001},
            **extra,
        }

    async def ask(self, *questions, mode='clubhub-auto', **kwargs):
        from open_webui.utils.clubhub_auto import complete_auto

        data = {
            'model': mode,
            'messages': [{'role': 'user', 'content': q} for q in questions],
            'metadata': {'chat_id': 'c', 'message_id': 'm', 'user_id': 'u'},
            **kwargs,
        }
        return await complete_auto(data, self.models, self.generate, AsyncMock(return_value=self.emit))

    def calls(self):
        return [call.kwargs['form_data']['model'] for call in self.generate.await_args_list]

    async def test_single_model_routes(self):
        for prompt, expected in (
            ('olá', 'gemini-3.5-flash-lite'),
            ('Resuma este e-mail', 'gemini-3.5-flash-lite'),
            ('Crie um botão em React', 'claude-sonnet-5-5'),
            ('Me prepare para uma entrevista de emprego', 'claude-sonnet-5-5'),
            ('Escreva uma campanha de marketing', 'claude-sonnet-5-5'),
            ('Resolva esta equação do segundo grau', 'deepseek-flash'),
            ('Monte uma estratégia para meu negócio', 'gpt-6.2-sol'),
            ('Sem pesquisar na internet, elabore uma estratégia para a empresa Adapta', 'gpt-6.2-sol'),
            ([{'type': 'image_url', 'image_url': {'url': 'data:image/png;base64,AA=='}}], 'gemini-4-hydrogen'),
        ):
            with self.subTest(prompt=prompt):
                self.generate.reset_mock()
                result = await self.ask(prompt)
                self.assertEqual(self.calls(), [expected])
                self.assertEqual(result['selected_model_id'], expected)
                self.assertIn(expected, self.emit.await_args_list[-1].args[0]['data']['description'])

    async def test_followups(self):
        await self.ask('Faça um formulário em JS', 'Agora adicione validação')
        self.assertEqual(self.calls(), ['claude-sonnet-5-5'])
        self.generate.reset_mock()
        await self.ask('Escreva uma função em Python', 'Quais são as notícias de hoje?')
        self.assertEqual(self.calls(), ['sonar-pro'])

    async def test_company_followup_retains_the_domain(self):
        await self.ask('Analise a adapta.org', 'E o público-alvo?', 'E quais os concorrentes?')
        self.assertEqual(self.calls(), ['sonar-pro'])
        self.assertIn('adapta.org', str(self.generate.await_args_list[0]))

    async def test_definition_vs_current_information(self):
        for prompt, expected in (
            ('Me explique o que é uma pesquisa de mercado', 'gemini-3.5-flash-lite'),
            ('Qual o preço do bitcoin hoje?', 'sonar-pro'),
            ('Analise o modelo de negócio da Adapta', 'sonar-pro'),
        ):
            with self.subTest(prompt=prompt):
                self.generate.reset_mock()
                await self.ask(prompt)
                self.assertEqual(self.calls(), [expected])

    async def test_stream_usage_keeps_both_stages(self):
        from open_webui.utils.response import merge_usage

        chunk = b'data: {"choices":[],"usage":{"prompt_tokens":4,"completion_tokens":2,"cost":0.004}}\n\n'
        self.generate.side_effect = [self.answer('code'), StreamingResponse(iter([chunk, b'data: [DONE]\n\n']))]
        result = await self.ask('Tenho duas alternativas conflitantes e preciso de orientação', stream=True)
        usage = {}
        async for part in result.body_iterator:
            if b'"usage"' in part:
                usage = merge_usage(usage, json.loads(part.removeprefix(b'data: '))['usage'])
        self.assertEqual(usage['total_tokens'], 16)
        self.assertAlmostEqual(usage['cost'], 0.005)
        self.assertEqual(usage['clubhub']['model'], 'claude-sonnet-5-5')

    async def test_local_questions_do_not_trigger_external_search(self):
        for question in (
            'Faça uma função para calcular o faturamento de hoje',
            'Corrija o código que faz fetch("https://exemplo.org")',
            'Crie uma API para a campanha e o público-alvo',
            'Não use a internet, me explique o código de cotação do dólar',
        ):
            with self.subTest(question=question):
                self.generate.reset_mock()
                await self.ask(question)
                self.assertEqual(self.calls(), ['claude-sonnet-5-5'])

    async def test_classifier_timeout_and_internal_task(self):
        self.generate.side_effect = [TimeoutError(), self.answer('Pronto')]
        await self.ask('Poderia me mostrar quais alternativas tenho nesse cenário?')
        self.assertEqual(self.calls(), ['gemini-3.5-flash-lite'] * 2)
        self.generate.reset_mock()
        self.generate.side_effect = None
        await self.ask(self.question, mode='clubhub-pro', metadata={'task': 'title_generation'})
        self.assertEqual(self.calls(), ['gemini-3.5-flash-lite'])

    async def test_missing_document_route_does_not_fall_through_to_text(self):
        del self.models['gemini-4-hydrogen']
        del self.models['gemini-3.5-flash-lite']
        result = await self.ask('O que tem aqui?', files=[{'type': 'image'}])
        self.assertEqual(result.status_code, 503)
        self.generate.assert_not_awaited()

    async def test_no_previous_secret_in_search(self):
        await self.ask('Conteúdo da reunião privada', 'Agora pesquise as notícias de hoje')
        self.assertNotIn('reunião privada', str(self.generate.await_args_list[0]))

    async def test_search_with_upstream_sourced_context(self):
        await self.ask('Pesquise notícias de hoje', metadata={'sources': [{'source': {'url': 'https://example.org'}}]})
        self.assertNotIn('sonar-pro', self.calls())

    async def test_research_with_sources_and_synthesis(self):
        url = 'https://adapta.org/planos'
        self.generate.side_effect = [self.answer('Estimativa [1]', citations=[url]), self.answer('Análise [1]')]
        result = await self.ask('Mensagem privada anterior', self.question)
        self.assertEqual(self.calls(), ['sonar-pro', 'gpt-6.2-sol'])
        self.assertNotIn('Mensagem privada', str(self.generate.await_args_list[0]))
        self.assertIn(url, str(self.generate.await_args_list[1]))
        self.assertIn(url, result['choices'][0]['message']['content'])
        self.assertEqual(result['selected_model_id'], 'gpt-6.2-sol')
        self.assertEqual(result['usage']['total_tokens'], 20)
        self.assertAlmostEqual(result['usage']['cost'], 0.002)
        self.assertEqual(result['usage']['clubhub']['category'], 'business_research')

    async def test_research_followup_and_no_sources(self):
        self.generate.return_value = self.answer('Não há dados.', citations=['javascript:invalid'])
        result = await self.ask('Analise a adapta.org', 'E o faturamento deles?')
        self.assertEqual(self.calls(), ['sonar-pro'])
        self.assertIn('adapta.org', str(self.generate.await_args_list[0]))
        self.assertNotIn('javascript:', result['choices'][0]['message']['content'])
        self.assertIn('fontes', result['choices'][0]['message']['content'].lower())

    async def test_stream_backup_if_synthesis_times_out(self):
        self.generate.side_effect = [self.answer('Pesquisa', citations=['https://adapta.org']), TimeoutError()]
        result = await self.ask(self.question, stream=True)
        self.assertIsInstance(result, StreamingResponse)
        output = b''.join([part async for part in result.body_iterator])
        self.assertIn(b'sonar-pro', output)
        self.assertIn(b'Pesquisa', output)
        self.assertIn(b'https://adapta.org', output)
        self.assertIn(b'[DONE]', output)
        self.assertEqual(self.calls(), ['sonar-pro', 'gpt-6.2-sol'])

    async def test_unavailable_search_never_becomes_offline(self):
        self.generate.return_value = JSONResponse({'error': {'message': DEPRECATED}}, 404)
        result = await self.ask(self.question)
        self.assertEqual(self.calls(), ['sonar-pro', 'sonar'])
        self.assertNotIn(b'litellm', result.body)
        self.assertIn('pesquisa', json.loads(result.body)['error']['message'].lower())

    async def test_model_permissions_and_fallback(self):
        del self.models['claude-sonnet-5-5']
        result = await self.ask('Crie um botão em React')
        self.assertEqual(self.calls(), ['claude-haiku-4-5'])
        self.assertEqual(result['selected_model_id'], 'claude-haiku-4-5')
        del self.models['sonar']
        del self.models['sonar-pro']
        result = await self.ask(self.question)
        self.assertGreaterEqual(result.status_code, 400)
        self.generate.assert_awaited_once()

    async def test_auto_classifier_and_invalid_result(self):
        for category, expected in [('code', 'claude-sonnet-5-5'), ('openrouter/invalid', 'gemini-3.5-flash-lite')]:
            with self.subTest(category=category):
                self.generate.reset_mock()
                self.generate.side_effect = [self.answer(category), self.answer('ok')]
                result = await self.ask('Tenho duas alternativas conflitantes e gostaria de entender as diferenças')
                self.assertEqual(self.calls(), ['gemini-3.5-flash-lite', expected])
                self.assertLessEqual(self.generate.await_args_list[0].kwargs['form_data']['max_tokens'], 32)
                self.assertEqual(result['usage']['total_tokens'], 20)

    async def test_pro(self):
        self.generate.side_effect = [self.answer('Rascunho'), self.answer('Revisão')]
        result = await self.ask('Revise a minha estratégia', mode='clubhub-pro')
        self.assertEqual(self.calls(), ['claude-sonnet-5-5', 'gpt-6.2-sol'])
        self.assertIn('Rascunho', str(self.generate.await_args_list[-1]))
        self.assertEqual(result['choices'][0]['message']['content'], 'Revisão')

    async def test_single_stream_fallback(self):
        chunk = b'data: {"choices":[{"delta":{"content":"ok"}}]}\n\n'
        self.generate.side_effect = [
            HTTPException(404, DEPRECATED),
            StreamingResponse(iter([chunk, b'data: [DONE]\n\n'])),
        ]
        response = await self.ask('Crie um componente React', stream=True)
        content = b''.join([part async for part in response.body_iterator])
        self.assertIn(b'claude-haiku-4-5', content)
        self.assertIn(chunk, content)
        self.assertEqual(self.calls(), ['claude-sonnet-5-5', 'claude-haiku-4-5'])
