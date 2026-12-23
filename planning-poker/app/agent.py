"""Графовий робочий процес Planning Poker на Google ADK 2.x + KB із ЛР 2."""

import os
from functools import lru_cache

from google.adk import Workflow
from google.adk.apps import App
from google.adk.models import Gemini
from google.adk.models.base_llm import BaseLlm
from google.adk.workflow import JoinNode
from google.genai import types

from .agents import SearchFn, build_agents
from .nodes import fib_check, intake, publish, reject, round_gate

MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")


@lru_cache(maxsize=1)
def _kb():
    from .kb.tools import build_tools
    return build_tools()


def kb_search(query: str, tag: str = "") -> str:
    return _kb().search_knowledge(query, tag or None)


def build_workflow(model: BaseLlm | str, search_fn: SearchFn | None = None) -> Workflow:
    a = build_agents(model, search_fn=search_fn or kb_search)
    estimates_join = JoinNode(name="estimates_join")
    trio = (a["dev"], a["qa"], a["security"])

    return Workflow(
        name="planning_poker",
        max_concurrency=2,
        edges=[
            ("START", intake),
            (intake, {"ok": a["kb_researcher"], "reject": reject}),
            (a["kb_researcher"], trio),
            (a["dev"], estimates_join),
            (a["qa"], estimates_join),
            (a["security"], estimates_join),
            (estimates_join, fib_check),
            (fib_check, {"ok": a["moderator"], "fix": trio}),
            (a["moderator"], round_gate),
            (round_gate, {"next_round": trio, "publish": publish}),
        ],
    )


root_agent = build_workflow(
    Gemini(model=MODEL, retry_options=types.HttpRetryOptions(attempts=6, initial_delay=2.0, max_delay=30.0, exp_base=2.0, jitter=1.0, http_status_codes=[408, 429, 500, 502, 503, 504]))
)
app = App(root_agent=root_agent, name="app")
