#include <assert.h>
#include <math.h>
#include <stddef.h>
#include <stdio.h>

double rrf_score(int rank_a, int rank_b, double k);
int pack_token_budget(const int *tokens, size_t n, int budget);
int step_within_budget(int step_index, int max_steps);
double estimate_token_cost_usd(int tokens, double cost_per_1k);

int main(void) {
    assert(rrf_score(0, 1, 60.0) > rrf_score(0, -1, 60.0));
    int toks[3] = {60, 50, 30};
    assert(pack_token_budget(toks, 3, 95) == 2);
    assert(step_within_budget(2, 4) == 1 && step_within_budget(4, 4) == 0);
    assert(fabs(estimate_token_cost_usd(2500, 0.002) - 0.005) < 1e-9);
    printf("C11 test_core passed (4/4)\n");
    return 0;
}
