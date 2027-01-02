package mcpotel

import "testing"

func TestRRF(t *testing.T) {
	fused := ReciprocalRankFusion([][]string{{"doc-b", "doc-a"}, {"doc-a", "doc-c"}}, 60.0)
	if len(fused) != 3 || fused[0].ID != "doc-a" {
		t.Fatalf("expected doc-a first, got %+v", fused)
	}
}

func TestPackContextBudget(t *testing.T) {
	packed := PackContextBudget([]RankedItem{
		{ID: "d1", Score: 0.9, Tokens: 60},
		{ID: "d1", Score: 0.85, Tokens: 60},
		{ID: "d2", Score: 0.8, Tokens: 50},
		{ID: "d3", Score: 0.7, Tokens: 30},
	}, 95)
	if len(packed) != 2 || packed[0].ID != "d1" || packed[1].ID != "d3" {
		t.Fatalf("unexpected packed set: %+v", packed)
	}
}

func TestValidateToolStep(t *testing.T) {
	if ok, _ := ValidateToolStep("search_docs", []string{"search_docs"}, 1, 4); !ok {
		t.Fatal("expected allowlisted tool to pass")
	}
	if ok, reason := ValidateToolStep("drop_table", []string{"search_docs"}, 1, 4); ok || reason != "tool_not_allowlisted" {
		t.Fatalf("expected rejection, got %v %s", ok, reason)
	}
}

func TestEstimateTokenCostUSD(t *testing.T) {
	if EstimateTokenCostUSD(2500, 0.002) != 0.005 {
		t.Fatal("unexpected token cost")
	}
}
