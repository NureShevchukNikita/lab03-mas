# Паспорт мультиагентної системи (MAS-CARD)

## 1. Ідентифікація
- **Назва:** `planning-poker` (Planning Poker MAS)
- **Версія та дата:** `1.0.0` від `23.12.2026`
- **Автор:** Шевчук Нікіта Вікторович, група ПЗПІ-23-1, ХНУРЕ (кафедра ПІ; GitHub: `NureShevchukNikita`)
- **Ліцензія:** Навчальний проєкт на базі Google ADK (Apache-2.0)
- **Репозиторій GitHub:** https://github.com/NureShevchukNikita/lab03-mas (гілка `main`, коміт `893a2ae`, 57 файлів)
- **Посилання на архів:** https://drive.google.com/file/d/1Lj3c3A32l8Fy_gBt-trNX0EvEvwkNdki/view?usp=sharing

## 2. Призначення
- **Задача:** Багаторольове оцінювання трудомісткості інженерних задач у сторі-поінтах за шкалою Фібоначчі (`1, 2, 3, 5, 8, 13, 21`) з ідентифікацією ризиків і заземленням відповідей на локальну базу знань із ЛР 2.
- **Зв’язок із варіантом / КР:** Варіант № 17 («Planning Poker») із переліку завдань ЛР 3; інтеграція RAG-бази знань ЛР 2 (48 чанків Obsidian).
- **Вхід і результат:**
  - *Вхід:* текстовий опис інженерної задачі (через `run_cli.py` або ADK Playground).
  - *Результат:* структурований Markdown-звіт зі спільною оцінкою SP, статусом консенсусу, ризиками, коментарями модератора та перевірюваними wiki-посиланнями `[[Note#Heading]]`.
- **Межі:** Система не генерує код реалізації, не змінює вміст Obsidian-нотаток і не має інструментів із побічними ефектами (лише read-only `search_knowledge`). При відсутності консенсусу після 3 раундів рішення передається команді.
- **Чому кілька агентів:**
  - Задача природно поділяється на незалежні професійні ролі (`Dev`, `QA`, `Security`) із різними критеріями оцінювання.
  - Потрібен окремий RAG-дослідник (`kb_researcher`), оскільки в Google ADK 2.x неможливо поєднувати `output_schema` з викликом інструментів в одному агенті.
  - Необхідна незалежна фасилітація та детермінований контроль (`moderator` + `fib_check` + `round_gate`).

## 3. Агенти і вузли
| Вузол | Тип | Контракт / інструмент | Ключ стану / маршрут |
| :--- | :--- | :--- | :--- |
| `intake` | Функція | Валідація `types.Content` | `request`, `rounds`, `feedback`, `fib_issues`; маршрути `ok` / `reject` |
| `reject` | Функція | Відмова без виклику LLM | Повідомлення користувачу |
| `kb_researcher` | LLM + tool | `tools=[search_knowledge]` (без `output_schema`) | `kb_context` (1 раз у раунді 1) |
| `dev_estimator` | LLM | `output_schema=EstimatorOutput` | `dev_estimate` (Backend/AI Dev) |
| `qa_estimator` | LLM | `output_schema=EstimatorOutput` | `qa_estimate` (QA/Eval Eng.) |
| `security_estimator` | LLM | `output_schema=EstimatorOutput` | `security_estimate` (Security) |
| `estimates_join` | `JoinNode` | Очікує завершення 3 паралельних гілок | Словник результатів `trio` |
| `fib_check` | Функція | Перевірка `FIBONACCI_SCALE = (1, 2, 3, 5, 8, 13, 21)` | `fib_issues`; маршрути `ok` / `fix` |
| `moderator` | LLM | `output_schema=ModeratorVerdict` | `verdict` (`CONSENSUS` / `NEXT_ROUND`) |
| `round_gate` | Функція | Перевірка розкиду (≤ 1 кроку) та `MAX_ROUNDS = 3` | `rounds`, `feedback`, `round_summary`, `stop_reason`; маршрути `next_round` / `publish` |
| `publish` | Функція | Детермінований рендер Markdown | `report` |

## 4. Граф і ліміти
- **Шаблони МАС:** послідовний конвеєр (`intake → kb_researcher`), паралельне розгалуження й збирання fan-out/fan-in (3 естіматори → `estimates_join`), генератор/критик (естіматори та `moderator`), обмежений цикл зворотного зв’язку без повторного виклику `kb_researcher`, детермінована маршрутизація `Event(route=...)`.
- **Ліміти:** `MAX_ROUNDS = 3`; `max_concurrency = 2`.
- **Схема переходів (`edges` у `app/agent.py`):**
  ```text
  START -> intake
  intake --[ok]--> kb_researcher
  intake --[reject]--> reject
  kb_researcher --> (dev_estimator, qa_estimator, security_estimator)  # max_concurrency=2
  (dev_estimator, qa_estimator, security_estimator) --> estimates_join
  estimates_join --> fib_check
  fib_check --[ok]--> moderator
  fib_check --[fix]--> (dev_estimator, qa_estimator, security_estimator)
  moderator --> round_gate
  round_gate --[next_round]--> (dev_estimator, qa_estimator, security_estimator)
  round_gate --[publish]--> publish
  ```

## 5. Середовище
- **Фреймворк:** Google ADK 2.x (`Workflow`, `JoinNode`, `InMemoryRunner`)
- **ОС і Python:** WSL 2 (Ubuntu), Python 3.12, менеджер пакетів `uv`
- **Модель:** `gemini-3.5-flash-lite` із `HttpRetryOptions(attempts=6, initial_delay=2.0, max_delay=30.0, exp_base=2.0, jitter=1.0, http_status_codes=[408, 429, 500, 502, 503, 504])`
- **Запуск:** `agents-cli playground` або `uv run python run_cli.py "<запит>"`
- **Тести:** `uv run pytest -v tests/unit`
- **Змінна оточення:** `GEMINI_API_KEY` (значення не публікується)

## 6. Результати
- **Модульні тести (`ScriptedLlm`, без API):** `11 passed in 1.36s` (`tests/unit/`).
- **Порівняльний експеримент (5 задач × 2 режими = 10/10 прогонів):**

| Метрика | `team` (MAS) | `solo` (1 виклик) | Порівняння |
| :--- | :---: | :---: | :---: |
| Середня кількість раундів | 1,4 | 1,0 | +0,4 (цикл спрацював на `t2`, `t3`) |
| Валідність шкали Фібоначчі | 5 / 5 (100 %) | 5 / 5 (100 %) | Однакова |
| Середня кількість ризиків (унік.) | 8,4 (8,4) | 7,4 (7,4) | +13,5 % (на `t1–t3`: +26,3 %) |
| Заземлені посилання на БЗ ЛР 2 | 28 / 28 (100 %) | 0 / 0 | 0 галюцинацій; на `t5` (поза БЗ) — 0/0 |
| Середня кількість LLM-викликів | 7,6 (Σ = 38) | 1,0 (Σ = 5) | 7,60× дорожче |
| Середня кількість токенів | 14 126,0 (Σ = 70 630) | 975,8 (Σ = 4 879) | 14,48× дорожче |
| Середній час виконання, с | 27,17 (Σ = 135,87) | 6,23 (Σ = 31,13) | 4,36× повільніше |
| Сліпа ручна оцінка (0–2) | 10 / 10 (сер. 2,0) | 10 / 10 (сер. 2,0) | Обидва без критичних помилок |

## 7. Обмеження і ризики
1. У двораундових задачах (`t2_hybrid_rrf`, `t3_eval_bench`) споживання токенів зростає у 24–25× проти `solo`.
2. Можливі тимчасові помилки API `503 UNAVAILABLE` (компенсовано `HttpRetryOptions(attempts=6)` і `max_concurrency=2`).
3. У CLI-запуску `runs/20261223_140951` агент `security_estimator` одноразово опустив `[[ ]]` у полі `kb_refs`.
4. В інтерактивному ADK Playground траплялося нетипове скорочення `«(IDOR/БФЗ)»`.
5. Обов’язкова перевірка відсутності `.env`, `.venv/`, `runs/`, `app/.adk/` та API-ключів перед кожним комітом (виконано через `git ls-files` + regex-перевірку `git diff --cached`).

## 8. Журнал змін
- **1.0.0 (23.12.2026)** — перша версія: граф `Workflow`, інтеграція БЗ ЛР 2, 11 модульних тестів, живі CLI-запуски, експеримент 5×2, сліпа ручна оцінка (10/10 для обох режимів) та публікація у GitHub (коміт `893a2ae`, 57 файлів).