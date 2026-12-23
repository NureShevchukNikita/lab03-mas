"""Тести оркестрації графа Planning Poker на підмінній моделі без мережі."""

import asyncio

from app.agent import build_workflow
from app.nodes import MAX_ROUNDS
from run_cli import run_once
from tests.fixtures import (
    CONSENSUS_5,
    DEV_2,
    DEV_5,
    DEV_BAD_4,
    KB_FRAGMENT,
    KB_SUMMARY,
    KB_TOOL_CALL,
    NEXT_ROUND,
    QA_5,
    SEC_13,
    SEC_8,
    TASK,
)
from tests.scripted import ScriptedLlm

M_KB = "knowledge base researcher"
M_DEV = "backend AI developer estimator"
M_QA = "QA evaluation estimator"
M_SEC = "application security estimator"
M_MOD = "Planning Poker moderator"


def run(script, request=TASK):
    queries: list[tuple[str, str]] = []

    def fake_search(query: str, tag: str = "") -> str:
        queries.append((query, tag))
        return KB_FRAGMENT

    model = ScriptedLlm(model="scripted", script=script)
    result = asyncio.run(run_once(build_workflow(model, search_fn=fake_search), request))
    return result, model, queries


def test_consensus_first_round():
    result, model, queries = run({
        M_KB: [KB_TOOL_CALL, KB_SUMMARY],
        M_DEV: [DEV_5],
        M_QA: [QA_5],
        M_SEC: [SEC_8],
        M_MOD: [CONSENSUS_5],
    })
    state = result["state"]
    assert state["stop_reason"] == "consensus" and state["rounds"] == 1
    assert len(queries) == 1 and queries[0][1] == "оцінювання"
    assert "**5 SP**" in state["report"]
    assert model.calls.count(M_KB) == 2
    assert model.calls.count(M_MOD) == 1


def test_next_round_then_consensus():
    result, model, queries = run({
        M_KB: [KB_TOOL_CALL, KB_SUMMARY],
        M_DEV: [DEV_2, DEV_5],
        M_QA: [QA_5, QA_5],
        M_SEC: [SEC_13, SEC_8],
        M_MOD: [NEXT_ROUND, CONSENSUS_5],
    })
    state = result["state"]
    assert state["stop_reason"] == "consensus" and state["rounds"] == 2
    assert len(queries) == 1  # KB search is NOT repeated on round 2
    assert model.calls.count(M_DEV) == 2
    assert model.calls.count(M_MOD) == 2


def test_loop_is_bounded():
    result, model, _ = run({
        M_KB: [KB_TOOL_CALL, KB_SUMMARY],
        M_DEV: [DEV_5],
        M_QA: [QA_5],
        M_SEC: [SEC_8],
        M_MOD: [NEXT_ROUND],
    })
    state = result["state"]
    assert state["stop_reason"] == "max_rounds"
    assert state["rounds"] == MAX_ROUNDS
    assert model.calls.count(M_MOD) == MAX_ROUNDS
    assert model.calls.count(M_KB) == 2


def test_invalid_fibonacci_returns_without_moderator():
    result, model, _ = run({
        M_KB: [KB_TOOL_CALL, KB_SUMMARY],
        M_DEV: [DEV_BAD_4, DEV_5],
        M_QA: [QA_5],
        M_SEC: [SEC_8],
        M_MOD: [CONSENSUS_5],
    })
    state = result["state"]
    assert state["rounds"] == 2 and state["stop_reason"] == "consensus"
    assert model.calls.count(M_DEV) == 2
    assert model.calls.count(M_MOD) == 1  # moderator skipped on invalid round 1


def test_premature_consensus_blocked_by_gate():
    result, model, _ = run({
        M_KB: [KB_TOOL_CALL, KB_SUMMARY],
        M_DEV: [DEV_2, DEV_5],
        M_QA: [QA_5, QA_5],
        M_SEC: [SEC_13, SEC_8],
        M_MOD: [CONSENSUS_5, CONSENSUS_5],
    })
    state = result["state"]
    assert state["rounds"] == 2 and state["stop_reason"] == "consensus"
    assert model.calls.count(M_MOD) == 2


def test_short_request_rejected_without_llm():
    result, model, queries = run({}, request="кнопка")
    assert model.calls == []
    assert queries == []
    assert any("Запит відхилено" in r["text"] for r in result["trace"])
