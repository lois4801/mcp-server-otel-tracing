"""Bounded tool-using agent loop with a strict step cap, per-tool timeout, retry budget,
and a Human-in-the-Loop (HITL) approval gate for destructive tools."""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
from dataclasses import dataclass
from typing import Any, Callable, Protocol

from .auth import require_scope
from .registry import CapabilityRegistry, validate_arguments
from .sanitize import sanitize_untrusted_output
from .schemas import AgentRunResult, McpError, Principal
from .tracing import TOOL_NAME, SpanRecorder


@dataclass(frozen=True)
class ToolCall:
    tool: str
    arguments: dict[str, Any]


@dataclass(frozen=True)
class FinalAnswer:
    output: Any


class Planner(Protocol):
    """Decides the next action from the sanitized observation history."""

    def next_action(self, history: list[dict[str, Any]]) -> ToolCall | FinalAnswer: ...


class TransientToolError(Exception):
    """Retryable tool failure (for example a temporary upstream outage)."""


class ToolTimeoutError(Exception):
    """Tool exceeded its per-tool timeout."""


@dataclass(frozen=True)
class LoopLimits:
    max_steps: int = 6
    retry_budget: int = 2
    default_tool_timeout_seconds: float = 2.0

    def __post_init__(self) -> None:
        if self.max_steps < 1:
            raise ValueError("max_steps must be >= 1")
        if self.retry_budget < 0:
            raise ValueError("retry_budget must be >= 0")


ApprovalCallback = Callable[[str, dict[str, Any], Principal], bool]


class BoundedAgentLoop:
    def __init__(
        self,
        registry: CapabilityRegistry,
        *,
        limits: LoopLimits | None = None,
        approval_callback: ApprovalCallback | None = None,
        recorder: SpanRecorder | None = None,
    ) -> None:
        self.registry = registry
        self.limits = limits or LoopLimits()
        self.approval_callback = approval_callback
        self.recorder = recorder or SpanRecorder()

    def _invoke_with_timeout(self, handler: Callable[[dict[str, Any]], Any], arguments: dict[str, Any], timeout: float) -> Any:
        pool = ThreadPoolExecutor(max_workers=1)
        future = pool.submit(handler, arguments)
        try:
            return future.result(timeout=timeout)
        except FutureTimeout:
            future.cancel()
            raise ToolTimeoutError(f"tool exceeded timeout of {timeout:.3f}s") from None
        finally:
            pool.shutdown(wait=False, cancel_futures=True)

    def run(self, planner: Planner, principal: Principal) -> AgentRunResult:
        history: list[dict[str, Any]] = []
        trace: list[dict[str, Any]] = []
        retries_used = 0
        tool_calls = 0
        with self.recorder.start_span("agent.loop", {"agent.max_steps": self.limits.max_steps}):
            for step in range(1, self.limits.max_steps + 1):
                action = planner.next_action(history)
                if isinstance(action, FinalAnswer):
                    trace.append({"step": step, "action": "final_answer"})
                    return AgentRunResult("completed", action.output, step, tool_calls, retries_used, trace)

                tool = self.registry.get_tool(action.tool)
                try:
                    require_scope(principal, tool.required_scope)
                    arguments = validate_arguments(tool.input_schema, action.arguments)
                except McpError as exc:
                    trace.append({"step": step, "tool": tool.name, "outcome": "rejected", "reason": exc.message})
                    return AgentRunResult("rejected", None, step, tool_calls, retries_used, trace)

                if tool.destructive:
                    approved = bool(self.approval_callback and self.approval_callback(tool.name, arguments, principal))
                    if not approved:
                        trace.append({"step": step, "tool": tool.name, "outcome": "awaiting_human_approval"})
                        return AgentRunResult(
                            "awaiting_human_approval",
                            None,
                            step,
                            tool_calls,
                            retries_used,
                            trace,
                            pending_approval={"tool": tool.name, "arguments": arguments, "requested_by": principal.subject},
                        )

                timeout = tool.timeout_seconds or self.limits.default_tool_timeout_seconds
                while True:
                    tool_calls += 1
                    try:
                        with self.recorder.start_span(f"execute_tool {tool.name}", {TOOL_NAME: tool.name}, kind="INTERNAL"):
                            raw = self._invoke_with_timeout(tool.handler, arguments, timeout)
                        break
                    except (TransientToolError, ToolTimeoutError) as exc:
                        if retries_used < self.limits.retry_budget:
                            retries_used += 1
                            trace.append({"step": step, "tool": tool.name, "outcome": "retry", "reason": str(exc)})
                            continue
                        trace.append({"step": step, "tool": tool.name, "outcome": "failed", "reason": str(exc)})
                        return AgentRunResult("failed", None, step, tool_calls, retries_used, trace)
                    except Exception as exc:  # non-retryable tool error
                        trace.append({"step": step, "tool": tool.name, "outcome": "failed", "reason": type(exc).__name__})
                        return AgentRunResult("failed", None, step, tool_calls, retries_used, trace)

                text = raw if isinstance(raw, str) else json.dumps(raw, sort_keys=True)
                sanitized = sanitize_untrusted_output(text)
                observation = {
                    "tool": tool.name,
                    "output": sanitized.text,
                    "flagged": sanitized.flagged,
                }
                history.append(observation)
                trace.append({"step": step, "tool": tool.name, "outcome": "ok", "flagged": sanitized.flagged})

            trace.append({"step": self.limits.max_steps, "action": "step_cap_reached"})
            return AgentRunResult("step_cap_reached", None, self.limits.max_steps, tool_calls, retries_used, trace)
