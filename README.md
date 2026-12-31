<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/hero-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="assets/hero-light.svg">
  <img src="assets/hero-light.svg" alt="mcp-server-otel-tracing — secured Model Context Protocol server with OpenTelemetry Generative AI tracing" width="1000">
</picture>

<br/>

[![CI](https://github.com/lois4801/mcp-server-otel-tracing/actions/workflows/ci.yml/badge.svg?style=flat-square)](https://github.com/lois4801/mcp-server-otel-tracing/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-047857?style=flat-square)
![Protocol](https://img.shields.io/badge/protocol-MCP%20%2B%20JSON--RPC%202.0-4338CA?style=flat-square)
![Dependencies](https://img.shields.io/badge/dependencies-0%20runtime-0F766E?style=flat-square)
![License](https://img.shields.io/badge/license-MIT-334155?style=flat-square)

<p>A secured <strong>Model Context Protocol (MCP)</strong> server speaking <strong>JSON-RPC 2.0</strong>, with scoped bearer permissions, untrusted-output sanitization, a bounded tool-using agent loop with a Human-in-the-Loop (HITL) approval gate, <strong>OpenTelemetry (OTel)</strong> Generative AI (GenAI) tracing, Financial Operations (FinOps) cost-per-1,000-calls reporting, and a deterministic structured output repair loop.</p>

</div>

<img src="assets/divider.svg" alt="" width="100%">

> [!TIP]
> **Recruiter quick check:** inspect the 4 scoped merged [Pull Requests](https://github.com/lois4801/mcp-server-otel-tracing/pulls?q=is%3Apr+is%3Amerged), confirm Continuous Integration (CI) passes on Python 3.10–3.12, and run `python -m mcp_server_otel_tracing` to print the full JSON report.

## What Is This Repository For? (Plain-English Overview)

AI applications increasingly let models call tools: look up a ticket, read a document, or update a record. The Model Context Protocol (MCP) is the open standard that connects models to those tools. Once a model can act, three questions matter in production:

1. **Who is calling, and are they allowed to do this?** Every request carries a bearer token; the server checks the token, its expiry, its audience, and the permission scope required by each tool.
2. **Can a tool's output trick the model?** Tool results are untrusted data. The sanitizer strips control characters, redacts credentials, neutralizes instruction-override phrases, and wraps output in explicit untrusted-content markers.
3. **Can we see and afford what happened?** Every request, tool call, and model call becomes an OpenTelemetry (OTel) span using Generative AI (GenAI) semantic conventions, including Time-to-First-Token (TTFT), token usage, and prompt version tags.

## Core Capabilities

| Capability | Implementation Proof |
| --- | --- |
| JSON-RPC 2.0 envelope validation | Parse errors (`-32700`), invalid requests (`-32600`), and unknown methods (`-32601`) return standard error objects |
| Typed capability registry | Tools, resources, and prompts with JSON Schema argument validation (type, required, enum, bounds) |
| Scoped OAuth 2.1 / bearer permissions | SHA-256 token digests, expiry, audience checks, `401` unauthorized vs. `403` insufficient scope |
| Untrusted-output sanitization | Credential redaction, injection-phrase neutralization, marker escaping, size cap |
| Bounded agent loop | Strict step cap, per-tool timeout, shared retry budget, HITL approval gate for destructive tools |
| OTel GenAI tracing | Parent/child spans exported as OpenTelemetry Protocol (OTLP) JSON with TTFT, tokens, model, and prompt version |
| FinOps calculator | Total cost, average cost per call, and cost per 1,000 calls, broken down by prompt version |
| Structured output repair | Deterministic loop: parse, strip Markdown fences, extract balanced JSON, normalize syntax, close truncated JSON |

## Animated Workflow

<div align="center">
  <img src="assets/mcp-otel-workflow.gif" alt="Secured MCP request, bounded agent loop, and OpenTelemetry tracing workflow" width="850">
</div>

**Plain-English Explanation:** A client sends a JSON-RPC 2.0 request (Step 01). The server verifies the bearer token and the permission scope the requested tool needs, rejecting missing, expired, or under-privileged callers (Step 02). Approved tool calls run inside a bounded agent loop that stops at a strict step cap, times out slow tools, retries temporary failures within a fixed budget, and pauses destructive tools until a human approves (Step 03). Tool output is sanitized before it goes back to the model, and malformed structured answers pass through the repair loop (Step 04). Every step is recorded as an OpenTelemetry (OTel) span so latency, Time-to-First-Token (TTFT), token usage, and cost per 1,000 calls can be reviewed (Step 05).

## Quick Start

```bash
pip install -e ".[dev]"
pytest -v --tb=short
python -m mcp_server_otel_tracing
python -m mcp_server_otel_tracing --json-out report.json --markdown-out report.md
```

<details>
<summary><strong>Click to expand sample protocol outcomes</strong></summary>

| Check | Outcome |
| --- | --- |
| Reader lists tools | ok |
| Missing bearer token | error `-32001`: missing Authorization header |
| Reader calls destructive `close_ticket` | error `-32003`: insufficient scope |
| Operator calls destructive `close_ticket` without approval | error `-32010`: requires human approval |
| Agent loop that never finishes | `step_cap_reached` |

</details>

## Design Decisions, Tradeoffs & Known Limitations

- **Zero runtime dependencies:** implemented with the Python standard library so CI is fast and deterministic.
- **Transport-agnostic core:** the server handles JSON-RPC messages directly; a Streamable HTTP or stdio transport can wrap `SecureMcpServer.handle` without changing authorization logic.
- **Opaque demo tokens:** the verifier models OAuth 2.1 resource-server checks (expiry, audience, scopes) with opaque tokens; JSON Web Token (JWT) signature validation can be added behind the same `verify` interface.
- **Per-tool timeouts** use worker threads; a timed-out handler cannot be forcibly killed in pure Python, so production deployments should also enforce timeouts inside tool clients.

## Scoped Pull Request History

| PR | Branch | Scope |
|---|---|---|
| [#1](https://github.com/lois4801/mcp-server-otel-tracing/pull/1) | `feat/core-schemas` | Typed MCP / JSON-RPC contracts, bearer permission checks, capability registry + unit tests |
| [#2](https://github.com/lois4801/mcp-server-otel-tracing/pull/2) | `feat/core-engine` | Secured server, sanitizer, bounded agent loop, OTel GenAI tracing, FinOps calculator, output repair + tests |
| [#3](https://github.com/lois4801/mcp-server-otel-tracing/pull/3) | `feat/cli-and-reporting` | Command-line demo, JSON and Markdown reports + integration tests |
| [#4](https://github.com/lois4801/mcp-server-otel-tracing/pull/4) | `docs/animated-readme-and-architecture` | Dark/Light animated SVG hero banners, studio-grade workflow GIF, and executive README |
