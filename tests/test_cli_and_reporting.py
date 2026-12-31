import json

import pytest

from mcp_server_otel_tracing.cli import main, run_demo, to_markdown
from mcp_server_otel_tracing.demo import (
    ADMIN_TOKEN,
    OPERATOR_TOKEN,
    READER_TOKEN,
    LoopingPlanner,
    ScriptedPlanner,
    build_demo_registry,
    build_demo_verifier,
)
from mcp_server_otel_tracing.schemas import FORBIDDEN, UNAUTHORIZED, McpError, ToolDefinition
from mcp_server_otel_tracing.server import SecureMcpServer


def rpc(server, token, method, params=None, rid=1):
    header = f"Bearer {token}" if token else None
    return server.handle({"jsonrpc": "2.0", "id": rid, "method": method, "params": params or {}}, header)


@pytest.fixture
def server():
    return SecureMcpServer(build_demo_registry(), build_demo_verifier())


def test_cli_reports(tmp_path, capsys):
    json_out = tmp_path / "report.json"
    md_out = tmp_path / "report.md"
    assert main(["--json-out", str(json_out), "--markdown-out", str(md_out)]) == 0
    report = json.loads(json_out.read_text())
    assert report["agent_runs"]["step_cap"]["status"] == "step_cap_reached"
    assert report["agent_runs"]["hitl_gate"]["status"] == "awaiting_human_approval"
    assert report["protocol_checks"]["missing_token_rejected"]["error"]["code"] == UNAUTHORIZED
    assert report["finops"]["cost_per_1000_calls_usd"] > 0
    assert "Cost per 1,000 calls" in md_out.read_text()
    assert main([]) == 0
    assert json.loads(capsys.readouterr().out)["server"] == "mcp-server-otel-tracing"
    assert "Bounded Agent Loop" in to_markdown(run_demo())
