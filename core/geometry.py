import math
from collections import Counter

MIN_VISIBILITY = 0.5

# Індекси точок BlazePose для кожної сторони тіла
SIDE_LANDMARKS = {
    "left": {"ear": 7, "shoulder": 11, "elbow": 13, "wrist": 15, "hip": 23, "knee": 25, "ankle": 27},
    "right": {"ear": 8, "shoulder": 12, "elbow": 14, "wrist": 16, "hip": 24, "knee": 26, "ankle": 28},
}

# Стопа окремо від SIDE_LANDMARKS: pick_side усереднює visibility по SIDE_LANDMARKS, а стопи
# видно гірше — вибір сторони тіла не повинен від них залежати
FOOT_LANDMARKS = {
    "left": {"heel": 29, "toe": 31},
    "right": {"heel": 30, "toe": 32},
}

# Кут рахується у середній точці трійки
JOINT_ANGLES = {
    "knee": ("hip", "knee", "ankle"),
    "hip": ("shoulder", "hip", "knee"),
    "elbow": ("shoulder", "elbow", "wrist"),
    "body_line": ("shoulder", "hip", "ankle"),
    "neck": ("ear", "shoulder", "hip"),
}


def angle_between(a, b, c):
    """Кут у точці b між відрізками b→a і b→c, у градусах від 0 до 180."""
    bax, bay = a[0] - b[0], a[1] - b[1]
    bcx, bcy = c[0] - b[0], c[1] - b[1]
    norm = math.hypot(bax, bay) * math.hypot(bcx, bcy)
    if norm == 0:
        return math.nan
    cos_angle = (bax * bcx + bay * bcy) / norm
    # Захист від похибки округлення, через яку acos отримує 1.0000000002
    cos_angle = max(-1.0, min(1.0, cos_angle))
    return math.degrees(math.acos(cos_angle))


def angle_from_vertical(bottom, top):
    """Нахил відрізка bottom→top від вертикалі: 0 — стоїть рівно, 90 — лежить горизонтально."""
    dx = top[0] - bottom[0]
    dy = top[1] - bottom[1]
    if dx == 0 and dy == 0:
        return math.nan
    # У кадрі вісь y спрямована вниз, тому «вгору» — це від'ємний dy
    return math.degrees(math.atan2(abs(dx), -dy))


def to_pixels(landmark, frame_size):
    """Переводить нормовані координати [0,1] у пікселі, щоб кути не спотворювались пропорціями кадру."""
    width, height = frame_size
    return landmark.x * width, landmark.y * height


def _visible_points(pose, frame_size, side, names):
    """Повертає точки у пікселях або None, якщо хоч одна з них погано видима."""
    landmarks = [pose[SIDE_LANDMARKS[side][name]] for name in names]
    if any(landmark.visibility < MIN_VISIBILITY for landmark in landmarks):
        return None
    return [to_pixels(landmark, frame_size) for landmark in landmarks]


def joint_angle(pose, frame_size, joint, side):
    """Кут суглоба з JOINT_ANGLES для сторони "left" або "right"; NaN, якщо точки погано видимі."""
    points = _visible_points(pose, frame_size, side, JOINT_ANGLES[joint])
    if points is None:
        return math.nan
    return angle_between(*points)


def torso_lean(pose, frame_size, side):
    """Нахил корпусу (лінія стегно→плече) від вертикалі; NaN, якщо точки погано видимі."""
    points = _visible_points(pose, frame_size, side, ("hip", "shoulder"))
    if points is None:
        return math.nan
    return angle_from_vertical(*points)


def thigh_angle(pose, frame_size, side):
    """Нахил стегна (стегно→коліно) від горизонталі зі знаком; NaN, якщо точки погано видимі.

    90 — стоїть, 0 — стегно паралельне підлозі, < 0 — таз нижче колін (глибше паралелі).
    Не залежить від того, у який бік повернута людина.
    """
    points = _visible_points(pose, frame_size, side, ("hip", "knee"))
    if points is None:
        return math.nan
    hip, knee = points
    # y у кадрі росте вниз: таз вище коліна = hip_y < knee_y = додатний кут
    return math.degrees(math.atan2(knee[1] - hip[1], abs(knee[0] - hip[0])))


def shin_lean(pose, frame_size, side):
    """Нахил гомілки (щиколотка→коліно) від вертикалі; NaN, якщо точки погано видимі."""
    points = _visible_points(pose, frame_size, side, ("ankle", "knee"))
    if points is None:
        return math.nan
    return angle_from_vertical(*points)


def foot_angle(pose, frame_size, side):
    """Нахил стопи (п'ята→носок) від горизонталі зі знаком; NaN, якщо п'яту чи носок погано видно.

    0 — стопа рівно на підлозі, > 0 — п'ята вище носка (п'ята відривається).
    Абсолютне значення залежить від нахилу камери, тому правила порівнюють його зі стоячою позою.
    """
    landmarks = [pose[FOOT_LANDMARKS[side][name]] for name in ("heel", "toe")]
    if any(landmark.visibility < MIN_VISIBILITY for landmark in landmarks):
        return math.nan
    heel, toe = (to_pixels(landmark, frame_size) for landmark in landmarks)
    # y у кадрі росте вниз: п'ята вище носка = heel_y < toe_y = додатний кут
    return math.degrees(math.atan2(toe[1] - heel[1], abs(toe[0] - heel[0])))


def key_visibility(pose, side, names):
    """Найменша visibility точок names сторони тіла (впевненість, що їх усі видно); NaN без пози."""
    if pose is None:
        return math.nan
    return min(pose[SIDE_LANDMARKS[side][name]].visibility for name in names)


def body_line_bend(pose, frame_size, side):
    """Згин лінії плече–стегно–щиколотка в градусах зі знаком; NaN, якщо точки погано видимі.

    0 — тіло пряме, > 0 — таз провисає до підлоги, < 0 — таз задертий угору.
    Знак не залежить від того, у який бік повернута людина.
    Якщо щиколотку не видно (камера низько, ступні поза кадром), лінію ведемо до коліна:
    у віджиманні ноги прямі, тож коліно лежить на тій самій лінії.
    """
    points = (
        _visible_points(pose, frame_size, side, ("shoulder", "hip", "ankle"))
        or _visible_points(pose, frame_size, side, ("shoulder", "hip", "knee"))
    )
    if points is None:
        return math.nan
    shoulder, hip, ankle = points
    bend = 180 - angle_between(shoulder, hip, ankle)

    # Векторний добуток показує, з якого боку лінії плече→щиколотка лежить стегно.
    # Лінію завжди ведемо зліва направо, тоді додатний добуток = стегно нижче лінії (y росте вниз).
    line_x, line_y = ankle[0] - shoulder[0], ankle[1] - shoulder[1]
    if line_x < 0:
        line_x, line_y = -line_x, -line_y
    cross = line_x * (hip[1] - shoulder[1]) - line_y * (hip[0] - shoulder[0])
    return bend if cross >= 0 else -bend


def pick_side(pose):
    """Вибирає сторону тіла, яку камера бачить краще (за середньою visibility)."""
    def mean_visibility(side):
        indices = SIDE_LANDMARKS[side].values()
        return sum(pose[i].visibility for i in indices) / len(indices)

    return "left" if mean_visibility("left") >= mean_visibility("right") else "right"


# Збоку плечі майже накладаються одне на одне; спереду між ними — ширина плечей, порівнянна з торсом
SIDE_VIEW_MAX_SHOULDER_RATIO = 0.5


def is_side_view(pose, frame_size):
    """Чи стоїть людина боком до камери: відстань між плечима ≤ половини довжини торсу (у пікселях)."""
    left, right = SIDE_LANDMARKS["left"], SIDE_LANDMARKS["right"]
    shoulders = [to_pixels(pose[s["shoulder"]], frame_size) for s in (left, right)]
    hips = [to_pixels(pose[s["hip"]], frame_size) for s in (left, right)]
    shoulder_mid = _midpoint(*shoulders)
    hip_mid = _midpoint(*hips)
    torso = math.dist(shoulder_mid, hip_mid)
    if torso == 0:
        return True
    return math.dist(*shoulders) / torso <= SIDE_VIEW_MAX_SHOULDER_RATIO


def side_view_share(poses, frame_size):
    """Частка кадрів з людиною, де вона боком до камери; NaN — людини немає в жодному кадрі."""
    flags = [is_side_view(pose, frame_size) for pose in poses if pose is not None]
    return sum(flags) / len(flags) if flags else math.nan


def _midpoint(a, b):
    return (a[0] + b[0]) / 2, (a[1] + b[1]) / 2


def video_side(poses):
    """Сторона, яку камера бачить краще в більшості кадрів — одна на все відео, щоб графік не стрибав."""
    sides = Counter(pick_side(pose) for pose in poses if pose is not None)
    if not sides:
        raise ValueError("У відео не знайдено жодної пози")
    return sides.most_common(1)[0][0]
