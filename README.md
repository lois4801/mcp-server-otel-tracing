<div align="center">

<img src="assets/hero-banner.svg" alt="mcp-server-otel-tracing — Arctic Mist & Signal Teal" width="1000">

<br/>

[![CI](https://github.com/lois4801/mcp-server-otel-tracing/actions/workflows/ci.yml/badge.svg?style=flat-square)](https://github.com/lois4801/mcp-server-otel-tracing/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-F1F7F9?style=flat-square&labelColor=0E7490)
![Dependencies](https://img.shields.io/badge/dependencies-0%20runtime-1E293B?style=flat-square)
![Tests](https://img.shields.io/badge/tests-23%20passing-10B981?style=flat-square)
![License](https://img.shields.io/badge/license-MIT-334155?style=flat-square)

<p><strong>MCP Server & OpenTelemetry Tracing Kit</strong> — Model Context Protocol tool registry, capability-scoped auth, structured argument repair, agentic tool loop, and OpenTelemetry span tracing.</p>

</div>

---

## 1. Architecture & Workflow Visuals

### Visual 1: Mcp Otel Workflow

<div align="center">
  <img src="assets/mcp-otel-workflow.gif" alt="mcp-server-otel-tracing — Mcp Otel Workflow" width="940">
</div>

**What this visual shows and why it matters:** Visualizes an agent request entering the MCP Server, checking capability-scoped Auth, repairing/validating tool schemas, executing registered tools, and emitting correlated OpenTelemetry spans.

---

## 2. Why This Matters

As AI agents adopt the Model Context Protocol (MCP), engineering teams need strict tool authorization, resilient argument validation and repair, and end-to-end OpenTelemetry trace visibility across every tool invocation. This standalone kit implements a clean MCP tool server runtime with full trace correlation.

---

## 3. Module & Capability Matrix

| Module | Core Primitives | Guarantees & Failure Modes Handled |
| --- | --- | --- |
| `registry.py / auth.py` | Tool registry & capability authorization | Schema-validated tool discovery with per-caller permission scopes |
| `repair.py / agent.py` | Structured argument repair & agent loop | Recovers malformed tool arguments safely within bounded retries |
| `demo.py / cli.py` | mcp-otel-demo CLI | Runs an end-to-end traced MCP tool session and prints structured span telemetry |

---

## 4. Quickstart & Runnable Walkthrough

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
mcp-otel-demo
```

---

## 5. Verification & Quality Summary

| Check | Status | Details |
| --- | --- | --- |
| Automated Test Suite | Passing (`23` tests) | Covers core paths, boundary conditions, failure/recovery, adversarial inputs, and CLI smoke tests |
| Visual Identity | Bespoke Luxury Theme | `Arctic Mist & Signal Teal` animated SVG hero (`assets/hero-banner.svg`) + animated workflow visual(s) |
| Runtime Footprint | `0 runtime` | Deterministic, local-first execution with reproducible seeds |
| Security & IP Hygiene | Verified (`0` leaks) | Zero secrets, zero private URLs, zero external credentials — see [`SECURITY.md`](SECURITY.md) |

---

## 6. Security & Scope Boundary

This repository is strictly a **standalone, synthetic open-source reference kit** designed for reproducible engineering verification, architecture evaluation, and CI testing. It contains **no production credentials, no private endpoints, and no proprietary application internals**. See [`SECURITY.md`](SECURITY.md) for responsible disclosure guidelines and [`LICENSE`](LICENSE) for MIT licensing terms.
## Multi-Language Implementations

Alongside the primary Python package in `src/`, this repository includes native, zero-dependency ports of its core domain engine under `implementations/`:

| Language | Folder | Local Verification Command |
| :--- | :--- | :--- |
| **TypeScript** | `implementations/typescript/` | `node --test implementations/typescript/index.test.ts` |
| **Go** | `implementations/go/` | `cd implementations/go && go test ./...` |
| **Java 21** | `implementations/java/` | `javac implementations/java/*.java && java -cp implementations/java CoreEngineTest` |
| **C11** | `implementations/c/` | `gcc -std=c11 -Wall -Wextra -Werror implementations/c/test_core.c -o /tmp/test_core && /tmp/test_core` |
| **C# / .NET 8** | `implementations/csharp/` | `dotnet test implementations/csharp/CoreEngine.csproj` |
| **SQLite SQL** | `implementations/sql/` | `sqlite3 :memory: < implementations/sql/schema.sql` |
