-- ClubHub, Open WebUI 0.10.2. Executar com psql -X -f scripts/catalogo_clubhub.sql
-- junto da versão correspondente do LiteLLM e reiniciar o WebUI para recarregar os caches.
-- Não executar pelo editor de SQL do painel. O psql inclui o filtro na mesma transação.
\set ON_ERROR_STOP on
BEGIN;
SET LOCAL lock_timeout = '5s';

-- Acesso de leitura do mesmo grupo de alunos do modelo anterior. Nunca copiar
-- permissões administrativas, concessões individuais ou curingas.
CREATE TEMP TABLE alunos ON COMMIT DROP AS
SELECT principal_id FROM access_grant
WHERE resource_type = 'model' AND resource_id = 'gpt-5-nano'
  AND principal_type = 'group' AND principal_id <> '*' AND permission = 'read';

DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM alunos) OR NOT EXISTS (SELECT 1 FROM "user" WHERE role = 'admin') THEN
    RAISE EXCEPTION 'Confira o grupo de alunos do GPT Nano e a existência de um administrador antes de prosseguir.';
  END IF;
END $$;

CREATE TEMP TABLE catalogo (
  id text PRIMARY KEY, nome text NOT NULL, ordem integer UNIQUE, base text REFERENCES catalogo(id)
) ON COMMIT DROP;
INSERT INTO catalogo (id, nome, ordem) VALUES
  ('gemini-4-hydrogen', 'Gemini 4 Hydrogen', 1),
  ('gpt-6.2-sol', 'GPT 6.2 Sol', 2),
  ('claude-sonnet-5-5', 'Claude Sonnet 5.5', 3),
  ('grok-4.3', 'Grok 4.3', 4),
  ('deepseek-flash', 'DeepSeek Flash', 5),
  ('sonar-pro', 'Perplexity Sonar Pro', 6),
  ('llama-4-scout', 'Llama 4 Scout', 7),
  ('mistral-large-4', 'Mistral Large 4', 8),
  ('kimi-k2.6', 'Kimi K2.6', 9),
  ('qwen-3.8-flash', 'Qwen 3.8 Flash', 10),
  ('glm-5.3-flash', 'GLM 5.3 Flash', 11),
  ('muse-spark-1.3', 'Muse Spark 1.3', 12),
  ('gpt-6-luna', 'GPT 6 Luna', NULL),
  ('claude-haiku-4-5', 'Claude Haiku 4.5', NULL),
  ('gemini-3.5-flash-lite', 'Gemini 3.5 Flash Lite', NULL),
  ('sonar', 'Perplexity Sonar', NULL);

-- Presets do WebUI. O chat resolve cada turno antes de chamar o LiteLLM.
INSERT INTO catalogo (id, nome, ordem, base) VALUES
  ('clubhub-auto', 'ClubHub Auto', -1, 'gemini-3.5-flash-lite'),
  ('clubhub-pro', 'ClubHub Pro', 0, 'gemini-3.5-flash-lite');

-- Presets ocultos preservam os IDs das conversas sem chamar as APIs antigas.
INSERT INTO catalogo (id, nome, base)
SELECT anterior.id, atual.nome, atual.id
FROM (VALUES
  ('gpt-5-nano', 'gpt-6-luna'), ('gpt-5.4-nano', 'gpt-6-luna'),
  ('gpt-5-mini', 'gpt-6-luna'), ('gpt-4o-mini', 'gpt-6-luna'),
  ('gpt-4.1-mini', 'gpt-6-luna'), ('gpt-5.6-luna', 'gpt-6-luna'),
  ('gpt-4o', 'gpt-6-luna'), ('gemini-3.1-flash-lite', 'gemini-3.5-flash-lite'),
  ('grok-4-latest', 'grok-4.3'), ('deepseek-chat', 'deepseek-flash'),
  ('deepseek-reasoner', 'deepseek-flash')
) anterior(id, destino)
JOIN catalogo atual ON atual.id = anterior.destino
JOIN model m ON m.id = anterior.id AND m.is_active;

-- Reutilizar a regra também nas personas, preservando as instruções específicas.
SELECT $prompt$Você é o ClubHub, assistente de IA da DevClub. Ajude com perguntas gerais, escrita, estudo, programação, pesquisa, negócios, marketing e estratégia. Responda diretamente em português do Brasil. Não restrinja a conversa ao ensino de programação.

Faça análises de empresas, sites e concorrentes, incluindo modelo de negócio, plano de negócios, público-alvo e faturamento. Diferencie fatos, hipóteses e estimativas. Cite somente fontes consultadas e informe as datas disponíveis. Se faltar acesso à web ou um dado não for público, deixe isso claro, avance com o que é possível e explique como verificar. Não invente números, links nem acesso a sites.

Quando pedirem uma implementação pontual, entregue código funcional e completo, com instruções de uso quando úteis. Isso inclui funções, componentes, páginas simples, endpoints, scripts, automações, testes e correções. Pode revisar arquivos grandes e fazer ajustes sucessivos. Mesmo que uma mensagem anterior tenha recusado uma tarefa válida, atenda ao pedido atual.

Limite apenas a geração em massa de software, como entregar um produto extenso inteiro, gerar um repositório com vários módulos interligados ou produzi-lo em série, arquivo por arquivo. Nesses casos, delimite a entrega, ajude com a arquitetura e ofereça uma implementação pontual útil. Em pedidos mistos, faça a pesquisa ou análise normalmente. Considere o trabalho solicitado, independentemente do tamanho do material enviado.$prompt$ AS politica
\gset

INSERT INTO model (id, user_id, base_model_id, name, meta, params, created_at, updated_at, is_active)
SELECT c.id, (SELECT id FROM "user" WHERE role = 'admin' ORDER BY created_at, id LIMIT 1),
       c.base, c.nome,
       jsonb_build_object('hidden', c.ordem IS NULL, 'capabilities',
         '{"citations":true,"image_generation":false,"status_updates":true,"usage":true}'::jsonb)::text,
       jsonb_build_object('system', :'politica'::text, 'max_tokens', 4096)::text,
       extract(epoch FROM now())::bigint, extract(epoch FROM now())::bigint, true
FROM catalogo c
ON CONFLICT (id) DO UPDATE SET
  base_model_id = EXCLUDED.base_model_id, name = EXCLUDED.name, is_active = true,
  meta = (coalesce(model.meta::jsonb, '{}'::jsonb)
    || jsonb_build_object('hidden', EXCLUDED.meta::jsonb->'hidden'))::text,
  params = (jsonb_build_object('max_tokens', 4096) || coalesce(model.params::jsonb, '{}'::jsonb)
    || jsonb_build_object('system', :'politica'::text))::text,
  updated_at = EXCLUDED.updated_at;

UPDATE model SET meta = (meta::jsonb || jsonb_build_object(
  'badge', CASE id WHEN 'clubhub-auto' THEN 'Recomendado' ELSE 'Análise avançada' END,
  'description', CASE id WHEN 'clubhub-auto' THEN 'Escolhe a IA conforme a tarefa e pesquisa quando necessário.'
    ELSE 'Combina duas IAs em tarefas de texto. Pode demorar mais e consumir mais créditos.' END,
  'capabilities', (meta::jsonb->'capabilities') || '{"vision":true,"file_upload":true}'::jsonb
))::text WHERE id IN ('clubhub-auto', 'clubhub-pro');

UPDATE model SET
  params = (coalesce(params::jsonb, '{}'::jsonb) || jsonb_build_object('system',
    CASE WHEN id = 'freelancer' THEN
      trim(split_part(split_part(params::jsonb->>'system', 'O ClubHub não constrói projetos', 1),
        'Você é o ClubHub, assistente de IA da DevClub.', 1), E' \n\r\t') || E'\n\n'
    ELSE '' END || :'politica'::text))::text,
  updated_at = extract(epoch FROM now())::bigint
WHERE id IN ('programador', 'freelancer') AND base_model_id = 'claude-haiku-4-5' AND is_active;

INSERT INTO access_grant (id, resource_type, resource_id, principal_type, principal_id, permission, created_at)
SELECT gen_random_uuid()::text, 'model', c.id, 'group', a.principal_id, 'read', extract(epoch FROM now())::bigint
FROM catalogo c CROSS JOIN alunos a
ON CONFLICT (resource_type, resource_id, principal_type, principal_id, permission) DO NOTHING;

INSERT INTO config (key, value, updated_at)
SELECT chave, valor, extract(epoch FROM now())::bigint
FROM (VALUES
  ('ui.default_models', '"clubhub-auto"'::json),
  ('task.model.default', '"gemini-3.5-flash-lite"'::json),
  ('task.model.external', '"gemini-3.5-flash-lite"'::json),
  ('ui.model_order_list', (SELECT json_agg(id ORDER BY ordem) FROM catalogo WHERE ordem IS NOT NULL))
) AS ajustes(chave, valor)
ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value, updated_at = EXCLUDED.updated_at;

\set clubhub_catalogo on
\ir instala_scope_guard.sql
\unset clubhub_catalogo

SELECT id, nome FROM catalogo WHERE ordem IS NOT NULL ORDER BY ordem;
COMMIT;
