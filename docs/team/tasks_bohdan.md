# Бриф: Богдан (`parkulabbohdan98`) — аналіз техніки, живий аналіз, екран огляду

Цей файл — інструкція для Claude Code, який працює з Богданом. Паралельно з Льошею
([tasks_lesha.md](tasks_lesha.md)) працює інший Claude. Загальний план — [work_plan.md](work_plan.md),
формати даних — [contract.md](contract.md).

## Перед кожною сесією

1. `git fetch && git status` — працюємо в гілці таски від свіжого `main` (див. «Git»).
2. Перечитати [contract.md](contract.md): усе, що віддаєш Льоші, має йому відповідати.
3. `python -m pytest` — зелені до початку роботи.

## Твої файли

`core/` (увесь пакет), `tools/` (усі скрипти), `data/labels/`, `data/exclude.txt`,
`tests/` (крім `backend/tests/`), `docs/research/*_rules.md`,
`docs/research/*_evaluation.md`, `frontend/public/cues/`, `frontend/src/features/review/`.

**Не чіпай:** `backend/`, решту `frontend/` (крім двох тек вище), файли деплою. Якщо щось там
заважає — напиши Льоші / в PR, а не правь сам. `frontend/src/api/` (типи й клієнт API) — Льошин:
імпортуй, не змінюй.

Змінити [contract.md](contract.md) — тільки окремим PR, і спершу домовитись з Льошею.

## Задачі по порядку

Позначай `[x]` у цьому файлі, коли таска в `main`.

**Стан на 30.11.** Б-0, Б-3…Б-9 зроблені й зібрані в `dev` (разом з LLM-критиком і планом з `TASK.md`);
у `main` — після злиття PR #14 (рев'ю Льоші). Б-1 — пороги й `squats_rules.md` є, розмітка ще `claude-draft`.

**Що лишилось, по черзі:**
1. Закрити PR #5–#13 з приміткою «увійшло в #14»; закомітити або відкотити зміну в `tools/live_camera.py`.
2. **Б-13 деплой на Railway** — задеплоєно 30.11; лишилось: автодеплой з GitHub, перевірка з телефона.
3. Б-11 (5.1) разом з Льошею на задеплоєній версії.
4. Б-1, Б-2 — розмітка людиною; Б-10 (3.4).
5. Б-12 — слайди, демо-відео, репетиція.

### Б-0. Старт (День 0, до всього іншого)
- [x] Закомітити 3.1 (`core/exercises/squats.py`, `core/geometry.py`, тести, `CLAUDE.md`) у `dev_b`,
      PR `dev_b` → `main` (там і злита гілка Саші з 2.4). Льоша стартує від цього `main`.

### Б-1. [#164](https://github.com/RCSS-DataLab/students-projects/issues/164) 3.1 Правила помилок присідань (~5 год)
- [ ] Розмітити в `data/labels/squats.csv` вердикт і коди помилок (`shallow_depth`, `forward_lean`,
      `head_position`) для відео з `data/raw/squats/` (крім `data/exclude.txt`). Вердикт є в імені файлу.
- [x] Налаштувати пороги на початку `squats.py` за `python -m tools.evaluate squats`.
- [x] `docs/research/squats_rules.md` за зразком `docs/research/pushups_rules.md`: критерій → метрика → поріг → чому.
- [ ] Людина підтверджує чернетку (`labeled_by=claude-draft`) і ставить `rep_count` хоча б для 20 відео
      (гайд — `docs/research/squats_labeling.md`).
- [ ] За `squats_evaluation.md`: нахил корпусу (точність 12%) — інша метрика або вимкнути; голова (0%, обличчя
      розмиті) — вимкнути; відрив п'ят (5 FP) — підняти поріг. Після змін — `python -m tools.evaluate squats`.
- **Готово:** звіт `docs/research/squats_evaluation.md` згенеровано, пороги задокументовані, тести зелені.

### Б-2. [#293](https://github.com/RCSS-DataLab/students-projects/issues/293) 3.2.2 Перевірка віджимань (~4 год)
- [ ] Як в issue: переглянути чернетку `data/labels/pushups.csv`, дозаписати 2–3 відео на помилку,
      `python -m tools.evaluate pushups`, оновити пороги й `docs/research/pushups_rules.md`.

### Б-3. Метадані правил (~2 год) — **розблоковує Льошу**
- [x] У `pushups.py` і `squats.py` додати `Rule`, `RULES`, `MISTAKE_TIPS`, `MISTAKE_CUES`, `REP_ANGLE`
      за [contract.md §1](contract.md). `detect_mistakes` переписати через `RULES`, щоб поріг жив в одному місці.
- [x] Тест: для кожної вправи ключі `RULES`, `MISTAKE_TIPS`, `MISTAKE_CUES` = ключам `MISTAKE_NAMES`.

### Б-4. `core/analysis.py` — `analyze()` (~4 год, частина [#170](https://github.com/RCSS-DataLab/students-projects/issues/170)) — **розблоковує Льошу**
- [x] Відео → пози (`PoseEstimator`, як у `core/video_processing.py`) → ряди кутів → `analyze_reps` →
      JSON строго за [contract.md §2](contract.md): `excess`, `worst_s`, `max_excess`, `mean_excess`,
      `series` ≤ 10 Гц, NaN → `null`, `usable` + `warnings`.
- [x] Логіку «результати повторень → dict» винести в чисту функцію без відео й моделі, щоб покрити тестами
      на синтетичних рядах (як у `tests/test_squats.py`). Тест, що `json.dumps(result, allow_nan=False)` проходить.
- [x] FPS: у відео з `MediaRecorder` (`.webm`) FPS у метаданих часто хибний — брати час кадрів
      (`CAP_PROP_POS_MSEC`) або `DEFAULT_FPS`, перевірити на одному `.webm`.
- **Готово:** `python -c "from core.analysis import analyze; ..."` на відео з датасету дає валідний JSON.

### Б-5. [#171](https://github.com/RCSS-DataLab/students-projects/issues/171) 4.3 Відео з лініями тіла (~6 год)
- [x] `analyze()` пише `out_dir/rendered.mp4`: скелет (`core/drawing.py`), лічильник повторень,
      частина тіла з помилкою підсвічена червоним біля `worst_s` (±0.5 с), назва помилки текстом.
- [x] Кодек **H.264** (`avc1`); якщо OpenCV не вміє — перекодувати через `ffmpeg`. `mp4v` у браузері
      не грається — перевірити, що файл відкривається в Chrome.
- Еталонне відео поруч — лише якщо лишиться час (див. «Якщо не встигаємо» у work_plan).

### Б-6. Живий аналіз: `core/live.py` (~8 год) — **розблоковує Льошу**
- [x] `landmarks_from_json`, `LiveAnalyzer` за [contract.md §4](contract.md).
- [x] Потоковий підрахунок повторень: `find_reps` працює по всьому відео (персентилі), тут потрібна
      онлайн-версія — гістерезис зі стартовими порогами для `REP_ANGLE` (константи вгорі файлу), які
      підлаштовуються після перших повторень. Згладжування — `LandmarkSmoother`.
- [x] Після кожного повторення — ті самі `summarize` + `detect_mistakes`, що й офлайн (не дублювати правила).
- [x] Готовність до старту (`status`): людину видно, ключові точки сторони видимі, камера збоку,
      для віджимань — планка (`MIN_PLANK_TORSO_LEAN`).
- [x] Обмеження підказок: ≤ 1 `cue` за повторення, ≥ 4 с між ними, першою — більша `excess`.
- [x] Тести на синтетичній послідовності поз: правильна кількість `rep`, `cue` з'являється для поганого
      повторення і не спамить.

### Б-7. Голосові підказки (~2 год)
- [x] `frontend/public/cues/<code>.mp3` для всіх `MISTAKE_CUES` і статусів (`status_<code>.mp3`) — записати
      голосом або згенерувати TTS. Тексти — з [contract.md §1, §4](contract.md).

### Б-8. `tools/live_camera.py` — живий режим на ноутбуці (~3 год)
- [x] Вебкамера (`cv2.VideoCapture(0)`) → `PoseEstimator` → `LiveAnalyzer`; у вікні скелет, лічильник,
      текст підказки; звук з `frontend/public/cues/`, якщо вдасться без важких залежностей.
- Навіщо: перевіряти `LiveAnalyzer` без вебу і **запасне демо**, якщо веб-живий режим не встигне.

### Б-9. [#173](https://github.com/RCSS-DataLab/students-projects/issues/173) 4.5 Екран огляду (~12 год)
Чекає: Льошина заготовка React (Л-2) у `main`. До Б-4 працюй на прикладі JSON з контракту.
Код — у `frontend/src/features/review/`, дані — через `frontend/src/api/`.
- [x] Підсумок: кількість повторень, вердикт, попередження `warnings`.
- [x] Список помилок: назва, у скількох повтореннях (`share`, `reps`), **амплітуда** — «до 9° понад норму»
      (`max_excess`), порада `tip`.
- [x] Графік кута `rep_angle` у часі з виділеними повтореннями; для вибраного правила — графік його
      `series` з горизонтальною лінією `limit` і зафарбованою зоною за межею.
- [x] Таблиця по повтореннях: метрика кожного правила, червоним — за межею, з `excess`.
- [x] Відео `rendered`; клік по помилці / повторенню перемотує на `worst_s` / `start_s`.
- [x] Працює на телефоні (вузький екран).
- **Готово:** екран коректно показує результат API для тестового відео (віджимання й присідання).

### Б-10. [#167](https://github.com/RCSS-DataLab/students-projects/issues/167) 3.4 Оцінка якості (~6 год)
- [x] Метрики з 1.4 на відкладеній тестовій вибірці (20%), список провалів з поясненням. Звіт у `docs/`.
      → `python -m tools.quality_report --timing 2` → `docs/research/quality_evaluation.md`. Перезапустити після
      підтвердження розмітки (Б-1, Б-2): зараз пороги налаштовані на тих самих чернеткових мітках.

### Б-11. Разом з Льошею: [#175](https://github.com/RCSS-DataLab/students-projects/issues/175) 5.1 (~4 год)
- [ ] Завантаження → аналіз → огляд і живий підхід → огляд, на телефоні.

### Б-12. [#178](https://github.com/RCSS-DataLab/students-projects/issues/178) 5.4 + [#290](https://github.com/RCSS-DataLab/students-projects/issues/290) 5.5 (~10 год)
- [ ] Слайди, демо-відео (живий режим + огляд), репетиція.
- [ ] Документація: оцінка пози, правила, живий аналіз, відомі обмеження.

### Б-13. [#177](https://github.com/RCSS-DataLab/students-projects/issues/177) 5.3 Деплой на Railway (~2 год)
Інструкція — `README.md`, розділ «Railway». Файли деплою Льошині: якщо треба правити `Dockerfile` /
`railway.json` / `deploy/` — малий PR з рев'ю Льоші.
- [x] Проєкт Railway з GitHub-репо (гілка `dev`, після злиття #14 — `main`), PostgreSQL, Volume на `/data`.
- [x] Variables: `DATABASE_URL=${{Postgres.DATABASE_URL}}`, `STORAGE_DIR=/data/storage`, `RAILWAY_RUN_UID=0`,
      `LLM_PROVIDER`, `LLM_MODEL`, `LLM_API_KEY` (ключ — тільки в Railway, не в git і не в чат).
- [x] Generate Domain → `https://…up.railway.app`; `/api/health` відповідає; одне відео присідань
      проходить аналіз (15–30 с, ~1–2 ГБ пам'яті — перевірити, що тариф витримує).
- [x] Посилання в `README.md`: https://app-production-bf7ded3a.up.railway.app — аналіз присідань (14 повторень,
      рендер, Range 206) і LLM-критик (gemini) перевірені 30.11.
- [ ] Дати GitHub-застосунку Railway доступ до `parkulabbohdan98/fitness-app` (github.com → Settings →
      Applications → Railway → Configure), щоб пуш у `dev` деплоївся сам; поки — `railway up` (README).
- [ ] Перевірити з телефона: камера й живий режим (разом з Льошею, Л-5 / 5.1).
- **Готово:** застосунок відкривається з телефона за HTTPS, камера працює.

## Як перевіряти

```bash
python -m pytest                    # завжди перед PR
python -m tools.evaluate pushups          # після зміни порогів віджимань
python -m tools.evaluate squats           # після зміни порогів присідань
python -m tools.live_camera squats        # після змін у core/live.py
```

Тести — на синтетичних даних, без моделі й відео (як наявні в `tests/`). Коментарі, докстрінги й
повідомлення користувачу — українською (див. `CLAUDE.md`).

## Git

- Гілка від свіжого `main`: `feature/<issue>-<коротко>`, наприклад `feature/171-render`, `feature/live-analyzer`.
- PR у `main`, рев'ю — Льоша. Перед PR: `git pull --rebase origin main` і `python -m pytest`.
- Б-3, Б-4, Б-6 розблоковують Льошу — їх у `main` якнайшвидше, навіть якщо пороги ще не остаточні.

## Коли зупинитися й спитати Богдана

- Потрібно змінити формат з [contract.md](contract.md).
- Потрібно правити файли Льоші.
- Нова залежність у `requirements.txt`.
- Результат `tools/evaluate.py` погіршився після зміни порогів.
