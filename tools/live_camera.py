"""Живий режим на ноутбуці: вебкамера → MediaPipe → LiveAnalyzer → скелет, лічильник і підказки у вікні.

Те саме, що робить вебзастосунок у живому режимі (docs/team/contract.md §4), але без браузера —
щоб перевіряти core/live.py і як запасне демо. Озвучка — mp3 з frontend/public/cues/ (лише Windows,
без додаткових залежностей); на інших системах підказка тільки текстом.

Використання: python -m tools.live_camera squats|pushups [--camera 0] [--mirror]
Будь-яка клавіша або хрестик вікна — завершити підхід; у терміналі буде підсумок.
"""
import argparse
import sys
import time
from pathlib import Path

import cv2

from core.analysis import EXERCISES
from core.drawing import draw_skeleton
from core.live import LIVE_FPS, LiveAnalyzer
from core.rendering import MISTAKE_COLOR_RGB, TEXT_COLOR_RGB, draw_text_lines, find_font

WINDOW_NAME = "Live analysis"
# cv2.waitKey повертає -1, коли нічого не натиснуто
NO_KEY = -1
CUES_DIR = Path("frontend/public/cues")
# Скільки секунд тримати на екрані останню підказку
CUE_SHOW_S = 2.5
READY_COLOR_RGB = (120, 255, 120)
# Що показати, коли спробу не зараховано (rep.reason з core/rep_scoring.py)
NOT_COUNTED_TEXTS = {
    "mistakes": "Не зараховано: помилки техніки",
    "low_confidence": "Не зараховано: погано тебе видно",
}


def play_audio(path):
    """Програє mp3 без очікування (Windows MCI); на інших системах і без файлу — нічого."""
    if sys.platform != "win32" or not path.is_file():
        return
    import ctypes

    mci = ctypes.windll.winmm.mciSendStringW
    mci("close cue", None, 0, None)
    mci(f'open "{path.resolve()}" type mpegvideo alias cue', None, 0, None)
    mci("play cue", None, 0, None)


def stop_audio():
    """Обірвати підказку, що ще звучить, щоб після закриття вікна не було тиші з запізненням."""
    if sys.platform == "win32":
        import ctypes

        ctypes.windll.winmm.mciSendStringW("close cue", None, 0, None)


class Overlay:
    """Що показувати у вікні: статус, кількість повторень, «не зараховано», остання підказка."""

    def __init__(self):
        self.status = ("Чекаю на камеру…", TEXT_COLOR_RGB)
        self.reps = 0
        self.cue, self.cue_until = None, 0.0
        # Окремо від підказки: одразу після rep «не зараховано» приходить cue з причиною
        self.notice, self.notice_until = None, 0.0

    def handle(self, message, now):
        if message["type"] == "status":
            color = READY_COLOR_RGB if message["state"] == "ready" else MISTAKE_COLOR_RGB
            self.status = (message["text"], color)
            play_audio(CUES_DIR / message["audio"])
        elif message["type"] == "rep":
            self.reps = message["count"]
            if not message.get("counted", True):
                reason = message["rep"].get("reason")
                self.notice, self.notice_until = NOT_COUNTED_TEXTS.get(reason, "Не зараховано"), now + CUE_SHOW_S
        elif message["type"] == "cue":
            self.cue, self.cue_until = message["text"], now + CUE_SHOW_S
            play_audio(CUES_DIR / message["audio"])

    def lines(self, now):
        lines = [self.status, (f"Повторень: {self.reps}", TEXT_COLOR_RGB)]
        if self.notice and now < self.notice_until:
            lines.append((self.notice, MISTAKE_COLOR_RGB))
        if self.cue and now < self.cue_until:
            lines.append((self.cue, MISTAKE_COLOR_RGB))
        return lines


def window_closed():
    """Вікно закрили хрестиком: без цієї перевірки imshow просто відкриває його знову."""
    try:
        return cv2.getWindowProperty(WINDOW_NAME, cv2.WND_PROP_VISIBLE) < 1
    except cv2.error:  # вікна вже немає
        return True


def print_summary(summary, exercise):
    print(f"Повторень зараховано: {summary['rep_count']} із {summary.get('attempts', summary['rep_count'])} спроб")
    if not summary["mistakes"]:
        print("Помилок, що повторюються, немає.")
    for mistake in summary["mistakes"]:
        reps = ", ".join(map(str, mistake["reps"]))
        print(f"- {mistake['name']}: у {mistake['share']:.0%} повторень ({reps}). {exercise.MISTAKE_TIPS[mistake['code']]}")


def open_camera(camera):
    """Відкрити камеру і прочитати перший кадр; без камери або кадрів — зрозуміла помилка."""
    cap = cv2.VideoCapture(camera)
    if not cap.isOpened():
        raise SystemExit(f"Камера {camera} не відкрилася")
    # Розмір — з першого кадру: деякі камери не повідомляють CAP_PROP_FRAME_WIDTH/HEIGHT (дають 0)
    success, first_frame = cap.read()
    if not success:
        cap.release()
        raise SystemExit(f"Камера {camera} не віддає кадрів")
    return cap, first_frame


def run(exercise_name, camera, mirror):
    from core.pose_estimator import PoseEstimator

    cap, first_frame = open_camera(camera)
    frame_size = (first_frame.shape[1], first_frame.shape[0])
    font = find_font(max(18, frame_size[1] // 18))
    estimator = PoseEstimator()
    analyzer = LiveAnalyzer(exercise_name, frame_size)
    overlay = Overlay()
    start = time.monotonic()
    last_estimator_ms = last_analyzer_ms = -1
    cv2.namedWindow(WINDOW_NAME, cv2.WINDOW_NORMAL)
    try:
        while True:
            success, frame = cap.read()
            if not success:
                break
            if mirror:
                frame = cv2.flip(frame, 1)
            now = time.monotonic()
            timestamp_ms = max(int((now - start) * 1000), last_estimator_ms + 1)
            last_estimator_ms = timestamp_ms
            pose = estimator.detect(frame, timestamp_ms)
            # Аналізатор розрахований на ~15 кадрів/с — стільки ж шле браузер
            if timestamp_ms - last_analyzer_ms >= 1000 / LIVE_FPS:
                last_analyzer_ms = timestamp_ms
                for message in analyzer.update(pose, timestamp_ms):
                    overlay.handle(message, now)
            if pose is not None:
                draw_skeleton(frame, pose)
            if font is not None:
                frame = draw_text_lines(frame, overlay.lines(now), font)
            cv2.imshow(WINDOW_NAME, frame)
            # Будь-яка клавіша (незалежно від розкладки) або хрестик — завершити
            if cv2.waitKey(1) != NO_KEY or window_closed():
                break
    finally:
        cap.release()
        estimator.close()
        cv2.destroyAllWindows()
        cv2.waitKey(1)  # на Windows без цього вікно може лишитися висіти
        stop_audio()
    print_summary(analyzer.finish(), EXERCISES[exercise_name])


def main():
    parser = argparse.ArgumentParser(description="Живий аналіз техніки з вебкамери")
    parser.add_argument("exercise", choices=sorted(EXERCISES))
    parser.add_argument("--camera", type=int, default=0, help="номер камери (за замовчуванням 0)")
    parser.add_argument("--mirror", action="store_true", help="дзеркалити зображення (фронтальна камера)")
    args = parser.parse_args()
    run(args.exercise, args.camera, args.mirror)


if __name__ == "__main__":
    main()
