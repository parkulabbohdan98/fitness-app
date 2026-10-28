import cv2

MIN_VISIBILITY = 0.5

POSE_CONNECTIONS = [
    # Тулуб
    (11, 12), (11, 23), (12, 24), (23, 24),
    # Ліва рука
    (11, 13), (13, 15),
    # Права рука
    (12, 14), (14, 16),
    # Ліва нога
    (23, 25), (25, 27), (27, 31),
    # Права нога
    (24, 26), (26, 28), (28, 32),
]


def draw_skeleton(frame, pose):
    """Малює лінії скелета й точки на кадрі."""
    height, width, _ = frame.shape

    for start_idx, end_idx in POSE_CONNECTIONS:
        start = pose[start_idx]
        end = pose[end_idx]
        if start.visibility < MIN_VISIBILITY or end.visibility < MIN_VISIBILITY:
            continue
        x1, y1 = int(start.x * width), int(start.y * height)
        x2, y2 = int(end.x * width), int(end.y * height)
        cv2.line(frame, (x1, y1), (x2, y2), (255, 255, 0), 2)

    for landmark in pose:
        x = int(landmark.x * width)
        y = int(landmark.y * height)
        cv2.circle(frame, (x, y), 5, (0, 255, 0), -1)