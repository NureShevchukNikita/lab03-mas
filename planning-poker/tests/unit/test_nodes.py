"""Модульні тести детермінованих функцій Planning Poker."""

from app.nodes import _median_fib, fib_spread_steps, fibonacci_issues, render_report
from tests.fixtures import CONSENSUS_5, DEV_5, DEV_BAD_4, QA_5, SEC_8, TASK


def test_fibonacci_issues_accepts_valid_estimates():
    assert fibonacci_issues({"dev_estimate": DEV_5, "qa_estimate": QA_5, "security_estimate": SEC_8}) == []


def test_fibonacci_issues_rejects_non_fibonacci_and_empty_rationale():
    bad_qa = {**QA_5, "rationale": "   ", "risks": []}
    issues = fibonacci_issues({"dev_estimate": DEV_BAD_4, "qa_estimate": bad_qa, "security_estimate": SEC_8})
    assert any("не входить до ряду Фібоначчі" in i for i in issues)
    assert any("порожнє обґрунтування" in i for i in issues)
    assert any("1-4 ризики" in i for i in issues)


def test_fib_spread_steps_and_median():
    assert fib_spread_steps([5, 5, 8]) == 1
    assert fib_spread_steps([2, 5, 13]) == 4
    assert fib_spread_steps([4, 5, 8]) is None
    assert _median_fib([2, 5, 13]) == 5
    assert _median_fib([5, 8, 8]) == 8


def test_render_report_contains_all_sections():
    report = render_report({
        "request": TASK,
        "kb_context": "[[Метрики пошуку hit@k і MRR#MRR]]",
        "dev_estimate": DEV_5,
        "qa_estimate": QA_5,
        "security_estimate": SEC_8,
        "verdict": CONSENSUS_5,
        "rounds": 1,
        "stop_reason": "consensus",
        "fib_issues": [],
    })
    assert "## Контекст із бази знань (ЛР 2)" in report
    assert "## Оцінки експертів" in report
    assert "## Ключові ризики" in report
    assert "**5 SP**" in report
