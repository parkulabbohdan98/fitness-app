# Контракт між аналізом (Богдан) і вебзастосунком (Льоша)

Єдине джерело правди про формати даних між `core/` і `backend/` + `frontend/`.
Змінювати — **окремим PR лише в цей файл**, який бачать обоє, і тільки потім код.
Поки чогось із цього ще немає в коді, Льоша працює на заглушках із прикладів нижче.

## 1. Правила вправ (`core/exercises/<вправа>.py`, пише Богдан)

Кожен модуль вправи, крім наявних `MISTAKE_NAMES`, `RULE_METRIC`, `SERIES_NAMES`, `analyze_reps`,
`video_mistakes`, `is_usable`, має віддавати:

```python
Rule = namedtuple("Rule", ["metric", "series", "direction", "limit"])
RULES = {code: Rule(...)}         # той самий порядок кодів, що й у MISTAKE_NAMES
MISTAKE_TIPS = {code: "..."}      # порада для екрана огляду (повне речення)
MISTAKE_CUES = {code: "..."}      # коротка голосова команда (2–4 слова)
REP_ANGLE = "elbow" | "knee"
```

- `metric` — поле `<Вправа>Metrics`, за яким перевіряється правило.
- `series` — ряд з `angle_series`, з якого рахується метрика (для графіка й «найгіршого кадру»).
- `direction`: `"max"` — помилка, якщо `metric > limit`; `"min"` — помилка, якщо `metric < limit`.
- **Амплітуда помилки** `excess` = на скільки градусів метрика вийшла за межу:
  `metric - limit` для `"max"`, `limit - metric` для `"min"`. Завжди > 0, якщо помилка є.

Поточні правила (пороги — з коду на 23.11, після 3.1; можуть змінитися після 3.2.2 і підтвердження розмітки):

| вправа | code | metric | series | direction | limit |
|---|---|---|---|---|---|
| pushups | `shallow_bottom` | `elbow_bottom` | `elbow` | max | 100 |
| pushups | `no_lockout` | `elbow_top` | `elbow` | min | 137 |
| pushups | `hip_sag` | `bend_sag` | `body_line_bend` | max | 14 |
| pushups | `hip_pike` | `bend_pike` | `body_line_bend` | min | -10 |
| pushups | `head_position` | `neck` | `neck` | min | 145 |
| squats | `shallow_depth` | `thigh_bottom` | `thigh` | max | 15 |
| squats | `forward_lean` | `lean_excess` | `lean_excess` | max | 20 |
| squats | `head_position` | `neck` | `neck` | min | 130 |

Тексти (чернетка, Богдан може уточнити):

| code | голосова команда (`cue`) | порада (`tip`) |
|---|---|---|
| `shallow_bottom` | Опускайся нижче | Опускайся, доки лікті не зігнуться приблизно до 90°: груди — на висоті кулака від підлоги. |
| `no_lockout` | Випрямляй руки | Вгорі повністю випрямляй руки, перш ніж починати наступне повторення. |
| `hip_sag` | Підтягни таз | Напруж прес і сідниці: плечі, таз і п'яти — на одній лінії. |
| `hip_pike` | Опусти таз | Не задирай таз — тіло пряме від плечей до п'ят. |
| `head_position` | Тримай голову рівно | Не опускай і не задирай голову — шия продовжує лінію спини. |
| `shallow_depth` | Присідай глибше | Опускайся, доки стегна не стануть щонайменше паралельно підлозі. |
| `forward_lean` | Підніми тулуб | Тримай груди піднятими: спина приблизно паралельна гомілкам. |

## 2. Аналіз відео: `core/analysis.py` (пише Богдан, викликає Льоша)

```python
EXERCISES = ("pushups", "squats")

def analyze(video_path: str, exercise: str, out_dir: str, source: str = "upload") -> dict:
    """Повний аналіз одного відео. Пише out_dir/rendered.mp4 (H.264, грається в браузері).
    ValueError з українським повідомленням: невідома вправа, відео не читається або довше 10 хв,
    людину не знайдено."""
```

- Синхронна й довга (десятки секунд на CPU) — бекенд запускає її у фоні.
- Модель — `models/pose_landmarker_full.task`, шляхи відносні: процес запускається з кореня репо.
- `source` лише копіюється у відповідь (`"upload"` або `"live"`).

### Відповідь (`AnalysisResult`)

Числа в градусах, час у секундах; NaN → `null` (JSON не має NaN).

```json
{
  "exercise": "squats",
  "source": "upload",
  "side": "left",
  "fps": 30.0,
  "duration_s": 12.4,
  "usable": true,
  "warnings": [],
  "rep_angle": "knee",
  "rep_count": 3,
  "rules": [
    {"code": "shallow_depth", "name": "Недостатня глибина", "metric": "thigh_bottom", "series": "thigh",
     "direction": "max", "limit": 10, "unit": "°",
     "tip": "Опускайся, доки стегна не стануть щонайменше паралельно підлозі.", "cue": "Присідай глибше"}
  ],
  "reps": [
    {
      "index": 1, "start_s": 0.8, "bottom_s": 1.6, "end_s": 2.5,
      "metrics": {"knee_bottom": 72.0, "knee_top": 171.0, "thigh_bottom": 19.0, "lean_excess": 13.0, "neck": 152.0},
      "mistakes": [{"code": "shallow_depth", "value": 19.0, "limit": 10, "excess": 9.0, "worst_s": 1.6,
                    "frame": 48, "confidence": 0.9}]
    }
  ],
  "mistakes": [
    {"code": "shallow_depth", "name": "Недостатня глибина", "tip": "…", "share": 0.67, "reps": [1, 3],
     "max_excess": 9.0, "mean_excess": 6.5}
  ],
  "metrics": {"rep_duration_mean_s": 2.1, "rep_duration_cv": 0.21, "reps_with_mistakes": 2,
              "tracking_confidence": 1.0},
  "series": {"t": [0.0, 0.1, 0.2], "knee": [172.1, 170.4, null], "thigh": [88.0, 86.5, null]},
  "rendered_video": "rendered.mp4"
}
```

- `rules` — усі правила вправи (щоб екран огляду показував і ті, що пройдені).
- `reps[].metrics` — усі поля `<Вправа>Metrics`, крім `frames`, `detected_ratio`, `side`.
- `reps[].mistakes[].worst_s` — кадр повторення, де ряд `series` правила найближчий до `value`, тобто
  момент, який описує метрика (для глибини — низ присіду, для провисання таза — його пік): туди
  перемотує екран огляду, там підсвічує 4.3. Напрям правила для цього не підходить: «недостатня
  глибина» — правило `"max"`, але її метрика — нижня точка ряду.
- `reps[].mistakes[].frame` — номер кадру відео того самого моменту, що й `worst_s` (для ключових кадрів
  LLM-критика). У правил без ряду по кадрах (темп, `series: "tempo"`) — низ повторення.
- `reps[].mistakes[].confidence` — наскільки вірити помилці, 0…1: частка кадрів повторення, де ключові
  точки видно з visibility ≥ 0.7 × запас за межею (повний від 5°/5%) × надійність правила
  (`RULE_RELIABILITY` у модулі вправи; неперевірені на розмітці правила — 0.4–0.6).
- `rules[].unit` — `"°"` або `"%"` (нерівний темп, `tempo_uneven`).
- `metrics` — загальні метрики підходу: середня тривалість повторення (с), її коефіцієнт варіації,
  скільки повторень мають помилки, частка кадрів з упевнено видимими ключовими точками. NaN → `null`.
- `mistakes` — помилки всього відео: ті, що є щонайменше в 50% повторень (`video_mistakes`).
- `series` — усі ряди `SERIES_NAMES`, проріджені до ≤ 10 точок на секунду, `t` — спільна вісь часу.
- `rendered_video: null` + попередження у `warnings` — якщо відео з лініями тіла зробити не вдалося;
  аналіз при цьому повний (фронт показує огляд без відео).
- `usable: false` + `warnings` (українською) — коли `is_usable` не пройдено (людину видно в < 50% кадрів,
  камера не збоку, …). Повторення й помилки тоді є, але фронт показує попередження.

## 3. REST API (пише Льоша, `backend/`)

Помилки — стандартний FastAPI `{"detail": "<український текст>"}`.

| метод | шлях | що робить |
|---|---|---|
| POST | `/api/analyses` | multipart: `video` (файл), `exercise`, `source` (`upload` за замовч. / `live`) → **202** `{"id": "...", "status": "processing"}` |
| GET | `/api/analyses/{id}` | `{"id", "status": "processing"\|"done"\|"failed", "exercise", "source", "created_at", "error": null\|"текст", "result": AnalysisResult\|null}` |
| GET | `/api/analyses/{id}/video?kind=rendered\|original` | файл відео (підтримка Range, щоб працювала перемотка) |
| GET | `/api/analyses?limit=20` | історія: `[{"id", "exercise", "source", "created_at", "status", "rep_count", "mistakes": ["code"]}]` |
| GET | `/api/stats?weeks=17&tz=Europe/Kyiv` | статистика для головного екрана, див. нижче |
| WS | `/ws/live` | живий режим, розділ 4 |

Перевірки на вході: `exercise` ∈ `EXERCISES`; розширення `.mp4 .mov .webm .avi`; ≤ 100 МБ (413);
≤ 120 с (422). `ValueError` з `analyze()` → `status: "failed"`, `error` = текст помилки.
Фронт опитує `GET /api/analyses/{id}` раз на 2 с, поки `processing`.

`GET /api/stats` рахує лише готові аналізи (`status: "done"`); дні — у часовому поясі `tz` (IANA, за замовч. `UTC`),
вікно — `weeks` тижнів (1–53) від понеділка до сьогодні. Невідомий `tz` → 422.

```json
{
  "days": [{"date": "2026-11-23", "workouts": 2, "reps": 19}],
  "total_workouts": 47,
  "streak_weeks": 3,
  "this_week": {"week": 48, "workouts": 3},
  "last": {
    "pushups": {"id": "…", "created_at": "2026-11-21T18:10:00Z", "rep_count": 12, "mistakes": ["hip_sag"]},
    "squats": null
  }
}
```

`days` — лише дні з тренуваннями; `total_workouts` — за вікно; `streak_weeks` — тижні поспіль (пн–нд) з тренуванням,
поточний тиждень без тренувань серію не обриває; `this_week.week` — номер тижня ISO; `last` — останній готовий
аналіз кожної вправи або `null`.

## 4. Живий режим: WebSocket `/ws/live`

**Пози рахує браузер** (MediaPipe Tasks Vision JS, `PoseLandmarker`, той самий `pose_landmarker_full.task`,
режим VIDEO), на сервер ідуть лише 33 точки — не відео. **Правила рахує Python** (`core/live.py`), тож
логіка помилок одна для завантаженого відео й живого режиму.

### Клієнт → сервер

```json
{"type": "start", "exercise": "squats", "width": 720, "height": 1280}
{"type": "frame", "t_ms": 1234.5, "landmarks": [[0.51, 0.32, -0.1, 0.98], "… 33 точки: x, y, z, visibility"]}
{"type": "frame", "t_ms": 1301.2, "landmarks": null}
{"type": "stop"}
```

- `x, y` нормалізовані [0, 1], як їх дає MediaPipe; `landmarks: null` — людини в кадрі немає.
- `t_ms` строго зростає; надсилати ≤ 15 кадрів на секунду.

### Сервер → клієнт

```json
{"type": "status", "state": "not_ready", "code": "not_side_view", "text": "Стань боком до камери", "audio": "status_not_side_view.mp3"}
{"type": "status", "state": "ready", "code": "ready", "text": "Можна починати", "audio": "status_ready.mp3"}
{"type": "rep", "count": 3, "rep": {"index": 3, "mistakes": [{"code": "forward_lean", "value": 27.0, "limit": 20, "excess": 7.0}]}}
{"type": "cue", "code": "forward_lean", "text": "Підніми тулуб", "audio": "forward_lean.mp3"}
{"type": "summary", "rep_count": 10, "mistakes": [{"code": "forward_lean", "name": "…", "share": 0.6, "reps": [2, 3, 5]}]}
{"type": "error", "text": "…"}
```

- `status` — лише коли стан змінився. Коди `not_ready`: `no_person` (Не бачу тебе в кадрі),
  `not_full_body` (Відійди, щоб усе тіло було в кадрі), `not_side_view` (Стань боком до камери),
  `not_in_plank` (Стань у планку — лише віджимання).
- `rep` — після кожного завершеного повторення. `cue` — не частіше ніж раз на 4 с і не більше одного
  за повторення (першою — помилка з більшою амплітудою). Обмеження частоти робить `core/live.py`.
- На `stop` сервер шле `summary` і закриває з'єднання.
- `LiveAnalyzer.update` кидає `ValueError`, якщо підхід перевищив межу кадрів (10 хв при 15 кадр/с
  із запасом ×2): сервер шле `error` з цим текстом і закриває з'єднання.
- `audio` — ім'я файлу в `frontend/public/cues/`. Якщо файлу немає — фронт озвучує `text` через
  `speechSynthesis` (`lang = "uk-UA"`), якщо й голосу немає — показує текст великим шрифтом.

### Python API живого аналізу (пише Богдан, викликає Льоша з WebSocket-обробника)

```python
# core/live.py
def landmarks_from_json(points: list | None) -> list | None:
    """[[x, y, z, visibility] × 33] → поза у форматі PoseEstimator.detect; None → None."""

class LiveAnalyzer:
    def __init__(self, exercise: str, frame_size: tuple[int, int]): ...
    def update(self, pose, timestamp_ms: float) -> list[dict]:
        """Один кадр → список повідомлень status / rep / cue (формат вище), часто порожній."""
    def finish(self) -> dict:
        """Повідомлення summary."""
```

### Огляд після живого підходу

Браузер під час підходу пише відео через `MediaRecorder`. На `stop` фронт завантажує його в
`POST /api/analyses` з `source=live` і відкриває той самий екран огляду. Тобто огляд живого підходу
= звичайний аналіз відео, окремого формату немає.
