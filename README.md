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
---

## Multi-Language Proof Suite

This repository is part of a **37-repository polyglot open-source engineering suite** spanning 7 production languages and infrastructure stacks. Explore the full [AI Engineering Proof Hub](https://github.com/lois4801/ai-engineering-proof-hub) or jump directly to native flagship repositories:

| Language / Stack | Flagship Repository | Focus Area |
| :--- | :--- | :--- |
| **Python** | [ai-systems-engineering-capstone-kit](https://github.com/lois4801/ai-systems-engineering-capstone-kit) | Unified 6-role AI, ML, Gen AI, Agentic, SWE & FDE primitives |
| **TypeScript** | [ts-agentic-streaming-sdk-kit](https://github.com/lois4801/ts-agentic-streaming-sdk-kit) | SSE/NDJSON streaming, incremental PII redaction & HITL tool sandbox |
| **Go** | [go-ai-gateway-rate-limiter](https://github.com/lois4801/go-ai-gateway-rate-limiter) | Race-free sharded rate limiter, failover router & idempotency middleware |
| **Java 21** | [java-enterprise-ai-workflow-engine](https://github.com/lois4801/java-enterprise-ai-workflow-engine) | Immutable DAG Saga orchestrator, tenant RBAC & SHA-256 audit ledger |
| **C# / .NET 8** | [dotnet-ai-adapter-kit](https://github.com/lois4801/dotnet-ai-adapter-kit) | Enterprise .NET AI provider adapter, circuit breaker & escalation hooks |
| **SQL / dbt** | [sql-dbt-data-quality-kit](https://github.com/lois4801/sql-dbt-data-quality-kit) | ELT runner, data quality gates & dbt staging/mart schema tests |
| **Terraform HCL** | [multicloud-ai-terraform-iac](https://github.com/lois4801/multicloud-ai-terraform-iac) | Multi-cloud AI infrastructure, budget guardrails & policy-as-code |
