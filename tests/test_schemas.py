import pytest

from mcp_server_otel_tracing.auth import BearerTokenVerifier, require_scope
from mcp_server_otel_tracing.registry import CapabilityRegistry, validate_arguments
from mcp_server_otel_tracing.schemas import FORBIDDEN, UNAUTHORIZED, McpError, Principal, ToolDefinition


def test_missing_or_malformed_bearer_header_is_unauthorized():
    for header in (None, "", "Basic abc", "Bearer "):
        with pytest.raises(McpError) as exc:
            BearerTokenVerifier.extract_bearer(header)
        assert exc.value.code == UNAUTHORIZED


def test_unknown_bearer_token_is_unauthorized():
    verifier = BearerTokenVerifier("aud-a")
    verifier.issue("known-token-value-01", "u", {"tools:read"})
    with pytest.raises(McpError) as exc:
        verifier.verify("Bearer unknown-token-value")
    assert exc.value.code == UNAUTHORIZED


def test_expired_and_wrong_audience_tokens_rejected():
    now = {"t": 1000.0}
    verifier = BearerTokenVerifier("aud-a", clock=lambda: now["t"])
    verifier.issue("short-lived-token-1", "u", {"tools:read"}, ttl_seconds=10)
    verifier.issue("other-audience-token", "u", {"tools:read"}, audience="aud-b")
    now["t"] = 1011.0
    with pytest.raises(McpError) as expired:
        verifier.verify("Bearer short-lived-token-1")
    assert expired.value.code == UNAUTHORIZED
    with pytest.raises(McpError):
        verifier.verify("Bearer other-audience-token")


def test_valid_token_resolves_principal_and_revocation_works():
    verifier = BearerTokenVerifier("aud-a")
    verifier.issue("valid-token-value-1", "reader", {"tools:read", "tickets:read"})
    principal = verifier.verify("Bearer valid-token-value-1")
    assert principal.subject == "reader" and principal.has_scope("tickets:read")
    verifier.revoke("valid-token-value-1")
    with pytest.raises(McpError):
        verifier.verify("Bearer valid-token-value-1")
    with pytest.raises(ValueError):
        verifier.issue("short", "u", set())


def test_scope_enforcement_and_admin_override():
    reader = Principal("reader", frozenset({"tickets:read"}))
    with pytest.raises(McpError) as denied:
        require_scope(reader, "tickets:write")
    assert denied.value.code == FORBIDDEN
    assert denied.value.data["required_scope"] == "tickets:write"
    require_scope(Principal("admin", frozenset({"mcp:admin"})), "anything:at-all")


def test_tool_argument_schema_validation():
    schema = {"type": "object", "properties": {"n": {"type": "integer", "minimum": 1}, "k": {"type": "string", "enum": ["a"]}},
              "required": ["n"], "additionalProperties": False}
    assert validate_arguments(schema, {"n": 2}) == {"n": 2}
    for bad in ({}, {"n": True}, {"n": 0}, {"n": 1, "k": "z"}, {"n": 1, "extra": 1}, ["not", "a", "dict"]):
        with pytest.raises(McpError):
            validate_arguments(schema, bad)


def test_registry_rejects_duplicates_and_bad_names_and_lists_sorted():
    registry = CapabilityRegistry()
    registry.register_tool(ToolDefinition("zeta_tool", "d", {"type": "object"}, "s", lambda a: a))
    registry.register_tool(ToolDefinition("alpha_tool", "d", {"type": "object"}, "s", lambda a: a))
    assert [t["name"] for t in registry.list_tools()] == ["alpha_tool", "zeta_tool"]
    with pytest.raises(ValueError):
        registry.register_tool(ToolDefinition("alpha_tool", "d", {"type": "object"}, "s", lambda a: a))
    with pytest.raises(ValueError):
        registry.register_tool(ToolDefinition("Bad Name", "d", {"type": "object"}, "s", lambda a: a))
    with pytest.raises(McpError):
        registry.get_tool("missing")
