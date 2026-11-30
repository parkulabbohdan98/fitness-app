# Workout Tracker — ШІ-тренер техніки

**Команда T3 · RCSS DataLab · 2026**

Знімаєш **присідання** чи **віджимання** збоку на телефон — застосунок рахує повторення, знаходить помилки
техніки й показує їх на відео. ШІ-тренер перевіряє ці помилки за кадрами, пояснює їх людською мовою, ставить
кілька запитань і складає **план наступного тренування**. Наступне відео порівнюється з попереднім — видно,
які помилки зникли, а які лишились.

| | |
|---|---|
| 🌐 **Робоча версія** | https://app-production-bf7ded3a.up.railway.app — відкривати з телефона, можна додати на головний екран |
| 🎞️ **Слайди (10 шт.)** | https://claude.ai/artifact/K1LVCqQmhirZSx4EMzhGCe · PPTX / PDF — у теці «Документація» команди |
| 🛠️ **Технічна документація** | [ARCHITECTURE.md](ARCHITECTURE.md) — схема, код кожного кроку, дані, API, як додати вправу, деплой |
| 📏 **Правила й якість** | [squats_rules.md](docs/research/squats_rules.md) · [pushups_rules.md](docs/research/pushups_rules.md) · [quality_evaluation.md](docs/research/quality_evaluation.md) |
| 💰 **Монетизація** | [нижче](#монетизація-й-економіка) |
| 📋 **Дошка задач** | [Project 8, Workout Tracker](https://github.com/orgs/RCSS-DataLab/projects/8/views/1?sliceBy%5Bvalue%5D=3.+Workout+Tracker) |

<p>
<img src="docs/images/screen_home.png" alt="Головна: вибір вправи й календар тренувань" width="270">
<img src="docs/images/screen_plan.png" alt="План наступного тренування від ШІ-тренера" width="270">
</p>

## Як подивитися за 2 хвилини

1. Відкрий на телефоні https://app-production-bf7ded3a.up.railway.app і введи будь-яке ім'я.
2. **Присідання → Завантажити відео** — відео присідань, знято збоку, все тіло в кадрі (15–30 с).
   Через ~20 с — огляд: повторення, помилки з амплітудою («на 9° понад норму»), графіки кутів, відео з лініями
   тіла; тап по помилці перемотує на її момент.
3. Нижче — **рев'ю ШІ-тренера**: які помилки він підтвердив за кадрами, поради, запитання.
   Відповідай або пропусти → **«Скласти план наступного тренування»**.
4. **Живий підхід:** головна → Присідання → Живий підхід → «Почати», постав телефон збоку на підлогу.
   Голос скаже «Можна починати», далі рахує повторення й підказує («Присідай глибше»). «Стоп» → повний розбір.

Без телефона те саме працює в Chrome на ноутбуці з вебкамерою.

## Що вміє

| | |
|---|---|
| 📹 **Відео** | Повторення з фазами, помилки з амплітудою, графіки кутів, відео з лініями тіла, де частина тіла з помилкою червона |
| 🎙️ **Живий підхід** | Скелет наживо, голосові підказки українською під час підходу, після «Стоп» — повний розбір |
| 🤖 **ШІ-тренер** | Gemini як суддя перевіряє кожну помилку (підтверджено / хибна тривога / не певно), пояснює, ставить запитання |
| 📋 **План** | 1–3 фокуси техніки, допоміжні вправи, навантаження, як зняти наступне відео; прогрес відносно минулої сесії |

**Помилки, які ловимо.** Присідання: глибина, нахил корпусу, голова, відрив п'ят, темп.
Віджимання: амплітуда внизу, руки вгорі, провисання й задертий таз, голова.

## Як це працює

```mermaid
flowchart LR
    V["📹 Відео<br/>або живий підхід"] --> MP["MediaPipe<br/>33 точки тіла"]
    MP --> ANG["Кути +<br/>згладжування"]
    ANG --> REPS["Повторення<br/>вниз · низ · вгору"]
    REPS --> RULES["Правила<br/>з порогами"]
    RULES --> LLM["🤖 ШІ-тренер<br/>суддя · поради · запитання"]
    LLM --> PLAN["📋 План<br/>наступного тренування"]
    PLAN -. "наступне відео" .-> V
```

Помилки шукає пояснюваний алгоритм — кути між точками тіла й пороги, тому можна сказати, на скільки градусів
людина вийшла за межу. ШІ лише перевіряє ці помилки за кадрами й пише текст. Живий режим рахує пози прямо в
браузері, на сервер ідуть лише 33 точки на кадр.

<p>
<img src="docs/research/squats_demo.png" alt="Кут коліна, повторення й фази присідань" width="560">
</p>

## Якість

| Метрика | Результат |
|---|---|
| Недостатня глибина присідань | точність 90%, повнота 100% |
| Правила віджимань (4 з 5) | точність 80–100% |
| Живий лічильник vs офлайн-аналіз (віджимання) | ±1 повторення в 63 з 67 відео |
| Час аналізу відео | ~20 с (мета ≤ 60 с) |
| Автотести | 311 Python + 83 фронтенд |

Звіт — [quality_evaluation.md](docs/research/quality_evaluation.md) (тестова вибірка 20% людей, список провалів).

## Що зроблено, що перевірено, а що ні

**Зроблено:** аналіз відео для присідань і віджимань; живий режим з голосом; ШІ-тренер (суддя, рев'ю,
запитання) і план наступного тренування з порівнянням з попередньою сесією; вебзастосунок з історією по
користувачах; деплой на Railway.

**Перевірено**
- Автотести: 311 Python (core + backend, LLM — мок) і 83 фронтенд; збірка фронтенду.
- На робочій версії: завантаження → аналіз → відео з перемоткою → рев'ю ШІ → план; живий режим через WebSocket
  на записаних позах з датасету (статуси й голосові підказки приходять); усі 14 mp3 програються; екрани на
  ширині телефона.

**Не перевірено**
- Живий режим на реальних телефонах (Chrome Android, Safari iOS) — перевіряли в Chrome на ПК.
- Розмітку частково ще має підтвердити людина; пороги налаштовані на ній же, тож цифри якості оптимістичні.
- Нахил корпусу, голова й відрив п'ят у присіданнях розмітку не розділяють — їх додатково перевіряє ШІ-суддя.
- Тестування людьми не з команди — у крос-тестуванні.

## Монетизація й економіка

*Оцінка команди, ринком не перевірена.*

- **Freemium.** Безкоштовно — живий режим з голосовими підказками (рахується в браузері, серверу майже нічого не
  коштує) і кілька аналізів відео на тиждень. Підписка — необмежені аналізи, ШІ-тренер з планами, історія прогресу.
- **B2B.** Тренерам і залам — розбір техніки клієнтів між особистими тренуваннями.
- **Витрати на користувача:** CPU на аналіз (~20 с на відео), один запит до LLM з кількома кадрами на сесію,
  зберігання відео. Живий режим дешевий: на сервер ідуть лише точки, не відео.
- **Як здешевити масштаб:** аналіз відео перенести в браузер (MediaPipe уже працює там у живому режимі),
  старі відео видаляти, лишаючи результат; дешевша модель для порад, сильніша — лише для судді.

## Швидкий старт для розробника

```bash
python -m venv mp_env && source mp_env/bin/activate
pip install -r requirements.txt -r backend/requirements.txt
cp .env.example .env && docker compose up -d db
alembic -c backend/alembic.ini upgrade head
uvicorn backend.app.main:app --reload        # API на :8000
cd frontend && npm install && npm run dev    # UI на :5173
```

**Стек:** Python · MediaPipe · FastAPI · PostgreSQL · React + TypeScript · Gemini · Docker · Railway.
Детальніше — розділи нижче й [ARCHITECTURE.md](ARCHITECTURE.md).

---

## План робіт
Хто що робить і контракт між аналізом і вебзастосунком — [docs/team/work_plan.md](docs/team/work_plan.md).
Як влаштований застосунок — [ARCHITECTURE.md](ARCHITECTURE.md).

## Структура репозиторію

```
core/       аналіз: пози, кути, повторення, правила вправ, analyze(), живий аналіз, рендер
backend/    FastAPI: app/, migrations/ (Alembic), tests/
frontend/   React + Vite
tools/      усі скрипти: python -m tools.<назва> (екстракція, оцінка, графіки, розмітка, вебкамера)
tests/      тести core і tools
data/       raw/, processed/ (не в git), labels/ (ручна розмітка), exclude.txt
models/     модель MediaPipe (не в git)
docs/       team/ (план, контракт, брифи); research/ (правила, оцінки, графіки)
deploy/     Caddyfile, entrypoint контейнера
```

Усе запускається з кореня репозиторію.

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
| `ANALYSIS_STUB` | `0` | `1` — замість `core.analysis` / `core.live` заглушки з [docs/team/contract.md](docs/team/contract.md) |
| `ANALYZER` | `rules` | реалізація `core.analyzer` (правила; ML — пізніше) |
| `LLM_PROVIDER` / `LLM_MODEL` / `LLM_API_KEY` | `none` / — / — | LLM-критик і план (`gemini`); без ключа — рев'ю й план з порад правил |
| `MAX_UPLOAD_MB` / `MAX_DURATION_S` | `100` / `120` | ліміти завантаження |

Шаблон усіх змінних — [.env.example](.env.example): `cp .env.example .env`. Ключ Gemini — на
aistudio.google.com → Get API key (у git його не класти: `.env` у `.gitignore`).

Перевірити LLM-критика на одному відео без вебу:

```bash
python -m tools.try_critic data/raw/squats/subject_019_squat_bad_side.mp4 --exercise squats --out out/019
```

Поки `core/analysis.py` і `core/live.py` немає, заглушки вмикаються самі; що саме працює — видно в `/api/health`.

## Фронтенд (Vite + React + TypeScript)

```bash
cd frontend
npm install
npm run dev                    # http://localhost:5173, /api і /ws проксіюються на :8000
VITE_USE_MOCKS=1 npm run dev   # без бекенду: приклади з docs/team/contract.md
npm test && npm run build
```

- `src/api/` — типи за контрактом, клієнт REST, приклад результату (`fixtures/`), моки.
- `src/features/review/` — екран огляду (веде Богдан), отримує `{ analysisId, result }`.

## Деплой (Docker)

Один образ (`Dockerfile`): зібраний фронт + FastAPI + `core/` + модель MediaPipe (качається під час
збірки). Поруч PostgreSQL і Caddy, який дає HTTPS (без HTTPS камера в браузері не працює).

```bash
# на сервері з доменом, що вказує на нього (порти 80 і 443 відкриті)
DOMAIN=fit.example.com POSTGRES_PASSWORD=<пароль> docker compose --profile prod up -d --build
docker compose --profile prod logs -f app
```

- Міграції застосовуються при старті контейнера (`deploy/entrypoint.sh`).
- Відео — у томі `storage`, БД — у томі `pgdata`.
- `ANALYSIS_STUB=1` — підняти без справжнього аналізу; `VITE_POSE_MODEL=lite` — легша модель для живого режиму.
- Хостинг: підходить будь-який VPS з Docker (WebSocket і великі завантаження Caddy пропускає).
  PaaS без Docker Compose (Render, Fly.io) — той самий `Dockerfile` + їхній керований PostgreSQL
  і диск для `STORAGE_DIR`.

### Railway

**Робоча версія:** https://app-production-bf7ded3a.up.railway.app (проєкт `workout-tracker`, сервіси `app` + `Postgres`,
Volume на `/data`).

Railway збирає той самий `Dockerfile` (налаштування — [railway.json](railway.json)), сам дає HTTPS-домен
і `PORT`, тож Caddy не потрібен.

Оновити з локальної теки (поки GitHub-застосунок Railway не має доступу до репо, автодеплою з `dev` немає):

```bash
npm i -g @railway/cli && railway login
railway link            # проєкт workout-tracker, сервіс app
railway up --service app --detach
```

`.sh` у репо завжди з LF (`.gitattributes`): з CRLF, як їх робить `core.autocrlf` на Windows, контейнер не стартує
(`/entrypoint.sh: No such file or directory`).

1. New Project → Deploy from GitHub repo → цей репозиторій, гілка `dev` (або `main`).
2. У проєкті: **+ New → Database → PostgreSQL**.
3. У сервісі застосунку → **Variables**:
   - `DATABASE_URL` = `${{Postgres.DATABASE_URL}}` (бекенд сам переведе `postgresql://` на драйвер psycopg);
   - `STORAGE_DIR` = `/data/storage`;
   - `LLM_PROVIDER` = `gemini`, `LLM_MODEL` = `gemini-3.5-flash-lite`, `LLM_API_KEY` = ключ;
   - `RAILWAY_RUN_UID` = `0` — том Railway належить root, а контейнер працює від користувача `app`;
     без цього запис відео впаде з помилкою доступу.
4. **+ New → Volume**, змонтувати в сервіс застосунку на `/data` — відео й ключові кадри переживуть перезапуск.
5. **Settings → Networking → Generate Domain** — адреса `https://…up.railway.app`, з неї працює камера.

Міграції застосовуються при старті (`deploy/entrypoint.sh`), перевірка — `/api/health`. Аналіз одного відео
займає 15–30 с CPU і ~1–2 ГБ пам'яті (MediaPipe) — тариф має це витримувати.

### Перевірка на телефоні без домену

Камера потребує HTTPS, тож для тесту з телефона — тунель до локального сервера:

```bash
cd frontend && npm run build && cd ..
uvicorn backend.app.main:app --port 8000      # віддає і API, і зібраний фронт
cloudflared tunnel --url http://localhost:8000 # або: ngrok http 8000
```

Відкрити на телефоні видану `https://…` адресу.