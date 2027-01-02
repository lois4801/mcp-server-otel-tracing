import java.util.*;

public final class CoreEngineTest {
    private static void check(boolean cond, String msg) {
        if (!cond) throw new AssertionError(msg);
    }

    public static void main(String[] args) {
        var fused = CoreEngine.reciprocalRankFusion(List.of(List.of("doc-b", "doc-a"), List.of("doc-a", "doc-c")), 60.0);
        check("doc-a".equals(fused.get(0).id()), "RRF consensus top doc failed");

        var packed = CoreEngine.packContextBudget(List.of(
            new CoreEngine.RankedItem("d1", 0.9, 60),
            new CoreEngine.RankedItem("d1", 0.85, 60),
            new CoreEngine.RankedItem("d2", 0.8, 50),
            new CoreEngine.RankedItem("d3", 0.7, 30)
        ), 95);
        check(packed.size() == 2 && "d1".equals(packed.get(0).id()) && "d3".equals(packed.get(1).id()), "context pack failed");

        check(CoreEngine.isToolStepAllowed("search_docs", List.of("search_docs"), 1, 4), "allowlisted tool failed");
        check(!CoreEngine.isToolStepAllowed("drop_table", List.of("search_docs"), 1, 4), "sandbox block failed");
        check(CoreEngine.estimateTokenCostUsd(2500, 0.002) == 0.005, "token cost failed");
        System.out.println("Java CoreEngineTest passed (4/4)");
    }
}
