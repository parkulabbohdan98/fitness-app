"""Ручна розмітка кількості повторень: програє відео, людина тисне клавішу на кожне повторення.

Запуск з кореня репозиторію:
    python -m tools.label_reps squats --by <ім'я>          # усі ще не розмічені відео
    python -m tools.label_reps squats --by <ім'я> --redo   # переглянути й розмічені
    python -m tools.label_reps squats --video subject_002_squat_bad_side

Клавіші у вікні:
    Пробіл — +1 повторення (тиснути, коли людина повернулась у верхню точку)
    0–9 — набрати число цифрами (якщо рахуєш очима; має перевагу над пробілами)
    Backspace / u — −1 (або стерти набрану цифру)        p — пауза        r — почати відео спочатку (лічильник з нуля)
    , / . — повільніше / швидше
    Enter — зберегти й перейти до наступного    n — пропустити (не впевнений)    Esc — вийти

Результат пишеться в data/labels/<вправа>.csv (стовпці rep_count і rep_count_by; решта рядків і стовпців
зберігаються). Відео з data/exclude.txt пропускаються. Повторення, обрізане на початку чи в кінці
відео, не рахуйте — алгоритм його теж не рахує.
"""
import argparse
import csv
import sys
from pathlib import Path

import cv2

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.dataset import RAW_DIR, is_excluded, load_excluded  # noqa: E402

VIDEO_EXTENSIONS = {".mp4", ".avi", ".mov", ".mkv"}
LABEL_FIELDS = ["video", "rep_count", "rep_count_by", "verdict", "mistakes", "confidence", "labeled_by", "note"]
WINDOW_NAME = "Label reps"
DEFAULT_FPS = 30
SPEEDS = [0.25, 0.5, 1.0, 1.5, 2.0]

ESC_KEY, ENTER_KEYS, BACKSPACE_KEY = 27, {10, 13}, 8


def read_labels(path):
    """Рядки розмітки за назвою відео та порядок стовпців (стовпці з LABEL_FIELDS додаються)."""
    if not path.exists():
        return {}, list(LABEL_FIELDS)
    with open(path, newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        rows = {row["video"]: row for row in reader}
        fields = list(reader.fieldnames)
    fields += [field for field in LABEL_FIELDS if field not in fields]
    return rows, fields


def write_labels(path, rows, fields):
    """Пише через тимчасовий файл, щоб збій посеред запису не зіпсував розмітку."""
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_suffix(".csv.part")
    with open(part, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        for video in sorted(rows):
            writer.writerow({field: rows[video].get(field, "") for field in fields})
    part.replace(path)


def verdict_from_name(stem):
    """good/bad з назви файлу датасету присідань (subject_NNN_squat_good_side), інакше порожньо."""
    for verdict in ("good", "bad"):
        if f"_{verdict}_" in stem or stem.endswith(f"_{verdict}"):
            return verdict
    return ""


def draw_overlay(frame, count, typed, confirm_zero, speed, paused, position, total):
    # cv2.putText не вміє кирилицю, тому підказки у вікні англійською
    if confirm_zero:
        first = "Save 0 reps? Enter = yes, any other key = back"
    elif typed:
        first = f"reps: {typed} (typed)"
    else:
        first = f"reps: {count}"
    lines = [
        first,
        f"speed x{speed}{'  PAUSED' if paused else ''}   frame {position}/{total}",
        "Space +1  Bksp -1  0-9 type number  p pause  r restart  ,/. speed  Enter save  n skip  Esc quit",
    ]
    for i, text in enumerate(lines):
        scale = 1.2 if i == 0 else 0.6
        y = 40 + i * 32
        cv2.putText(frame, text, (15, y), cv2.FONT_HERSHEY_SIMPLEX, scale, (0, 0, 0), 4, cv2.LINE_AA)
        cv2.putText(frame, text, (15, y), cv2.FONT_HERSHEY_SIMPLEX, scale, (0, 255, 255), 2, cv2.LINE_AA)


def label_video(video_path):
    """Програє відео; повертає кількість повторень, None (пропустити) або "quit"."""
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        print(f"Відео не відкрилося: {video_path}")
        return None
    fps = cap.get(cv2.CAP_PROP_FPS) or DEFAULT_FPS
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    count, speed_index, paused = 0, SPEEDS.index(1.0), False
    typed = ""  # число, набране цифрами (замість натискань пробілу)
    confirm_zero = False  # Enter при нулі — перепитуємо, бо найчастіше це забутий пробіл
    frame = None
    try:
        while True:
            if not paused or frame is None:
                ok, next_frame = cap.read()
                if ok:
                    frame = next_frame
                else:
                    paused = True  # кінець відео: стоїмо на останньому кадрі, чекаємо Enter
            if frame is None:
                return None
            shown = frame.copy()
            position = int(cap.get(cv2.CAP_PROP_POS_FRAMES))
            draw_overlay(shown, count, typed, confirm_zero, SPEEDS[speed_index], paused, position, total)
            cv2.imshow(WINDOW_NAME, shown)

            delay = max(1, int(1000 / (fps * SPEEDS[speed_index])))
            key = cv2.waitKey(30 if paused else delay) & 0xFF
            if key == 255:  # нічого не натиснуто
                continue
            if confirm_zero:
                if key in ENTER_KEYS:
                    return 0
                confirm_zero = False
                continue
            if key == ord(" "):
                count += 1
            elif ord("0") <= key <= ord("9"):
                typed = (typed + chr(key)).lstrip("0") or "0"
            elif key in (BACKSPACE_KEY, ord("u")):
                if typed:
                    typed = typed[:-1]
                else:
                    count = max(0, count - 1)
            elif key == ord("p"):
                paused = not paused
            elif key == ord("r"):
                cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                count, typed, paused, frame = 0, "", False, None
            elif key == ord(","):
                speed_index = max(0, speed_index - 1)
            elif key == ord("."):
                speed_index = min(len(SPEEDS) - 1, speed_index + 1)
            elif key in ENTER_KEYS:
                result = int(typed) if typed else count
                if result == 0:
                    confirm_zero = True
                else:
                    return result
            elif key == ord("n"):
                return None
            elif key == ESC_KEY:
                return "quit"
    finally:
        cap.release()


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("exercise", help="папка у data/raw/, напр. squats")
    parser.add_argument("--by", required=True, help="хто розмічає (пишеться в labeled_by)")
    parser.add_argument("--video", help="лише одне відео (назва без розширення)")
    parser.add_argument("--redo", action="store_true", help="показувати й уже розмічені відео")
    args = parser.parse_args()

    labels_path = Path("data/labels") / f"{args.exercise}.csv"
    rows, fields = read_labels(labels_path)
    excluded = load_excluded()
    videos = sorted(
        path for path in (RAW_DIR / args.exercise).iterdir()
        if path.suffix.lower() in VIDEO_EXTENSIONS and not is_excluded(path, excluded)
    )
    if args.video:
        videos = [path for path in videos if path.stem == args.video]
    elif not args.redo:
        videos = [path for path in videos if not rows.get(path.stem, {}).get("rep_count")]
    if not videos:
        raise SystemExit("Немає відео для розмітки")

    cv2.namedWindow(WINDOW_NAME, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(WINDOW_NAME, 960, 540)
    try:
        for number, video in enumerate(videos, start=1):
            print(f"[{number}/{len(videos)}] {video.name}")
            result = label_video(video)
            if result == "quit":
                break
            if result is None:
                print("  пропущено")
                continue
            row = rows.setdefault(video.stem, {"video": video.stem})
            row["rep_count"] = str(result)
            row["rep_count_by"] = args.by
            if not row.get("verdict"):
                # Вердикт із назви файлу датасету — не перевірений людиною
                row["verdict"] = verdict_from_name(video.stem)
                row["labeled_by"] = row.get("labeled_by") or "dataset-name"
                row["confidence"] = row.get("confidence") or "medium"
            write_labels(labels_path, rows, fields)  # після кожного відео, щоб нічого не втратити
            print(f"  повторень: {result}")
    finally:
        cv2.destroyAllWindows()
    print(f"Розмітка: {labels_path}")


if __name__ == "__main__":
    main()
