"""Робота з датасетом data/raw/: які відео виключені (data/exclude.txt)."""
from pathlib import Path

RAW_DIR = Path("data/raw")
EXCLUDE_FILE = Path("data/exclude.txt")


def load_excluded(path=EXCLUDE_FILE):
    """Множина виключених відео як рядки «<вправа>/<файл>» (шляхи відносно data/raw/)."""
    path = Path(path)
    if not path.exists():
        return set()
    excluded = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            excluded.add(Path(line).as_posix())
    return excluded


def is_excluded(video_path, excluded):
    """Чи відео data/raw/<вправа>/<файл> є у виключених (порівнюються папка вправи й ім'я файлу)."""
    video_path = Path(video_path)
    return f"{video_path.parent.name}/{video_path.name}" in excluded


def excluded_stems(exercise, excluded):
    """Імена виключених відео вправи без розширення — так відео названі в data/labels/*.csv."""
    return {Path(item).stem for item in excluded if Path(item).parent.name == exercise}
