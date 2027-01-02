/* MCP Tool Dispatcher & OpenTelemetry Span Aggregator — C11 Reference Implementation (mcp-server-otel-tracing) */
#include <stddef.h>

double rrf_score(int rank_a, int rank_b, double k) {
    double s = 0.0;
    if (rank_a >= 0) s += 1.0 / (k + (double)(rank_a + 1));
    if (rank_b >= 0) s += 1.0 / (k + (double)(rank_b + 1));
    return s;
}

int pack_token_budget(const int *tokens, size_t n, int budget) {
    int used = 0, count = 0;
    for (size_t i = 0; i < n; i++) {
        if (used + tokens[i] <= budget) {
            used += tokens[i];
            count++;
        }
    }
    return count;
}

int step_within_budget(int step_index, int max_steps) {
    return step_index >= 0 && step_index < max_steps ? 1 : 0;
}

double estimate_token_cost_usd(int tokens, double cost_per_1k) {
    if (tokens < 0) tokens = 0;
    return ((double)tokens / 1000.0) * cost_per_1k;
}
