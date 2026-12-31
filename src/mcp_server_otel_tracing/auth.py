"""Scoped bearer-token permission checks aligned with the OAuth 2.1 resource-server model
used by the Model Context Protocol (MCP) authorization specification."""

from __future__ import annotations

import hashlib
import hmac
import time
from dataclasses import dataclass

from .schemas import FORBIDDEN, UNAUTHORIZED, McpError, Principal


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class TokenRecord:
    subject: str
    scopes: frozenset[str]
    audience: str
    expires_at: float


class BearerTokenVerifier:
    """Verifies opaque bearer tokens. Only SHA-256 digests are stored, never raw tokens."""

    def __init__(self, audience: str, clock=time.time) -> None:
        self.audience = audience
        self._clock = clock
        self._records: dict[str, TokenRecord] = {}

    def issue(self, token: str, subject: str, scopes: set[str] | frozenset[str], *, audience: str | None = None,
              ttl_seconds: float = 3600.0) -> None:
        if not token or len(token) < 16:
            raise ValueError("bearer tokens must be at least 16 characters")
        self._records[_digest(token)] = TokenRecord(
            subject=subject,
            scopes=frozenset(scopes),
            audience=audience or self.audience,
            expires_at=self._clock() + ttl_seconds,
        )

    def revoke(self, token: str) -> None:
        self._records.pop(_digest(token), None)

    @staticmethod
    def extract_bearer(authorization_header: str | None) -> str:
        if not authorization_header:
            raise McpError(UNAUTHORIZED, "missing Authorization header", {"www_authenticate": "Bearer"})
        parts = authorization_header.split(" ", 1)
        if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1].strip():
            raise McpError(UNAUTHORIZED, "Authorization header must use the Bearer scheme", {"www_authenticate": "Bearer"})
        return parts[1].strip()

    def verify(self, authorization_header: str | None) -> Principal:
        token = self.extract_bearer(authorization_header)
        digest = _digest(token)
        record = None
        for stored_digest, candidate in self._records.items():
            if hmac.compare_digest(stored_digest, digest):
                record = candidate
        if record is None:
            raise McpError(UNAUTHORIZED, "invalid bearer token", {"www_authenticate": 'Bearer error="invalid_token"'})
        if record.expires_at <= self._clock():
            raise McpError(UNAUTHORIZED, "expired bearer token", {"www_authenticate": 'Bearer error="invalid_token"'})
        if record.audience != self.audience:
            raise McpError(UNAUTHORIZED, "bearer token audience does not match this server",
                           {"www_authenticate": 'Bearer error="invalid_token"'})
        return Principal(subject=record.subject, scopes=record.scopes)


def require_scope(principal: Principal, scope: str) -> None:
    """Raise a forbidden error when the principal lacks the required scope."""
    if not principal.has_scope(scope):
        raise McpError(
            FORBIDDEN,
            f"insufficient scope: '{scope}' is required",
            {"required_scope": scope, "www_authenticate": f'Bearer error="insufficient_scope", scope="{scope}"'},
        )
