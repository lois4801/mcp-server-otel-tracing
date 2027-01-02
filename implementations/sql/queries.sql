-- Retrieval & Agent Telemetry Queries (mcp-server-otel-tracing)
SELECT tool_name, rrf_score, tokens_used
FROM mcp_otel_spans
WHERE step_allowed = 1
ORDER BY rrf_score DESC;

SELECT SUM(tokens_used) AS total_tokens, ROUND(SUM(cost_usd), 6) AS total_cost_usd
FROM mcp_otel_spans;

SELECT step_allowed, COUNT(*) AS step_count
FROM mcp_otel_spans
GROUP BY step_allowed;
