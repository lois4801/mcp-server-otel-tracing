import test from "node:test";
import assert from "node:assert/strict";
import { reciprocalRankFusion, packContextBudget, validateToolStep, estimateTokenCostUsd } from "./index.ts";

test("RRF ranks consensus documents first", () => {
  const fused = reciprocalRankFusion([["doc-b", "doc-a"], ["doc-a", "doc-c"]]);
  assert.equal(fused[0].id, "doc-a");
  assert.ok(fused[0].score > fused[1].score);
});

test("context packer deduplicates and respects token budget", () => {
  const packed = packContextBudget([
    { id: "d1", score: 0.9, tokens: 60 },
    { id: "d1", score: 0.85, tokens: 60 },
    { id: "d2", score: 0.8, tokens: 50 },
    { id: "d3", score: 0.7, tokens: 30 },
  ], 95);
  assert.deepEqual(packed.map((x) => x.id), ["d1", "d3"]);
});

test("tool step guard enforces allowlist and max step budget", () => {
  assert.equal(validateToolStep("search_docs", ["search_docs", "query_sql"], 1, 4).allowed, true);
  assert.equal(validateToolStep("drop_table", ["search_docs"], 1, 4).reason, "tool_not_allowlisted");
  assert.equal(validateToolStep("search_docs", ["search_docs"], 4, 4).reason, "step_budget_exceeded");
});

test("token cost estimator computes deterministic USD cost", () => {
  assert.equal(estimateTokenCostUsd(2500, 0.002), 0.005);
});
