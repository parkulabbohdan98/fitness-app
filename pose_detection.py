import cv2
from pathlib import Path

from core.pose_estimator import PoseEstimator
from core.drawing import draw_skeleton
from core.landmarks_csv import LandmarksCsvWriter
from core.smoothing import LandmarkSmoother

VIDEO_PATH = "data/raw/pushups/64f7ef6d-5a82-48e1-b75f-cca64f151315.mp4"
WINDOW_NAME = "Pose Detection"
TOGGLE_SMOOTHING_KEY = ord("s")
# Відео зі скелетом потрібне лише для візуальної перевірки; при масовій обробці вимикати
SAVE_SKELETON_VIDEO = True
video_path = Path(VIDEO_PATH)
output_dir = Path("data/processed") / video_path.parent.name
csv_path = output_dir / (video_path.stem + ".csv")
skeleton_video_path = output_dir / (video_path.stem + "_skeleton.mp4")

estimator = PoseEstimator()

cap = cv2.VideoCapture(VIDEO_PATH)
if not cap.isOpened():
    raise RuntimeError(f"Відео не відкрилося: {VIDEO_PATH}")

video_fps = cap.get(cv2.CAP_PROP_FPS)
if video_fps <= 0:
    video_fps = 30
frame_index = 0
frame_size = (
    int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
    int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
)
output_dir.mkdir(parents=True, exist_ok=True)
csv_writer = None
video_writer = None

smoother = LandmarkSmoother(*frame_size)
smoothing_enabled = True

cv2.namedWindow(WINDOW_NAME, cv2.WINDOW_NORMAL)
cv2.resizeWindow(WINDOW_NAME, 960, 540)
cv2.moveWindow(WINDOW_NAME, 100, 50)
cv2.setWindowProperty(WINDOW_NAME, cv2.WND_PROP_TOPMOST, 1)

try:
    csv_writer = LandmarksCsvWriter(csv_path, video_path.name, frame_size)
    if SAVE_SKELETON_VIDEO:
        video_writer = cv2.VideoWriter(
            str(skeleton_video_path),
            cv2.VideoWriter_fourcc(*"mp4v"),
            video_fps,
            frame_size,
        )
        if not video_writer.isOpened():
            raise RuntimeError(f"Не вдалося створити відео: {skeleton_video_path}")

    while True:
        success, frame = cap.read()
        if not success:
            break

        frame_index += 1
        frame_timestamp_ms = int(frame_index * 1000 / video_fps)

        pose = estimator.detect(frame, frame_timestamp_ms)
        csv_writer.write_frame(frame_index, frame_timestamp_ms, pose)
        if pose is not None:
            # фільтр оновлюємо завжди, щоб при перемиканні не було стрибка
            smoothed_pose = smoother(pose, frame_timestamp_ms)
            draw_skeleton(frame, smoothed_pose if smoothing_enabled else pose)

        mode = "smoothed (One Euro)" if smoothing_enabled else "raw"
        cv2.putText(frame, f"{mode} - 's' to toggle", (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 255), 2)

        if video_writer is not None:
            video_writer.write(frame)
        cv2.imshow(WINDOW_NAME, frame)
        key = cv2.waitKey(int(1000 / video_fps)) & 0xFF
        if key == 27:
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
    cv2.destroyAllWindows()