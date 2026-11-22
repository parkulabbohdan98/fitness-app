## План робіт
Хто що робить і контракт між аналізом і вебзастосунком — [docs/work_plan.md](docs/work_plan.md).

## Дані
Відео не зберігаються в репозиторії. Завантажити: <посилання на Drive / Kaggle>
Розкласти так:
- data/raw/pushups/
- data/raw/squats/

## Модель
Завантажити `pose_landmarker_full.task` з
https://ai.google.dev/edge/mediapipe/solutions/vision/pose_landmarker
і покласти в `models/`

## Бекенд (FastAPI + PostgreSQL)
Усе — з кореня репо, у тому ж `mp_env`:

```bash
pip install -r requirements.txt -r backend/requirements.txt
docker compose up -d db                        # PostgreSQL 16 на localhost:5432
alembic -c backend/alembic.ini upgrade head    # створити / оновити схему
uvicorn backend.app.main:app --reload          # http://localhost:8000/api/health
python -m pytest backend/tests                 # тести бекенду (SQLite, без Docker)
```

Змінні середовища (або файл `.env` у корені):

| змінна | за замовчуванням | що це |
|---|---|---|
| `DATABASE_URL` | `postgresql+psycopg://fitness:fitness@localhost:5432/fitness` | БД |
| `STORAGE_DIR` | `storage` | відео аналізів: `STORAGE_DIR/<id>/` |
| `ANALYSIS_STUB` | `0` | `1` — замість `core.analysis` / `core.live` заглушки з [docs/contract.md](docs/contract.md) |
| `MAX_UPLOAD_MB` / `MAX_DURATION_S` | `100` / `120` | ліміти завантаження |

Поки `core/analysis.py` і `core/live.py` немає, заглушки вмикаються самі; що саме працює — видно в `/api/health`.

## Фронтенд (Vite + React + TypeScript)

```bash
cd frontend
npm install
npm run dev                    # http://localhost:5173, /api і /ws проксіюються на :8000
VITE_USE_MOCKS=1 npm run dev   # без бекенду: приклади з docs/contract.md
npm test && npm run build
```

- `src/api/` — типи за контрактом, клієнт REST, приклад результату (`fixtures/`), моки.
- `src/features/review/` — екран огляду (веде Богдан), отримує `{ analysisId, result }`.