"""Запуск Planning Poker із термінала зі збереженням звіту та трасування.

uv run python run_cli.py "опис задачі" [--mode team|solo]
"""

import argparse
import asyncio
import json
import time
from collections import defaultdict
from pathlib import Path

from dotenv import load_dotenv
from google.adk import Workflow
from google.adk.runners import InMemoryRunner
from google.genai import types

load_dotenv()

APP_NAME = "planning_poker"


async def run_once(agent, request: str) -> dict:
    runner = InMemoryRunner(agent=agent, app_name=APP_NAME)
    session = await runner.session_service.create_session(app_name=APP_NAME, user_id="student")
    trace, calls, tokens = [], defaultdict(int), defaultdict(int)
    started = time.perf_counter()
    message = types.Content(role="user", parts=[types.Part(text=request)])

    async for event in runner.run_async(
        user_id="student", session_id=session.id, new_message=message
    ):
        text = ""
        if event.content and event.content.parts:
            text = "".join(p.text or "" for p in event.content.parts)
        route = event.actions.route if event.actions else None
        from_model = text and event.author != "user" and not (
            isinstance(agent, Workflow) and event.author == agent.name
        )
        if event.usage_metadata or from_model:
            calls[event.author] += 1
        if event.usage_metadata:
            tokens[event.author] += event.usage_metadata.total_token_count or 0
        node = (event.node_info.path or "") if getattr(event, "node_info", None) else ""
        trace.append({
            "t": round(time.perf_counter() - started, 2),
            "author": event.author,
            "node": node.split("/")[-1],
            "route": route,
            "text": text[:300],
        })

    session = await runner.session_service.get_session(
        app_name=APP_NAME, user_id="student", session_id=session.id
    )
    return {
        "state": dict(session.state),
        "trace": trace,
        "llm_calls": dict(calls),
        "tokens": dict(tokens),
        "seconds": round(time.perf_counter() - started, 2),
    }


def main() -> None:
    from google.adk.models import Gemini
    from app.agent import MODEL, build_workflow
    from app.baseline import build_solo_agent
    from app.nodes import render_report

    parser = argparse.ArgumentParser()
    parser.add_argument("request")
    parser.add_argument("--mode", choices=["team", "solo"], default="team")
    args = parser.parse_args()

    model = Gemini(model=MODEL, retry_options=types.HttpRetryOptions(attempts=6, initial_delay=2.0, max_delay=30.0, exp_base=2.0, jitter=1.0, http_status_codes=[408, 429, 500, 502, 503, 504]))
    agent = {"team": build_workflow, "solo": build_solo_agent}[args.mode](model)
    result = asyncio.run(run_once(agent, args.request))

    state = result["state"]
    if args.mode == "solo" and isinstance(state.get("solo"), dict):
        state = {
            **state["solo"],
            "request": args.request,
            "kb_context": "Не використовується (режим solo: один агент без бази знань).",
            "rounds": 1,
            "stop_reason": "single call",
        }
    report = state.get("report") or render_report(state)
    print(report)
    print(
        f"\n[{args.mode}] LLM calls: {result['llm_calls']}, "
        f"tokens: {sum(result['tokens'].values())}, time: {result['seconds']} s"
    )

    out = Path("runs") / time.strftime("%Y%m%d_%H%M%S")
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{args.mode}_report.md").write_text(report, encoding="utf-8")
    (out / f"{args.mode}_trace.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf-8"
    )
    print(f"saved: {out}")


if __name__ == "__main__":
    main()
