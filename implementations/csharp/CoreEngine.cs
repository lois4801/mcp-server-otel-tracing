// MCP Tool Dispatcher & OpenTelemetry Span Aggregator — C# / .NET 8 Reference Implementation (mcp-server-otel-tracing)
namespace McpServerOtelTracing;

public sealed record RankedItem(string Id, double Score, int Tokens);

public static class CoreEngine
{
    public static IReadOnlyList<RankedItem> ReciprocalRankFusion(IReadOnlyList<IReadOnlyList<string>> rankings, double k = 60.0)
    {
        var scores = new Dictionary<string, double>(StringComparer.Ordinal);
        foreach (var list in rankings)
        {
            for (var i = 0; i < list.Count; i++)
            {
                scores[list[i]] = scores.GetValueOrDefault(list[i]) + 1.0 / (k + i + 1);
            }
        }
        return scores
            .Select(kv => new RankedItem(kv.Key, kv.Value, 0))
            .OrderByDescending(x => x.Score)
            .ThenBy(x => x.Id, StringComparer.Ordinal)
            .ToList();
    }

    public static IReadOnlyList<RankedItem> PackContextBudget(IReadOnlyList<RankedItem> items, int budget = 160)
    {
        var seen = new HashSet<string>(StringComparer.Ordinal);
        var packed = new List<RankedItem>();
        var used = 0;
        foreach (var item in items.OrderByDescending(x => x.Score))
        {
            if (!seen.Add(item.Id)) continue;
            if (used + item.Tokens <= budget)
            {
                packed.Add(item);
                used += item.Tokens;
            }
        }
        return packed;
    }

    public static bool IsToolStepAllowed(string tool, IReadOnlyCollection<string> allowlist, int stepIndex, int maxSteps = 6) =>
        stepIndex < maxSteps && allowlist.Contains(tool);

    public static double EstimateTokenCostUsd(int tokens, double costPer1k = 0.0018) =>
        Math.Round((Math.Max(0, tokens) / 1000.0) * costPer1k, 6);
}
