"""Робота з рядами значень по кадрах, де NaN означає «людини в кадрі немає»."""
import math

# Довші пропуски не заповнюємо: за секунду людина могла зробити що завгодно
MAX_GAP_FRAMES = 10
SMOOTH_WINDOW = 5


def percentile(values, q):
    """Перцентиль q (0–100) без NaN; NaN, якщо значень немає."""
    clean = sorted(v for v in values if not math.isnan(v))
    if not clean:
        return math.nan
    position = (len(clean) - 1) * q / 100
    lower = math.floor(position)
    upper = math.ceil(position)
    return clean[lower] + (clean[upper] - clean[lower]) * (position - lower)


def fill_gaps(values, max_gap=MAX_GAP_FRAMES):
    """Лінійно заповнює короткі пропуски (NaN) між відомими значеннями; повертає новий список."""
    filled = list(values)
    known = [i for i, v in enumerate(values) if not math.isnan(v)]
    for left, right in zip(known, known[1:]):
        gap = right - left - 1
        if 0 < gap <= max_gap:
            step = (values[right] - values[left]) / (gap + 1)
            for offset in range(1, gap + 1):
                filled[left + offset] = values[left] + step * offset
    return filled


def smooth(values, window=SMOOTH_WINDOW):
    """Ковзне середнє з вікном по центру; NaN у вікні ігноруються, порожнє вікно дає NaN."""
    half = window // 2
    result = []
    for i in range(len(values)):
        neighbours = [v for v in values[max(0, i - half):i + half + 1] if not math.isnan(v)]
        result.append(sum(neighbours) / len(neighbours) if neighbours else math.nan)
    return result
