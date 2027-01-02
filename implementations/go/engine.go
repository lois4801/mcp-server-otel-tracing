// Package mcpotel provides the Go implementation of MCP Tool Dispatcher & OpenTelemetry Span Aggregator.
package mcpotel

import (
	"math"
	"sort"
)

type RankedItem struct {
	ID     string
	Score  float64
	Tokens int
}

func ReciprocalRankFusion(rankings [][]string, k float64) []RankedItem {
	scores := map[string]float64{}
	for _, list := range rankings {
		for idx, id := range list {
			scores[id] += 1.0 / (k + float64(idx+1))
		}
	}
	out := make([]RankedItem, 0, len(scores))
	for id, sc := range scores {
		out = append(out, RankedItem{ID: id, Score: sc})
	}
	sort.Slice(out, func(i, j int) bool {
		if out[i].Score == out[j].Score {
			return out[i].ID < out[j].ID
		}
		return out[i].Score > out[j].Score
	})
	return out
}

func PackContextBudget(items []RankedItem, budget int) []RankedItem {
	cp := append([]RankedItem(nil), items...)
	sort.Slice(cp, func(i, j int) bool { return cp[i].Score > cp[j].Score })
	seen := map[string]bool{}
	packed := []RankedItem{}
	used := 0
	for _, it := range cp {
		if seen[it.ID] {
			continue
		}
		if used+it.Tokens <= budget {
			seen[it.ID] = true
			packed = append(packed, it)
			used += it.Tokens
		}
	}
	return packed
}

func ValidateToolStep(tool string, allowlist []string, stepIndex, maxSteps int) (bool, string) {
	if stepIndex >= maxSteps {
		return false, "step_budget_exceeded"
	}
	for _, a := range allowlist {
		if a == tool {
			return true, "ok"
		}
	}
	return false, "tool_not_allowlisted"
}

func EstimateTokenCostUSD(tokens int, costPer1k float64) float64 {
	if tokens < 0 {
		tokens = 0
	}
	return math.Round((float64(tokens)/1000.0)*costPer1k*1e6) / 1e6
}
