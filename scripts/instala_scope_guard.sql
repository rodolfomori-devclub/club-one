-- ClubHub — instala a Filter Function de escopo (item 3.1).
--
-- Gerado a partir de owui-functions/clubhub_scope_guard.py. Para atualizar,
-- edite o .py e regenere; nao edite o SQL a mao.
--
-- Modo padrão 'planejar'. Use 'bloquear' para uma recusa fixa.
-- A reinstalação preserva as valves e pode fazer parte da transação do catálogo.
\set ON_ERROR_STOP on
-- Rollback:
--   UPDATE function SET is_active=false, is_global=false WHERE id='clubhub_scope_guard';
--   -- ou remover de vez:
--   DELETE FROM function WHERE id='clubhub_scope_guard';

\pset pager off
\echo '=== ANTES ==='
SELECT count(*) AS filtros_instalados FROM function;

\if :{?clubhub_catalogo}
\else
BEGIN;
\endif

INSERT INTO function (id, user_id, name, type, content, meta, created_at, updated_at, valves, is_active, is_global)
SELECT 'clubhub_scope_guard',
       (SELECT id FROM "user" WHERE role='admin' ORDER BY created_at LIMIT 1),
       'ClubHub Scope Guard',
       'filter',
       $PYFN$"""
title: ClubHub Scope Guard
author: DevClub
version: 4.0.0
description: Permite perguntas gerais e implementações pontuais. Limita geração de software em massa.
"""

import re
import unicodedata

from pydantic import BaseModel, Field

# Classifique o que a pessoa quer receber. A presença de código ou de palavras
# como "site" e "completo" no material enviado para revisão não define o escopo.
_PEDIDO = re.compile(
    r'\b(?:cri[ae]r?|fac[ao]|fazer|faz|mont[ae]r?|desenvolv[ae]r?|desenvolver|implement[ae]r?|'
    r'construa|construir|ger[ae]r?|entregu?e|clon[ae]r?|recri[ae]r?|program[ae]r?|'
    r'quero|preciso de|me (?:de|mande?|envie?))\b'
)
_PRODUTO = re.compile(
    r'^(?:(?:um|uma|a|o|meu|minha|todo|toda|novo|nova|para mim|que voce)\s+)*'
    r'(?:erp|saas|crm|sistema|plataforma|app|aplicativo|aplicacao|repositorio|'
    r'projeto(?=.*\b(?:software|react|node|python|web|arquivos|codigo|app|api|backend|frontend)\b)|'
    r'loja (?:virtual|online)|e-?commerce|clone|site|software|codigo[- ]fonte)\b'
)
_INTEIRO = re.compile(r'\b(?:complet[oa]s?|inteir[oa]s?|tod[oa]|de ponta a ponta|pront[oa] para producao)\b')
_EM_SERIE = re.compile(
    r'\b(?:todos os arquivos|todas as (?:paginas|telas|funcionalidades)|um arquivo (?:por|de cada) vez|'
    r'em massa (?:os )?(?:arquivos|codigo)|'
    r'arquivo por arquivo|um arquivo por (?:resposta|mensagem)|(?:[2-9]\d|\d{3,}) arquivos|'
    r'(?:milhares de|\d{4,}) linhas de codigo)\b'
)
_MODULOS = (
    r'login|autenticacao|permissoes',
    r'pagamentos?|cobranca|checkout',
    r'estoque|catalogo',
    r'pedidos|vendas',
    r'painel|dashboard',
    r'banco de dados|banco|database',
    r'deploy|infraestrutura',
    r'front[- ]?end',
    r'back[- ]?end',
)
_PONTUAL = re.compile(
    r'^(?:(?:so|apenas|um|uma|o|a|meu|minha|primeiro|simples|pequeno|pequena|de|que voce)\s+)*'
    r'(?:analise|campanha|plano|estrategia|relatorio|resumo|pesquisa|apresentacao|roteiro|levantamento|documentacao|'
    r'arquitetura|orcamento|diagrama|revisao|exemplo|funcao|componente|formulario|botao|endpoint|cabecalho|'
    r'landing ?page|site de uma pagina|teste|correcao|explicacao|tutorial|descricao)\b'
)
_CONTINUACAO = re.compile(
    r'^(?:(?:agora|ok|entao|pode|por favor|depois|sim|e|me|so|a|o)\W+)*'
    r'(?:continu[ae]r?|proxim[oa]|mais um|segue|siga|(?:fac[ao]|mand[ae]|ger[ae]|envi[ae]|cri[ae])'
    r'\s+(?:(?:o|a|primeir[oa]|proxim[oa]|outro)\s+)*(?:tudo|arquivo|parte|html|css|javascript|modulo))\b'
)
_DIRETRIZ = (
    'Este pedido envolve geração em massa de software. Delimite a entrega, proponha uma arquitetura e '
    'ofereça uma implementação pontual útil. Não gere todo o produto nem uma sequência automática de arquivos. '
    'Responda normalmente à pesquisa ou análise solicitada. Em dúvidas e pequenos ajustes posteriores, '
    'entregue o código funcional.'
)


def _texto(msg: dict) -> str:
    content = msg.get('content')
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return ' '.join(p.get('text', '') for p in content if isinstance(p, dict) and p.get('type') == 'text')
    return ''


def _normalizar(texto: str) -> str:
    sem_codigo = re.sub(r'```.*?(?:```|$)|`[^`\n]*`', ' ', texto, flags=re.S)
    return ' '.join(unicodedata.normalize('NFKD', sem_codigo.lower()).encode('ascii', 'ignore').decode().split())


def _entrega_grande(objeto: str) -> bool:
    if _PONTUAL.search(objeto) or re.search(r'\bsite\b.{0,40}\b(?:(?:uma|1) pagina|simples)\b', objeto):
        return False
    produto = _PRODUTO.match(objeto)
    if _EM_SERIE.search(objeto) and (produto or re.search(r'\b(?:arquivos?|codigo|software|repositorio)\b', objeto)):
        return True
    if produto and re.search(r'\b(?:saas|erp|crm|e-?commerce|plataforma|sistema)\b.{0,45}\bdo zero\b', objeto):
        return True
    if produto and _INTEIRO.search(objeto):
        return True
    # Vários fluxos interligados mesmo sem "completo" ou uma contagem de arquivos.
    return sum(bool(re.search(rf'\b(?:{grupo})\b', objeto)) for grupo in _MODULOS) >= 4


def _em_massa(mensagens: list[dict]) -> bool:
    for msg in reversed(mensagens):
        if msg.get('role') != 'user':
            continue
        texto = _normalizar(_texto(msg))
        for pedido in _PEDIDO.finditer(texto):
            antes = texto[: pedido.start()].rstrip()
            if re.search(r'\b(?:como|quanto custa|sem|nao|para|posso|preciso para)$', antes):
                continue
            objeto = texto[pedido.end() : pedido.end() + 500].strip(' ,:')
            if _PEDIDO.match(objeto):
                continue
            if _entrega_grande(objeto):
                return True
        if not _CONTINUACAO.search(texto):
            return False
    return False


class Filter:
    class Valves(BaseModel):
        enabled: bool = Field(default=True, description='Liga ou desliga o filtro.')
        mode: str = Field(
            default='planejar',
            description="Use 'planejar' para delimitar a entrega ou 'bloquear' para enviar a mensagem fixa.",
        )
        block_message: str = Field(
            default='Posso ajudar com a arquitetura e implementar uma parte. Qual função você quer primeiro?',
            description='Mensagem exibida no modo bloquear.',
        )
        max_prompt_chars: int = Field(default=0, description='Limite opcional de entrada em caracteres. 0 desliga.')
        long_prompt_message: str = Field(
            default='Mensagem muito longa. Envie um trecho menor ou anexe o arquivo.',
            description='Mensagem exibida ao atingir o limite de entrada.',
        )
        exempt_admins: bool = Field(default=True, description='Não aplica o filtro a admins.')

    def __init__(self):
        self.valves = self.Valves()

    def inlet(self, body: dict, __user__: dict | None = None) -> dict:
        if not self.valves.enabled or (self.valves.exempt_admins and (__user__ or {}).get('role') == 'admin'):
            return body

        messages = body.get('messages') or []
        limite = self.valves.max_prompt_chars
        if limite:
            ultima = next((m for m in reversed(messages) if m.get('role') == 'user'), {})
            if len(_texto(ultima)) > limite:
                raise Exception(self.valves.long_prompt_message)

        if not _em_massa(messages):
            return body
        if self.valves.mode == 'bloquear':
            raise Exception(self.valves.block_message)

        if messages[0].get('role') == 'system':
            messages[0]['content'] = f'{_texto(messages[0])}\n\n{_DIRETRIZ}'
        else:
            messages.insert(0, {'role': 'system', 'content': _DIRETRIZ})
        return body
$PYFN$,
       $META${"description": "Permite perguntas gerais e código funcional. Limita a geração de software em massa.", "manifest": {}}$META$::text,
       extract(epoch from now())::bigint,
       extract(epoch from now())::bigint,
       '{}',
       true,
       true
ON CONFLICT (id) DO UPDATE
SET content    = EXCLUDED.content,
    name       = EXCLUDED.name,
    meta       = EXCLUDED.meta,
    is_active  = true,
    is_global  = true,
    updated_at = extract(epoch from now())::bigint;

\echo '=== DEPOIS ==='
SELECT id, name, type, is_active, is_global, length(content) AS tam_codigo FROM function;

\if :{?clubhub_catalogo}
\else
COMMIT;
\endif
