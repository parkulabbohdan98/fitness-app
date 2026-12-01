# Як працює Workout Tracker

Застосунок дивиться відео вправи (знято збоку), рахує повторення, знаходить помилки техніки, просить
ШІ-тренера перевірити ці помилки за кадрами й пояснити їх людині, ставить кілька запитань і складає
план наступного тренування. Наступне відео порівнюється з попереднім — це **цикл**, а не разовий аналіз.

Два режими: **завантажене відео** і **живий підхід** з камери телефона з голосовими підказками
(після «Стоп» запис підходу проходить той самий цикл).

Формати даних — [docs/team/contract.md](docs/team/contract.md), запуск і деплой — [README.md](README.md),
хто що робить — [docs/team/work_plan.md](docs/team/work_plan.md).

## 1. Схема

### Цикл тренування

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

### Де що працює

```mermaid
flowchart LR
    subgraph Browser["Браузер (телефон)"]
        UI["React SPA<br/>frontend/"]
        MPJS["MediaPipe Tasks Vision<br/>PoseLandmarker (VIDEO)"]
        REC["MediaRecorder"]
        CAM(["Камера"])
        CAM --> MPJS
        CAM --> REC
        MPJS -- "33 точки" --> UI
    end

    subgraph Server["Сервер (Docker, Railway)"]
        API["FastAPI<br/>backend/app"]
        WORKER["Воркер<br/>1 потік"]
        ADAPTER["analysis_adapter"]
        CORE["core/<br/>analysis, live, critic, planner"]
        DB[("PostgreSQL")]
        FS[("STORAGE_DIR<br/>відео, кадри")]
    end
    LLM(["Gemini API"])

    UI -- "REST /api/*" --> API
    UI -- "WebSocket /ws/live" --> API
    REC -- "відео підходу (source=live)" --> API
    API --> DB
    API --> FS
    API -- "черга: аналіз, рев'ю, план" --> WORKER
    WORKER --> ADAPTER
    API -- "/ws/live" --> ADAPTER
    ADAPTER --> CORE
    CORE --> LLM
```

HTTPS дає Railway; на власному сервері — Caddy з `deploy/Caddyfile` (`docker compose --profile prod`).

| Частина | Де | Що робить |
|---|---|---|
| SPA | `frontend/` | Vite + React + TypeScript. Головна, завантаження, статус, огляд, живий режим, історія. |
| Клієнт API | `frontend/src/api/` | Типи за контрактом, REST-клієнт, моки (`VITE_USE_MOCKS=1`). |
| Екран огляду | `frontend/src/features/review/` | Графіки кутів, помилки з амплітудою, відео з перемоткою. |
| Тренер | `frontend/src/features/coach/` | Рев'ю ШІ, запитання, план, прогрес. |
| Живий режим | `frontend/src/features/live/` | Камера, MediaPipe, скелет на `<canvas>`, WebSocket, звук, запис. |
| API | `backend/app/routes/` | REST і WebSocket живого режиму. |
| Воркер | `backend/app/worker.py` | Одна черга на все важке: аналіз на CPU, запити до LLM. |
| Адаптер | `backend/app/analysis_adapter.py` | Єдине місце, що імпортує `core.analysis` / `core.live`; заглушки. |
| Аналіз | `core/` | Пози, кути, повторення, правила, критик, план (Python). |

## 2. Кроки й де вони в коді

**1. Відео.** Фронт: `frontend/src/pages/UploadPage.tsx` або `features/live/LivePage.tsx`;
`frontend/src/api/client.ts` → `createAnalysis()` шле файл, вправу, `user_id` (`src/user.ts`) і `plan_id`.
Бекенд: `backend/app/routes/analyses.py` (`POST /api/analyses`) перевіряє вхід — вправа, розширення
(`.mp4 .mov .webm .avi`), ≤ 100 МБ (413), ≤ 120 с (422) — зберігає файл у `STORAGE_DIR/<id>/`, створює
рядок `analyses` (це «сесія») і ставить аналіз у чергу `backend/app/worker.py`. Фронт опитує
`GET /api/analyses/{id}` раз на 2 с; відео віддається з `Range` (206), тож `<video>` перемотує на помилку.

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
`ValueError` з `analyze()` → `failed` з текстом помилки, інший збій → `failed` із загальним текстом.

**3. LLM-критик.** `core/llm.py` (`LLMClient`, `GeminiClient`, `generate_validated` — Pydantic-схема +
повтор при невалідній відповіді), `core/critic.py`, промпти `prompts/critic_*.md`, задача
`backend/app/jobs.py` (`run_critique`), API `backend/app/routes/critique.py`, фронт
`frontend/src/features/coach/CoachPanel.tsx`. Один запит з кадрами: 0) суддя — `confirmed` /
`rejected` / `uncertain` для кожної помилки (таблиця `judge_verdicts`); 1) опис; 2) поради;
3) запитання. Без ключа чи при збої — рев'ю з порад правил (`source: "rules"`).

**4. План.** `core/progress.py` (порівняння з попередньою сесією тієї ж вправи, без ШІ), `core/planner.py`
(+ план без ШІ й бібліотека вправ `DRILLS`), промпти `prompts/plan_*.md`, задача `run_plan`,
API `backend/app/routes/plans.py`, історія з прогресом — `GET /api/users/{id}/history`.
У план ідуть лише помилки, які суддя не відхилив. «Записати наступне тренування» → наступне відео
приходить з `plan_id` → прогрес рахується відносно сесії, з якої план зроблено.

Після перезапуску сервера аналізи, рев'ю й плани, що лишились у `processing`, ставляться в чергу знову.

### Живий підхід

```mermaid
sequenceDiagram
    participant B as Браузер
    participant S as /ws/live
    participant L as core.live.LiveAnalyzer
    B->>S: start {exercise, width, height}
    S->>L: LiveAnalyzer(exercise, (w, h))
    loop ≤ 15 кадрів/с
        B->>S: frame {t_ms, landmarks[33×4] | null}
        S->>L: update(pose, t_ms)
        L-->>S: [status | rep | cue]
        S-->>B: status / rep / cue
    end
    B->>S: stop
    S->>L: finish()
    S-->>B: summary, закриття
    B->>B: MediaRecorder → POST /api/analyses (source=live)
```

- **Пози рахує браузер**, на сервер ідуть лише 33 точки — це дешево для мережі й сервера.
- **Правила рахує Python** (`core/live.py`) — логіка помилок одна для відео й живого режиму.
  Повторення з грубою помилкою чи погано видиме не зараховується (`core/rep_scoring.py`).
- Сервер перевіряє кожне повідомлення: 33 точки по 4 скінченні числа, `t_ms` строго зростає,
  відома вправа, `start` перед кадрами. Кривий кадр → `error`, сесія триває. Ліміт сесії — 10 хв.
- Звук: `frontend/public/cues/<audio>.mp3` (`python -m tools.generate_cues`) → якщо немає,
  `speechSynthesis` (`uk-UA`) → якщо немає голосу, лише текст. Черга без накладань; на iOS звук
  вмикає тап «Почати». Екран не гасне (`navigator.wakeLock`).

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

**Таблиці** (`backend/app/models.py`, міграції Alembic — `backend/migrations/`): `users` (логін і
хеш пароля scrypt), `auth_sessions` (sha256 токена з cookie `wt_session`), `analyses` (сесія: `exercise`, `source` `upload`/`live`, `status`, `error`, шляхи до відео,
`result` JSONB, `user_id`, `plan_id`), `reps`, `detected_errors`, `judge_verdicts`, `feedback`,
`user_answers`, `plans`. Відео й ключові кадри лежать на диску (`STORAGE_DIR/<id>/`), не в БД.

## 4. API коротко

Повний формат — [contract.md §3–4](docs/team/contract.md). Помилки — `{"detail": "<український текст>"}`.

| метод | шлях | що |
|---|---|---|
| GET | `/api/health` | `{"status": "ok", "analysis": "core"\|"stub", "live": …}` |
| POST | `/api/analyses` | multipart `video`, `exercise`, `source`, `plan_id?` → 202 `{id}`; власник — з cookie |
| GET | `/api/analyses/{id}` | статус і `result` |
| GET | `/api/analyses/{id}/video?kind=rendered\|original` | відео, `Range` → 206 |
| GET | `/api/analyses?limit=20` | останні власні аналізи (без входу — 401) |
| POST / GET | `/api/analyses/{id}/critique` | запустити / отримати рев'ю критика |
| POST / GET | `/api/analyses/{id}/answers` | відповіді на запитання |
| POST / GET | `/api/analyses/{id}/plan` | скласти / отримати план; `GET /api/plans/{id}` |
| GET | `/api/analyses/{id}/progress` | порівняння з попередньою сесією |
| POST | `/api/auth/register` · `/login` · `/logout` | вхід за логіном і паролем → cookie `wt_session`; `GET /api/auth/me` |
| GET | `/api/users/{id}/history` | свої сесії з прогресом (чужі — 403) |
| GET | `/api/stats` | тижнева статистика власних тренувань для головної |
| WS | `/ws/live` | живий режим |

## 5. Як додати вправу

1. Скопіюй `core/exercises/squats.py` → `core/exercises/<нова>.py`, залиш ті самі імена (`REP_ANGLE`,
   `KEY_POINTS`, `SERIES_NAMES`, `RULES`, `RULE_UNITS`, `RULE_RELIABILITY`, `MISTAKE_WEIGHTS`,
   `MISTAKE_NAMES/TIPS/CUES/JOINTS`, `angle_series`, `summarize`, `detect_mistakes`, `analyze_reps`, …).
2. Опиши кути (`core/geometry.py`), метрики й правила.
3. Додай вправу в `EXERCISES` (`core/analysis.py`) і `EXERCISE_NAMES` (`frontend/src/api/types.ts`).
4. `python -m tools.generate_cues`; вправи для плану без ШІ — у `DRILLS` (`core/planner.py`).
5. `python -m pytest` (`tests/test_rules.py` перевірить метадані), за наявності розмітки —
   `python -m tools.evaluate <нова>`. Критик і план працюють без змін.

## 6. Пороги й промпти

- Пороги — константи вгорі `core/exercises/<вправа>.py`; після зміни `python -m tools.evaluate <вправа>`.
- `RULE_RELIABILITY` — наскільки вірити правилу; `MISTAKE_WEIGHTS` — коли знімати повторення наживо.
- Промпти — `prompts/*.md` (змінні `$input_json`, `$images`); перевірка — `python -m tools.try_critic`.
- Модель і провайдер — `.env` (`LLM_PROVIDER`, `LLM_MODEL`, `LLM_API_KEY`); новий провайдер — клас у `core/llm.py`.

## 7. Запуск, заглушки, тести, деплой

Докладно — [README.md](README.md). Коротко: `cp .env.example .env`, `docker compose up -d db`,
`alembic -c backend/alembic.ini upgrade head`, `uvicorn backend.app.main:app`, `cd frontend && npm run dev`
(проксі `/api` і `/ws` на :8000).

**Заглушки.** `ANALYSIS_STUB=1` — замість `core` адаптер повертає приклад з контракту (`analyze()` через
3 с; живий режим — `ready`, повторення кожні 3 с, підказка на кожне друге); що працює — видно в
`/api/health`. `LLM_PROVIDER=none` або порожній ключ — рев'ю й план без ШІ. Фронт без бекенду —
`VITE_USE_MOCKS=1`.

**Тести.** `python -m pytest` (core + backend; LLM — мок, БД — SQLite, без Docker) і `cd frontend && npm test`.

**Деплой.** Один образ (`Dockerfile`): фронт збирається в Node, модель MediaPipe качається під час
збірки, `deploy/entrypoint.sh` робить міграції й запускає **один** процес uvicorn. Railway
(`railway.json`, розділ «Railway» у README) дає PostgreSQL, Volume на `/data` і HTTPS; альтернатива —
`docker compose --profile prod` з Caddy.

## 8. Що зроблено, що спрощено, обмеження, що далі

**Зроблено:** цикл «відео → алгоритм → ШІ-суддя й рев'ю → запитання → план → наступне відео з
порівнянням»; живий режим з голосом; присідання й віджимання; історія по користувачах; деплой на Railway.

**Спрощено:** чужий аналіз відкривається лише власнику (інакше 404), але аналіз без входу — будь-кому з посиланням;
ліміт спроб входу — у пам'яті процесу;
безкоштовний Gemini (дані можуть використовуватись Google — обличчя розмиваємо, людей на фоні — ні);
лише зйомка збоку.

**Якість правил** ([docs/research/quality_evaluation.md](docs/research/quality_evaluation.md), задача 3.4;
`python -m tools.quality_report`). Розмітка поки чернеткова (`labeled_by=claude-draft`), пороги налаштовано
на ній же — цифри оптимістичні. Час аналізу відео — ~20 с (мета ≤ 60 с).
- **Віджимання:** «руки вгорі», провисання й задертий таз, голова збігаються з розміткою (точність 80–100%);
  «неповна амплітуда внизу» не перевірена — у розмітці немає прикладів.
- **Присідання:** глибина — точність 90%, повнота 100%. Нахил корпусу, голова й відрив п'ят розмітку не
  розділяють (обличчя в датасеті розмиті, метрика нахилу не збігається з кадрами) — у них низька
  `RULE_RELIABILITY`, їх перевіряє ШІ-суддя. Підрахунок повторень звірено лише на 2 відео.

**Обмеження:**
- **CPU й одна черга.** Аналіз відео — десятки секунд, кілька завантажень чекають одне на одне.
  Uvicorn має бути одним процесом: черга в пам'яті (статус у БД, тож незавершене дораховується).
- **HTTPS обов'язковий для камери** — без нього `getUserMedia` недоступний (крім `localhost`).
- **MediaPipe JS на телефоні.** `full`-модель може гальмувати на слабких телефонах; `lite`
  (`VITE_POSE_MODEL=lite`) швидша, але пороги налаштовані на `full`. Модель і wasm вантажаться з CDN.
- **Відео з `MediaRecorder`** (`.webm`) не має надійного FPS — `analyze()` бере час кадрів; тривалість
  такого відео сервер може не визначити, тоді ліміт 120 с не перевіряється. Safari пише `video/mp4`,
  Chrome — `video/webm`; обидва приймаються.
- **Голос українською:** `speechSynthesis` часто без `uk-UA` — тому основне джерело звуку — mp3.

**Далі:** людині підтвердити розмітку й порахувати повторення (`tools/label_reps`), перезапустити
`tools.evaluate` і `tools.quality_report`; калібрувати пороги за `judge_verdicts`; `MLAnalyzer` у `core/analyzer.py` на накопичених кадрах
і вердиктах; сильніша модель критика; авторизація; зйомка спереду; нові вправи; окремі процеси-воркери.
