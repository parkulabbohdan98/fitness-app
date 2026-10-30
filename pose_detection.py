import cv2

from core.pose_estimator import PoseEstimator
from core.drawing import draw_skeleton
from core.smoothing import LandmarkSmoother

VIDEO_PATH = "data/raw/pushups/64f7ef6d-5a82-48e1-b75f-cca64f151315.mp4"
WINDOW_NAME = "Pose Detection"
TOGGLE_SMOOTHING_KEY = ord("s")

estimator = PoseEstimator()

cap = cv2.VideoCapture(VIDEO_PATH)
if not cap.isOpened():
    raise RuntimeError(f"Відео не відкрилося: {VIDEO_PATH}")

video_fps = cap.get(cv2.CAP_PROP_FPS)
if video_fps <= 0:
    video_fps = 30
frame_index = 0

frame_width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
frame_height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
smoother = LandmarkSmoother(frame_width, frame_height)
smoothing_enabled = True

cv2.namedWindow(WINDOW_NAME, cv2.WINDOW_NORMAL)
cv2.resizeWindow(WINDOW_NAME, 960, 540)
cv2.moveWindow(WINDOW_NAME, 100, 50)
cv2.setWindowProperty(WINDOW_NAME, cv2.WND_PROP_TOPMOST, 1)

try:
    while True:
        success, frame = cap.read()
        if not success:
            break

        frame_index += 1
        frame_timestamp_ms = int(frame_index * 1000 / video_fps)

        pose = estimator.detect(frame, frame_timestamp_ms)
        if pose is not None:
            # фільтр оновлюємо завжди, щоб при перемиканні не було стрибка
            smoothed_pose = smoother(pose, frame_timestamp_ms)
            draw_skeleton(frame, smoothed_pose if smoothing_enabled else pose)

        mode = "smoothed (One Euro)" if smoothing_enabled else "raw"
        cv2.putText(frame, f"{mode} - 's' to toggle", (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 255), 2)

        cv2.imshow(WINDOW_NAME, frame)
        key = cv2.waitKey(int(1000 / video_fps)) & 0xFF
        if key == 27:
            break
        if key == TOGGLE_SMOOTHING_KEY:
            smoothing_enabled = not smoothing_enabled

finally:
    cap.release()
    estimator.close()
    cv2.destroyAllWindows()