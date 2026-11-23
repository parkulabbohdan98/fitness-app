# Архітектура Workout Tracker

Вебзастосунок перевіряє техніку віджимань і присідань: рахує повторення, знаходить помилки й показує,
на скільки градусів рух вийшов за межу. Два режими: **завантажене відео** і **живий підхід** з камери
телефона з голосовими підказками.

Формати даних між частинами — [contract.md](team/contract.md). Хто що робить — [work_plan.md](team/work_plan.md).

## Схема

```mermaid
flowchart LR
    subgraph Browser["Браузер (телефон)"]
        UI["React SPA<br/>frontend/"]
        MP["MediaPipe Tasks Vision<br/>PoseLandmarker (VIDEO)"]
        REC["MediaRecorder"]
        CAM(["Камера"])
        CAM --> MP
        CAM --> REC
        MP -- "33 точки" --> UI
    end

    subgraph Server["Сервер (Docker)"]
        CADDY["Caddy<br/>HTTPS"]
        API["FastAPI<br/>backend/app"]
        WORKER["Воркер аналізу<br/>1 потік"]
        ADAPTER["analysis_adapter"]
        CORE["core/<br/>analysis.py, live.py,<br/>exercises/*"]
        DB[("PostgreSQL<br/>analyses")]
        FS[("STORAGE_DIR<br/>original / rendered")]
    end

    UI -- "REST /api/analyses" --> CADDY
    UI -- "WebSocket /ws/live" --> CADDY
    REC -- "відео підходу (source=live)" --> CADDY
    CADDY --> API
    API --> DB
    API --> FS
    API -- "черга" --> WORKER
    WORKER --> ADAPTER
    API -- "/ws/live" --> ADAPTER
    ADAPTER --> CORE
```

| Частина | Де | Що робить |
|---|---|---|
| SPA | `frontend/` | Vite + React + TypeScript. Сторінки: головна, завантаження, статус, огляд, живий режим, історія. |
| Клієнт API | `frontend/src/api/` | Типи за контрактом, REST-клієнт, моки (`VITE_USE_MOCKS=1`). |
| Екран огляду | `frontend/src/features/review/` | Веде Богдан (Б-9): графіки кутів, помилки з амплітудою, відео з перемоткою. |
| Живий режим | `frontend/src/features/live/` | Камера, MediaPipe, скелет на `<canvas>`, WebSocket, звук, запис. |
| API | `backend/app/routes/` | REST аналізів і WebSocket живого режиму. |
| Воркер | `backend/app/worker.py` | Черга на один потік: `analyze()` важкий, на CPU паралельність лише шкодить. |
| Адаптер | `backend/app/analysis_adapter.py` | Єдине місце, що імпортує `core.analysis` / `core.live`; заглушки, поки їх немає. |
| Аналіз | `core/` | Пози, згладжування, кути, повторення, правила помилок (Python, MediaPipe). |

## Потоки даних

### Завантажене відео

1. `POST /api/analyses` (multipart: `video`, `exercise`, `source`) — перевірки: вправа, розширення
   (`.mp4 .mov .webm .avi`), ≤ 100 МБ (413), ≤ 120 с (422, тривалість читає OpenCV).
2. Файл → `STORAGE_DIR/<id>/original.<ext>`, рядок у `analyses` зі статусом `processing`, id у чергу. Відповідь 202.
3. Воркер викликає `analyze(video, exercise, out_dir, source)` → `result` (JSONB) і `rendered.mp4`.
   `ValueError` → `failed` з текстом помилки; будь-який інший збій → `failed` із загальним текстом.
4. Фронт опитує `GET /api/analyses/{id}` раз на 2 с; `done` → екран огляду.
5. Відео — `GET /api/analyses/{id}/video?kind=rendered|original` з підтримкою `Range` (206), тож
   `<video>` перемотує на момент помилки.

Після перезапуску сервера аналізи, що лишились у `processing`, ставляться в чергу знову.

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
- Сервер перевіряє кожне повідомлення: 33 точки по 4 скінченні числа, `t_ms` строго зростає,
  відома вправа, `start` перед кадрами. Кривий кадр → `error`, сесія триває. Ліміт сесії — 10 хв.
- Звук: файл `frontend/public/cues/<audio>` → якщо немає, `speechSynthesis` (`uk-UA`) → якщо немає
  голосу, лише текст. Підказки граються по черзі, без накладань; на iOS звук вмикає тап «Почати».
- Екран не гасне (`navigator.wakeLock`). Після «Стоп» запис підходу проходить звичайний аналіз —
  окремого формату огляду для живого режиму немає.

## Заглушки

Поки Богдан не влив `core/analysis.py` (Б-4) і `core/live.py` (Б-6), адаптер повертає приклади з
контракту: `analyze()` — приклад §2 через 3 с; `LiveAnalyzer` — `ready`, повторення кожні 3 с, підказка
на кожне друге. Примусово: `ANALYSIS_STUB=1`. Що працює зараз — видно в `GET /api/health`
(`"analysis": "core" | "stub"`). Фронт без бекенду — `VITE_USE_MOCKS=1` (ті самі приклади в пам'яті вкладки).

## API коротко

Повний формат — [contract.md §3–4](team/contract.md). Помилки — `{"detail": "<український текст>"}`.

| метод | шлях | відповідь |
|---|---|---|
| GET | `/api/health` | `{"status": "ok", "analysis": "core"\|"stub", "live": "core"\|"stub"}` |
| POST | `/api/analyses` | 202 `{id, status: "processing"}`; 413 завеликий; 422 вправа / формат / тривалість / нечитабельне відео |
| GET | `/api/analyses/{id}` | `{id, status, exercise, source, created_at, error, result}`; 404 |
| GET | `/api/analyses/{id}/video?kind=` | відео, `Range` → 206 |
| GET | `/api/analyses?limit=20` | історія `[{id, exercise, source, created_at, status, rep_count, mistakes}]` |
| WS | `/ws/live` | живий режим |

## Дані

Таблиця `analyses`: `id` (uuid), `exercise`, `source` (`upload` / `live`), `status`
(`processing` / `done` / `failed`), `error`, `created_at` (UTC), `original_path`, `rendered_path`,
`result` (JSONB, `AnalysisResult`). Таблиця `users` є (вимога 4.1), але без авторизації в MVP аналізи
ні до кого не прив'язані. Схема — Alembic, `backend/migrations/`. Відео лежать на диску, не в БД.

## Локальний запуск

```bash
python3 -m venv mp_env && source mp_env/bin/activate
pip install -r requirements.txt -r backend/requirements.txt
docker compose up -d db
alembic -c backend/alembic.ini upgrade head
uvicorn backend.app.main:app --reload            # :8000
cd frontend && npm install && npm run dev        # :5173, проксі /api і /ws на :8000
```

Тести: `python -m pytest` (core + backend, SQLite, без Docker) і `cd frontend && npm test`.

## Деплой

`docker compose --profile prod up -d --build` з `DOMAIN=<домен>`: образ застосунку (`Dockerfile`:
фронт збирається в Node, модель качається під час збірки), PostgreSQL і Caddy з автоматичним HTTPS.
Деталі й тест на телефоні через тунель — у [README](../README.md#деплой-docker).

## Обмеження

- **CPU.** Аналіз відео — десятки секунд; черга на один потік, тож кілька завантажень чекають одне
  на одне. Масштабування — окремі процеси-воркери (не в MVP). Uvicorn має бути **одним процесом**:
  черга живе в пам'яті процесу (статус — у БД, тож після перезапуску незавершене дораховується).
- **HTTPS обов'язковий для камери.** Без нього `getUserMedia` недоступний (крім `localhost`).
- **MediaPipe JS на телефоні.** `full`-модель може гальмувати на слабких телефонах; `lite`
  (`VITE_POSE_MODEL=lite`) швидша, але пороги правил налаштовані на `full`.
- **Модель і wasm MediaPipe** у браузері вантажаться з CDN Google / jsDelivr — потрібен інтернет.
- **Відео з `MediaRecorder`** (`.webm`) не має надійного FPS у метаданих — `analyze()` бере час кадрів;
  тривалість такого відео сервер може не визначити, тоді ліміт 120 с не перевіряється.
- **Safari** пише `video/mp4`, Chrome — `video/webm`; обидва приймаються.
- **Голос українською:** `speechSynthesis` часто без `uk-UA` — тому основне джерело звуку — записані mp3.
- **Без авторизації:** історія спільна для всіх, хто має адресу.
