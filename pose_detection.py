import cv2

from core.pose_estimator import PoseEstimator
from core.drawing import draw_skeleton

VIDEO_PATH = "data/raw/pushups/64f7ef6d-5a82-48e1-b75f-cca64f151315.mp4"
WINDOW_NAME = "Pose Detection"

estimator = PoseEstimator()

cap = cv2.VideoCapture(VIDEO_PATH)
if not cap.isOpened():
    raise RuntimeError(f"Відео не відкрилося: {VIDEO_PATH}")

video_fps = cap.get(cv2.CAP_PROP_FPS)
if video_fps <= 0:
    video_fps = 30
frame_index = 0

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
            draw_skeleton(frame, pose)

        cv2.imshow(WINDOW_NAME, frame)
        if cv2.waitKey(int(1000 / video_fps)) & 0xFF == 27:
            break

finally:
    cap.release()
    estimator.close()
    cv2.destroyAllWindows()