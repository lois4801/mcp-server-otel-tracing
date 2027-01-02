using Xunit;

namespace McpServerOtelTracing;

public sealed class CoreEngineTests
{
    [Fact]
    public void RrfRanksConsensusDocumentFirst()
    {
        var fused = CoreEngine.ReciprocalRankFusion(new[] { new[] { "doc-b", "doc-a" }, new[] { "doc-a", "doc-c" } });
        Assert.Equal("doc-a", fused[0].Id);
    }

    [Fact]
    public void ContextPackerEnforcesTokenBudget()
    {
        var packed = CoreEngine.PackContextBudget(new[]
        {
            new RankedItem("d1", 0.9, 60),
            new RankedItem("d1", 0.85, 60),
            new RankedItem("d2", 0.8, 50),
            new RankedItem("d3", 0.7, 30),
        }, 95);
        Assert.Equal(2, packed.Count);
        Assert.Equal("d3", packed[1].Id);
    }

    [Fact]
    public void ToolSandboxEnforcesAllowlist()
    {
        Assert.True(CoreEngine.IsToolStepAllowed("search_docs", new[] { "search_docs" }, 1, 4));
        Assert.False(CoreEngine.IsToolStepAllowed("drop_table", new[] { "search_docs" }, 1, 4));
    }

    [Fact]
    public void EstimatesDeterministicTokenCost()
    {
        Assert.Equal(0.005, CoreEngine.EstimateTokenCostUsd(2500, 0.002));
    }
}
