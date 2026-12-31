"""Secured Model Context Protocol (MCP) server speaking JSON-RPC 2.0."""

from __future__ import annotations

import json
from typing import Any

from .auth import BearerTokenVerifier, require_scope
from .registry import CapabilityRegistry, validate_arguments
from .sanitize import sanitize_untrusted_output
from .schemas import (
    APPROVAL_REQUIRED,
    INTERNAL_ERROR,
    INVALID_REQUEST,
    JSONRPC_VERSION,
    MCP_PROTOCOL_VERSION,
    METHOD_NOT_FOUND,
    PARSE_ERROR,
    McpError,
)
from .tracing import MCP_METHOD, TOOL_NAME, SpanRecorder

SERVER_INFO = {"name": "mcp-server-otel-tracing", "version": "0.1.0"}


class SecureMcpServer:
    def __init__(
        self,
        registry: CapabilityRegistry,
        verifier: BearerTokenVerifier,
        recorder: SpanRecorder | None = None,
        approval_callback=None,
    ) -> None:
        self.registry = registry
        self.verifier = verifier
        self.recorder = recorder or SpanRecorder()
        self.approval_callback = approval_callback

    # ---- JSON-RPC plumbing -------------------------------------------------
    @staticmethod
    def _result(request_id: Any, result: dict[str, Any]) -> dict[str, Any]:
        return {"jsonrpc": JSONRPC_VERSION, "id": request_id, "result": result}

    @staticmethod
    def _error(request_id: Any, error: McpError) -> dict[str, Any]:
        return {"jsonrpc": JSONRPC_VERSION, "id": request_id, "error": error.to_error_object()}

    def handle_json(self, payload: str, authorization: str | None) -> str:
        try:
            message = json.loads(payload)
        except json.JSONDecodeError:
            return json.dumps(self._error(None, McpError(PARSE_ERROR, "Parse error")))
        return json.dumps(self.handle(message, authorization))

    def handle(self, message: Any, authorization: str | None) -> dict[str, Any]:
        if not isinstance(message, dict) or message.get("jsonrpc") != JSONRPC_VERSION or not isinstance(message.get("method"), str):
            request_id = message.get("id") if isinstance(message, dict) else None
            return self._error(request_id, McpError(INVALID_REQUEST, "Invalid Request"))
        request_id = message.get("id")
        method = message["method"]
        params = message.get("params") or {}
        if not isinstance(params, dict):
            return self._error(request_id, McpError(INVALID_REQUEST, "params must be an object"))
        try:
            principal = self.verifier.verify(authorization)
            with self.recorder.start_span(method, {MCP_METHOD: method}, kind="SERVER"):
                result = self._dispatch(method, params, principal)
            return self._result(request_id, result)
        except McpError as exc:
            return self._error(request_id, exc)
        except Exception as exc:
            return self._error(request_id, McpError(INTERNAL_ERROR, "Internal error", {"type": type(exc).__name__}))

    # ---- MCP methods -------------------------------------------------------
    def _dispatch(self, method: str, params: dict[str, Any], principal) -> dict[str, Any]:
        if method == "initialize":
            return {
                "protocolVersion": MCP_PROTOCOL_VERSION,
                "capabilities": {"tools": {"listChanged": False}, "resources": {}, "prompts": {}},
                "serverInfo": SERVER_INFO,
            }
        if method == "ping":
            return {}
        if method == "tools/list":
            require_scope(principal, "tools:read")
            return {"tools": self.registry.list_tools()}
        if method == "tools/call":
            return self._call_tool(params, principal)
        if method == "resources/list":
            require_scope(principal, "resources:read")
            return {"resources": self.registry.list_resources()}
        if method == "resources/read":
            require_scope(principal, "resources:read")
            resource = self.registry.get_resource(str(params.get("uri", "")))
            require_scope(principal, resource.required_scope)
            sanitized = sanitize_untrusted_output(resource.reader())
            return {"contents": [{"uri": resource.uri, "mimeType": resource.mime_type, "text": sanitized.text}]}
        if method == "prompts/list":
            require_scope(principal, "prompts:read")
            return {"prompts": self.registry.list_prompts()}
        if method == "prompts/get":
            require_scope(principal, "prompts:read")
            return self.registry.render_prompt(str(params.get("name", "")), params.get("arguments") or {})
        raise McpError(METHOD_NOT_FOUND, f"Method not found: {method}")

    def _call_tool(self, params: dict[str, Any], principal) -> dict[str, Any]:
        require_scope(principal, "tools:call")
        name = params.get("name")
        if not isinstance(name, str):
            raise McpError(-32602, "tools/call requires a string 'name'")
        tool = self.registry.get_tool(name)
        require_scope(principal, tool.required_scope)
        arguments = validate_arguments(tool.input_schema, params.get("arguments") or {})
        if tool.destructive:
            approved = bool(self.approval_callback and self.approval_callback(tool.name, arguments, principal))
            if not approved:
                raise McpError(APPROVAL_REQUIRED, f"tool '{tool.name}' is destructive and requires human approval",
                               {"tool": tool.name})
        with self.recorder.start_span(f"tools/call {tool.name}", {TOOL_NAME: tool.name}):
            raw = tool.handler(arguments)
        text = raw if isinstance(raw, str) else json.dumps(raw, sort_keys=True)
        sanitized = sanitize_untrusted_output(text)
        return {
            "content": [{"type": "text", "text": sanitized.text}],
            "isError": False,
            "_meta": {"sanitizerFlagged": sanitized.flagged, "redactions": len(sanitized.redactions)},
        }
