-- Últimos 30 dias de Auto e Pro. Sem conteúdo das mensagens ou identificação dos alunos.
-- A latência vai até a primeira resposta disponível, incluindo a revisão quando solicitada.
-- O custo informado pelo provedor pode ser parcial. Ausência de custo não significa custo zero.
WITH avaliacoes AS (
    SELECT DISTINCT ON (user_id, meta->>'chat_id', meta->>'message_id')
        user_id, (meta->>'chat_id') || '-' || (meta->>'message_id') AS mensagem,
        data->>'rating' AS nota
    FROM feedback
    WHERE type = 'rating' AND updated_at >= extract(epoch FROM now() - interval '30 days')
    ORDER BY user_id, meta->>'chat_id', meta->>'message_id', updated_at DESC, id DESC
), respostas AS (
    SELECT id, user_id, chat_id, model_id, usage->'clubhub'->>'category' AS categoria,
        usage->'clubhub'->>'model' AS modelo,
        CASE WHEN json_typeof(usage->'clubhub'->'latency_ms') = 'number'
            THEN (usage->'clubhub'->>'latency_ms')::numeric END AS ms,
        CASE WHEN json_typeof(usage->'total_tokens') = 'number' THEN (usage->>'total_tokens')::numeric END AS tokens,
        CASE WHEN json_typeof(usage->'output_tokens') = 'number' THEN (usage->>'output_tokens')::numeric END AS saida,
        CASE WHEN json_typeof(usage->'cost') = 'number' THEN (usage->>'cost')::numeric END AS custo
    FROM chat_message
    WHERE role = 'assistant' AND done AND model_id IN ('clubhub-auto', 'clubhub-pro')
        AND created_at >= extract(epoch FROM now() - interval '30 days')
        AND usage->'clubhub'->>'category' IS NOT NULL
), volumes AS (
    SELECT *,
        sum(saida) OVER (PARTITION BY model_id, categoria, modelo, user_id) AS saida_aluno,
        sum(saida) OVER (PARTITION BY model_id, categoria, modelo, chat_id) AS saida_conversa
    FROM respostas
)
SELECT model_id AS modo, categoria, modelo, count(*) AS respostas,
    count(nota) AS avaliadas, count(*) FILTER (WHERE nota = '1') AS positivas,
    round(avg(ms)) AS latencia_media_ms, sum(tokens) AS tokens,
    count(custo) AS respostas_com_custo, sum(custo) AS custo_informado_usd,
    max(saida_aluno) AS pico_tokens_saida_por_aluno, max(saida_conversa) AS pico_tokens_saida_por_conversa
FROM volumes v LEFT JOIN avaliacoes a ON a.mensagem = v.id AND a.user_id = v.user_id
GROUP BY model_id, categoria, modelo
ORDER BY respostas DESC, modo, categoria, modelo;
