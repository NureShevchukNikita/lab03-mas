"""Готові відповіді агентів для тестів Planning Poker без викликів API."""

from google.genai import types

TASK = "Додати автоматичне оцінювання ретрівера hit@4 і MRR та калібрування порогу."

KB_TOOL_CALL = types.Part(
    function_call=types.FunctionCall(
        name="search_knowledge",
        args={"query": "hit@4 MRR калібрування порогу", "tag": "оцінювання"},
    )
)
KB_SUMMARY = "- Використовуємо hit@4, MRR і поріг 0.38 [[Метрики пошуку hit@k і MRR#MRR]]."
KB_FRAGMENT = '<fragment source="[[Метрики пошуку hit@k і MRR#MRR]]">MRR = середнє 1/r.</fragment>'

DEV_5 = {
    "role": "Backend/AI Developer",
    "points": 5,
    "confidence": 4,
    "rationale": "Потрібен скрипт оцінювання, збереження метрик і CLI.",
    "risks": ["Затримки API при прогонах"],
    "kb_refs": ["[[Метрики пошуку hit@k і MRR#MRR]]"],
}
DEV_2 = {**DEV_5, "points": 2}
DEV_BAD_4 = {**DEV_5, "points": 4}

QA_5 = {
    "role": "QA/Eval Engineer",
    "points": 5,
    "confidence": 4,
    "rationale": "Необхідний контрольний набір і офлайн-тести метрик.",
    "risks": ["Мало запитів поза базою знань"],
    "kb_refs": ["[[Метрики пошуку hit@k і MRR#MRR]]"],
}
SEC_8 = {
    "role": "Security Engineer",
    "points": 8,
    "confidence": 3,
    "rationale": "Треба виключити персональні дані з контрольного набору.",
    "risks": ["Витік даних у зовнішній API"],
    "kb_refs": [],
}
SEC_13 = {**SEC_8, "points": 13}

CONSENSUS_5 = {
    "decision": "CONSENSUS",
    "final_points": 5,
    "summary": "Оцінки узгоджені в межах одного кроку Фібоначчі (5 і 8).",
    "comments": [],
}
NEXT_ROUND = {
    "decision": "NEXT_ROUND",
    "final_points": None,
    "summary": "Великий розкид між оцінками.",
    "comments": ["Узгодьте обсяг робіт із безпеки та обсяг контрольного набору."],
}
