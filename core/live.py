"""Живий аналіз: пози кадр за кадром → статус готовності, повторення, помилки й голосові підказки.

Формат повідомлень — docs/team/contract.md §4. Пози рахує браузер (або tools/live_camera.py), сюди приходять
33 точки на кадр. Помилки перевіряються тими самими summarize + detect_mistakes, що й для
завантаженого відео, тож правила живуть в одному місці — core/exercises/<вправа>.py.
Числа кадрів нижче розраховані на LIVE_FPS кадрів/с (стільки шле браузер за контрактом).
"""
import math
from collections import Counter, deque
from statistics import median

from core.analysis import get_exercise, rep_mistake_details, to_json
from core.drawing import MIN_VISIBILITY
from core.exercises.common import RepResult, mistake_shares
from core.geometry import SIDE_LANDMARKS, key_visibility, pick_side, to_pixels, torso_lean
from core.rep_scoring import LOW_CONFIDENCE, judge_rep
from core.reps import DOWN_LEVEL, MIN_RANGE_DEGREES, RANGE_HIGH_PERCENTILE, RANGE_LOW_PERCENTILE, UP_LEVEL, Rep
from core.series import percentile
from core.smoothing import Landmark

# Скільки кадрів на секунду подавати в LiveAnalyzer (браузер шле стільки ж, docs/team/contract.md §4)
LIVE_FPS = 15
LANDMARK_COUNT = 33
VALUES_PER_LANDMARK = 4  # x, y, z, visibility

# --- Підрахунок повторень ---
# Ковзна медіана кута: 3 кадри ≈ 0.2 с. Медіана прибирає поодинокі стрибки трекінгу (кут 170 → 40 → 170),
# а більше вікно «з'їло» б амплітуду швидких віджимань (повторення ≈ 0.5 с ≈ 7 кадрів)
ANGLE_SMOOTH_FRAMES = 3
# Коротше за це (верх → верх) — не повторення, а шум, поки людина стає на позицію
MIN_REP_FRAMES = 5
# Пороги гістерезису — з перцентилів кута за останні ~10 с, як find_reps рахує їх по всьому відео
RANGE_WINDOW_FRAMES = 150
# Повторення закривається у верхній точці: коли кут упав від піку на стільки градусів
# або стільки кадрів не ріс (людина зупинилась угорі). Закривати на перетині порогу не можна —
# тоді «верх» повторення не потрапить у метрики й «руки не випрямляються» спрацює хибно
PEAK_DROP_DEGREES = 5
PEAK_HOLD_FRAMES = 8

# --- Статус готовності ---
# Новий статус приймаємо, лише якщо він тримається стільки кадрів поспіль (~1 с): поки людина йде
# до місця, стан перескакує «не бачу» → «не все тіло» → «не боком» кілька разів на секунду
STATUS_CONFIRM_FRAMES = LIVE_FPS
# «Готово» не спамить (це кінцевий стан) і відкриває підхід — приймаємо швидко, щоб не загубити
# перше повторення (на датасеті з 1 с затримкою точний підрахунок віджимань падав з 52/67 до 12/67)
READY_CONFIRM_FRAMES = 5
# Між двома статусами «не готовий» — пауза: кожен статус озвучується, і без паузи голос спамить.
# Якщо за паузу стан змінився, після неї приходить уже підсумковий стан. «Готово» — без паузи
STATUS_COOLDOWN_MS = 3000
# Сторону тіла вибираємо більшістю за стільки перших кадрів з людиною
SIDE_PICK_FRAMES = 15
# Камера збоку: відстань між плечима мала порівняно з довжиною корпусу (анфас — ≈ 0.7–0.9)
SIDE_VIEW_MAX_SHOULDER_RATIO = 0.5
STATUS_TEXTS = {
    "no_person": "Не бачу тебе в кадрі",
    "not_full_body": "Відійди, щоб усе тіло було в кадрі",
    "not_side_view": "Стань боком до камери",
    "not_in_plank": "Стань у планку",
    "ready": "Можна починати",
}
READY = "ready"

# --- Підказки ---
CUE_COOLDOWN_MS = 4000

# Межа на кадри в одному підході: контракт обмежує сесію 10 хв при LIVE_FPS, але клієнт може
# слати частіше — запас ×2, далі ValueError (пам'ять росте з кожним кадром)
MAX_SESSION_FRAMES = LIVE_FPS * 60 * 10 * 2


def landmarks_from_json(points):
    """[[x, y, z, visibility] × 33] з WebSocket → поза як у PoseEstimator.detect; None → None.

    ValueError, якщо формат не той (кількість точок, не числа, NaN).
    """
    if points is None:
        return None
    if not isinstance(points, list) or len(points) != LANDMARK_COUNT:
        raise ValueError(f"Очікувалося {LANDMARK_COUNT} точки пози")
    pose = []
    for point in points:
        if not isinstance(point, list) or len(point) != VALUES_PER_LANDMARK or not all(map(_is_number, point)):
            raise ValueError("Кожна точка пози — чотири числа: x, y, z, visibility")
        pose.append(Landmark(*(float(value) for value in point)))
    return pose


def _is_number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        return math.isfinite(float(value))
    except OverflowError:  # ціле з JSON довше за float — від недовіреного клієнта
        return False


class StreamingRepCounter:
    """Онлайн-підрахунок повторень за одним кутом — потокова версія core.reps.find_reps.

    update(index, angle) отримує кадри по одному (NaN — людини немає) і повертає Rep,
    щойно повторення завершилось у верхній точці, інакше None.
    """

    def __init__(self):
        self._recent = deque(maxlen=ANGLE_SMOOTH_FRAMES)
        self._window = deque(maxlen=RANGE_WINDOW_FRAMES)
        self._values = {}  # кадр → згладжений кут
        # На відміну від find_reps (відео може початися посеред руху), живий підхід починається
        # вгорі: статус «готово» вимагає стояти / бути в планці. Поки людина нерухома, порогів ще
        # немає (діапазон кута < MIN_RANGE_DEGREES), тому верх відстежуємо й без них
        self._state = "up"
        self._peak = self._start = self._bottom = None
        self._pending = None  # (start, bottom) повторення, у якого ще шукаємо верхню точку кінця
        # Останні робочі пороги: якщо людина довго тримає низ, вікно «схлопується» (діапазон
        # < MIN_RANGE_DEGREES), і без них лічильник перестав би бачити підйом
        self._last_thresholds = None

    def update(self, index, angle):
        if math.isnan(angle):
            return None
        self._recent.append(angle)
        value = median(self._recent)
        self._values[index] = value
        self._window.append(value)
        if self._peak is None:
            self._peak = index
        thresholds = self._thresholds()
        if thresholds is not None:
            self._last_thresholds = thresholds
        else:
            thresholds = self._last_thresholds
        if thresholds is None:  # людина ще не рухалась: просто стежимо за верхом
            if value > self._values[self._peak]:
                self._peak = index
            return None
        down, up = thresholds

        if self._state == "down":
            if value < self._values[self._bottom]:
                self._bottom = index
            if value > up:
                self._pending = (self._start, self._bottom)
                self._state, self._peak = "up", index
            return None

        # up: стежимо за піком; він і кінець завершеного повторення, і початок наступного
        if value > self._values[self._peak]:
            self._peak = index
        finished = None
        peak_value = self._values[self._peak]
        if self._pending is not None and (
            value <= peak_value - PEAK_DROP_DEGREES or index - self._peak >= PEAK_HOLD_FRAMES
        ):
            finished = self.flush()
        if value < down:
            self._state, self._start, self._bottom = "down", self._peak, index
        return finished

    def flush(self):
        """Повторення, що чекає на верхню точку, — закрити зараз (кінець підходу); інакше None."""
        if self._pending is None:
            return None
        start, bottom = self._pending
        self._pending = None
        if self._peak - start < MIN_REP_FRAMES:
            return None
        return Rep(start, bottom, self._peak)

    def _thresholds(self):
        low = percentile(self._window, RANGE_LOW_PERCENTILE)
        high = percentile(self._window, RANGE_HIGH_PERCENTILE)
        if math.isnan(low) or high - low < MIN_RANGE_DEGREES:
            return None
        return low + DOWN_LEVEL * (high - low), low + UP_LEVEL * (high - low)


class LiveAnalyzer:
    """Один живий підхід: update() на кожен кадр → повідомлення status / rep / cue, finish() → summary.

    Кожне завершене повторення — це спроба; зараховується вона чи ні, вирішує core/rep_scoring.py
    (впевненість трекінгу й зважені помилки). У повідомленні rep `count` — лише зараховані.
    """

    def __init__(self, exercise, frame_size):
        self._name = exercise
        self._exercise = get_exercise(exercise)
        self._frame_size = frame_size
        self._counter = StreamingRepCounter()
        self._series = {name: [] for name in self._exercise.SERIES_NAMES}
        # Найменша visibility ключових точок сторони тіла по кадрах (NaN — людини немає)
        self._visibility = []
        self._side = None
        self._side_votes = Counter()
        self._status = None
        self._started = False
        self._candidate, self._candidate_frames = None, 0
        self._last_status_ms = -math.inf
        self._attempts = []  # (RepResult, RepJudgement) для кожної спроби
        self._last_cue_ms = -math.inf

    def update(self, pose, timestamp_ms):
        """Один кадр (поза або None) → список повідомлень за docs/team/contract.md §4 (часто порожній).

        ValueError, якщо підхід перевищив MAX_SESSION_FRAMES кадрів — сесію треба закрити.
        """
        if len(self._series[self._exercise.REP_ANGLE]) >= MAX_SESSION_FRAMES:
            raise ValueError("Підхід задовгий — почни новий")
        if pose is not None:
            self._vote_side(pose)
        messages = []
        status = self._confirm_status(self._status_code(pose), timestamp_ms)
        if status is not None:
            messages.append(status)

        # «Готово» лише відкриває підхід: далі рахуємо всі кадри з людиною, навіть якщо статус
        # змінився (трекінг на мить загубив людину, вона вийшла краєм з кадру) — статус тоді
        # лише підказка користувачу, а не причина викинути повторення
        if self._status == READY:
            self._started = True
        tracked = self._started and pose is not None
        angles = self._angles(pose) if tracked else dict.fromkeys(self._series, math.nan)
        index = len(self._series[self._exercise.REP_ANGLE])
        for name, value in angles.items():
            self._series[name].append(value)
        self._visibility.append(self._key_visibility(pose) if tracked else math.nan)

        rep = self._counter.update(index, angles[self._exercise.REP_ANGLE])
        if rep is not None:
            messages += self._on_rep(rep, timestamp_ms)
        return messages

    def finish(self):
        """Кінець підходу → повідомлення summary (незакрите повторення теж рахується)."""
        rep = self._counter.flush()
        if rep is not None:
            self._check_rep(rep)
        # Спроби, де людину погано видно, у статистику помилок не беремо — їхнім метрикам не віримо.
        # Номери в `reps` — номери спроб (як rep.index у повідомленнях rep)
        reliable = [
            (number, result)
            for number, (result, judgement) in enumerate(self._attempts, start=1)
            if judgement.reason != LOW_CONFIDENCE
        ]
        results = [result for _, result in reliable]
        shares = mistake_shares(results)
        mistakes = [
            {
                "code": code,
                "name": self._exercise.MISTAKE_NAMES[code],
                "share": shares[code],
                "reps": [number for number, result in reliable if code in result.mistakes],
            }
            for code in self._exercise.video_mistakes(results)
        ]
        return to_json({
            "type": "summary",
            "rep_count": self._counted_reps(),
            "attempts": len(self._attempts),
            "mistakes": mistakes,
        })

    # --- повторення й підказки ---

    def _on_rep(self, rep, timestamp_ms):
        result, judgement = self._check_rep(rep)
        # Людину погано видно — метрикам не віримо: помилок не показуємо й не озвучуємо
        reliable = judgement.reason != LOW_CONFIDENCE
        details = rep_mistake_details(self._exercise, result.metrics, result.mistakes) if reliable else []
        messages = [to_json({
            "type": "rep",
            "count": self._counted_reps(),
            "counted": judgement.counted,
            "rep": {
                "index": len(self._attempts),
                "mistakes": details,
                # Униз, а не до найближчого: зараховане 0.996 не повинно виглядати як 1.0
                "penalty": math.floor(judgement.penalty * 100) / 100,
                "reason": judgement.reason,
            },
        })]
        if reliable:
            cue = self._pick_cue(details, timestamp_ms)
            if cue is not None:
                messages.append(cue)
        return messages

    def _check_rep(self, rep):
        """Ті самі метрики й правила, що й для завантаженого відео (common.analyze_reps),
        плюс вердикт, чи зараховувати спробу (core/rep_scoring.py)."""
        rep_series = {name: values[rep.start:rep.end + 1] for name, values in self._series.items()}
        detected = sum(not math.isnan(v) for v in rep_series[self._exercise.REP_ANGLE])
        metrics = self._exercise.summarize(rep_series, detected, self._side)
        result = RepResult(rep, metrics, self._exercise.detect_mistakes(metrics))
        visibilities = self._visibility[rep.start:rep.end + 1]
        judgement = judge_rep(self._exercise, metrics, result.mistakes, rep_series, visibilities)
        self._attempts.append((result, judgement))
        return result, judgement

    def _counted_reps(self):
        return sum(judgement.counted for _, judgement in self._attempts)

    def _key_visibility(self, pose):
        """Найменша visibility точок, без яких вправу не оцінити (KEY_POINTS вправи)."""
        return key_visibility(pose, self._side, self._exercise.KEY_POINTS)

    def _pick_cue(self, details, timestamp_ms):
        """Не більше однієї підказки на повторення й не частіше за CUE_COOLDOWN_MS; першою — більша амплітуда."""
        if not details or timestamp_ms - self._last_cue_ms < CUE_COOLDOWN_MS:
            return None
        worst = max(details, key=lambda detail: detail["excess"])
        self._last_cue_ms = timestamp_ms
        code = worst["code"]
        return {"type": "cue", "code": code, "text": self._exercise.MISTAKE_CUES[code], "audio": f"{code}.mp3"}

    def _angles(self, pose):
        series = self._exercise.angle_series([pose], self._frame_size, self._side)
        return {name: values[0] for name, values in series.items()}

    # --- статус готовності ---

    def _vote_side(self, pose):
        if self._side is None or sum(self._side_votes.values()) < SIDE_PICK_FRAMES:
            self._side_votes[pick_side(pose)] += 1
            self._side = self._side_votes.most_common(1)[0][0]

    def _status_code(self, pose):
        if pose is None:
            return "no_person"
        side = SIDE_LANDMARKS[self._side]
        for name in self._exercise.KEY_POINTS:
            point = pose[side[name]]
            if point.visibility < MIN_VISIBILITY or not (0 <= point.x <= 1 and 0 <= point.y <= 1):
                return "not_full_body"
        if not self._is_side_view(pose):
            return "not_side_view"
        plank_min = getattr(self._exercise, "MIN_PLANK_TORSO_LEAN", None)
        if plank_min is not None and not torso_lean(pose, self._frame_size, self._side) >= plank_min:
            return "not_in_plank"
        return READY

    def _is_side_view(self, pose):
        left, right = SIDE_LANDMARKS["left"], SIDE_LANDMARKS["right"]
        shoulders = [to_pixels(pose[s["shoulder"]], self._frame_size) for s in (left, right)]
        hips = [to_pixels(pose[s["hip"]], self._frame_size) for s in (left, right)]
        shoulder_mid = _midpoint(*shoulders)
        hip_mid = _midpoint(*hips)
        torso = math.dist(shoulder_mid, hip_mid)
        if torso == 0:
            return True
        return math.dist(*shoulders) / torso <= SIDE_VIEW_MAX_SHOULDER_RATIO

    def _confirm_status(self, code, timestamp_ms):
        """Повідомлення status, коли новий стан протримався STATUS_CONFIRM_FRAMES кадрів
        (READY_CONFIRM_FRAMES для «готово») і минула пауза STATUS_COOLDOWN_MS після попереднього
        статусу (крім «готово»); інакше None."""
        if code == self._status:
            self._candidate, self._candidate_frames = None, 0
            return None
        if code == self._candidate:
            self._candidate_frames += 1
        else:
            self._candidate, self._candidate_frames = code, 1
        needed = READY_CONFIRM_FRAMES if code == READY else STATUS_CONFIRM_FRAMES
        if self._candidate_frames < needed:
            return None
        # Під час паузи кандидат лишається й «дозріває»: після паузи прийде саме він
        if code != READY and timestamp_ms - self._last_status_ms < STATUS_COOLDOWN_MS:
            return None
        self._status, self._candidate, self._candidate_frames = code, None, 0
        self._last_status_ms = timestamp_ms
        return {
            "type": "status",
            "state": "ready" if code == READY else "not_ready",
            "code": code,
            "text": STATUS_TEXTS[code],
            "audio": f"status_{code}.mp3",
        }


def _midpoint(a, b):
    return (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
