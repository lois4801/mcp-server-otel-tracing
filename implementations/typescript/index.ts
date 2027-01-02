// MCP Tool Dispatcher & OpenTelemetry Span Aggregator — TypeScript Reference Implementation (mcp-server-otel-tracing)

export interface RankedItem {
  id: string;
  score: number;
  tokens: number;
}

export function reciprocalRankFusion(
  rankings: readonly (readonly string[])[],
  k = 60.0,
): Array<{ id: string; score: number }> {
  const scores = new Map<string, number>();
  for (const list of rankings) {
    list.forEach((id, idx) => {
      const prev = scores.get(id) ?? 0;
      scores.set(id, prev + 1 / (k + idx + 1));
    });
  }
  return [...scores.entries()]
    .map(([id, score]) => ({ id, score }))
    .sort((a, b) => b.score - a.score || a.id.localeCompare(b.id));
}

export function packContextBudget(items: readonly RankedItem[], budget = 160): RankedItem[] {
  const seen = new Set<string>();
  const packed: RankedItem[] = [];
  let used = 0;
  for (const item of [...items].sort((a, b) => b.score - a.score)) {
    if (seen.has(item.id)) continue;
    if (used + item.tokens <= budget) {
      seen.add(item.id);
      packed.push(item);
      used += item.tokens;
    }
  }
  return packed;
}

export function validateToolStep(
  tool: string,
  allowlist: readonly string[],
  stepIndex: number,
  maxSteps = 6,
): { allowed: boolean; reason: string } {
  if (stepIndex >= maxSteps) return { allowed: false, reason: "step_budget_exceeded" };
  if (!allowlist.includes(tool)) return { allowed: false, reason: "tool_not_allowlisted" };
  return { allowed: true, reason: "ok" };
}

export function estimateTokenCostUsd(tokens: number, costPer1k = 0.0018): number {
  return Number(((Math.max(0, tokens) / 1000) * costPer1k).toFixed(6));
}
