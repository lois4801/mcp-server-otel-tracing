"""Deterministic structured JavaScript Object Notation (JSON) output repair loop.

Language model outputs often wrap JSON in Markdown fences, add prose, use trailing commas,
or truncate closing brackets. The repair loop applies a fixed sequence of safe transforms
and validates the result against a required-key schema, retrying up to a bounded budget."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any

_FENCE = re.compile(r"```(?:json|JSON)?\s*(.*?)\s*```", re.DOTALL)
_TRAILING_COMMA = re.compile(r",\s*([}\]])")
_PY_LITERALS = [(re.compile(r"\bTrue\b"), "true"), (re.compile(r"\bFalse\b"), "false"), (re.compile(r"\bNone\b"), "null")]


@dataclass
class RepairResult:
    ok: bool
    value: Any = None
    attempts: int = 0
    repairs_applied: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


def _extract_balanced(text: str) -> str | None:
    start = min([i for i in (text.find("{"), text.find("[")) if i != -1], default=-1)
    if start == -1:
        return None
    opener = text[start]
    closer = "}" if opener == "{" else "]"
    depth = 0
    in_string = False
    escape = False
    for i in range(start, len(text)):
        ch = text[i]
        if in_string:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_string = False
            continue
        if ch == '"':
            in_string = True
        elif ch == opener:
            depth += 1
        elif ch == closer:
            depth -= 1
            if depth == 0:
                return text[start : i + 1]
    return text[start:]


def _close_truncated(text: str) -> str:
    stack: list[str] = []
    in_string = False
    escape = False
    for ch in text:
        if in_string:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_string = False
            continue
        if ch == '"':
            in_string = True
        elif ch in "{[":
            stack.append("}" if ch == "{" else "]")
        elif ch in "}]" and stack:
            stack.pop()
    suffix = '"' if in_string else ""
    return text.rstrip().rstrip(",") + suffix + "".join(reversed(stack))


def repair_json_output(raw: str, required_keys: tuple[str, ...] = (), max_attempts: int = 5) -> RepairResult:
    """Repair and validate a structured output. Never evaluates code; only parses JSON."""
    result = RepairResult(ok=False)
    candidate = raw
    stages = ["parse_as_is", "strip_markdown_fence", "extract_balanced_json", "normalize_syntax", "close_truncated_json"]
    for attempt, stage in enumerate(stages[:max_attempts], start=1):
        result.attempts = attempt
        if stage == "strip_markdown_fence":
            match = _FENCE.search(candidate)
            if match:
                candidate = match.group(1)
                result.repairs_applied.append(stage)
        elif stage == "extract_balanced_json":
            extracted = _extract_balanced(candidate)
            if extracted is not None and extracted != candidate:
                candidate = extracted
                result.repairs_applied.append(stage)
        elif stage == "normalize_syntax":
            before = candidate
            candidate = _TRAILING_COMMA.sub(r"\1", candidate)
            for pattern, replacement in _PY_LITERALS:
                candidate = pattern.sub(replacement, candidate)
            candidate = candidate.replace("\u201c", '"').replace("\u201d", '"')
            if candidate != before:
                result.repairs_applied.append(stage)
        elif stage == "close_truncated_json":
            closed = _close_truncated(candidate)
            if closed != candidate:
                candidate = closed
                result.repairs_applied.append(stage)
        try:
            value = json.loads(candidate)
        except json.JSONDecodeError as exc:
            result.errors.append(f"{stage}: {exc.msg}")
            continue
        if required_keys:
            if not isinstance(value, dict):
                result.errors.append(f"{stage}: expected a JSON object")
                continue
            missing = [k for k in required_keys if k not in value]
            if missing:
                result.errors.append(f"{stage}: missing required key(s) {missing}")
                result.value = value
                return result
        result.ok = True
        result.value = value
        return result
    return result
