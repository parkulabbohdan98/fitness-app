import csv
from pathlib import Path

class LandmarksCsvWriter:
    def __init__(self, csv_path, video_name, frame_size):
        self.video_name = video_name
        # Розмір кадру потрібен, щоб перевести нормовані координати в пікселі при розрахунку кутів
        self.frame_width, self.frame_height = frame_size
        csv_path = Path(csv_path)
        csv_path.parent.mkdir(parents=True, exist_ok=True)
        self.file = open(csv_path, "w", newline="", encoding="utf-8")
        self.writer = csv.writer(self.file)
        self.writer.writerow([
            "video", "frame_width", "frame_height", "frame", "timestamp_ms",
            "landmark", "x", "y", "z", "visibility",
        ])

    def write_frame(self, frame_index, timestamp_ms, pose):
        for i in range(33):
            if pose is None:
                coords = ["", "", "", ""]
            else:
                landmark = pose[i]
                coords = [landmark.x, landmark.y, landmark.z, landmark.visibility]
            self.writer.writerow(
                [self.video_name, self.frame_width, self.frame_height, frame_index, timestamp_ms, i] + coords
            )

    def close(self):
        self.file.close()


