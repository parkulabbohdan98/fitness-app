# Як працює Workout Tracker

Застосунок дивиться відео вправи (знято збоку), рахує повторення, знаходить помилки техніки, просить
ШІ-тренера перевірити ці помилки за кадрами й пояснити їх людині, ставить кілька запитань і складає
план наступного тренування. Наступне відео порівнюється з попереднім — це **цикл**, а не разовий аналіз.

Вебчастина (живий режим, WebSocket) — [docs/architecture.md](docs/architecture.md),
формати даних — [docs/team/contract.md](docs/team/contract.md), запуск і деплой — [README.md](README.md).

## 1. Схема

```mermaid
flowchart LR
    V["1. Відео<br/>завантаження або живий підхід"] --> A
    subgraph A["2. Алгоритм (без ШІ, core/)"]
        MP["MediaPipe:<br/>33 точки тіла"] --> ANG["кути + згладжування"]
        ANG --> REPS["повторення<br/>(вниз / низ / вгору)"]
        REPS --> RULES["правила з порогами<br/>→ помилки + впевненість"]
        RULES --> KF["ключові кадри<br/>(обличчя розмите)"]
    end
    A -- "JSON + кадри" --> C["3. LLM-критик<br/>суддя · опис · поради · запитання"]
    C --> H["людина відповідає<br/>(human-in-the-loop)"]
    H --> P["4. План<br/>фокуси · вправи · навантаження · зйомка"]
    P -- "наступне відео з plan_id" --> V
    ML["ML-аналізатор<br/>(пізніше)"] -.-> A
```

Нейромережа в алгоритмі одна — **MediaPipe** (знаходить точки тіла). Помилки шукає наш алгоритм:
кути між точками й пороги. LLM (Gemini) лише перевіряє ці помилки за кадрами й пише текст.

## 2. Кроки й де вони в коді

**1. Відео.** Фронт: `frontend/src/pages/UploadPage.tsx` або `features/live/LivePage.tsx`;
`frontend/src/api/client.ts` → `createAnalysis()` шле файл, вправу, `user_id` (`src/user.ts`) і `plan_id`.
Бекенд: `backend/app/routes/analyses.py` (`POST /api/analyses`) зберігає файл, створює рядок
`analyses` (це «сесія») і ставить аналіз у чергу `backend/app/worker.py` (один потік на все важке).

**2. Алгоритм (`core/`).**
| Що | Де |
|---|---|
| Інтерфейс аналізатора | `core/analyzer.py`: `Analyzer`, `RuleBasedAnalyzer`, `get_analyzer` |
| Увесь аналіз | `core/analysis.py`: `analyze()`; чиста частина `build_result()` |
| Точки, кути | `core/pose_estimator.py`, `core/geometry.py` |
| Повторення | `core/reps.py`: `find_reps()` |
| Правила вправи | `core/exercises/squats.py`, `pushups.py` (пороги вгорі файлу, `RULES`) |
| Впевненість | `core/rep_scoring.py`: `mistake_confidence` |
| Ключові кадри | `core/keyframes.py` (`blur_face` розмиває обличчя) |
Воркер розкладає результат у таблиці `reps` і `detected_errors` (`backend/app/persistence.py`).

**3. LLM-критик.** `core/llm.py` (`LLMClient`, `GeminiClient`, `generate_validated` — Pydantic-схема +
повтор при невалідній відповіді), `core/critic.py`, промпти `prompts/critic_*.md`, задача
`backend/app/jobs.py` (`run_critique`), API `backend/app/routes/critique.py`, фронт
`frontend/src/features/coach/CoachPanel.tsx`. Один запит з кадрами: 0) суддя — `confirmed` /
`rejected` / `uncertain` для кожної помилки (таблиця `judge_verdicts`); 1) опис; 2) поради;
3) запитання. Без ключа чи при збої — рев'ю з порад правил (`source: "rules"`).

**4. План.** `core/progress.py` (порівняння з попередньою сесією, без ШІ), `core/planner.py`
(+ план без ШІ й бібліотека вправ `DRILLS`), промпти `prompts/plan_*.md`, задача `run_plan`,
API `backend/app/routes/plans.py`, історія з прогресом — `GET /api/users/{id}/history`.
У план ідуть лише помилки, які суддя не відхилив. «Записати наступне тренування» → наступне відео
приходить з `plan_id` → прогрес рахується відносно сесії, з якої план зроблено.

## 3. Дані на кожному кроці (скорочено)

```json
// після алгоритму: analyses.result
{"rep_count": 7, "reps": [{"index": 3, "mistakes": [{"code": "shallow_depth", "value": 29.4, "limit": 15,
  "excess": 14.4, "worst_s": 7.87, "frame": 118, "confidence": 0.9}]}],
 "metrics": {"rep_duration_mean_s": 2.1, "tracking_confidence": 1.0},
 "keyframes": [{"file": "keyframes/kf_04.jpg", "rep": 3, "codes": ["shallow_depth"]}]}
// після критика: feedback.content
{"verdicts": [{"error_id": "r3:shallow_depth", "verdict": "confirmed", "reason": "На зображенні 4 стегна вище паралелі."}],
 "summary": "…", "mistakes": [{"code": "shallow_depth", "text": "…"}], "advice": ["…"], "questions": ["…", "…"]}
// відповіді: user_answers
[{"question": "Чи тягнуло литки?", "answer": "Так"}]
// план: plans.content
{"focus": [{"title": "Глибина", "cue": "Стегна паралельно підлозі", "code": "shallow_depth"}],
 "drills": [{"name": "Мобільність гомілковостопу", "dosage": "2 × 30 с", "why": "…"}],
 "load": {"weight": "без ваги", "sets": 3, "reps": 5, "note": "…"}, "filming": ["…"],
 "progress": {"fixed": [], "remaining": [{"code": "shallow_depth", "before": 15, "after": 9, "trend": "improved"}], "new": []}}
```

## 4. Як додати вправу

1. Скопіюй `core/exercises/squats.py` → `core/exercises/<нова>.py`, залиш ті самі імена (`REP_ANGLE`,
   `KEY_POINTS`, `SERIES_NAMES`, `RULES`, `RULE_UNITS`, `RULE_RELIABILITY`, `MISTAKE_WEIGHTS`,
   `MISTAKE_NAMES/TIPS/CUES/JOINTS`, `angle_series`, `summarize`, `detect_mistakes`, `analyze_reps`, …).
2. Опиши кути (`core/geometry.py`), метрики й правила.
3. Додай вправу в `EXERCISES` (`core/analysis.py`) і `EXERCISE_NAMES` (`frontend/src/api/types.ts`).
4. `python -m tools.generate_cues`; вправи для плану без ШІ — у `DRILLS` (`core/planner.py`).
5. `python -m pytest` (`tests/test_rules.py` перевірить метадані), за наявності розмітки —
   `python -m tools.evaluate <нова>`. Критик і план працюють без змін.

## 5. Пороги й промпти

- Пороги — константи вгорі `core/exercises/<вправа>.py`; після зміни `python -m tools.evaluate <вправа>`.
- `RULE_RELIABILITY` — наскільки вірити правилу; `MISTAKE_WEIGHTS` — коли знімати повторення наживо.
- Промпти — `prompts/*.md` (змінні `$input_json`, `$images`); перевірка — `python -m tools.try_critic`.
- Модель і провайдер — `.env` (`LLM_PROVIDER`, `LLM_MODEL`, `LLM_API_KEY`); новий провайдер — клас у `core/llm.py`.

## 6. Запуск і тести

Див. README. Коротко: `cp .env.example .env`, `docker compose up -d db`,
`alembic -c backend/alembic.ini upgrade head`, `uvicorn backend.app.main:app`, `cd frontend && npm run dev`.
Тести: `python -m pytest` (LLM — мок, БД — SQLite) і `cd frontend && npm test`.

## 7. Що зроблено, що спрощено, що далі

**Зроблено:** цикл «відео → алгоритм → ШІ-суддя й рев'ю → запитання → план → наступне відео з
порівнянням»; живий режим з голосом; присідання й віджимання; історія по користувачах.

**Спрощено:** користувач лише за іменем; перевірені на розмітці тільки глибина присідань і «руки вгорі»
у віджиманнях (решта — низька надійність, їх перевіряє суддя); безкоштовний Gemini (дані можуть
використовуватись Google — обличчя розмиваємо, людей на фоні — ні); лише зйомка збоку; одна черга задач.

**Далі:** калібрувати пороги за `judge_verdicts`; `MLAnalyzer` у `core/analyzer.py` на накопичених кадрах
і вердиктах; сильніша модель критика; авторизація; зйомка спереду; нові вправи.
