"""OpenTelemetry (OTel) Generative AI (GenAI) semantic-convention span recorder and
OpenTelemetry Protocol (OTLP) JSON exporter, plus a Financial Operations (FinOps)
cost-per-1,000-calls calculator."""

from __future__ import annotations

import itertools
import secrets
import time
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any, Iterator

from .schemas import SpanRecord

# OTel GenAI semantic convention attribute names.
GEN_AI_SYSTEM = "gen_ai.system"
GEN_AI_OPERATION = "gen_ai.operation.name"
GEN_AI_REQUEST_MODEL = "gen_ai.request.model"
GEN_AI_INPUT_TOKENS = "gen_ai.usage.input_tokens"
GEN_AI_OUTPUT_TOKENS = "gen_ai.usage.output_tokens"
GEN_AI_TTFT = "gen_ai.server.time_to_first_token"
PROMPT_VERSION = "gen_ai.prompt.version"
MCP_METHOD = "mcp.method.name"
TOOL_NAME = "gen_ai.tool.name"


class ManualClock:
    """Deterministic nanosecond clock for tests and reproducible demos."""

    def __init__(self, start_ns: int = 1_767_000_000_000_000_000) -> None:
        self.now_ns = start_ns

    def __call__(self) -> int:
        return self.now_ns

    def advance_ms(self, milliseconds: float) -> None:
        self.now_ns += int(milliseconds * 1_000_000)


class SpanRecorder:
    """Records spans with parent/child linkage and exports OTLP JSON."""

    def __init__(self, service_name: str = "mcp-server-otel-tracing", clock=None, id_seed: int | None = None) -> None:
        self.service_name = service_name
        self.clock = clock or time.time_ns
        self.spans: list[SpanRecord] = []
        self._stack: list[SpanRecord] = []
        self._counter = itertools.count(1)
        self._id_seed = id_seed

    def _new_id(self, nbytes: int) -> str:
        if self._id_seed is None:
            return secrets.token_hex(nbytes)
        n = next(self._counter)
        return f"{self._id_seed:0{nbytes}x}{n:0{nbytes}x}"[-nbytes * 2:]

    @contextmanager
    def start_span(self, name: str, attributes: dict[str, Any] | None = None, kind: str = "INTERNAL",
                   trace_id: str | None = None) -> Iterator[SpanRecord]:
        parent = self._stack[-1] if self._stack else None
        span = SpanRecord(
            trace_id=trace_id or (parent.trace_id if parent else self._new_id(16)),
            span_id=self._new_id(8),
            name=name,
            start_unix_nano=self.clock(),
            end_unix_nano=self.clock(),
            attributes=dict(attributes or {}),
            parent_span_id=parent.span_id if parent else None,
            kind=kind,
        )
        self._stack.append(span)
        try:
            yield span
        except Exception as exc:
            span.status = "ERROR"
            span.attributes["error.type"] = type(exc).__name__
            raise
        finally:
            span.end_unix_nano = self.clock()
            self._stack.pop()
            self.spans.append(span)

    def record_genai_call(
        self,
        *,
        operation: str,
        model: str,
        system: str,
        input_tokens: int,
        output_tokens: int,
        time_to_first_token_ms: float,
        duration_ms: float,
        prompt_version: str,
        parent_clock_advance=None,
    ) -> SpanRecord:
        """Record a completed GenAI model call with token usage and Time-to-First-Token (TTFT)."""
        if input_tokens < 0 or output_tokens < 0:
            raise ValueError("token counts must be non-negative")
        if time_to_first_token_ms < 0 or duration_ms < time_to_first_token_ms:
            raise ValueError("duration must be >= Time-to-First-Token (TTFT) >= 0")
        start = self.clock()
        span = SpanRecord(
            trace_id=self._stack[-1].trace_id if self._stack else self._new_id(16),
            span_id=self._new_id(8),
            parent_span_id=self._stack[-1].span_id if self._stack else None,
            name=f"{operation} {model}",
            start_unix_nano=start,
            end_unix_nano=start + int(duration_ms * 1_000_000),
            kind="CLIENT",
            attributes={
                GEN_AI_SYSTEM: system,
                GEN_AI_OPERATION: operation,
                GEN_AI_REQUEST_MODEL: model,
                GEN_AI_INPUT_TOKENS: int(input_tokens),
                GEN_AI_OUTPUT_TOKENS: int(output_tokens),
                GEN_AI_TTFT: round(time_to_first_token_ms / 1000.0, 6),
                PROMPT_VERSION: prompt_version,
            },
        )
        self.spans.append(span)
        return span

    def export_otlp_json(self) -> dict[str, Any]:
        return {
            "resourceSpans": [
                {
                    "resource": {"attributes": [{"key": "service.name", "value": {"stringValue": self.service_name}}]},
                    "scopeSpans": [
                        {
                            "scope": {"name": "mcp_server_otel_tracing", "version": "0.1.0"},
                            "spans": [s.to_otlp() for s in self.spans],
                        }
                    ],
                }
            ]
        }


@dataclass(frozen=True)
class ModelPrice:
    """Price per one million tokens, in United States dollars (USD)."""

    input_per_million: float
    output_per_million: float


class FinOpsCalculator:
    """Estimates model spend and normalizes it to cost per 1,000 calls."""

    def __init__(self, prices: dict[str, ModelPrice]) -> None:
        self.prices = dict(prices)

    def call_cost(self, model: str, input_tokens: int, output_tokens: int) -> float:
        if model not in self.prices:
            raise KeyError(f"no price configured for model '{model}'")
        price = self.prices[model]
        return (input_tokens * price.input_per_million + output_tokens * price.output_per_million) / 1_000_000

    def summarize(self, spans: list[SpanRecord]) -> dict[str, Any]:
        calls = [s for s in spans if GEN_AI_INPUT_TOKENS in s.attributes]
        total_cost = 0.0
        input_tokens = output_tokens = 0
        ttfts: list[float] = []
        by_prompt_version: dict[str, dict[str, float]] = {}
        for span in calls:
            model = str(span.attributes[GEN_AI_REQUEST_MODEL])
            i_tok = int(span.attributes[GEN_AI_INPUT_TOKENS])
            o_tok = int(span.attributes[GEN_AI_OUTPUT_TOKENS])
            cost = self.call_cost(model, i_tok, o_tok)
            total_cost += cost
            input_tokens += i_tok
            output_tokens += o_tok
            ttfts.append(float(span.attributes.get(GEN_AI_TTFT, 0.0)) * 1000.0)
            version = str(span.attributes.get(PROMPT_VERSION, "unversioned"))
            bucket = by_prompt_version.setdefault(version, {"calls": 0, "cost_usd": 0.0})
            bucket["calls"] += 1
            bucket["cost_usd"] = round(bucket["cost_usd"] + cost, 8)
        count = len(calls)
        ordered = sorted(ttfts)
        p95 = ordered[min(len(ordered) - 1, int(round(0.95 * (len(ordered) - 1))))] if ordered else 0.0
        return {
            "genai_calls": count,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "total_cost_usd": round(total_cost, 8),
            "average_cost_per_call_usd": round(total_cost / count, 8) if count else 0.0,
            "cost_per_1000_calls_usd": round(total_cost / count * 1000, 6) if count else 0.0,
            "average_ttft_ms": round(sum(ttfts) / count, 3) if count else 0.0,
            "p95_ttft_ms": round(p95, 3),
            "by_prompt_version": by_prompt_version,
        }
