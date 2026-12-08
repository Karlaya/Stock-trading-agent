"""Strategic Model Routing policy for balancing latency, cost, and reasoning depth.

Routes each specialist agent and dynamic request tier to the optimal Gemini model:
- `ModelTier.FAST` (`gemini-2.5-flash`): High-throughput parallel data retrieval,
  structured lookups, self-evaluation checks, and conversation compaction.
- `ModelTier.REASONING` (`gemini-2.5-pro`): Complex multi-factor synthesis resolving
  conflicts between bullish technicals and severe country sociopolitical risks,
  multi-country portfolio comparisons, and executive coordination.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class ModelTier(str, Enum):
    """Named model capability tiers."""

    FAST = "fast"
    REASONING = "reasoning"


@dataclass(frozen=True)
class RoutingDecision:
    """Explainable routing selection logged to structured telemetry."""

    task_role: str
    selected_tier: ModelTier
    model_name: str
    reason: str


HIGH_COMPLEXITY_KEYWORDS: tuple[str, ...] = (
    "compare",
    "portfolio",
    "conflict",
    "election",
    "sanction",
    "tariff",
    "recession",
    "hedge",
    "macro",
    "crisis",
    "coup",
    "unrest",
    "sovereign",
)


class ModelRouter:
    """Deterministically selects the right Gemini model for each role and query."""

    def __init__(
        self,
        fast_model: str = "gemini-2.5-flash",
        reasoning_model: str = "gemini-2.5-pro",
    ) -> None:
        self.fast_model = fast_model
        self.reasoning_model = reasoning_model

    def select_for_agent_role(self, agent_role: str) -> RoutingDecision:
        """Assign static model tier based on the specialist agent's workload."""
        pro_roles = {
            "root_coordinator",
            "timing_decision_synthesizer",
        }
        if agent_role in pro_roles:
            return RoutingDecision(
                task_role=agent_role,
                selected_tier=ModelTier.REASONING,
                model_name=self.reasoning_model,
                reason=(
                    "Requires multi-factor cross-domain planning and conflict "
                    "resolution between technical momentum and sociopolitical risk."
                ),
            )
        return RoutingDecision(
            task_role=agent_role,
            selected_tier=ModelTier.FAST,
            model_name=self.fast_model,
            reason=(
                "Optimized for low-latency structured tool calling, parallel data "
                "collection, trade staging, or quality-gate verification."
            ),
        )

    def select_for_prompt(
        self,
        prompt_text: str,
        *,
        default_tier: ModelTier = ModelTier.FAST,
        signal_conflict: bool = False,
    ) -> RoutingDecision:
        """Dynamically escalate to Pro when query complexity or signal conflict is high."""
        lowered = prompt_text.lower()
        matched_keywords = [kw for kw in HIGH_COMPLEXITY_KEYWORDS if kw in lowered]
        is_long_multi_factor = len(prompt_text.split()) >= 35

        if signal_conflict or len(matched_keywords) >= 2 or is_long_multi_factor:
            reasons: list[str] = []
            if signal_conflict:
                reasons.append("technical vs sociopolitical signal conflict")
            if matched_keywords:
                reasons.append(f"complex macro terms ({', '.join(matched_keywords[:3])})")
            if is_long_multi_factor:
                reasons.append("multi-part analytical query")
            return RoutingDecision(
                task_role="dynamic_request",
                selected_tier=ModelTier.REASONING,
                model_name=self.reasoning_model,
                reason=f"Escalated to reasoning tier due to {'; '.join(reasons)}.",
            )

        model = (
            self.reasoning_model
            if default_tier == ModelTier.REASONING
            else self.fast_model
        )
        return RoutingDecision(
            task_role="dynamic_request",
            selected_tier=default_tier,
            model_name=model,
            reason="Routine lookup/execution routed to cost-efficient tier.",
        )
