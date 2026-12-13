
from pathlib import Path
import random
import shutil

ROOT = Path(
    r"C:\Users\SWAPNIL\OneDrive\Desktop\BRRED\animal_breed_ai_system"
)

DATASET = ROOT / "animal_detection_dataset" / "buffalo"
TRAIN_IMAGES = DATASET / "train" / "images"
TRAIN_LABELS = DATASET / "train" / "labels"

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
RANDOM_SEED = 42


def main():
    if not TRAIN_IMAGES.exists() or not TRAIN_LABELS.exists():
        print("ERROR: Buffalo train images or labels folder is missing.")
        return

    valid_images = DATASET / "valid" / "images"
    valid_labels = DATASET / "valid" / "labels"
    test_images = DATASET / "test" / "images"
    test_labels = DATASET / "test" / "labels"

    # Avoid accidentally overwriting an existing split.
    if any(p.exists() for p in [
        valid_images, valid_labels, test_images, test_labels
    ]):
        print("ERROR: Valid or test folders already exist.")
        print("Check them before running this script again.")
        return

    images = [
        p for p in TRAIN_IMAGES.iterdir()
        if p.is_file() and p.suffix.lower() in IMAGE_EXTENSIONS
    ]

    if len(images) < 10:
        print("ERROR: Not enough images for an 80/10/10 split.")
        return

    # Check every image has a matching YOLO label file.
    missing_labels = [
        image.name for image in images
        if not (TRAIN_LABELS / (image.stem + ".txt")).exists()
    ]

    if missing_labels:
        print("ERROR: Some images have no matching label files.")
        for name in missing_labels[:20]:
            print("Missing label for:", name)
        print("No files were moved.")
        return

    # Check for label files without corresponding images.
    image_stems = {image.stem for image in images}
    orphan_labels = [
        p.name for p in TRAIN_LABELS.glob("*.txt")
        if p.stem not in image_stems
    ]

    if orphan_labels:
        print("ERROR: Some label files have no matching images.")
        for name in orphan_labels[:20]:
            print("Orphan label:", name)
        print("No files were moved.")
        return

    random.seed(RANDOM_SEED)
    random.shuffle(images)

    total = len(images)
    valid_count = round(total * 0.10)
    test_count = round(total * 0.10)

    valid_set = images[:valid_count]
    test_set = images[valid_count:valid_count + test_count]

    # Remaining images stay in the train folder.
    valid_images.mkdir(parents=True)
    valid_labels.mkdir(parents=True)
    test_images.mkdir(parents=True)
    test_labels.mkdir(parents=True)

    def move_pairs(items, destination_images, destination_labels):
        for image in items:
            label = TRAIN_LABELS / (image.stem + ".txt")

            shutil.move(str(image), str(destination_images / image.name))
            shutil.move(str(label), str(destination_labels / label.name))

    try:
        move_pairs(valid_set, valid_images, valid_labels)
        move_pairs(test_set, test_images, test_labels)
    except Exception as error:
        print("ERROR while moving files:", error)
        print("Some files may already have been moved.")
        print("Do not rerun until the folders are inspected.")
        return

    train_remaining = len([
        p for p in TRAIN_IMAGES.iterdir()
        if p.is_file() and p.suffix.lower() in IMAGE_EXTENSIONS
    ])

    print("\nBUFFALO DATASET SPLIT COMPLETED")
    print("--------------------------------")
    print("Original total images:", total)
    print("Training images:", train_remaining)
    print("Validation images:", len(valid_set))
    print("Testing images:", len(test_set))
    print("All image-label pairs checked before splitting.")
    print("Random seed:", RANDOM_SEED)


if __name__ == "__main__":
    main()
