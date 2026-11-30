# Бриф: Льоша (`MartyniukAleksei`) — бекенд, фронтенд, живий режим у браузері, деплой

Цей файл — інструкція для Claude Code, який працює з Льошею. Паралельно з Богданом
([tasks_bohdan.md](tasks_bohdan.md)) працює інший Claude. Загальний план — [work_plan.md](work_plan.md),
формати даних — [contract.md](contract.md).

## Перед кожною сесією

1. `git fetch && git status` — працюємо в гілці таски від свіжого `main` (див. «Git»).
2. Перечитати [contract.md](contract.md): API і WebSocket мають йому відповідати.
3. `python -m pytest` (корінь репо) і тести фронту — зелені до початку роботи.

## Твої файли

`backend/`, `frontend/` (крім `frontend/src/features/review/` і `frontend/public/cues/` — це Богданові),
`Dockerfile`, `docker-compose.yml`, конфіги деплою, `backend/requirements.txt`.

**Не чіпай:** `core/`, `tools/`, `data/labels/`, `tests/` у корені. Бекенд лише **імпортує**
`core.analysis.analyze` і `core.live` — якщо там чогось бракує чи є баг, напиши Богданові / в PR.
`frontend/src/api/` (типи й клієнт API) — твій, Богдан ним користується в екрані огляду: не ламай його
без попередження.

Змінити [contract.md](contract.md) — тільки окремим PR, і спершу домовитись з Богданом.

## Заглушки: як не чекати на Богдана

- **Бекенд:** `backend/app/analysis_adapter.py` — єдине місце, що імпортує `core.analysis` і `core.live`.
  Якщо `ANALYSIS_STUB=1` або модуля ще немає — `analyze()` повертає приклад з [contract.md §2](contract.md)
  (через 3 с затримки), а `LiveAnalyzer`-заглушка шле `status: ready`, `rep` кожні 3 с і `cue` на
  кожне друге повторення.
- **Фронт:** `frontend/src/api/fixtures/analysis_example.json` — той самий приклад; `VITE_USE_MOCKS=1`
  вмикає роботу без бекенду.
- Коли Богдан влив Б-4 / Б-6 у `main` — прибрати заглушку зі шляху за замовчуванням (лишити для тестів).

## Задачі по порядку

Позначай `[x]` у цьому файлі, коли таска в `main`.

**Стан на 30.11.** Л-1…Л-6 зроблені, весь код (разом з LLM-критиком і планом з `TASK.md`) — у `dev`.
Деплой на Railway тепер веде Богдан (його Б-13); Docker-файли лишаються твоїми.

**Що лишилось, по черзі:**
1. **Л-10** — рев'ю й злиття PR #14 `dev` → `main` (#5–#13 Богдан закриє як дублі).
2. Л-3 — Range на сервері працює, лишилось перевірити перемотку в Safari.
3. Л-5 — перевірка на телефоні: https://app-production-bf7ded3a.up.railway.app.
   У #14 від Богдана — правка `Dockerfile` (`libegl1`, `libgles2`, `fonts-dejavu-core`: без них MediaPipe
   на сервері падав) і `.gitattributes` (`.sh` з LF) — глянь на рев'ю.
4. Л-8 (5.1) разом з Богданом на задеплоєній версії.
5. Л-11 (5.2) — тести на нових людях; Л-9 — звести документацію; Л-12 — issue на дошці.

### Л-0. Старт (День 0)
- [x] Дочекатися, поки Богдан зіллє `dev_b` → `main` (Б-0), відгалузитися від нього.
- [x] Разом пройтися по [contract.md](contract.md) і підтвердити.

### Л-1. [#169](https://github.com/RCSS-DataLab/students-projects/issues/169) 4.1 Репозиторій, FastAPI, БД (~8 год)
- [x] `core/` лишається в корені (на ньому всі скрипти й тести); поруч `backend/` і `frontend/`.
      Бекенд запускається з кореня: `uvicorn backend.app.main:app` (шляхи до моделі відносні).
- [x] FastAPI, налаштування через змінні середовища (`DATABASE_URL`, `STORAGE_DIR`, `ANALYSIS_STUB`).
- [x] PostgreSQL через `docker-compose.yml`, SQLAlchemy + Alembic. Таблиця `analyses`: `id` (uuid),
      `exercise`, `source`, `status`, `error`, `created_at`, шляхи до відео, `result` (JSONB).
      `users` — як вимагає 4.1, але без авторизації в MVP.
- [x] Файли відео — у `STORAGE_DIR/<id>/` (додати в `.gitignore`), не в БД.
- **Готово:** сервер стартує локально, `alembic upgrade head` створює схему, README з командами запуску.

### Л-2. [#172](https://github.com/RCSS-DataLab/students-projects/issues/172) 4.4 React і завантаження (~12 год)
- [x] **Спершу (і одразу в `main`) — заготовка:** Vite + React + TypeScript, роутинг, `frontend/src/api/`
      (типи за [contract.md](contract.md), клієнт, fixture, `VITE_USE_MOCKS`), порожня сторінка
      `/review/:id`, що рендерить компонент з `frontend/src/features/review/`. **Це розблоковує Богдана (Б-9).**
- [x] Сторінки: головна (вправа + режим «Завантажити відео» / «Живий підхід»), завантаження з прогресом,
      статус обробки (опитування раз на 2 с), історія (Л-6).
- [x] Підказка, як поставити камеру (збоку, все тіло в кадрі) — на головній і перед завантаженням.
- [x] Верстка під телефон у першу чергу.
- **Готово:** макети погоджені з Богданом; відео доходить до бекенду, статус видно.

### Л-3. [#170](https://github.com/RCSS-DataLab/students-projects/issues/170) 4.2 REST API (~9 год)
- [x] Ендпоінти з [contract.md §3](contract.md). Аналіз — у фоні (черга на 1 воркер: MediaPipe на CPU
      важкий), статус у БД.
- [x] Перевірки на вході: вправа, розширення, розмір, тривалість; зрозумілі українські помилки.
- [x] Віддача відео з підтримкою Range (перемотка в `<video>`) — на Railway відповідає 206 (30.11).
- [ ] Перевірити перемотку в Safari (iOS).
- [x] Тести (`backend/tests/`, `TestClient`, `ANALYSIS_STUB=1`): успіх, невідома вправа, завеликий файл,
      помилка `analyze()` → `failed`.
- **Готово:** валідний JSON для тестового відео, помилки обробляються.

### Л-4. WebSocket `/ws/live` (~4 год)
- [x] Обробник за [contract.md §4](contract.md): `start` → `LiveAnalyzer(exercise, (width, height))`,
      `frame` → `landmarks_from_json` → `update` → повідомлення назад, `stop` → `finish` → закрити.
- [x] Перевірка повідомлень (33 точки по 4 числа, `t_ms` зростає, відома вправа), ліміт сесії 10 хв.
      Кривий кадр — `error` і далі працювати, а не падати.
- [x] Тест через `TestClient.websocket_connect` на заглушці.

### Л-5. Живий режим у браузері (~12 год)
- [x] Камера (`getUserMedia`, вибір передньої / задньої), `@mediapipe/tasks-vision` `PoseLandmarker`
      у режимі VIDEO. Модель `pose_landmarker_full.task` — з офіційного сховища MediaPipe або віддавати
      бекендом (у git її немає).
- [x] Скелет поверх відео на `<canvas>`, лічильник повторень, статус і текст підказки великим шрифтом.
- [x] Відправка кадрів ≤ 15/с у WebSocket, прийом `status` / `rep` / `cue` / `summary`.
- [x] Звук: черга без накладань; `frontend/public/cues/<audio>`, якщо файлу немає — `speechSynthesis`
      (`uk-UA`), якщо голосу немає — лише текст. На iOS звук розблоковується тапом «Почати».
- [x] Екран не гасне під час підходу (`navigator.wakeLock`).
- [x] `MediaRecorder` пише підхід; на «Стоп» — `POST /api/analyses` з `source=live` → екран огляду.
- [ ] Якщо `full`-модель гальмує на телефоні — спробувати `lite` і **сказати Богданові** (пороги можуть зсунутися).
      Перемикач є: `VITE_POSE_MODEL=lite`. Перевірити на телефоні.
- [ ] Встановлення на головний екран (маніфест + іконки вже є): Chrome → ⋮ → «Додати на головний екран»,
      Safari → «Поділитися» → «На початковий екран»; з іконки камера й звук теж мають працювати.
- [ ] Перевірити наживо в Chrome (Android) і Safari (iOS): камера, скелет, звук, запис — код покритий
      лише юніт-тестами (троттлінг, черга звуку, сесія WebSocket, формат запису).
- Камера в браузері працює лише на `localhost` або HTTPS — для тесту на телефоні потрібен Л-7 або тунель.

### Л-6. Історія (~2 год)
- [x] Список останніх аналізів (`GET /api/analyses`) → клік відкриває огляд.

### Л-7. [#177](https://github.com/RCSS-DataLab/students-projects/issues/177) 5.3 Деплой (~5 год)
- [x] Docker-образ: бекенд + зібраний фронт + модель (качається при збірці). PostgreSQL, том для
      `STORAGE_DIR`, підтримка WebSocket на хостингу. (`Dockerfile`, `docker-compose.yml --profile prod`,
      Caddy з HTTPS — `deploy/`.)
- [x] Хостинг — Railway (`railway.json`, розділ «Railway» у `README.md`).
- Сам деплой робить Богдан (Б-13). Якщо йому треба змінити `Dockerfile` / `railway.json` / `deploy/` —
  прийде малий PR тобі на рев'ю.

### Л-8. Разом з Богданом: [#175](https://github.com/RCSS-DataLab/students-projects/issues/175) 5.1 (~4 год)
- [ ] На задеплоєній версії з телефона: завантаження → аналіз → огляд → LLM-рев'ю → запитання → план,
      і живий підхід → огляд. Баги — списком в issue #175.

### Л-9. [#290](https://github.com/RCSS-DataLab/students-projects/issues/290) 5.5 Документація (~8 год)
- [x] Архітектура (схема: браузер → API / WebSocket → `core`), API, локальний запуск, деплой, обмеження.
      → [ARCHITECTURE.md](../../ARCHITECTURE.md)
- [x] Зведено в один `ARCHITECTURE.md` (корінь); `docs/architecture.md` — посилання на нього.
- [ ] Богдан вичитує розділи про аналіз і правила.
- **Готово:** документ у `main`, переглянутий усією командою.

### Л-10. Злиття `dev` → `main` (~1 год)
- [x] Рев'ю PR #14 (тести зелені, фікс прогресу між вправами) — лишилось злиття. `python -m pytest`, `cd frontend && npm test && npm run build`, злиття.

### Л-11. [#176](https://github.com/RCSS-DataLab/students-projects/issues/176) 5.2 Тести на нових людях (~4 год)
- [ ] Дати задеплоєний застосунок 2–3 людям не з датасету (завантаження й живий режим).
- [ ] Список проблем в issue #176; критичні у своїх файлах — виправити, у `core/` — Богданові.

### Л-12. Таска на дошці (~15 хв)
- [x] Завести issue `[T3]` «LLM-критик і план тренування» ([#342](https://github.com/RCSS-DataLab/students-projects/issues/342)) на дошці Project 8 (зроблено — `ARCHITECTURE.md`),
      щоб ця частина роботи була врахована.

### Резерв (якщо лишиться час, plan-b: cut)
- [ ] [#251](https://github.com/RCSS-DataLab/students-projects/issues/251) 3.5 кращий датасет присідань

## Як перевіряти

```bash
python -m pytest                                   # тести core (Богданові) — не мають ламатися
python -m pytest backend/tests                     # тести бекенду
ANALYSIS_STUB=1 uvicorn backend.app.main:app       # бекенд без моделі
cd frontend && npm test && npm run build           # фронт
```

Коментарі й повідомлення користувачу — українською (див. `CLAUDE.md`).

## Git

- Гілка від свіжого `main`: `feature/<issue>-<коротко>`, наприклад `feature/169-backend`, `feature/live-ws`.
- PR у `main`, рев'ю — Богдан. Перед PR: `git pull --rebase origin main` і всі тести.
- Заготовку React (перший крок Л-2) — у `main` якнайшвидше: на ній стоїть Б-9 Богдана.

## Коли зупинитися й спитати Льошу

- Потрібно змінити формат з [contract.md](contract.md).
- Потрібно правити файли Богдана (`core/` тощо).
- Вибір хостингу, платні сервіси, нові великі залежності.
