
from pathlib import Path

root = Path("animal_detection_dataset")

for pattern in ["*.yaml", "*.yml", "classes.txt", "README*"]:
    print(f"\nSearching: {pattern}")

    for file in root.rglob(pattern):
        print("\nFound:", file)

        if file.is_file():
            print(file.read_text(
                encoding="utf-8",
                errors="ignore"
            )[:5000])
