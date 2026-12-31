"""Command-line interface and JSON / Markdown report generator."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from .agent import BoundedAgentLoop, LoopLimits, ToolCall
from .demo import (
    ADMIN_TOKEN,
    OPERATOR_TOKEN,
    READER_TOKEN,
    LoopingPlanner,
    ScriptedPlanner as DemoScriptedPlanner,
    build_demo_registry,
    build_demo_verifier,
)
from .repair import repair_json_output
from .server import SecureMcpServer
from .tracing import FinOpsCalculator, ModelPrice, SpanRecorder


def run_demo() -> dict[str, Any]:
    recorder = SpanRecorder(id_seed=0xA1)
    registry = build_demo_registry(flaky_failures=1)
    verifier = build_demo_verifier()
    approvals: list[str] = []

    def approve(tool: str, arguments: dict[str, Any], principal) -> bool:
        approvals.append(tool)
        return False  # default deny: destructive actions wait for a human

    server = SecureMcpServer(registry, verifier, recorder, approval_callback=approve)

    def rpc(token: str | None, method: str, params: dict[str, Any] | None = None, rid: int = 1) -> dict[str, Any]:
        header = f"Bearer {token}" if token else None
        return server.handle({"jsonrpc": "2.0", "id": rid, "method": method, "params": params or {}}, header)

    protocol_checks = {
        "initialize": rpc(READER_TOKEN, "initialize"),
        "tools_list": rpc(READER_TOKEN, "tools/list"),
        "lookup_ticket": rpc(READER_TOKEN, "tools/call", {"name": "lookup_ticket", "arguments": {"ticket_id": "T-1002"}}),
        "leaky_tool_sanitized": rpc(READER_TOKEN, "tools/call", {"name": "leaky_tool", "arguments": {}}),
        "missing_token_rejected": rpc(None, "tools/list"),
        "reader_close_ticket_forbidden": rpc(READER_TOKEN, "tools/call", {"name": "close_ticket", "arguments": {"ticket_id": "T-1001"}}),
        "operator_close_ticket_needs_approval": rpc(OPERATOR_TOKEN, "tools/call", {"name": "close_ticket", "arguments": {"ticket_id": "T-1001"}}),
        "resource_read": rpc(READER_TOKEN, "resources/read", {"uri": "docs://support-handbook"}),
        "prompt_get": rpc(READER_TOKEN, "prompts/get", {"name": "triage_ticket", "arguments": {"ticket_id": "T-1002"}}),
    }

    principal = verifier.verify(f"Bearer {OPERATOR_TOKEN}")
    loop = BoundedAgentLoop(registry, limits=LoopLimits(max_steps=6, retry_budget=2), approval_callback=approve, recorder=recorder)
    happy = loop.run(DemoScriptedPlanner([
        ToolCall("flaky_upstream", {"value": "ping"}),
        ToolCall("lookup_ticket", {"ticket_id": "T-1001"}),
        ToolCall("leaky_tool", {}),
    ], final="triage complete"), principal)
    capped = BoundedAgentLoop(registry, limits=LoopLimits(max_steps=3), recorder=recorder).run(LoopingPlanner(), principal)
    gated = loop.run(DemoScriptedPlanner([ToolCall("close_ticket", {"ticket_id": "T-1003"})]), principal)

    for i, (inp, out, ttft, dur, version) in enumerate([
        (820, 140, 180, 1450, "triage-v3"),
        (910, 165, 210, 1610, "triage-v3"),
        (760, 120, 165, 1320, "triage-v2"),
        (880, 150, 240, 1700, "triage-v3"),
    ]):
        recorder.record_genai_call(operation="chat", model="generic-chat-medium", system="generic-provider",
                                   input_tokens=inp, output_tokens=out, time_to_first_token_ms=ttft,
                                   duration_ms=dur, prompt_version=version)

    finops = FinOpsCalculator({"generic-chat-medium": ModelPrice(input_per_million=0.50, output_per_million=1.50)})
    repairs = {
        "fenced_with_prose": repair_json_output('Sure! Here is the result:\n```json\n{"priority": "P1", "action": "escalate"}\n```', ("priority", "action")),
        "trailing_commas_and_literals": repair_json_output('{"priority": "P2", "escalate": False,}', ("priority",)),
        "truncated": repair_json_output('{"priority": "P3", "tags": ["billing", "refund"', ("priority", "tags")),
        "unrecoverable": repair_json_output("no structured data here", ("priority",)),
    }

    return {
        "server": "mcp-server-otel-tracing",
        "protocol_checks": protocol_checks,
        "agent_runs": {"happy_path": happy.to_dict(), "step_cap": capped.to_dict(), "hitl_gate": gated.to_dict()},
        "structured_output_repair": {
            k: {"ok": v.ok, "value": v.value, "attempts": v.attempts, "repairs_applied": v.repairs_applied}
            for k, v in repairs.items()
        },
        "finops": finops.summarize(recorder.spans),
        "spans_recorded": len(recorder.spans),
        "otlp_export": recorder.export_otlp_json(),
    }


def to_markdown(report: dict[str, Any]) -> str:
    fin = report["finops"]
    runs = report["agent_runs"]
    lines = [
        "# Model Context Protocol (MCP) Server + OpenTelemetry (OTel) Tracing Report",
        "",
        "## Protocol and Permission Checks",
        "",
        "| Check | Outcome |",
        "| --- | --- |",
    ]
    for name, response in report["protocol_checks"].items():
        outcome = "error " + str(response["error"]["code"]) + ": " + response["error"]["message"] if "error" in response else "ok"
        lines.append(f"| {name} | {outcome} |")
    lines += ["", "## Bounded Agent Loop", "", "| Run | Status | Steps | Tool calls | Retries |", "| --- | --- | --- | --- | --- |"]
    for name, run in runs.items():
        lines.append(f"| {name} | {run['status']} | {run['steps']} | {run['tool_calls']} | {run['retries_used']} |")
    lines += ["", "## Structured Output Repair", "", "| Case | Repaired | Attempts | Repairs applied |", "| --- | --- | --- | --- |"]
    for name, rep in report["structured_output_repair"].items():
        lines.append(f"| {name} | {rep['ok']} | {rep['attempts']} | {', '.join(rep['repairs_applied']) or 'none'} |")
    lines += [
        "",
        "## OpenTelemetry (OTel) Generative AI (GenAI) Financial Operations (FinOps)",
        "",
        f"- GenAI calls traced: {fin['genai_calls']}",
        f"- Input / output tokens: {fin['input_tokens']} / {fin['output_tokens']}",
        f"- Total cost (USD): {fin['total_cost_usd']}",
        f"- Cost per 1,000 calls (USD): {fin['cost_per_1000_calls_usd']}",
        f"- Average / p95 Time-to-First-Token (TTFT) (ms): {fin['average_ttft_ms']} / {fin['p95_ttft_ms']}",
        f"- Spans recorded: {report['spans_recorded']}",
        "",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the secured MCP server + OTel tracing demo and emit reports.")
    parser.add_argument("--json-out", type=Path, help="Write the JSON report to this path")
    parser.add_argument("--markdown-out", type=Path, help="Write the Markdown report to this path")
    args = parser.parse_args(argv)
    report = run_demo()
    text = json.dumps(report, indent=2, sort_keys=True)
    if args.json_out:
        args.json_out.write_text(text + "\n", encoding="utf-8")
    if args.markdown_out:
        args.markdown_out.write_text(to_markdown(report), encoding="utf-8")
    if not args.json_out and not args.markdown_out:
        print(text)
    return 0
