"""Multi-Agent Google ADK definition for the Geo-Equity Timing Advisor.

Architecture (Multi-Agent Coordinator + Parallel + Sequential + Self-Eval + HITL):
    RootEquityCoordinator (Gemini Pro - Coordinator / Router)
    ├── EquityResearchPipeline (SequentialAgent)
    │   ├── ParallelSignalGatherer (ParallelAgent)
    │   │   ├── HistoricalMarketAnalystAgent (Gemini Flash)
    │   │   └── GeopoliticalSocialAnalystAgent (Gemini Flash)
    │   ├── QuantitativeSignalCalculatorAgent (Gemini Flash)
    │   ├── TimingDecisionSynthesizerAgent (Gemini Pro + EquityTimingRecommendation schema)
    │   └── SelfEvaluationCriticAgent (Gemini Flash - self-eval quality gate)
    └── TradeExecutionAgent (Gemini Flash + Human-in-the-Loop ToolConfirmation)

Global ADK App configuration binds:
- `EventsCompactionConfig` (sliding-window conversation summarization)
- `ContextCacheConfig` (Gemini/Vertex AI static prompt caching)
- Global `BasePlugin` chain:
  1. `EquityGovernanceGuardrailPlugin` (prompt injection, insider-trading block, notional cap, disclaimer)
  2. `AgentOpsAuditPlugin` (Intent vs. Outcome structured JSON logs + OpenTelemetry spans)
  3. `AsyncMemoryBackgroundPlugin` (non-blocking background memory consolidation)
"""

from __future__ import annotations

from google.adk.agents import LlmAgent, ParallelAgent, SequentialAgent
from google.adk.apps.app import App
from google.adk.tools.preload_memory_tool import PreloadMemoryTool

from geo_equity_advisor.config.model_routing import ModelRouter
from geo_equity_advisor.config.settings import AppSettings, load_settings
from geo_equity_advisor.memory.async_memory import AsyncMemoryBackgroundPlugin
from geo_equity_advisor.memory.compaction import (
    build_context_cache_config,
    build_events_compaction_config,
)
from geo_equity_advisor.observability.audit_plugin import AgentOpsAuditPlugin
from geo_equity_advisor.observability.logging_config import (
    configure_structured_logging,
    get_logger,
)
from geo_equity_advisor.observability.tracing import configure_tracing
from geo_equity_advisor.plugins.guardrails import EquityGovernanceGuardrailPlugin
from geo_equity_advisor.prompts.constitution import (
    COORDINATOR_CONSTITUTION,
    GEOPOLITICAL_SOCIAL_ANALYST_CONSTITUTION,
    HISTORICAL_MARKET_ANALYST_CONSTITUTION,
    QUANTITATIVE_CALCULATOR_CONSTITUTION,
    SELF_EVAL_CRITIC_CONSTITUTION,
    TIMING_SYNTHESIZER_CONSTITUTION,
    TRADE_EXECUTION_CONSTITUTION,
)
from geo_equity_advisor.schemas.models import EquityTimingRecommendation
from geo_equity_advisor.tools.company_tools import (
    fetch_company_profile_and_domicile,
    list_supported_synthetic_equities,
)
from geo_equity_advisor.tools.geopolitical_tools import (
    fetch_country_political_and_social_context,
)
from geo_equity_advisor.tools.historical_tools import (
    fetch_historical_equity_ohlcv_and_technicals,
)
from geo_equity_advisor.tools.memory_tools import (
    retrieve_investor_risk_profile_from_memory,
    save_investor_preference_async,
)
from geo_equity_advisor.tools.signal_tools import calculate_buy_sell_timing_signal
from geo_equity_advisor.tools.trade_execution_tools import (
    build_trade_execution_function_tool,
)


def build_agent_hierarchy(settings: AppSettings | None = None) -> LlmAgent:
    """Construct the full multi-agent ADK graph with strategic model routing."""
    cfg = settings or load_settings()
    router = ModelRouter(
        fast_model=cfg.fast_model,
        reasoning_model=cfg.reasoning_model,
    )
    logger = get_logger("geo_equity_advisor.agent")

    historical_route = router.select_for_agent_role("historical_market_analyst")
    geopolitical_route = router.select_for_agent_role("geopolitical_social_analyst")
    calculator_route = router.select_for_agent_role("quantitative_signal_calculator")
    synthesizer_route = router.select_for_agent_role("timing_decision_synthesizer")
    critic_route = router.select_for_agent_role("self_evaluation_critic")
    trade_route = router.select_for_agent_role("trade_execution_specialist")
    coordinator_route = router.select_for_agent_role("root_coordinator")

    # 1. Parallel data-gathering specialists (Gemini Flash for fast concurrent I/O)
    historical_market_analyst = LlmAgent(
        name="historical_market_analyst",
        model=historical_route.model_name,
        description=(
            "Fetches synthetic historical OHLCV data and computes SMA-20/50, RSI-14, "
            "MACD, volatility, drawdown, and normalized technical momentum."
        ),
        instruction=HISTORICAL_MARKET_ANALYST_CONSTITUTION,
        tools=[
            fetch_company_profile_and_domicile,
            fetch_historical_equity_ohlcv_and_technicals,
        ],
        output_key="historical_analysis",
    )

    geopolitical_social_analyst = LlmAgent(
        name="geopolitical_social_analyst",
        model=geopolitical_route.model_name,
        description=(
            "Determines the company's headquarters country and evaluates political "
            "stability, election cycles, tariffs, fiscal/monetary stance, and social unrest."
        ),
        instruction=GEOPOLITICAL_SOCIAL_ANALYST_CONSTITUTION,
        tools=[
            fetch_company_profile_and_domicile,
            fetch_country_political_and_social_context,
        ],
        output_key="sociopolitical_analysis",
    )

    parallel_signal_gatherer = ParallelAgent(
        name="parallel_signal_gatherer",
        description=(
            "Concurrently gathers quantitative historical market technicals and "
            "country-level political & social context for the target equity."
        ),
        sub_agents=[historical_market_analyst, geopolitical_social_analyst],
    )

    # 2. Deterministic multi-factor calculator agent (Gemini Flash)
    quantitative_signal_calculator = LlmAgent(
        name="quantitative_signal_calculator",
        model=calculator_route.model_name,
        description=(
            "Invokes `calculate_buy_sell_timing_signal` with verified technical and "
            "sociopolitical scores to produce a deterministic weighted verdict."
        ),
        instruction=QUANTITATIVE_CALCULATOR_CONSTITUTION,
        tools=[calculate_buy_sell_timing_signal],
        output_key="calculated_timing_signal",
    )

    # 3. Deep reasoning synthesizer (Gemini Pro + strict Pydantic output_schema)
    timing_decision_synthesizer = LlmAgent(
        name="timing_decision_synthesizer",
        model=synthesizer_route.model_name,
        description=(
            "Synthesizes historical technicals, country political/social context, and "
            "geopolitical veto rules into a strict `EquityTimingRecommendation` JSON."
        ),
        instruction=TIMING_SYNTHESIZER_CONSTITUTION,
        output_schema=EquityTimingRecommendation,
        output_key="timing_recommendation",
    )

    # 4. Automated Self-Evaluation Critic (quality & compliance gate)
    self_evaluation_critic = LlmAgent(
        name="self_evaluation_critic",
        model=critic_route.model_name,
        description=(
            "Audits the synthesized recommendation for dual historical + sociopolitical "
            "grounding, veto consistency, and educational non-advice compliance."
        ),
        instruction=SELF_EVAL_CRITIC_CONSTITUTION,
        output_key="critic_review",
    )

    # Sequential multi-agent research workflow
    equity_research_pipeline = SequentialAgent(
        name="equity_research_pipeline",
        description=(
            "End-to-end 4-stage equity timing analysis pipeline: parallel historical + "
            "sociopolitical research -> weighted signal calculation -> Pro synthesis -> "
            "self-evaluation quality gate."
        ),
        sub_agents=[
            parallel_signal_gatherer,
            quantitative_signal_calculator,
            timing_decision_synthesizer,
            self_evaluation_critic,
        ],
    )

    # 5. Human-in-the-Loop Trade Execution Specialist (explicit ToolConfirmation stop)
    trade_execution_agent = LlmAgent(
        name="trade_execution_agent",
        model=trade_route.model_name,
        description=(
            "Stages simulated paper BUY or SELL orders strictly gated behind mandatory "
            "Human-in-the-Loop approval (`stage_equity_trade_order_with_confirmation`)."
        ),
        instruction=TRADE_EXECUTION_CONSTITUTION,
        tools=[
            fetch_company_profile_and_domicile,
            build_trade_execution_function_tool(),
        ],
    )

    # 6. Root Coordinator Agent (Gemini Pro for multi-step delegation & planning)
    coordinator = LlmAgent(
        name="root_equity_coordinator",
        model=coordinator_route.model_name,
        description=(
            "Root coordinator guiding users through synthetic equity buy/sell timing "
            "using both historical data and domicile political-social context."
        ),
        instruction=COORDINATOR_CONSTITUTION,
        tools=[
            list_supported_synthetic_equities,
            retrieve_investor_risk_profile_from_memory,
            save_investor_preference_async,
            PreloadMemoryTool(),
        ],
        sub_agents=[
            equity_research_pipeline,
            trade_execution_agent,
        ],
    )

    logger.info(
        "agent_hierarchy_initialized",
        coordinator_model=coordinator_route.model_name,
        synthesizer_model=synthesizer_route.model_name,
        specialist_model=historical_route.model_name,
        sub_agent_count=len(coordinator.sub_agents),
    )
    return coordinator


def build_app(settings: AppSettings | None = None) -> App:
    """Build the top-level ADK App with compaction, context caching, and global plugins."""
    cfg = settings or load_settings()
    configure_tracing(
        service_name=cfg.otel_service_name,
        exporter_mode=cfg.otel_exporter,
    )
    configure_structured_logging(log_level=cfg.log_level)

    router = ModelRouter(
        fast_model=cfg.fast_model,
        reasoning_model=cfg.reasoning_model,
    )
    plugins = [
        EquityGovernanceGuardrailPlugin(
            max_single_order_notional_usd=cfg.max_single_order_notional_usd,
            model_router=router,
            model_armor_template_id=cfg.model_armor_template_id,
        ),
        AgentOpsAuditPlugin(),
        AsyncMemoryBackgroundPlugin(),
    ]

    coordinator = build_agent_hierarchy(cfg)
    return App(
        name=cfg.app_name,
        root_agent=coordinator,
        plugins=plugins,
        events_compaction_config=build_events_compaction_config(cfg),
        context_cache_config=build_context_cache_config(cfg),
    )


# Standard ADK entry points discovered by `adk web`, `adk run`, and `adk eval`.
app = build_app()
root_agent = app.root_agent
