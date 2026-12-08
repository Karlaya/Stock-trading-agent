"""Live Google ADK AgentEvaluator test against the golden evaluation dataset.

Runs automatically in CI only when `ENABLE_LIVE_EVAL=true` and `GOOGLE_API_KEY`
(or Vertex AI ADC) is configured. Locally run with:
    pytest tests/test_adk_live_eval.py -m live_eval -v
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from google.adk.evaluation.agent_evaluator import AgentEvaluator

EVALSET_PATH = (
    Path(__file__).resolve().parent.parent
    / "evals"
    / "golden_equity_evalset.evalset.json"
)


@pytest.mark.live_eval
@pytest.mark.asyncio
async def test_live_golden_evalset_with_adk_evaluator() -> None:
    """Execute full multi-agent LLM trajectory + response evaluation via ADK."""
    has_creds = bool(os.getenv("GOOGLE_API_KEY")) or (
        os.getenv("GOOGLE_GENAI_USE_VERTEXAI", "false").lower() == "true"
        and bool(os.getenv("GOOGLE_CLOUD_PROJECT"))
    )
    if not has_creds:
        pytest.skip(
            "Skipping live LLM eval: set GOOGLE_API_KEY or GOOGLE_GENAI_USE_VERTEXAI=true."
        )

    await AgentEvaluator.evaluate(
        agent_module="geo_equity_advisor.agent",
        agent_name="root_agent",
        eval_dataset_file_path_or_dir=str(EVALSET_PATH),
    )
