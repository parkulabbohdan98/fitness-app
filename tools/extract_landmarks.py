import argparse
import time
from pathlib import Path

from core.dataset import is_excluded, load_excluded
from core.video_processing import output_paths, process_video

VIDEO_EXTENSIONS = {".mp4", ".avi", ".mov", ".mkv"}


def find_videos(folder):
    """Усі відео в папці (без підпапок), крім виключених у data/exclude.txt, відсортовані за назвою."""
    excluded = load_excluded()
    return sorted(
        path for path in Path(folder).iterdir()
        if path.is_file() and path.suffix.lower() in VIDEO_EXTENSIONS and not is_excluded(path, excluded)
    )


def main():
    parser = argparse.ArgumentParser(
        description="Проганяє всі відео з папки через MediaPipe і зберігає точки в CSV (без вікна)."
    )
    parser.add_argument("folder", help="папка з відео, напр. data/raw/pushups")
    parser.add_argument("--skeleton", action="store_true", help="також зберегти відео зі скелетом")
    parser.add_argument("--overwrite", action="store_true", help="перерахувати навіть наявні CSV")
    args = parser.parse_args()

    videos = find_videos(args.folder)
    if not videos:
        raise SystemExit(f"У папці немає відео: {args.folder}")

    failed = []
    for number, video in enumerate(videos, start=1):
        csv_path, _ = output_paths(video)
        prefix = f"[{number}/{len(videos)}] {video.name}"
        if csv_path.exists() and not args.overwrite:
            print(f"{prefix}: CSV вже є, пропускаю")
            continue
        started = time.perf_counter()
        try:
            process_video(video, show=False, save_skeleton=args.skeleton)
        except Exception as error:  # одне бите відео не має зупиняти всю папку
            failed.append(video.name)
            print(f"{prefix}: ПОМИЛКА — {error}")
            continue
        print(f"{prefix}: готово за {time.perf_counter() - started:.1f} с")

    print(f"Оброблено {len(videos) - len(failed)} з {len(videos)} відео")
    if failed:
        print("Не вдалося обробити:", ", ".join(failed))


if __name__ == "__main__":
    main()
