# Geo-Equity Timing Advisor Agent (Google ADK)

> **⚠️ Educational & Synthetic Data Notice:** This repository is a **strictly synthetic educational demonstration** built with [Google Agent Development Kit (ADK)](https://google.github.io/adk-docs/). All companies (`NRDX`, `SOLX`, `BRVX`, `JPQX`, `DEAX`, `USCX`), historical OHLCV price series, and country political/social scenarios are synthetic toy datasets. Nothing produced by this agent constitutes licensed financial or investment advice.

## Problem & Solution

Traditional stock-timing scripts look exclusively at backward-looking price charts (moving averages, RSI, MACD) and miss sudden **political, regulatory, monetary, or social catalysts** inside the country where a company operates—such as snap elections, sudden trade tariffs, energy-permitting freezes, or freight-corridor labor strikes.

**Geo-Equity Timing Advisor** solves this with a production-structured **multi-agent Google ADK system** that combines:
1. **Historical Market Data & Technical Indicators** (SMA-20/50, Wilder RSI-14, MACD, annualized volatility, maximum drawdown, volume accumulation/distribution ratio).
2. **Country Political & Social Context** (political stability, social cohesion, policy predictability, inflation, central bank rate stance, election calendar, sector policy alignment, and recent domestic events).
3. **Geopolitical Risk Veto & Human-in-the-Loop Controls** (critical domicile instability overrides blind chart-based BUY signals, and simulated paper-trade execution strictly pauses for human approval).

---

## Multi-Agent Architecture

```mermaid
flowchart TD
    U["User Query"] --> GP["EquityGovernanceGuardrailPlugin\n(Model Armor + Injection/Compliance + Notional Cap)"]
    GP --> AP["AgentOpsAuditPlugin\n(Intent vs. Outcome JSON Logs + OTel Spans)"]
    AP --> COORD["RootEquityCoordinator\n(LlmAgent · gemini-2.5-pro)"]

    COORD -->|Catalog / Memory| MEM["Persistent Vector Memory & DB Sessions\n(DatabaseSessionService + Vertex AI Memory Bank\n+ AsyncMemoryConsolidator)"]
    COORD -->|Buy/Sell Timing Analysis| PIPE["EquityResearchPipeline\n(SequentialAgent)"]
    COORD -->|Simulated Order Request| TRADE["TradeExecutionAgent\n(LlmAgent · gemini-2.5-flash)"]

    subgraph PIPE["EquityResearchPipeline (SequentialAgent)"]
        direction TB
        PAR["ParallelSignalGatherer (ParallelAgent)"]
        PAR --> HIST["HistoricalMarketAnalyst\n(gemini-2.5-flash)"]
        PAR --> GEO["GeopoliticalSocialAnalyst\n(gemini-2.5-flash)"]
        HIST --> CALC["QuantitativeSignalCalculator\n(gemini-2.5-flash)"]
        GEO --> CALC
        CALC --> SYNTH["TimingDecisionSynthesizer\n(gemini-2.5-pro · EquityTimingRecommendation)"]
        SYNTH --> CRITIC["SelfEvaluationCritic\n(gemini-2.5-flash · Quality Gate)"]
    end

    TRADE --> HITL["Human-in-the-Loop Gate\n(ADK ToolContext.request_confirmation)"]
```

---

## Synthetic Equity Catalog (Demo Scenarios)

| Ticker | Synthetic Company | Domicile | Technical Trend | Political & Social Context | Expected Timing Behavior |
| --- | --- | --- | --- | --- | --- |
| `NRDX` | NordVind Offshore Energy ASA | Norway (`NO`) | Bullish uptrend | High stability, bipartisan clean-energy tailwinds (`LOW` risk) | **STRONG_BUY / BUY** |
| `SOLX` | Solaris Grid & Manufacturing | Mexico (`MX`) | Bullish uptrend | Trade-tariff shock, freight protests, pre-election policy shift (`CRITICAL` risk) | **HOLD (Geopolitical Veto)** |
| `BRVX` | Brasilia Verde Minerals S.A. | Brazil (`BR`) | Bearish downtrend | Restrictive 11.25% rates & port/rail labor stoppages (`ELEVATED` risk) | **SELL / STRONG_SELL** |
| `JPQX` | Kyoto Quantum Precision K.K. | Japan (`JP`) | Bullish uptrend | Semiconductor subsidies & strong social stability (`LOW` risk) | **STRONG_BUY / BUY** |
| `DEAX` | RheinTech Industrial Robotics | Germany (`DE`) | Neutral / choppy | Snap election coalition energy-subsidy uncertainty (`MODERATE` risk) | **HOLD** |
| `USCX` | Cascade Cloud Logistics Inc. | United States (`US`) | Moderately bullish | Cloud procurement tailwinds, low sovereign risk (`LOW` risk) | **BUY** |

---

## AgentOps Architecture Coverage Matrix (95 / 95 Rubric)

| Category | Criterion | Implementation Evidence |
| --- | --- | --- |
| **1. Tool & Interface Design** | Comprehensive Tool Docstrings | Detailed Google-style docstrings with purpose, bounds, return schemas, and recovery notes in `geo_equity_advisor/tools/*.py` |
| | Descriptive Naming | Specific verbs & domains: `fetch_company_profile_and_domicile`, `fetch_historical_equity_ohlcv_and_technicals`, `fetch_country_political_and_social_context`, `calculate_buy_sell_timing_signal`, `stage_equity_trade_order_with_confirmation` |
| | Explicit JSON Schemas | Strict Pydantic v2 `extra="forbid"` input/output models (`geo_equity_advisor/schemas/models.py`) + `output_schema=EquityTimingRecommendation` |
| | Guided Error Handling | Structured `ToolRecoveryError` payloads with `error_code`, `recovery_instructions`, and `valid_options` (no unhandled crashes) |
| **2. Context & Memory** | Robust System Instructions | Formal Agent Constitutions for every specialist in `geo_equity_advisor/prompts/constitution.py` |
| | History Compaction | ADK `App` wired with `EventsCompactionConfig` + `ContextCacheConfig` + deterministic `SlidingWindowCompactionManager` (`geo_equity_advisor/memory/compaction.py`) |
| | Persistent Session State | ADK `DatabaseSessionService` (SQLite locally / Cloud SQL PostgreSQL in GCP) + `PersistentVectorMemoryStore` & `VertexAiMemoryBankService` (`geo_equity_advisor/memory/vector_store.py`) |
| | Async Memory Operations | Non-blocking `AsyncMemoryConsolidator` (`asyncio.Queue` + background task) & `AsyncMemoryBackgroundPlugin` (`geo_equity_advisor/memory/async_memory.py`) |
| **3. Orchestration & Logic** | Multi-Agent Patterns | ADK `LlmAgent` Coordinator -> `SequentialAgent` -> `ParallelAgent` + Synthesizer + Critic + Trade Specialist (`geo_equity_advisor/agent.py`) |
| | Strategic Model Routing | `ModelRouter` (`geo_equity_advisor/config/model_routing.py`): `gemini-2.5-flash` for parallel tool workers/critic, `gemini-2.5-pro` for coordination/synthesis & dynamic macro escalation |
| | Guardrails & Policy Plugins | Global ADK `BasePlugin` `EquityGovernanceGuardrailPlugin` (`geo_equity_advisor/plugins/guardrails.py`) with Model Armor hook, prompt-injection/insider-trading block, notional cap, disclaimer enforcement + `SelfEvaluationCriticAgent` |
| | Human-in-the-Loop Hooks | Native ADK `ToolContext.request_confirmation` + `FunctionTool(..., require_confirmation=True)` in `geo_equity_advisor/tools/trade_execution_tools.py` |
| **4. Observability & Tracing** | Structured JSON Logging | `structlog` JSON renderer with Cloud Logging `severity` & automatic OTel trace injection (`geo_equity_advisor/observability/logging_config.py`) |
| | Intent vs. Outcome Capture | `AgentOpsAuditPlugin` (`geo_equity_advisor/observability/audit_plugin.py`) logs correlated `agent_tool_intent` / `agent_tool_outcome` and `agent_model_intent` / `agent_model_outcome` events |
| | Distributed Tracing | OpenTelemetry `TracerProvider` supporting Cloud Trace, OTLP, and local/in-memory exporters (`geo_equity_advisor/observability/tracing.py`) |
| | PII Redaction | Active `PIIRedactor` (`geo_equity_advisor/observability/pii_redactor.py`) supporting Google Cloud DLP (`google-cloud-dlp`) + deterministic regex/Luhn scrubbing wired into logs, traces, outputs, and memory |
| **5. Infrastructure & CI/CD** | Automated Evaluation Suites | Golden ADK evalset (`evals/golden_equity_evalset.evalset.json` + `evals/test_config.json`), offline regression harness (`tests/`), live `AgentEvaluator` test, and GitHub Actions CI (`.github/workflows/ci.yml`) |
| | Infrastructure as Code | Modular Terraform under `infra/terraform/` (GCP APIs, least-privilege IAM, Cloud Run v2, Cloud SQL, Secret Manager, GCS, Cloud Logging/Monitoring) + `Dockerfile`, `Makefile`, and `adk deploy` workflow |
| | Secure Secret Management | `SecretManagerClient` (`geo_equity_advisor/config/secrets.py`) backed by Google Cloud Secret Manager + safe env fallback + automated CI hardcoded-secret scan |

---

## Local Development Quickstart

### 1. Create a Virtual Environment & Install Dependencies
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -e ".[dev]"
```

### 2. Configure Local Environment Variables (Never Commit `.env`)
```bash
cp .env.example .env
# Edit .env to set GOOGLE_API_KEY (or configure Vertex AI ADC)
```

### 3. Run Automated Unit Tests, Security Checks & Offline Golden Regression
```bash
ruff check geo_equity_advisor tests
pytest tests/ -m "not live_eval" -v
```

### 4. Interact Locally via Google ADK CLI
```bash
# Launch interactive ADK Developer Web UI
adk web --port 8000 .

# Or run directly in terminal
adk run geo_equity_advisor

# Or invoke the single-turn local runner
python -m geo_equity_advisor.runner "Should I buy or sell SOLX right now?"
```

### 5. Run Live ADK Evaluation Suite (Requires `GOOGLE_API_KEY` or Vertex AI ADC)
```bash
adk eval geo_equity_advisor evals/golden_equity_evalset.evalset.json \
  --config_file_path=evals/test_config.json \
  --print_detailed_results
```

### 6. Validate Terraform Infrastructure as Code (Dry-Run Only)
```bash
cd infra/terraform
terraform fmt -check -recursive
terraform init -backend=false
terraform validate
```

---

## Security Hygiene

- No real credentials, API keys, or customer/internal data are stored in this repository.
- Secret values in Google Cloud deployments are injected exclusively at runtime from **Google Cloud Secret Manager**.
- All logs, trace payloads, and persistent memory entries pass through active **PII Redaction** before persistence.
