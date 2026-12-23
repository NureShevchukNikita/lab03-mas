"""Порівняльний експеримент team (Planning Poker MAS) vs solo на 5 задачах."""

import argparse
import asyncio
import json
import re
import time
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

from google.adk.models import Gemini
from google.genai import types

from app.agent import MODEL, build_workflow
from app.baseline import build_solo_agent
from app.nodes import _as_dict, _valid_points, collect_estimates, fib_spread_steps
from app.schemas import FIBONACCI_SCALE
from run_cli import run_once

REQUESTS_PATH = Path("eval/requests.json")
OUT_DIR = Path("eval/results")


def _make_model() -> Gemini:
    return Gemini(
        model=MODEL,
        retry_options=types.HttpRetryOptions(
            attempts=6,
            initial_delay=2.0,
            max_delay=30.0,
            exp_base=2.0,
            jitter=1.0,
            http_status_codes=[408, 429, 500, 502, 503, 504],
        ),
    )


def _norm_ref(ref: str) -> str:
    s = ref.strip()
    if s.startswith("[[") and s.endswith("]]"):
        s = s[2:-2]
    return s.split("|", 1)[0].strip()


def _metrics(task: dict, mode: str, result: dict) -> dict:
    raw_state = result["state"]
    if mode == "solo":
        solo = _as_dict(raw_state.get("solo"))
        state = {**solo, "request": task["request"], "kb_context": "", "rounds": 1, "stop_reason": "single call"}
    else:
        state = raw_state

    estimates = collect_estimates(state)
    verdict = _as_dict(state.get("verdict"))
    pts = _valid_points(estimates)
    final_pts = verdict.get("final_points")
    all_pts = [estimates[k].get("points") for k in ("dev_estimate", "qa_estimate", "security_estimate")] + [final_pts]
    all_valid_fib = all(isinstance(p, int) and not isinstance(p, bool) and p in FIBONACCI_SCALE for p in all_pts)

    risks = [str(r).strip() for est in estimates.values() for r in (est.get("risks") or []) if str(r).strip()]
    kb_context = str(state.get("kb_context") or "")
    ctx_links = {_norm_ref(m) for m in re.findall(r"\[\[([^\]]+)\]\]", kb_context)}
    kb_refs = [str(r).strip() for est in estimates.values() for r in (est.get("kb_refs") or []) if str(r).strip()]
    grounded = sum(1 for r in kb_refs if _norm_ref(r) in ctx_links)
    bracketed = sum(1 for r in kb_refs if r.startswith("[[") and r.endswith("]]"))

    return {
        "id": task["id"],
        "label": task["label"],
        "in_kb": task["in_kb"],
        "mode": mode,
        "rounds": state.get("rounds", 0),
        "stop_reason": state.get("stop_reason", "?"),
        "decision": verdict.get("decision", "?"),
        "dev_points": estimates["dev_estimate"].get("points"),
        "qa_points": estimates["qa_estimate"].get("points"),
        "security_points": estimates["security_estimate"].get("points"),
        "final_points": final_pts,
        "all_valid_fib": all_valid_fib,
        "spread_steps": fib_spread_steps(pts),
        "total_risks": len(risks),
        "unique_risks": len({r.lower() for r in risks}),
        "kb_context_links": len(ctx_links),
        "kb_refs_total": len(kb_refs),
        "kb_refs_grounded": grounded,
        "kb_refs_hallucinated": len(kb_refs) - grounded,
        "kb_refs_bracketed": bracketed,
        "llm_calls": result["llm_calls"],
        "llm_calls_total": sum(result["llm_calls"].values()),
        "tokens_by_agent": result["tokens"],
        "tokens_total": sum(result["tokens"].values()),
        "seconds": result["seconds"],
        "error": None,
    }


def _avg(rows: list[dict], key: str) -> float:
    vals = [r[key] for r in rows if isinstance(r.get(key), (int, float))]
    return round(sum(vals) / len(vals), 2) if vals else 0.0


def _build_summary_md(rows: list[dict]) -> str:
    lines = [
        "# Порівняння team (Planning Poker MAS) vs solo",
        "",
        "| Задача | Режим | В БЗ | Раунди | Dev/QA/Sec → Final | Розкид | Ризики (унік.) | Посилання (заземл./усього, дужки) | LLM-виклики | Токени | Час (с) |",
        "| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    for r in rows:
        if r.get("error"):
            lines.append(f"| {r['id']} | {r['mode']} | {'так' if r['in_kb'] else 'ні'} | — | ERROR: {r['error'][:60]} | — | — | — | — | — | — |")
            continue
        pts = f"{r['dev_points']}/{r['qa_points']}/{r['security_points']} → **{r['final_points']}**"
        refs = f"{r['kb_refs_grounded']}/{r['kb_refs_total']} ([[ ]]: {r['kb_refs_bracketed']})"
        lines.append(
            f"| {r['id']} | {r['mode']} | {'так' if r['in_kb'] else 'ні'} | {r['rounds']} ({r['stop_reason']}) | "
            f"{pts} | {r['spread_steps']} | {r['total_risks']} ({r['unique_risks']}) | {refs} | "
            f"{r['llm_calls_total']} | {r['tokens_total']} | {r['seconds']} |"
        )
    lines += [
        "",
        "## Агреговані показники (успішні прогони)",
        "",
        "| Режим | Прогонів | Сер. раундів | Валід. Фібоначчі | Сер. ризиків (унік.) | Заземл. посилань | Галюцинованих посилань | Сер. LLM-викликів | Сер. токенів | Сер. час (с) |",
        "| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    for mode in ("team", "solo"):
        ok = [r for r in rows if r["mode"] == mode and not r.get("error")]
        if not ok:
            continue
        valid_fib = sum(1 for r in ok if r["all_valid_fib"])
        lines.append(
            f"| {mode} | {len(ok)} | {_avg(ok, 'rounds')} | {valid_fib}/{len(ok)} | "
            f"{_avg(ok, 'total_risks')} ({_avg(ok, 'unique_risks')}) | "
            f"{sum(r['kb_refs_grounded'] for r in ok)}/{sum(r['kb_refs_total'] for r in ok)} | "
            f"{sum(r['kb_refs_hallucinated'] for r in ok)} | {_avg(ok, 'llm_calls_total')} | "
            f"{_avg(ok, 'tokens_total')} | {_avg(ok, 'seconds')} |"
        )
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--pause", type=float, default=4.0)
    args = parser.parse_args()

    tasks = json.loads(REQUESTS_PATH.read_text(encoding="utf-8"))
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rows: list[dict] = []

    for task in tasks:
        for mode in ("team", "solo"):
            out_file = OUT_DIR / f"{task['id']}_{mode}.json"
            if out_file.exists() and not args.force:
                cached = json.loads(out_file.read_text(encoding="utf-8"))
                if not cached.get("metrics", {}).get("error"):
                    print(f"[skip] {task['id']} ({mode}) — вже збережено")
                    rows.append(cached["metrics"])
                    continue

            print(f"[run ] {task['id']} ({mode})...", flush=True)
            try:
                model = _make_model()
                agent = build_workflow(model) if mode == "team" else build_solo_agent(model)
                result = asyncio.run(run_once(agent, task["request"]))
                m = _metrics(task, mode, result)
                payload = {"task": task, "mode": mode, "metrics": m, "result": result}
                print(
                    f"       done: {m['dev_points']}/{m['qa_points']}/{m['security_points']} -> {m['final_points']} SP | "
                    f"rounds={m['rounds']} ({m['stop_reason']}) | risks={m['unique_risks']} | "
                    f"refs={m['kb_refs_grounded']}/{m['kb_refs_total']} ([[ ]]:{m['kb_refs_bracketed']}) | "
                    f"calls={m['llm_calls_total']} | tokens={m['tokens_total']} | {m['seconds']}s",
                    flush=True,
                )
            except Exception as exc:
                m = {"id": task["id"], "label": task["label"], "in_kb": task["in_kb"], "mode": mode, "error": f"{type(exc).__name__}: {exc}"}
                payload = {"task": task, "mode": mode, "metrics": m}
                print(f"       ERROR: {m['error']}", flush=True)

            out_file.write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
            rows.append(m)
            if args.pause > 0:
                time.sleep(args.pause)

    summary_md = _build_summary_md(rows)
    (OUT_DIR / "summary.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT_DIR / "summary.md").write_text(summary_md, encoding="utf-8")
    print("\n" + summary_md)


if __name__ == "__main__":
    main()
