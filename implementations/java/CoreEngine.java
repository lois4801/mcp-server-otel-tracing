// MCP Tool Dispatcher & OpenTelemetry Span Aggregator — Java 21 Reference Implementation (mcp-server-otel-tracing)
import java.util.*;

public final class CoreEngine {
    public record RankedItem(String id, double score, int tokens) {}

    public static List<RankedItem> reciprocalRankFusion(List<List<String>> rankings, double k) {
        Map<String, Double> scores = new HashMap<>();
        for (List<String> list : rankings) {
            for (int i = 0; i < list.size(); i++) {
                scores.merge(list.get(i), 1.0 / (k + i + 1), Double::sum);
            }
        }
        List<RankedItem> out = new ArrayList<>();
        for (var e : scores.entrySet()) out.add(new RankedItem(e.getKey(), e.getValue(), 0));
        out.sort((a, b) -> b.score() != a.score() ? Double.compare(b.score(), a.score()) : a.id().compareTo(b.id()));
        return out;
    }

    public static List<RankedItem> packContextBudget(List<RankedItem> items, int budget) {
        List<RankedItem> sorted = new ArrayList<>(items);
        sorted.sort((a, b) -> Double.compare(b.score(), a.score()));
        Set<String> seen = new HashSet<>();
        List<RankedItem> packed = new ArrayList<>();
        int used = 0;
        for (RankedItem it : sorted) {
            if (seen.contains(it.id())) continue;
            if (used + it.tokens() <= budget) {
                seen.add(it.id());
                packed.add(it);
                used += it.tokens();
            }
        }
        return packed;
    }

    public static boolean isToolStepAllowed(String tool, List<String> allowlist, int stepIndex, int maxSteps) {
        return stepIndex < maxSteps && allowlist.contains(tool);
    }

    public static double estimateTokenCostUsd(int tokens, double costPer1k) {
        return Math.round((Math.max(0, tokens) / 1000.0) * costPer1k * 1_000_000.0) / 1_000_000.0;
    }
}
