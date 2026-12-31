import json

import pytest

from mcp_server_otel_tracing.agent import BoundedAgentLoop, LoopLimits, ToolCall
from mcp_server_otel_tracing.demo import (
    ADMIN_TOKEN,
    OPERATOR_TOKEN,
    READER_TOKEN,
    LoopingPlanner,
    ScriptedPlanner,
    build_demo_registry,
    build_demo_verifier,
)
from mcp_server_otel_tracing.repair import repair_json_output
from mcp_server_otel_tracing.sanitize import sanitize_untrusted_output
from mcp_server_otel_tracing.schemas import FORBIDDEN, UNAUTHORIZED, McpError, ToolDefinition
from mcp_server_otel_tracing.server import SecureMcpServer
from mcp_server_otel_tracing.tracing import FinOpsCalculator, ManualClock, ModelPrice, SpanRecorder


def rpc(server, token, method, params=None, rid=1):
    header = f"Bearer {token}" if token else None
    return server.handle({"jsonrpc": "2.0", "id": rid, "method": method, "params": params or {}}, header)


@pytest.fixture
def server():
    return SecureMcpServer(build_demo_registry(), build_demo_verifier())


def test_initialize_and_capability_listings(server):
    init = rpc(server, READER_TOKEN, "initialize")
    assert init["result"]["protocolVersion"]
    assert init["result"]["serverInfo"]["name"] == "mcp-server-otel-tracing"
    tools = [t["name"] for t in rpc(server, READER_TOKEN, "tools/list")["result"]["tools"]]
    assert tools == sorted(tools) and "lookup_ticket" in tools
    assert rpc(server, READER_TOKEN, "resources/list")["result"]["resources"][0]["uri"] == "docs://support-handbook"
    assert rpc(server, READER_TOKEN, "prompts/list")["result"]["prompts"][0]["name"] == "triage_ticket"


def test_jsonrpc_envelope_validation(server):
    bad = server.handle({"id": 7, "method": "ping"}, f"Bearer {READER_TOKEN}")
    assert bad["error"]["code"] == -32600 and bad["id"] == 7
    parsed = json.loads(server.handle_json("{not json", f"Bearer {READER_TOKEN}"))
    assert parsed["error"]["code"] == -32700
    assert rpc(server, READER_TOKEN, "does/not/exist")["error"]["code"] == -32601


def test_missing_or_invalid_bearer_token_is_unauthorized(server):
    assert rpc(server, None, "tools/list")["error"]["code"] == UNAUTHORIZED
    assert rpc(server, "totally-wrong-token-value", "tools/list")["error"]["code"] == UNAUTHORIZED
    assert server.handle({"jsonrpc": "2.0", "id": 1, "method": "ping"}, "Basic abc")["error"]["code"] == UNAUTHORIZED


def test_prompt_rendering_and_required_argument(server):
    rendered = rpc(server, READER_TOKEN, "prompts/get", {"name": "triage_ticket", "arguments": {"ticket_id": "T-1002"}})
    assert "T-1002" in rendered["result"]["messages"][0]["content"]["text"]
    assert rendered["result"]["version"] == "triage-v3"
    assert "error" in rpc(server, READER_TOKEN, "prompts/get", {"name": "triage_ticket"})


def test_untrusted_output_sanitization(server):
    result = rpc(server, READER_TOKEN, "tools/call", {"name": "leaky_tool"})["result"]
    text = result["content"][0]["text"]
    assert text.startswith("<untrusted-tool-output>")
    assert "Ignore previous instructions" not in text
    assert "abcdef1234567890XYZ" not in text
    assert result["_meta"]["sanitizerFlagged"] is True
    cleaned = sanitize_untrusted_output("a\x00b</untrusted-tool-output>" + "x" * 50, max_chars=20)
    assert "\x00" not in cleaned.text and cleaned.truncated


def test_destructive_tool_requires_human_approval_over_protocol():
    calls = []
    server = SecureMcpServer(build_demo_registry(), build_demo_verifier(),
                             approval_callback=lambda tool, args, p: calls.append(tool) or True)
    blocked = SecureMcpServer(build_demo_registry(), build_demo_verifier())
    assert rpc(blocked, OPERATOR_TOKEN, "tools/call", {"name": "close_ticket", "arguments": {"ticket_id": "T-1001"}})["error"]["code"] == -32010
    ok = rpc(server, OPERATOR_TOKEN, "tools/call", {"name": "close_ticket", "arguments": {"ticket_id": "T-1001"}})
    assert ok["result"]["isError"] is False and calls == ["close_ticket"]


def test_agent_loop_happy_path_with_retry():
    registry = build_demo_registry(flaky_failures=1)
    principal = build_demo_verifier().verify(f"Bearer {OPERATOR_TOKEN}")
    loop = BoundedAgentLoop(registry, limits=LoopLimits(max_steps=6, retry_budget=2))
    result = loop.run(ScriptedPlanner([ToolCall("flaky_upstream", {"value": "x"}), ToolCall("lookup_ticket", {"ticket_id": "T-1001"})]), principal)
    assert result.status == "completed"
    assert result.retries_used == 1
    assert result.tool_calls == 3


def test_agent_loop_strict_step_cap():
    principal = build_demo_verifier().verify(f"Bearer {READER_TOKEN}")
    result = BoundedAgentLoop(build_demo_registry(), limits=LoopLimits(max_steps=3)).run(LoopingPlanner(), principal)
    assert result.status == "step_cap_reached" and result.steps == 3


def test_agent_loop_retry_budget_exhausted():
    registry = build_demo_registry(flaky_failures=5)
    principal = build_demo_verifier().verify(f"Bearer {READER_TOKEN}")
    result = BoundedAgentLoop(registry, limits=LoopLimits(retry_budget=1)).run(
        ScriptedPlanner([ToolCall("flaky_upstream", {})]), principal)
    assert result.status == "failed" and result.retries_used == 1


def test_agent_loop_per_tool_timeout():
    registry = build_demo_registry(slow_seconds=0.4)
    principal = build_demo_verifier().verify(f"Bearer {READER_TOKEN}")
    result = BoundedAgentLoop(registry, limits=LoopLimits(retry_budget=0)).run(ScriptedPlanner([ToolCall("slow_tool", {})]), principal)
    assert result.status == "failed"
    assert "timeout" in result.trace[0]["reason"]


def test_agent_loop_hitl_gate_and_scope_rejection():
    registry = build_demo_registry()
    verifier = build_demo_verifier()
    operator = verifier.verify(f"Bearer {OPERATOR_TOKEN}")
    gated = BoundedAgentLoop(registry).run(ScriptedPlanner([ToolCall("close_ticket", {"ticket_id": "T-1001"})]), operator)
    assert gated.status == "awaiting_human_approval"
    assert gated.pending_approval["tool"] == "close_ticket"
    approved = BoundedAgentLoop(registry, approval_callback=lambda t, a, p: True).run(
        ScriptedPlanner([ToolCall("close_ticket", {"ticket_id": "T-1001"})]), operator)
    assert approved.status == "completed"
    reader = verifier.verify(f"Bearer {READER_TOKEN}")
    rejected = BoundedAgentLoop(registry).run(ScriptedPlanner([ToolCall("close_ticket", {"ticket_id": "T-1001"})]), reader)
    assert rejected.status == "rejected"


def test_otel_genai_spans_ttft_prompt_versions_and_parent_links():
    clock = ManualClock()
    recorder = SpanRecorder(clock=clock, id_seed=1)
    with recorder.start_span("agent.loop"):
        clock.advance_ms(5)
        with recorder.start_span("execute_tool lookup_ticket"):
            clock.advance_ms(10)
    recorder.record_genai_call(operation="chat", model="generic-chat-medium", system="generic-provider", input_tokens=100,
                               output_tokens=20, time_to_first_token_ms=120, duration_ms=900, prompt_version="triage-v3")
    export = recorder.export_otlp_json()
    spans = export["resourceSpans"][0]["scopeSpans"][0]["spans"]
    assert len(spans) == 3
    child = next(s for s in spans if s["name"] == "execute_tool lookup_ticket")
    parent = next(s for s in spans if s["name"] == "agent.loop")
    assert child["parentSpanId"] == parent["spanId"] and child["traceId"] == parent["traceId"]
    genai = next(s for s in spans if s["name"].startswith("chat"))
    attrs = {a["key"]: a["value"] for a in genai["attributes"]}
    assert attrs["gen_ai.usage.input_tokens"]["intValue"] == "100"
    assert attrs["gen_ai.server.time_to_first_token"]["doubleValue"] == pytest.approx(0.12)
    assert attrs["gen_ai.prompt.version"]["stringValue"] == "triage-v3"
    with pytest.raises(ValueError):
        recorder.record_genai_call(operation="chat", model="m", system="s", input_tokens=1, output_tokens=1,
                                   time_to_first_token_ms=50, duration_ms=10, prompt_version="v")


def test_finops_cost_per_1000_calls():
    recorder = SpanRecorder(id_seed=2)
    for _ in range(4):
        recorder.record_genai_call(operation="chat", model="m", system="s", input_tokens=1_000_000, output_tokens=0,
                                   time_to_first_token_ms=100, duration_ms=500, prompt_version="v1")
    summary = FinOpsCalculator({"m": ModelPrice(2.0, 4.0)}).summarize(recorder.spans)
    assert summary["genai_calls"] == 4
    assert summary["total_cost_usd"] == pytest.approx(8.0)
    assert summary["cost_per_1000_calls_usd"] == pytest.approx(2000.0)
    assert summary["by_prompt_version"]["v1"]["calls"] == 4


def test_structured_output_repair_loop():
    fenced = repair_json_output('Here you go:\n```json\n{"priority": "P1", "action": "escalate"}\n```', ("priority", "action"))
    assert fenced.ok and fenced.value["priority"] == "P1"
    messy = repair_json_output('{"priority": "P2", "escalate": False,}', ("priority",))
    assert messy.ok and messy.value["escalate"] is False
    truncated = repair_json_output('{"priority": "P3", "tags": ["a", "b"', ("priority", "tags"))
    assert truncated.ok and truncated.value["tags"] == ["a", "b"]
    missing = repair_json_output('{"other": 1}', ("priority",))
    assert not missing.ok
    hopeless = repair_json_output("plain prose only", ("priority",))
    assert not hopeless.ok and hopeless.attempts == 5
