"""Typed contracts for the Model Context Protocol (MCP) server, JSON-RPC 2.0 messages,
scoped bearer permissions, and OpenTelemetry (OTel) Generative AI (GenAI) spans."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

JSONRPC_VERSION = "2.0"
MCP_PROTOCOL_VERSION = "2025-06-18"

# Standard JSON-RPC 2.0 error codes plus MCP server application codes.
PARSE_ERROR = -32700
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601
INVALID_PARAMS = -32602
INTERNAL_ERROR = -32603
UNAUTHORIZED = -32001
FORBIDDEN = -32003
APPROVAL_REQUIRED = -32010


class McpError(Exception):
    """Protocol-level error that maps onto a JSON-RPC 2.0 error object."""

    def __init__(self, code: int, message: str, data: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.data = data or {}

    def to_error_object(self) -> dict[str, Any]:
        error: dict[str, Any] = {"code": self.code, "message": self.message}
        if self.data:
            error["data"] = dict(self.data)
        return error


@dataclass(frozen=True)
class Principal:
    """Authenticated caller resolved from a bearer token."""

    subject: str
    scopes: frozenset[str]

    def has_scope(self, scope: str) -> bool:
        return scope in self.scopes or "mcp:admin" in self.scopes


@dataclass(frozen=True)
class ToolDefinition:
    """A callable MCP tool with a JSON Schema input contract and a required scope."""

    name: str
    description: str
    input_schema: dict[str, Any]
    required_scope: str
    handler: Callable[[dict[str, Any]], Any] = field(compare=False, repr=False)
    destructive: bool = False
    timeout_seconds: float = 2.0

    def to_mcp(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "inputSchema": self.input_schema,
            "annotations": {"destructiveHint": self.destructive, "requiredScope": self.required_scope},
        }


@dataclass(frozen=True)
class ResourceDefinition:
    """A read-only MCP resource addressed by Uniform Resource Identifier (URI)."""

    uri: str
    name: str
    description: str
    mime_type: str
    required_scope: str
    reader: Callable[[], str] = field(compare=False, repr=False)

    def to_mcp(self) -> dict[str, Any]:
        return {"uri": self.uri, "name": self.name, "description": self.description, "mimeType": self.mime_type}


@dataclass(frozen=True)
class PromptArgument:
    name: str
    description: str
    required: bool = False


@dataclass(frozen=True)
class PromptDefinition:
    """A versioned MCP prompt template."""

    name: str
    description: str
    version: str
    template: str
    arguments: tuple[PromptArgument, ...] = ()
    required_scope: str = "prompts:read"

    def to_mcp(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "arguments": [
                {"name": a.name, "description": a.description, "required": a.required} for a in self.arguments
            ],
        }


@dataclass
class SpanRecord:
    """One OpenTelemetry (OTel) span exported in OpenTelemetry Protocol (OTLP) JSON shape."""

    trace_id: str
    span_id: str
    name: str
    start_unix_nano: int
    end_unix_nano: int
    attributes: dict[str, Any] = field(default_factory=dict)
    parent_span_id: str | None = None
    status: str = "OK"
    kind: str = "INTERNAL"

    @property
    def duration_ms(self) -> float:
        return (self.end_unix_nano - self.start_unix_nano) / 1_000_000

    def to_otlp(self) -> dict[str, Any]:
        def attr(key: str, value: Any) -> dict[str, Any]:
            if isinstance(value, bool):
                wrapped: dict[str, Any] = {"boolValue": value}
            elif isinstance(value, int):
                wrapped = {"intValue": str(value)}
            elif isinstance(value, float):
                wrapped = {"doubleValue": value}
            else:
                wrapped = {"stringValue": str(value)}
            return {"key": key, "value": wrapped}

        span: dict[str, Any] = {
            "traceId": self.trace_id,
            "spanId": self.span_id,
            "name": self.name,
            "kind": f"SPAN_KIND_{self.kind}",
            "startTimeUnixNano": str(self.start_unix_nano),
            "endTimeUnixNano": str(self.end_unix_nano),
            "attributes": [attr(k, v) for k, v in sorted(self.attributes.items())],
            "status": {"code": f"STATUS_CODE_{self.status}"},
        }
        if self.parent_span_id:
            span["parentSpanId"] = self.parent_span_id
        return span


@dataclass
class AgentRunResult:
    """Outcome of one bounded tool-using agent loop."""

    status: str
    final_output: Any
    steps: int
    tool_calls: int
    retries_used: int
    trace: list[dict[str, Any]] = field(default_factory=list)
    pending_approval: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "final_output": self.final_output,
            "steps": self.steps,
            "tool_calls": self.tool_calls,
            "retries_used": self.retries_used,
            "pending_approval": self.pending_approval,
            "trace": self.trace,
        }
