
from pathlib import Path
import shutil

ROOT = Path(r"C:\Users\SWAPNIL\OneDrive\Desktop\BRRED\animal_breed_ai_system")

DATASETS = [
    ROOT / "animal_detection_dataset" / "Cattle",
    ROOT / "animal_detection_dataset" / "buffalo",
]

SPLITS = ["train", "valid", "test"]


def convert_file(label_file):
    lines = label_file.read_text(encoding="utf-8").splitlines()
    converted = []

    for line_number, line in enumerate(lines, start=1):
        values = line.split()

        if not values:
            continue

        if len(values) == 5:
            converted.append(line)
            continue

        if len(values) < 7 or (len(values) - 1) % 2 != 0:
            raise ValueError(
                f"Invalid annotation at {label_file}, line {line_number}"
            )

        class_id = int(float(values[0]))
        coords = [float(x) for x in values[1:]]

        xs = coords[0::2]
        ys = coords[1::2]

        if not all(0 <= x <= 1 for x in xs + ys):
            raise ValueError(f"Coordinates outside 0-1: {label_file}")

        x_min, x_max = min(xs), max(xs)
        y_min, y_max = min(ys), max(ys)

        width = x_max - x_min
        height = y_max - y_min

        if width <= 0 or height <= 0:
            raise ValueError(f"Invalid bounding box: {label_file}")

        x_center = (x_min + x_max) / 2
        y_center = (y_min + y_max) / 2

        converted.append(
            f"{class_id} {x_center:.8f} {y_center:.8f} "
            f"{width:.8f} {height:.8f}"
        )

    return converted


def main():
    total = 0

    for dataset in DATASETS:
        print(f"\nProcessing: {dataset.name}")

        for split in SPLITS:
            label_dir = dataset / split / "labels"

            if not label_dir.exists():
                print(f"Skipping missing folder: {label_dir}")
                continue

            backup_dir = dataset / f"{split}_labels_original"
            backup_dir.mkdir(exist_ok=True)

            for label_file in label_dir.glob("*.txt"):
                backup_file = backup_dir / label_file.name

                if not backup_file.exists():
                    shutil.copy2(label_file, backup_file)

                converted = convert_file(label_file)
                label_file.write_text(
                    "\n".join(converted) + ("\n" if converted else ""),
                    encoding="utf-8"
                )

                total += 1

        print(f"Completed: {dataset.name}")

    print(f"\nConversion completed. Files processed: {total}")
    print("Original annotations are backed up in *_labels_original folders.")


if __name__ == "__main__":
    main()
