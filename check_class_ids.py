from pathlib import Path
from collections import Counter

root = Path("animal_detection_dataset/prepared_dataset")

for split in ["train", "valid", "test"]:
    label_folder = root / split / "labels"
    counts = Counter()
    invalid = 0

    for file in label_folder.glob("*.txt"):
        for line in file.read_text(encoding="utf-8").splitlines():
            parts = line.strip().split()

            if not parts:
                continue

            try:
                class_id = int(parts[0])
                counts[class_id] += 1
            except ValueError:
                invalid += 1

    print(f"\n{split.upper()}")
    print("Class IDs and annotation counts:", dict(sorted(counts.items())))
    print("Invalid annotation lines:", invalid)
