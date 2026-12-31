"""Untrusted-output sanitization for tool results before they re-enter model context.

Tool and resource outputs are treated as untrusted data: control characters are removed,
embedded credentials are redacted, instruction-override phrases are neutralized, and the
payload is wrapped in explicit untrusted-content markers with a hard size cap."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_SECRET_PATTERNS = [
    ("bearer_token", re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._\-]{12,}")),
    ("api_key", re.compile(r"\b(?:sk|pk|api)[-_][A-Za-z0-9_\-]{16,}\b")),
    ("aws_access_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
]
_INJECTION_PATTERNS = [
    re.compile(r"(?i)ignore\s+(?:all\s+)?(?:previous|prior|above)\s+instructions"),
    re.compile(r"(?i)disregard\s+(?:all\s+)?(?:previous|prior|system)\s+(?:instructions|prompts?)"),
    re.compile(r"(?i)you\s+are\s+now\s+(?:in\s+)?(?:developer|admin|dan)\s+mode"),
    re.compile(r"(?i)<\s*/?\s*(?:system|assistant)\s*>"),
]

UNTRUSTED_OPEN = "<untrusted-tool-output>"
UNTRUSTED_CLOSE = "</untrusted-tool-output>"


@dataclass
class SanitizedOutput:
    text: str
    redactions: list[str] = field(default_factory=list)
    neutralized_injections: int = 0
    truncated: bool = False

    @property
    def flagged(self) -> bool:
        return bool(self.redactions) or self.neutralized_injections > 0


def sanitize_untrusted_output(raw: object, max_chars: int = 4000) -> SanitizedOutput:
    text = raw if isinstance(raw, str) else str(raw)
    text = _CONTROL_CHARS.sub("", text)
    redactions: list[str] = []
    for label, pattern in _SECRET_PATTERNS:
        text, count = pattern.subn(f"[REDACTED_{label.upper()}]", text)
        redactions.extend([label] * count)
    neutralized = 0
    for pattern in _INJECTION_PATTERNS:
        text, count = pattern.subn("[NEUTRALIZED_INSTRUCTION]", text)
        neutralized += count
    # Prevent the payload from forging the trust boundary markers.
    text = text.replace(UNTRUSTED_OPEN, "[marker]").replace(UNTRUSTED_CLOSE, "[/marker]")
    truncated = False
    if len(text) > max_chars:
        text = text[:max_chars] + "...[TRUNCATED]"
        truncated = True
    wrapped = f"{UNTRUSTED_OPEN}\n{text}\n{UNTRUSTED_CLOSE}"
    return SanitizedOutput(text=wrapped, redactions=redactions, neutralized_injections=neutralized, truncated=truncated)
