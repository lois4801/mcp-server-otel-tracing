"""Typed tool, resource, and prompt registry for the Model Context Protocol (MCP) server."""

from __future__ import annotations

import re
from typing import Any

from .schemas import INVALID_PARAMS, McpError, PromptDefinition, ResourceDefinition, ToolDefinition

_NAME_RE = re.compile(r"^[a-z][a-z0-9_.-]{1,63}$")
_TYPE_MAP = {
    "string": str,
    "integer": int,
    "number": (int, float),
    "boolean": bool,
    "array": list,
    "object": dict,
}


def validate_arguments(schema: dict[str, Any], arguments: dict[str, Any]) -> dict[str, Any]:
    """Validate tool arguments against a small JSON Schema subset (type, required, enum, bounds)."""
    if not isinstance(arguments, dict):
        raise McpError(INVALID_PARAMS, "arguments must be a JSON object")
    properties: dict[str, Any] = schema.get("properties", {})
    for required in schema.get("required", []):
        if required not in arguments:
            raise McpError(INVALID_PARAMS, f"missing required argument '{required}'")
    if schema.get("additionalProperties") is False:
        unknown = sorted(set(arguments) - set(properties))
        if unknown:
            raise McpError(INVALID_PARAMS, f"unknown argument(s): {', '.join(unknown)}")
    for key, value in arguments.items():
        spec = properties.get(key)
        if spec is None:
            continue
        expected = spec.get("type")
        if expected in _TYPE_MAP:
            py_type = _TYPE_MAP[expected]
            if expected in ("integer", "number") and isinstance(value, bool):
                raise McpError(INVALID_PARAMS, f"argument '{key}' must be of type {expected}")
            if not isinstance(value, py_type):
                raise McpError(INVALID_PARAMS, f"argument '{key}' must be of type {expected}")
        if "enum" in spec and value not in spec["enum"]:
            raise McpError(INVALID_PARAMS, f"argument '{key}' must be one of {spec['enum']}")
        if "minimum" in spec and isinstance(value, (int, float)) and value < spec["minimum"]:
            raise McpError(INVALID_PARAMS, f"argument '{key}' must be >= {spec['minimum']}")
        if "maximum" in spec and isinstance(value, (int, float)) and value > spec["maximum"]:
            raise McpError(INVALID_PARAMS, f"argument '{key}' must be <= {spec['maximum']}")
    return dict(arguments)


class CapabilityRegistry:
    """Holds tools, resources, and prompts and exposes deterministic sorted listings."""

    def __init__(self) -> None:
        self._tools: dict[str, ToolDefinition] = {}
        self._resources: dict[str, ResourceDefinition] = {}
        self._prompts: dict[str, PromptDefinition] = {}

    def register_tool(self, tool: ToolDefinition) -> None:
        if not _NAME_RE.match(tool.name):
            raise ValueError(f"invalid tool name '{tool.name}'")
        if tool.name in self._tools:
            raise ValueError(f"tool '{tool.name}' is already registered")
        if tool.input_schema.get("type") != "object":
            raise ValueError("tool input_schema must be an object schema")
        self._tools[tool.name] = tool

    def register_resource(self, resource: ResourceDefinition) -> None:
        if "://" not in resource.uri:
            raise ValueError("resource uri must include a scheme, e.g. docs://handbook")
        if resource.uri in self._resources:
            raise ValueError(f"resource '{resource.uri}' is already registered")
        self._resources[resource.uri] = resource

    def register_prompt(self, prompt: PromptDefinition) -> None:
        if not _NAME_RE.match(prompt.name):
            raise ValueError(f"invalid prompt name '{prompt.name}'")
        if prompt.name in self._prompts:
            raise ValueError(f"prompt '{prompt.name}' is already registered")
        self._prompts[prompt.name] = prompt

    def get_tool(self, name: str) -> ToolDefinition:
        try:
            return self._tools[name]
        except KeyError:
            raise McpError(INVALID_PARAMS, f"unknown tool '{name}'") from None

    def get_resource(self, uri: str) -> ResourceDefinition:
        try:
            return self._resources[uri]
        except KeyError:
            raise McpError(INVALID_PARAMS, f"unknown resource '{uri}'") from None

    def get_prompt(self, name: str) -> PromptDefinition:
        try:
            return self._prompts[name]
        except KeyError:
            raise McpError(INVALID_PARAMS, f"unknown prompt '{name}'") from None

    def list_tools(self) -> list[dict[str, Any]]:
        return [self._tools[name].to_mcp() for name in sorted(self._tools)]

    def list_resources(self) -> list[dict[str, Any]]:
        return [self._resources[uri].to_mcp() for uri in sorted(self._resources)]

    def list_prompts(self) -> list[dict[str, Any]]:
        return [self._prompts[name].to_mcp() for name in sorted(self._prompts)]

    def render_prompt(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        prompt = self.get_prompt(name)
        values = dict(arguments or {})
        for arg in prompt.arguments:
            if arg.required and arg.name not in values:
                raise McpError(INVALID_PARAMS, f"missing required prompt argument '{arg.name}'")
            values.setdefault(arg.name, "")
        try:
            text = prompt.template.format(**{k: str(v) for k, v in values.items()})
        except KeyError as exc:
            raise McpError(INVALID_PARAMS, f"prompt template references undefined argument {exc}") from None
        return {
            "description": prompt.description,
            "version": prompt.version,
            "messages": [{"role": "user", "content": {"type": "text", "text": text}}],
        }
