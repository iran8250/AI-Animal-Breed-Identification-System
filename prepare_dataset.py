
import random
import shutil
from pathlib import Path

BASE = Path("animal_detection_dataset")
IMAGE_DIR = BASE / "train" / "images"
LABEL_DIR = BASE / "train" / "labels"

OUTPUT = BASE / "prepared_dataset"

random.seed(42)

images = [
    p for p in IMAGE_DIR.iterdir()
    if p.suffix.lower() in [".jpg", ".jpeg", ".png"]
]

random.shuffle(images)

train_end = int(len(images) * 0.80)
val_end = int(len(images) * 0.90)

splits = {
    "train": images[:train_end],
    "valid": images[train_end:val_end],
    "test": images[val_end:]
}

for split, files in splits.items():

    image_out = OUTPUT / split / "images"
    label_out = OUTPUT / split / "labels"

    image_out.mkdir(parents=True, exist_ok=True)
    label_out.mkdir(parents=True, exist_ok=True)

    copied = 0

    for image in files:

        label = LABEL_DIR / (image.stem + ".txt")

        if not label.exists():
            print("Missing label:", image.name)
            continue

        shutil.copy2(image, image_out / image.name)
        shutil.copy2(label, label_out / label.name)

        copied += 1

    print(f"{split}: {copied} images copied")

print("\nDataset preparation completed!")
print("Output folder:", OUTPUT)
