"""Production ADK Runner factory with persistent sessions, Memory Bank, and HITL CLI."""

from __future__ import annotations

import asyncio
from typing import Any

from google.adk.runners import Runner
from google.genai import types

from geo_equity_advisor.agent import build_app
from geo_equity_advisor.config.settings import AppSettings, load_settings
from geo_equity_advisor.memory.async_memory import get_async_memory_consolidator
from geo_equity_advisor.memory.vector_store import (
    create_adk_memory_service,
    create_adk_session_service,
)
from geo_equity_advisor.observability.logging_config import get_logger
from geo_equity_advisor.observability.tracing import get_tracer


def create_production_runner(settings: AppSettings | None = None) -> Runner:
    """Create a production ADK Runner wired with persistent DB sessions and Memory Bank."""
    cfg = settings or load_settings()
    adk_app = build_app(cfg)
    session_service = create_adk_session_service(cfg)
    memory_service = create_adk_memory_service(cfg)

    return Runner(
        app=adk_app,
        session_service=session_service,
        memory_service=memory_service,
    )


async def run_single_turn(
    user_message: str,
    *,
    user_id: str = "default_demo_investor",
    session_id: str = "demo-session-001",
    auto_confirm_hitl: bool | None = None,
    settings: AppSettings | None = None,
) -> dict[str, Any]:
    """Execute one conversational turn with tracing, persistent state, and HITL support.

    If the agent pauses on an `adk_request_confirmation` event (simulated trade order):
    - When `auto_confirm_hitl` is `None`, returns `status="awaiting_human_confirmation"`
      with the pending confirmation payload so the caller/UI can collect human sign-off.
    - When `auto_confirm_hitl` is `True` or `False`, resumes the paused session with
      the explicit confirmation decision.
    """
    cfg = settings or load_settings()
    runner = create_production_runner(cfg)
    logger = get_logger("geo_equity_advisor.runner")
    tracer = get_tracer("geo_equity_advisor.runner")

    existing = await runner.session_service.get_session(
        app_name=cfg.app_name,
        user_id=user_id,
        session_id=session_id,
    )
    if existing is None:
        await runner.session_service.create_session(
            app_name=cfg.app_name,
            user_id=user_id,
            session_id=session_id,
        )

    final_texts: list[str] = []
    pending_confirmations: list[dict[str, Any]] = []

    with tracer.start_as_current_span(
        "equity_advisor.runner.turn",
        attributes={"session.id": session_id, "user.id": user_id},
    ):
        message = types.Content(
            role="user",
            parts=[types.Part(text=user_message)],
        )
        async for event in runner.run_async(
            user_id=user_id,
            session_id=session_id,
            new_message=message,
        ):
            content = getattr(event, "content", None)
            parts = getattr(content, "parts", None) if content else None
            if not parts:
                continue
            for part in parts:
                fn_call = getattr(part, "function_call", None)
                if fn_call and getattr(fn_call, "name", "") == "adk_request_confirmation":
                    pending_confirmations.append(
                        {
                            "confirmation_call_id": getattr(fn_call, "id", ""),
                            "args": dict(getattr(fn_call, "args", {}) or {}),
                        }
                    )
                if getattr(part, "text", None) and event.is_final_response():
                    final_texts.append(part.text)

        if pending_confirmations and auto_confirm_hitl is not None:
            for pending in pending_confirmations:
                logger.info(
                    "hitl_confirmation_decision_submitted",
                    session_id=session_id,
                    confirmed=auto_confirm_hitl,
                )
                resume_msg = types.Content(
                    role="user",
                    parts=[
                        types.Part(
                            function_response=types.FunctionResponse(
                                id=pending["confirmation_call_id"],
                                name="adk_request_confirmation",
                                response={"confirmed": bool(auto_confirm_hitl)},
                            )
                        )
                    ],
                )
                async for event in runner.run_async(
                    user_id=user_id,
                    session_id=session_id,
                    new_message=resume_msg,
                ):
                    content = getattr(event, "content", None)
                    parts = getattr(content, "parts", None) if content else None
                    if parts:
                        for part in parts:
                            if getattr(part, "text", None) and event.is_final_response():
                                final_texts.append(part.text)

    # Allow background memory tasks to flush cleanly on single-turn CLI exits.
    await get_async_memory_consolidator().flush()

    return {
        "session_id": session_id,
        "status": (
            "awaiting_human_confirmation"
            if pending_confirmations and auto_confirm_hitl is None
            else "completed"
        ),
        "pending_confirmations": pending_confirmations,
        "response_text": "\n".join(final_texts).strip(),
    }


def main() -> None:
    """Simple CLI entry point for local testing without deploying to production."""
    import argparse
    import json

    parser = argparse.ArgumentParser(
        description="Geo-Equity Timing Advisor — Local Development Runner (Synthetic Data)"
    )
    parser.add_argument(
        "prompt",
        help="Question to ask the agent (e.g., 'Should I buy or sell SOLX right now?')",
    )
    parser.add_argument("--session-id", default="local-dev-session-001")
    parser.add_argument("--user-id", default="default_demo_investor")
    args = parser.parse_args()

    result = asyncio.run(
        run_single_turn(
            args.prompt,
            user_id=args.user_id,
            session_id=args.session_id,
        )
    )
    # Output clean structured JSON to stdout.
    import sys

    sys.stdout.write(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
