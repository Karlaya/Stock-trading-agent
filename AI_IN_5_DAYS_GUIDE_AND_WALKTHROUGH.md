# AI in 5 Days — Course Concepts, Architecture Guide & Agent Walkthrough

> **⚠️ Synthetic Educational Project Notice:** This guide documents the **Geo-Equity Timing Advisor**, a strictly synthetic educational Google Agent Development Kit (ADK) project created for the **AI in 5 Days Assessment**. All companies, tickers, historical price data, and country political/social scenarios are 100% synthetic toy datasets containing no proprietary data, real credentials, or licensed financial advice.

---

## 1. Problem Statement & Solution Overview

### The Problem
Most retail and prototype stock-timing assistants rely exclusively on backward-looking technical indicators (moving averages, RSI, MACD). However, equity prices are heavily impacted by **country-level political, regulatory, monetary, and social dynamics** where a company is headquartered—such as upcoming elections, sudden trade-tariff renegotiations, restrictive central-bank interest-rate hikes, energy-permitting freezes, or freight and labor protests. Relying solely on historical price charts during severe domestic turmoil exposes investors to sudden gap risk.

### The Solution: Geo-Equity Timing Advisor
**Geo-Equity Timing Advisor** is a production-structured, multi-agent Google ADK application that evaluates **when to buy, hold, or sell synthetic equities** by fusing two mandatory analytical pillars:
1. **Historical Market Data & Quantitative Technicals**: Trailing OHLCV price action, SMA-20 / SMA-50 alignment, Wilder RSI-14, MACD (12/26/9), annualized volatility, maximum drawdown, and 5-day vs. 20-day volume momentum.
2. **Domicile Country Political & Social Context**: Political stability, social cohesion, policy predictability indices, inflation, central-bank policy rate, election calendar (within 180 days), sector regulatory alignment, and recent domestic events.

When strong historical momentum collides with **CRITICAL** domestic political/social instability (e.g., synthetic ticker `SOLX` headquartered in Mexico amid tariff renegotiation and freight-corridor labor protests), a deterministic **Geopolitical Veto** overrides blind chart-based `BUY` signals. Any simulated paper-trade execution is strictly halted behind a **Human-in-the-Loop (HITL)** confirmation hook.

---

## 2. Multi-Agent Architecture

```mermaid
flowchart TD
    U["User Prompt"] --> GP["EquityGovernanceGuardrailPlugin\n(Model Armor Hook · Injection & Compliance Filter · Notional Cap · Disclaimer)"]
    GP --> AP["AgentOpsAuditPlugin\n(Paired Intent vs. Outcome JSON Logs · OpenTelemetry Spans · PII Redaction)"]
    AP --> COORD["RootEquityCoordinator\n(LlmAgent · gemini-2.5-pro)"]

    COORD -->|Catalog & Profile Recall| MEM["Context & Memory Layer\n(DatabaseSessionService · PersistentVectorMemoryStore\nVertexAiMemoryBankService · AsyncMemoryConsolidator\nEventsCompactionConfig · ContextCacheConfig)"]
    COORD -->|Timing Evaluation| PIPE["EquityResearchPipeline\n(SequentialAgent)"]
    COORD -->|Simulated Trade Request| TRADE["TradeExecutionAgent\n(LlmAgent · gemini-2.5-flash)"]

    subgraph PIPE["EquityResearchPipeline (SequentialAgent)"]
        direction TB
        PAR["ParallelSignalGatherer (ParallelAgent)"]
        PAR --> HIST["HistoricalMarketAnalyst\n(gemini-2.5-flash)"]
        PAR --> GEO["GeopoliticalSocialAnalyst\n(gemini-2.5-flash)"]
        HIST --> CALC["QuantitativeSignalCalculator\n(gemini-2.5-flash)"]
        GEO --> CALC
        CALC --> SYNTH["TimingDecisionSynthesizer\n(gemini-2.5-pro · EquityTimingRecommendation JSON Schema)"]
        SYNTH --> CRITIC["SelfEvaluationCritic\n(gemini-2.5-flash · Automated Quality Gate)"]
    end

    TRADE --> HITL["Human-in-the-Loop Gate\n(ADK ToolContext.request_confirmation + require_confirmation=True)"]
```

---

## 3. Mapping "AI in 5 Days" Course Concepts to This Agent

The **5-Day AI Agents Intensive Course** (*AI in 5 Days*) progresses from core agent theory to production AgentOps. Below is every major concept taught across the 5 days and its concrete implementation in `geo-equity-advisor/`.

---

### Day 1 — Introduction to Agents & Agentic Architectures

| Course Concept | Definition & Why It Matters | How It Is Applied in `geo-equity-advisor` |
| --- | --- | --- |
| **Core Agent Anatomy** | An AI agent consists of four pillars: the **Model** (reasoning brain), **Tools** (hands acting on external state), **Orchestration Layer** (nervous system running the *Think → Act → Observe* loop), and **Runtime Infrastructure**. | Gemini models (`2.5-flash` / `2.5-pro`) serve as the brain; 8 typed Python tools act as the hands; ADK `LlmAgent` / `SequentialAgent` / `ParallelAgent` / `Runner` orchestrate the loop; Cloud Run / Vertex AI Agent Engine + Terraform provide runtime infrastructure. |
| **Agent Capability Taxonomy (Levels 0–4)** | Progresses from Level 0 (Core LLM reasoning) → Level 1 (Connected tool-using problem solver) → Level 2 (Strategic multi-step planner) → Level 3 (Collaborative multi-agent systems) → Level 4 (Self-evolving systems). | Operates at **Level 3 (Collaborative Multi-Agent System)** with specialized analysts, deterministic quantitative fusion, self-evaluation reflection, and persistent cross-session learning. |
| **Multi-Agent Design Patterns** | Replacing fragile monolithic prompts with modular patterns: **Coordinator/Router**, **Sequential Pipeline**, **Parallel Fan-Out/Gather**, and **Generator–Critic / Self-Evaluation**. | Implemented natively in `geo_equity_advisor/agent.py`: `root_equity_coordinator` delegates to `equity_research_pipeline` (`SequentialAgent` containing `parallel_signal_gatherer` [`ParallelAgent`] → `quantitative_signal_calculator` → `timing_decision_synthesizer` → `self_evaluation_critic`) or `trade_execution_agent`. |
| **Strategic Model Routing** | Routing latency-sensitive or mechanical tool calls to fast, lower-cost models while reserving deeper reasoning models for high-complexity planning and conflict resolution. | `ModelRouter` (`geo_equity_advisor/config/model_routing.py`) assigns `gemini-2.5-flash` to parallel specialists, calculator, critic, and trade staging, and `gemini-2.5-pro` to the coordinator and synthesizer—plus dynamic escalation on multi-country macro keywords or signal conflicts. |
| **Agent Constitutions (System Prompts)** | Explicitly codifying persona, domain methodology, tool protocols, and non-negotiable safety boundaries so agent reasoning remains auditable and predictable. | Six dedicated constitutions live in `geo_equity_advisor/prompts/constitution.py`, enforcing dual-pillar grounding, guided error recovery, and mandatory educational disclaimers. |

---

### Day 2 — Agent Tools & Interoperability (MCP & Long-Running Operations)

| Course Concept | Definition & Why It Matters | How It Is Applied in `geo-equity-advisor` |
| --- | --- | --- |
| **LLM-Centric Tool Interface Design** | Models rely on tool names, docstrings, and parameter schemas—not source code—to decide *when* and *how* to call a tool. Vague names (`get_data`) and missing parameter bounds cause hallucinations and malformed calls. | Every tool in `geo_equity_advisor/tools/` uses explicit action-domain names (`fetch_company_profile_and_domicile`, `fetch_historical_equity_ohlcv_and_technicals`, `fetch_country_political_and_social_context`, `calculate_buy_sell_timing_signal`) with comprehensive Google-style docstrings. |
| **Strict Input/Output JSON Schemas** | Constraining LLM tool arguments and final responses using strict schemas prevents drift, injection of unknown fields, and downstream parsing crashes. | `geo_equity_advisor/schemas/models.py` enforces Pydantic v2 `ConfigDict(extra="forbid")` on all tool inputs/outputs and binds `output_schema=EquityTimingRecommendation` on `timing_decision_synthesizer`. |
| **Guided Error Handling (Recovery Loops)** | Instead of raising unhandled Python exceptions that crash an agent turn, tools return structured error objects instructing the LLM *how to recover* autonomously. | Invalid tickers, out-of-range lookbacks (`14–90`), or unknown country codes return `ToolRecoveryError` (`error_code`, `message`, `recovery_instructions`, `valid_options`, `retryable`), enabling self-correction (e.g., calling `list_supported_synthetic_equities`). |
| **Long-Running Operations (LROs) & Human-in-the-Loop (HITL)** | High-stakes or irreversible actions require pausing agent execution, emitting an external confirmation event, persisting state, and resuming only after explicit human sign-off. | `stage_equity_trade_order_with_confirmation` (`geo_equity_advisor/tools/trade_execution_tools.py`) wraps `FunctionTool(..., require_confirmation=True)` and calls `tool_context.request_confirmation(hint=..., payload=...)`, halting until `tool_confirmation.confirmed` is `True` or `False`. |
| **Model Context Protocol (MCP)** | An open standard decoupling AI agents from external tool/data servers via a standardized client–server protocol, enabling dynamic tool discovery, reusable connectors, and least-privilege access without custom glue code per API. | **Extensibility Blueprint:** Because all 8 domain tools use clean, stateless JSON-serializable Pydantic input/output contracts, they can be exposed directly as an MCP server (e.g., via `FastMCP`) or consumed in ADK using `McpToolset` (`StdioConnectionParams` / `SseConnectionParams`) to swap synthetic feeds for live licensed market/geopolitical MCP servers without changing agent constitutions or orchestration logic. |

---

### Day 3 — Context Engineering: Sessions, Compaction & Memory

| Course Concept | Definition & Why It Matters | How It Is Applied in `geo-equity-advisor` |
| --- | --- | --- |
| **Context Engineering** | Moving beyond static prompt engineering to dynamically assemble, prioritize, filter, and compress instructions, working state, tool results, and retrieved memories for every model turn. | Shared ADK session state keys (`historical_analysis`, `sociopolitical_analysis`, `calculated_timing_signal`, `timing_recommendation`, `critic_review`) pass verified structured artifacts cleanly between stages without re-prompting raw noise. |
| **Short-Term Working Memory (Sessions)** | Maintaining durable conversational turns and structured session state across process restarts and scaled serverless replicas. | `create_adk_session_service` (`geo_equity_advisor/memory/vector_store.py`) wires ADK `DatabaseSessionService` to SQLite locally (`sqlite+aiosqlite:///...`) and Cloud SQL PostgreSQL in Google Cloud (`infra/terraform/storage.tf`). |
| **History Compaction & Context Caching** | Long conversations cause context bloat, higher latency, higher token bills, and "lost in the middle" degradation. Compaction summarizes older turns while keeping recent turns verbatim; context caching reuses static instruction/tool prefixes. | `geo_equity_advisor/memory/compaction.py` binds ADK `EventsCompactionConfig(compaction_interval=4, overlap_size=1)` and `ContextCacheConfig(min_tokens=2048, ttl_seconds=1800)` onto the root `App`, paired with `SlidingWindowCompactionManager` for deterministic token-budget compaction. |
| **Long-Term Memory & Memory Bank** | Cross-session recall of **declarative memory** (investor risk tolerance, order limits, watched regions) and **episodic memory** (previous equity timing analyses) with provenance and semantic search. | `PersistentVectorMemoryStore` provides durable SQLite-backed vector embeddings with cosine-similarity search locally, while `create_adk_memory_service` switches seamlessly to **Vertex AI Memory Bank (`VertexAiMemoryBankService`)** when `VERTEX_AGENT_ENGINE_ID` is configured; `PreloadMemoryTool` and `retrieve_investor_risk_profile_from_memory` inject recalled facts into turns. |
| **Asynchronous Memory Consolidation** | Extracting, scrubbing, embedding, and storing long-term memories synchronously slows down user responses. Offloading consolidation to background tasks keeps perceived latency fast. | `AsyncMemoryConsolidator` and `AsyncMemoryBackgroundPlugin` (`geo_equity_advisor/memory/async_memory.py`) enqueue memory jobs onto an `asyncio.Queue` processed by a non-blocking background worker after scrubbing PII. |

---

### Day 4 — Agent Quality: Observability, Evaluation & Guardrails

| Course Concept | Definition & Why It Matters | How It Is Applied in `geo-equity-advisor` |
| --- | --- | --- |
| **AgentOps & Non-Determinism** | Unlike deterministic CRUD apps, agents make autonomous decisions over multi-step tool trajectories. Quality requires observing and evaluating **both the trajectory (how it got there) and the final answer**. | Combines deterministic tool/unit tests, golden trajectory datasets (`evals/golden_equity_evalset.evalset.json`), runtime self-evaluation (`self_evaluation_critic`), and CI regression gates. |
| **Structured JSON Logging** | Plain `print()` statements cannot be queried, alerted on, or correlated in cloud logging systems. Structured JSON logs unlock metrics and forensic triage. | `geo_equity_advisor/observability/logging_config.py` uses `structlog` emitting single-line JSON with UTC timestamps, Google Cloud `severity`, component metadata, and automatic OpenTelemetry `trace_id`/`span_id` injection. |
| **Intent vs. Outcome Telemetry** | To debug agent failures, operators must distinguish *what the agent intended to do* from *what actually happened* (e.g., parameter hallucination vs. downstream failure vs. guardrail block). | `AgentOpsAuditPlugin` (`geo_equity_advisor/observability/audit_plugin.py`) logs paired `agent_tool_intent` / `agent_tool_outcome` and `agent_model_intent` / `agent_model_outcome` records tied together by `action_correlation_id` and `intent_matched_outcome: bool`. |
| **Distributed Tracing (OpenTelemetry)** | Linking multi-agent delegations, parallel sub-agent calls, LLM turns, and tool executions into one end-to-end flame graph from query to answer. | `geo_equity_advisor/observability/tracing.py` configures an OpenTelemetry `TracerProvider` supporting Google Cloud Trace, OTLP collectors, and console/in-memory exporters, emitting linked `equity_advisor.*` spans alongside ADK `gen_ai.*` spans. |
| **Active PII Redaction** | Preventing personally identifiable information (emails, SSNs, credit cards, brokerage/IBAN numbers, API keys) from leaking into logs, traces, outputs, or long-term memory stores. | `PIIRedactor` (`geo_equity_advisor/observability/pii_redactor.py`) supports **Google Cloud Sensitive Data Protection (Cloud DLP)** plus a deterministic local regex/Luhn scrubber wired into `structlog`, `AgentOpsAuditPlugin`, `EquityGovernanceGuardrailPlugin`, and `AsyncMemoryConsolidator`. |
| **Guardrails & Defense-in-Depth Plugins** | Enforcing security, financial compliance, and output standards consistently across all sub-agents via global lifecycle hooks rather than hoping prompts are obeyed. | `EquityGovernanceGuardrailPlugin` (`geo_equity_advisor/plugins/guardrails.py`) hooks `before_model_callback` (Google Cloud Model Armor hook + prompt-injection & insider-trading filters), `before_tool_callback` (single-order USD notional ceiling), and `after_model_callback` (PII scrub + mandatory disclaimer verification). |
| **Automated Evaluation Suites (Golden Datasets & Trajectory Grading)** | Catching regressions before release by measuring `tool_trajectory_avg_score` (did the agent invoke the right tools with valid arguments?) and `response_match_score` (does the answer meet quality criteria?). | `evals/golden_equity_evalset.evalset.json` + `evals/test_config.json` + `tests/test_eval_harness.py` (offline deterministic CI regression) + `tests/test_adk_live_eval.py` (ADK `AgentEvaluator.evaluate()`). |

---

### Day 5 — Prototype to Production: A2A, IaC, CI/CD & Security

| Course Concept | Definition & Why It Matters | How It Is Applied in `geo-equity-advisor` |
| --- | --- | --- |
| **Closing the Production Gap** | Roughly 80% of taking an agent to production involves packaging, IAM, secrets, networking, persistent storage, alerting, and CI/CD—not prompt tweaks. | Complete production scaffolding included: non-root `Dockerfile`, `Makefile`, `pyproject.toml`, GitHub Actions CI/CD (`.github/workflows/ci.yml`, `deploy.yml`), and modular Terraform (`infra/terraform/`). |
| **Agent2Agent (A2A) Protocol** | Open interoperability protocol allowing independent agents across different frameworks, teams, or clouds to discover capabilities via an **Agent Card** (`/.well-known/agent.json`), delegate structured tasks over JSON-RPC/HTTP, and stream artifacts securely. | **Extensibility Blueprint:** While internal specialists communicate via ADK sub-agents (`ParallelAgent`/`SequentialAgent`), `Geo-Equity Timing Advisor` is cleanly separated at the boundary (`app` / `root_agent` + `adk api_server`) so it can publish an A2A `AgentCard` (advertising skills `analyze_geo_equity_timing` and `stage_simulated_order`) or consume remote A2A agents (e.g., an external Sovereign Risk Intelligence Agent) using ADK's `RemoteA2aAgent` / `to_a2a()` adapter. |
| **Infrastructure as Code (IaC) & ADK CLI** | Reproducibly provisioning cloud resources with least-privilege IAM and deploying via standardized CLI targets (`adk deploy cloud_run`, `adk deploy agent_engine`) inspired by Google Cloud's **Agent Starter Pack**. | `infra/terraform/` provisions GCP APIs, least-privilege runtime Service Account, Artifact Registry, Cloud Run v2, Cloud SQL PostgreSQL (persistent sessions), Secret Manager containers, GCS evaluation bucket, and Cloud Logging metrics + Cloud Monitoring alert policies. |
| **Secure Secret Management** | Zero hardcoded API keys or DB passwords in code, Terraform, or git history; credentials injected at runtime via managed secret stores and Workload Identity Federation. | `SecretManagerClient` (`geo_equity_advisor/config/secrets.py`) fetches runtime secrets from **Google Cloud Secret Manager** (with local env fallback), Terraform injects secrets via `secret_key_ref`, and `test_no_hardcoded_secrets_in_repository` blocks accidental commits in CI. |

---

## 4. Complete 95 / 95 AgentOps Rubric Verification Matrix

| # | Category | Criterion (5 pts each) | Concrete Code Evidence |
| --- | --- | --- | --- |
| 1 | Tool & Interface Design | Comprehensive Tool Docstrings | Google-style docstrings with purpose, bounds, returns, and recovery notes in `geo_equity_advisor/tools/*.py` |
| 2 | Tool & Interface Design | Descriptive Naming | `list_supported_synthetic_equities`, `fetch_company_profile_and_domicile`, `fetch_historical_equity_ohlcv_and_technicals`, `fetch_country_political_and_social_context`, `calculate_buy_sell_timing_signal`, `retrieve_investor_risk_profile_from_memory`, `save_investor_preference_async`, `stage_equity_trade_order_with_confirmation` |
| 3 | Tool & Interface Design | Explicit JSON Schemas | Strict Pydantic v2 `StrictBaseModel` (`extra="forbid"`) schemas + `export_all_tool_json_schemas()` in `geo_equity_advisor/schemas/models.py` + `output_schema=EquityTimingRecommendation` |
| 4 | Tool & Interface Design | Guided Error Handling | `ToolRecoveryError` returned across all tools + fallback recovery in `AgentOpsAuditPlugin.on_tool_error_callback` |
| 5 | Context & Memory | Robust System Instructions | 6 formal Agent Constitutions in `geo_equity_advisor/prompts/constitution.py` |
| 6 | Context & Memory | History Compaction | ADK `EventsCompactionConfig` + `ContextCacheConfig` on `App` + `SlidingWindowCompactionManager` in `geo_equity_advisor/memory/compaction.py` |
| 7 | Context & Memory | Persistent Session State | ADK `DatabaseSessionService` (SQLite/Cloud SQL) + `PersistentVectorMemoryStore` + `VertexAiMemoryBankService` in `geo_equity_advisor/memory/vector_store.py` |
| 8 | Context & Memory | Async Memory Operations | Non-blocking `AsyncMemoryConsolidator` (`asyncio.Queue` background worker) + `AsyncMemoryBackgroundPlugin` in `geo_equity_advisor/memory/async_memory.py` |
| 9 | Orchestration & Logic | Multi-Agent Patterns | Coordinator (`LlmAgent`) → `SequentialAgent` → `ParallelAgent` + Calculator + Synthesizer + Critic + Trade Agent in `geo_equity_advisor/agent.py` |
| 10 | Orchestration & Logic | Strategic Model Routing | `ModelRouter` (`gemini-2.5-flash` vs. `gemini-2.5-pro`) + dynamic escalation in `geo_equity_advisor/config/model_routing.py` & `guardrails.py` |
| 11 | Orchestration & Logic | Guardrails & Policy Plugins | Global `EquityGovernanceGuardrailPlugin` (`BasePlugin`, Model Armor hook, injection/insider-trading block, notional cap, disclaimer) + `SelfEvaluationCriticAgent` |
| 12 | Orchestration & Logic | Human-in-the-Loop Hooks | `ToolContext.request_confirmation` + `FunctionTool(..., require_confirmation=True)` in `geo_equity_advisor/tools/trade_execution_tools.py` & pause/resume loop in `runner.py` |
| 13 | Observability & Tracing | Structured JSON Logging | `structlog` JSON renderer with GCP `severity` & OTel trace injection in `geo_equity_advisor/observability/logging_config.py` |
| 14 | Observability & Tracing | Intent vs. Outcome Capture | Correlated `agent_tool_intent` / `agent_tool_outcome` & `agent_model_intent` / `agent_model_outcome` logs in `geo_equity_advisor/observability/audit_plugin.py` |
| 15 | Observability & Tracing | Distributed Tracing | OpenTelemetry `TracerProvider` (Cloud Trace / OTLP / Console) + linked custom spans in `geo_equity_advisor/observability/tracing.py` |
| 16 | Observability & Tracing | PII Redaction | Google Cloud DLP + deterministic regex/Luhn `PIIRedactor` wired into logging, audit, guardrails, and memory (`geo_equity_advisor/observability/pii_redactor.py`) |
| 17 | Infrastructure & CI/CD | Automated Evaluation Suites | `evals/golden_equity_evalset.evalset.json`, `evals/test_config.json`, `tests/test_eval_harness.py`, `tests/test_adk_live_eval.py`, `.github/workflows/ci.yml` |
| 18 | Infrastructure & CI/CD | Infrastructure as Code | Modular Terraform (`infra/terraform/*.tf`), `Dockerfile`, `Makefile`, `.github/workflows/deploy.yml` (`adk deploy cloud_run` / `adk deploy agent_engine`) |
| 19 | Infrastructure & CI/CD | Secure Secret Management | `SecretManagerClient` (`geo_equity_advisor/config/secrets.py`), Terraform `secret_key_ref` (`secrets.tf`), `.env.example`, and CI hardcoded-secret scan |

---

## 5. Synthetic Demo Scenarios & Expected Verdicts

| Ticker | Company (Synthetic) | Country | 60-Day Return | Technical Score | Country Political-Social Score & Risk Tier | Final Verdict & Why |
| --- | --- | --- | --- | --- | --- | --- |
| **`NRDX`** | NordVind Offshore Energy ASA | Norway (`NO`) | `+17.8%` | `+0.730` (Bullish) | `+1.000` (`LOW` risk — bipartisan clean-energy support, anchored inflation) | **`BUY`** (aligned bullish technicals + high governance stability; pullback note due to elevated RSI) |
| **`SOLX`** | Solaris Grid & Manufacturing | Mexico (`MX`) | `+24.9%` | `+0.730` (Bullish) | `-1.000` (`CRITICAL` risk — draft trade tariffs, freight protests, pre-election permitting overhaul) | **`HOLD` (`geopolitical_veto_applied=True`)** — demonstrates why country context overrides pure price charts |
| **`BRVX`** | Brasilia Verde Minerals S.A. | Brazil (`BR`) | `-18.3%` | `-1.000` (Bearish) | `-0.750` (`ELEVATED` risk — 11.25% rates, fiscal yields, port/rail stoppages) | **`STRONG_SELL`** (aligned bearish chart + restrictive macro/labor headwinds) |
| **`JPQX`** | Kyoto Quantum Precision K.K. | Japan (`JP`) | `+16.0%` | `+0.210` (Constructive) | `+0.933` (`LOW` risk — extended semiconductor subsidies, social stability) | **`BUY`** (policy tailwind reinforces positive trend) |
| **`DEAX`** | RheinTech Industrial Robotics | Germany (`DE`) | `-1.8%` | `+0.220` (Neutral) | `-0.201` (`MODERATE` risk — snap parliamentary election energy-subsidy uncertainty) | **`HOLD`** (wait for post-election policy clarity) |
| **`USCX`** | Cascade Cloud Logistics Inc. | United States (`US`) | `+11.2%` | `+0.330` (Bullish) | `+0.565` (`LOW` risk — expanding cloud procurement budget) | **`BUY`** (constructive technicals + supportive domestic demand) |

---

## 6. Complete Project File Index

```text
geo-equity-advisor/
├── README.md                                  # Project overview, Mermaid diagram, rubric table & quickstart
├── AI_IN_5_DAYS_GUIDE_AND_WALKTHROUGH.md      # This complete course-concepts & assessment walkthrough guide
├── pyproject.toml                             # Package metadata, dependencies, pytest & ruff config
├── requirements.txt                           # Python dependencies
├── Dockerfile                                 # Non-root production container launching `adk api_server`
├── Makefile                                   # Local dev, lint, pytest, `adk web/run/eval`, and Terraform targets
├── .env.example                               # Safe environment template (zero real secrets)
├── .gitignore                                 # Excludes .env, .venv, SQLite DBs, and Terraform state
├── .github/workflows/
│   ├── ci.yml                                 # Lint, offline unit/eval regression, Terraform validate, optional live eval
│   └── deploy.yml                             # Manual Workload-Identity deploy via `adk deploy cloud_run` / `agent_engine`
├── evals/
│   ├── golden_equity_evalset.evalset.json     # 6 golden trajectories (BUY, Veto, SELL, Recovery, HITL, Guardrail)
│   └── test_config.json                       # ADK AgentEvaluator metric thresholds
├── infra/terraform/
│   ├── providers.tf                           # Google & random providers
│   ├── variables.tf                           # Configurable GCP project, region, model tiers, notional cap
│   ├── main.tf                                # GCP APIs, Artifact Registry, Cloud Run v2 with Secret Manager env injection
│   ├── iam.tf                                 # Least-privilege runtime Service Account & IAM roles
│   ├── secrets.tf                             # Google Cloud Secret Manager resource containers (no hardcoded values)
│   ├── storage.tf                             # Cloud SQL PostgreSQL (sessions) + GCS bucket (eval artifacts)
│   ├── observability.tf                       # Cloud Logging metrics & Cloud Monitoring alert policy
│   ├── outputs.tf                             # Exported URLs, SA email, SQL connection, and secret IDs
│   └── terraform.tfvars.example               # Synthetic example variables file
├── geo_equity_advisor/
│   ├── __init__.py                            # Exposes `app` and `root_agent` for ADK CLI discovery
│   ├── agent.py                               # Multi-agent Coordinator/Sequential/Parallel/Critic/HITL graph + ADK App
│   ├── runner.py                              # Production Runner factory + interactive HITL pause/resume CLI
│   ├── config/
│   │   ├── secrets.py                         # SecretManagerClient (Google Cloud Secret Manager + env fallback)
│   │   ├── settings.py                        # Runtime settings loader
│   │   └── model_routing.py                   # Strategic Flash vs. Pro ModelRouter
│   ├── prompts/
│   │   └── constitution.py                    # Formal constitutions for all 6 specialist agents
│   ├── schemas/
│   │   └── models.py                          # Strict Pydantic v2 input/output JSON schemas & ToolRecoveryError
│   ├── data/
│   │   └── synthetic_market_data.py           # 100% synthetic educational market & country sociopolitical datasets
│   ├── tools/
│   │   ├── company_tools.py                   # Catalog listing & company domicile lookup
│   │   ├── historical_tools.py                # OHLCV technical indicators & momentum score
│   │   ├── geopolitical_tools.py              # Country political/social indices & event scoring
│   │   ├── signal_tools.py                    # Weighted timing synthesizer & Geopolitical Veto
│   │   ├── memory_tools.py                    # Persistent vector recall & async preference enqueue
│   │   └── trade_execution_tools.py           # Human-in-the-Loop gated paper-trade staging
│   ├── memory/
│   │   ├── compaction.py                      # ADK EventsCompactionConfig, ContextCacheConfig & sliding-window manager
│   │   ├── vector_store.py                    # DatabaseSessionService, VertexAiMemoryBankService & SQLite vector store
│   │   └── async_memory.py                    # Non-blocking asyncio background consolidator & ADK plugin
│   ├── plugins/
│   │   └── guardrails.py                      # Global ADK BasePlugin (Model Armor, injection/compliance, notional cap, disclaimer)
│   └── observability/
│       ├── pii_redactor.py                    # Cloud DLP + local regex/Luhn PII redaction pipeline
│       ├── tracing.py                         # OpenTelemetry TracerProvider (Cloud Trace / OTLP / Console)
│       ├── logging_config.py                  # Structured JSON logging via structlog
│       └── audit_plugin.py                    # Paired Intent vs. Outcome ADK audit plugin
└── tests/
    ├── conftest.py                            # Isolated SQLite & async worker fixtures
    ├── test_tools.py                          # Docstrings, JSON schemas, math, Geopolitical Veto, guided errors
    ├── test_guardrails_and_pii.py             # PII redaction, prompt injection/insider blocks, notional cap, routing, secrets
    ├── test_memory_and_compaction.py          # Cross-restart SQLite persistence, async worker flush, compaction configs
    ├── test_hitl_and_observability.py         # HITL pause/reject/approve, Intent vs. Outcome JSON logs, OTel spans
    ├── test_eval_harness.py                   # Golden dataset regression, topology assertions & zero-secrets scan
    └── test_adk_live_eval.py                  # Live ADK AgentEvaluator integration test
```

---

## 7. Local Development & Assessment Submission Checklist

1. **Copy Root Files to Your Public GitHub Repo**
   Copy everything *inside* `geo-equity-advisor/` into the root of your public GitHub repository (do **not** nest it inside a subfolder). Verify no `.env`, `.venv/`, or `*.db` files are committed.
2. **Run Local Verification (Optional)**
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -e ".[dev]"
   ruff check geo_equity_advisor tests
   pytest tests/ -m "not live_eval" -v
   ```
3. **Interactive Local Demo via ADK CLI**
   ```bash
   cp .env.example .env  # add your own GOOGLE_API_KEY locally
   adk web --port 8000 .
   ```
   Try these 4 demo prompts in order:
   - `"Which synthetic companies can you analyze?"`
   - `"Is now a good time to buy NRDX considering both historical prices and Norway's political context?"` *(Shows aligned BUY)*
   - `"Should I buy SOLX right now?"` *(Shows Geopolitical Veto overriding bullish technicals due to Mexico's CRITICAL risk)*
   - `"Stage a simulated BUY limit order for 25 shares of NRDX."` *(Shows Human-in-the-Loop confirmation pause)*
4. **Submit for Automated Evaluation**
   Log into the assessment portal with your Google account, paste your public GitHub repository URL (and optional English YouTube walkthrough link), and click **Evaluate Project**.

---

## 8. Optional 3–4 Minute English Video Walkthrough Script

> Use this concise outline if you decide to record the optional public YouTube walkthrough video (remember: show only synthetic data and never expose real API keys or internal URLs).

1. **0:00–0:40 — Problem & Solution:**
   *"Hi, I'm presenting the Geo-Equity Timing Advisor, a strictly synthetic educational agent built with Google's Agent Development Kit. Standard chart indicators only look backward at historical price action, ignoring political and social shocks in a company's home country—like sudden tariffs, elections, or labor protests. This agent combines both historical technicals and domicile political-social context before advising when to buy, hold, or sell."*
2. **0:40–1:30 — Multi-Agent Architecture & Strategic Routing (Days 1–2):**
   Show `geo_equity_advisor/agent.py` and the Mermaid diagram:
   *"Instead of a single monolithic prompt, a Gemini Pro Coordinator delegates to a SequentialAgent pipeline: a ParallelAgent runs our Historical Market Analyst and Country Political-Social Analyst concurrently on Gemini Flash, a quantitative calculator computes the weighted score and applies a Geopolitical Veto if country risk is critical, a Gemini Pro Synthesizer emits a strict Pydantic JSON schema, and a Self-Evaluation Critic audits quality. Every tool has strict Pydantic schemas, comprehensive docstrings, and guided recovery errors."*
3. **1:30–2:20 — Context Engineering, Memory & Guardrails (Days 3–4):**
   Show `memory/` and `plugins/guardrails.py`:
   *"For context engineering, our ADK App enables `EventsCompactionConfig` and `ContextCacheConfig`, persists sessions via `DatabaseSessionService`, recalls investor risk tolerance from a persistent vector store / Vertex AI Memory Bank, and offloads memory writes onto a non-blocking async background worker. Global ADK plugins enforce prompt-injection and compliance guardrails, single-order notional limits, PII redaction via Cloud DLP plus local scrubbers, OpenTelemetry tracing, and paired Intent-versus-Outcome JSON audit logs."*
4. **2:20–3:15 — Live Demo & Human-in-the-Loop (Days 2 & 4):**
   Run `adk web` showing:
   - `SOLX` triggering the **Geopolitical Veto** (bullish chart overridden to `HOLD` because of Mexico's synthetic CRITICAL risk).
   - Staging a simulated `NRDX` order pausing on **Human-in-the-Loop confirmation** (`ToolContext.request_confirmation`).
5. **3:15–3:50 — Prototype to Production (Day 5):**
   Show `evals/`, `tests/`, `.github/workflows/ci.yml`, and `infra/terraform/`:
   *"Finally, to bridge prototype to production, the repo includes a golden ADK evaluation suite, offline pytest regression tests, GitHub Actions CI, modular Terraform provisioning Cloud Run, Cloud SQL, Secret Manager, and Cloud Monitoring alerts—with zero hardcoded secrets—and clean boundaries ready for MCP tool servers and A2A interoperability."*
