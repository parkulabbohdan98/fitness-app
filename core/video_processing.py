from pathlib import Path

import cv2

from core.drawing import draw_skeleton
from core.landmarks_csv import LandmarksCsvWriter
from core.pose_estimator import PoseEstimator
from core.smoothing import LandmarkSmoother

PROCESSED_DIR = Path("data/processed")
WINDOW_NAME = "Pose Detection"
DEFAULT_FPS = 30
ESC_KEY = 27
TOGGLE_SMOOTHING_KEY = ord("s")


def output_paths(video_path, processed_dir=PROCESSED_DIR):
    """CSV і відео зі скелетом кладуться в data/processed/<вправа>/ з тією ж назвою, що й відео."""
    video_path = Path(video_path)
    output_dir = Path(processed_dir) / video_path.parent.name
    csv_path = output_dir / (video_path.stem + ".csv")
    skeleton_path = output_dir / (video_path.stem + "_skeleton.mp4")
    return csv_path, skeleton_path


def _open_window():
    cv2.namedWindow(WINDOW_NAME, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(WINDOW_NAME, 960, 540)
    cv2.moveWindow(WINDOW_NAME, 100, 50)
    cv2.setWindowProperty(WINDOW_NAME, cv2.WND_PROP_TOPMOST, 1)


def process_video(video_path, show=True, save_skeleton=True, processed_dir=PROCESSED_DIR):
    """Проганяє відео через MediaPipe, пише точки в CSV і (за бажанням) відео зі скелетом.

    show=True відкриває вікно й програє відео в реальному часі (Esc зупиняє,
    's' перемикає сирий / згладжений скелет); для масової обробки show=False —
    тоді кадри йдуть так швидко, як рахує модель.
    Згладжується лише намальований скелет, у CSV завжди пишуться сирі точки.
    Повертає шлях до CSV.
    """
    video_path = Path(video_path)
    csv_path, skeleton_path = output_paths(video_path, processed_dir)
    csv_path.parent.mkdir(parents=True, exist_ok=True)

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise RuntimeError(f"Відео не відкрилося: {video_path}")

    video_fps = cap.get(cv2.CAP_PROP_FPS)
    if video_fps <= 0:
        video_fps = DEFAULT_FPS
    frame_size = (
        int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
        int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
    )

    # Новий estimator на кожне відео: режим VIDEO вимагає, щоб час кадрів лише зростав
    estimator = PoseEstimator()
    csv_writer = None
    video_writer = None
    draws_skeleton = show or save_skeleton
    smoother = LandmarkSmoother(*frame_size) if draws_skeleton else None
    smoothing_enabled = True
    if show:
        _open_window()

    # Пишемо в .part і перейменовуємо лише в кінці: перерваний запуск не лишить
    # обрізаний CSV, який пакетна обробка потім вважала б готовим
    partial_csv_path = csv_path.with_name(csv_path.name + ".part")

    try:
        csv_writer = LandmarksCsvWriter(partial_csv_path, video_path.name, frame_size)
        if save_skeleton:
            video_writer = cv2.VideoWriter(
                str(skeleton_path), cv2.VideoWriter_fourcc(*"mp4v"), video_fps, frame_size
            )
            if not video_writer.isOpened():
                raise RuntimeError(f"Не вдалося створити відео: {skeleton_path}")

        frame_index = 0
        while True:
            success, frame = cap.read()
            if not success:
                break

            frame_index += 1
            frame_timestamp_ms = int(frame_index * 1000 / video_fps)

            pose = estimator.detect(frame, frame_timestamp_ms)
            csv_writer.write_frame(frame_index, frame_timestamp_ms, pose)
            if pose is not None and draws_skeleton:
                # фільтр оновлюємо завжди, щоб при перемиканні не було стрибка
                smoothed_pose = smoother(pose, frame_timestamp_ms)
                draw_skeleton(frame, smoothed_pose if smoothing_enabled else pose)
            if show:
                mode = "smoothed (One Euro)" if smoothing_enabled else "raw"
                cv2.putText(frame, f"{mode} - 's' to toggle", (10, 30),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 255), 2)

            if video_writer is not None:
                video_writer.write(frame)
            if show:
                cv2.imshow(WINDOW_NAME, frame)
                key = cv2.waitKey(int(1000 / video_fps)) & 0xFF
                if key == ESC_KEY:
                    break
                if key == TOGGLE_SMOOTHING_KEY:
                    smoothing_enabled = not smoothing_enabled
    finally:
        cap.release()
        estimator.close()
        if csv_writer is not None:
            csv_writer.close()
        if video_writer is not None:
            video_writer.release()
        if show:
            cv2.destroyAllWindows()

    partial_csv_path.replace(csv_path)
    return csv_path
