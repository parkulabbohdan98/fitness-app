import sys

from core.video_processing import process_video

DEFAULT_VIDEO_PATH = "data/raw/pushups/64f7ef6d-5a82-48e1-b75f-cca64f151315.mp4"

# Показує одне відео зі скелетом у вікні (Esc закриває, 's' перемикає сирий / згладжений скелет)
# і зберігає CSV та відео зі скелетом. Для обробки цілої папки без вікна є tools/extract_landmarks.py.
if __name__ == "__main__":
    video_path = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_VIDEO_PATH
    print(f"Збережено: {process_video(video_path, show=True, save_skeleton=True)}")
