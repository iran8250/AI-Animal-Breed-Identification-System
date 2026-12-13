
import os
import yaml
import shutil
import hashlib
from pathlib import Path
from collections import Counter

# ============================================================
# AI ANIMAL BREED DATASET MERGER
# CATTLE + BUFFALO
# 33 FINAL YOLO CLASSES
# ============================================================

ROOT = Path(
    r"C:\Users\SWAPNIL\OneDrive\Desktop\BRRED\animal_breed_ai_system"
)

OUTPUT = Path(r"C:\AnimalBreedAI\combined_dataset")

# The script searches for the original YAML files using
# their Roboflow project names.
CATTLE_PROJECT = "cattle-breed-9rfl6"
BUFFALO_PROJECT = "buffalo-l6hxb"

# If automatic discovery fails, enter the full YAML paths here.
# Example:
# CATTLE_YAML = ROOT / "datasets_raw/cattle/data.yaml"
# BUFFALO_YAML = ROOT / "datasets_raw/buffalo/data.yaml"

CATTLE_YAML = None
BUFFALO_YAML = None

IMAGE_EXTENSIONS = {
    ".jpg", ".jpeg", ".png", ".bmp", ".webp"
}

SPLITS = {
    "train": ["train"],
    "valid": ["valid", "val"],
    "test": ["test"]
}

# ============================================================
# FINAL CLASS LIST: 33 CLASSES
# ============================================================

CLASS_NAMES = [
    "Cattle_Alambadi",          # 0
    "Cattle_Amrit_Mahal",       # 1
    "Buffalo_Banni",            # 2
    "Cattle_Bargur",            # 3
    "Exotic_Brown_Swiss",       # 4
    "Cattle_Dangi",             # 5
    "Cattle_Deoni",             # 6
    "Cattle_Gir",               # 7
    "Exotic_Guernsey",          # 8
    "Cattle_Hallikar",          # 9
    "Cattle_Hariana",           # 10
    "Exotic_Holstein_Friesian", # 11
    "Buffalo_Jaffarabadi",      # 12
    "Exotic_Jersey",            # 13
    "Cattle_Kangayam",          # 14
    "Cattle_Kankrej",           # 15
    "Cattle_Malnad_Gidda",      # 16
    "Cattle_Nagori",            # 17
    "Cattle_Nagpuri",           # 18
    "Cattle_Nimari",            # 19
    "Cattle_Ongole",            # 20
    "Buffalo_Nili_Ravi",        # 21
    "Cattle_Pulikulam",          # 22
    "Exotic_Red_Dane",          # 23
    "Cattle_Red_Sindhi",        # 24
    "Cattle_Sahiwal",           # 25
    "Cattle_Tharparkar",        # 26
    "Cattle_Toda",              # 27
    "Cattle_Umblachery",        # 28
    "Cattle_Vechur",            # 29
    "Cattle_Kasaragod",         # 30
    "Cattle_Khillari",          # 31
    "Buffalo_Murrah"            # 32
]

# Normalize names so spelling/case differences can be mapped.
def normalize(name):
    return "".join(
        char.lower() for char in str(name)
        if char.isalnum()
    )


# ============================================================
# SOURCE CLASS NAME -> FINAL CLASS ID
# ============================================================

CLASS_MAP = {
    normalize("Alambadi"): 0,
    normalize("Amrit Mahal"): 1,
    normalize("Banni"): 2,
    normalize("Bargur"): 3,
    normalize("Brown Swiss"): 4,
    normalize("Dangi"): 5,
    normalize("Deoni"): 6,
    normalize("Gir"): 7,
    normalize("Guernsey"): 8,
    normalize("Hallikar"): 9,
    normalize("Hariana"): 10,
    normalize("Holstein Friesian"): 11,
    normalize("Jaffarabadi"): 12,
    normalize("jafarawadi"): 12,
    normalize("Jersey"): 13,
    normalize("Kangayam"): 14,
    normalize("Kankrej"): 15,
    normalize("Malnad Gidda"): 16,
    normalize("Nagori"): 17,
    normalize("Nagpuri"): 18,
    normalize("Nimari"): 19,
    normalize("Ongole"): 20,
    normalize("Nili-Ravi"): 21,
    normalize("Nili Ravi"): 21,
    normalize("Pulikulam"): 22,
    normalize("Red Dane"): 23,
    normalize("Red Sindhi"): 24,
    normalize("Sahiwal"): 25,
    normalize("Tharparkar"): 26,
    normalize("Toda"): 27,
    normalize("Umblachery"): 28,
    normalize("Vechur"): 29,
    normalize("Kasaragod"): 30,
    normalize("Khillari"): 31,
    normalize("Murrah"): 32
}


# ============================================================
# FIND DATASET YAML AUTOMATICALLY
# ============================================================

def discover_yaml(project_name):

    matches = []

    for file in ROOT.rglob("*"):
        if (
            file.is_file()
            and file.suffix.lower() in [".yaml", ".yml"]
            and OUTPUT not in file.parents
        ):
            try:
                with open(file, "r", encoding="utf-8") as f:
                    data = yaml.safe_load(f) or {}

                project = (
                    data.get("roboflow", {}).get("project", "")
                )

                if str(project).lower() == project_name.lower():
                    matches.append(file)

            except Exception:
                continue

    if len(matches) == 1:
        return matches[0]

    if len(matches) > 1:
        raise RuntimeError(
            f"Multiple YAML files found for {project_name}:\n"
            + "\n".join(str(p) for p in matches)
            + "\nSet the correct YAML path manually at the top."
        )

    raise FileNotFoundError(
        f"No YAML found for Roboflow project: {project_name}\n"
        "Check your extracted dataset folders or set the YAML "
        "path manually at the top of this script."
    )


# ============================================================
# READ CLASS NAMES
# ============================================================

def get_class_names(data):

    names = data.get("names")

    if isinstance(names, list):
        return names

    if isinstance(names, dict):
        return [
            names[k] for k in sorted(names, key=lambda x: int(x))
        ]

    raise ValueError("Invalid or missing class names in YAML.")


# ============================================================
# RESOLVE IMAGE DIRECTORY
# ============================================================

def resolve_image_dir(yaml_file, data, split_key):

    raw_path = data.get(split_key)

    if not raw_path:
        return None

    raw_path = Path(str(raw_path))

    yaml_dir = yaml_file.parent

    configured_root = data.get("path")

    if configured_root:
        base = Path(str(configured_root))

        if not base.is_absolute():
            base = yaml_dir / base
    else:
        base = yaml_dir

    candidates = [
        base / raw_path,
        yaml_dir / raw_path,
        yaml_dir.parent / raw_path,
    ]

    for candidate in candidates:
        if candidate.is_dir():
            return candidate.resolve()

    raise FileNotFoundError(
        f"Cannot find {split_key} images.\n"
        f"YAML: {yaml_file}\n"
        f"Configured path: {raw_path}\n"
        f"Checked: {candidates}"
    )


# ============================================================
# IMAGE HASH
# ============================================================

def file_hash(path):

    sha = hashlib.sha256()

    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            sha.update(block)

    return sha.hexdigest()


# ============================================================
# FIND LABEL DIRECTORY
# ============================================================

def get_label_dir(image_dir):

    if image_dir.name.lower() == "images":
        return image_dir.parent / "labels"

    raise ValueError(
        f"Expected an images folder but got: {image_dir}"
    )


# ============================================================
# VALIDATE AND REMAP YOLO LABELS
# ============================================================

def process_label(
    label_file,
    source_names,
    dataset_type,
    output_label
):

    counts = Counter()
    errors = []

    remapped_lines = []

    if not label_file.exists():
        return None, ["Missing annotation file"]

    with open(label_file, "r", encoding="utf-8") as f:
        lines = f.readlines()

    for line_number, line in enumerate(lines, start=1):

        line = line.strip()

        if not line:
            continue

        parts = line.split()

        # Detection format must have exactly:
        # class_id x_center y_center width height
        if len(parts) != 5:
            errors.append(
                f"{label_file.name}:{line_number}: "
                f"Expected 5 YOLO detection values, got {len(parts)}"
            )
            continue

        try:
            source_id = int(parts[0])
            x, y, w, h = map(float, parts[1:])

        except ValueError:
            errors.append(
                f"{label_file.name}:{line_number}: "
                "Non-numeric annotation"
            )
            continue

        if source_id < 0 or source_id >= len(source_names):
            errors.append(
                f"{label_file.name}:{line_number}: "
                f"Invalid source class ID {source_id}"
            )
            continue

        source_name = source_names[source_id]
        key = normalize(source_name)

        if key not in CLASS_MAP:
            errors.append(
                f"{label_file.name}:{line_number}: "
                f"Unmapped class: {source_name}"
            )
            continue

        if not all(map(lambda v: 0 <= v <= 1, [x, y, w, h])):
            errors.append(
                f"{label_file.name}:{line_number}: "
                "Coordinates must be between 0 and 1"
            )
            continue

        if w <= 0 or h <= 0:
            errors.append(
                f"{label_file.name}:{line_number}: "
                "Width and height must be positive"
            )
            continue

        if (
            x - w / 2 < -0.0001
            or y - h / 2 < -0.0001
            or x + w / 2 > 1.0001
            or y + h / 2 > 1.0001
        ):
            errors.append(
                f"{label_file.name}:{line_number}: "
                "Bounding box extends outside image"
            )
            continue

        final_id = CLASS_MAP[key]

        remapped_lines.append(
            f"{final_id} {x:.6f} {y:.6f} "
            f"{w:.6f} {h:.6f}\n"
        )

        counts[final_id] += 1

    if errors:
        return None, errors

    with open(output_label, "w", encoding="utf-8") as f:
        f.writelines(remapped_lines)

    return counts, []


# ============================================================
# PROCESS ONE DATASET
# ============================================================

def process_dataset(
    yaml_file,
    dataset_type,
    dataset_prefix
):

    print("\n" + "=" * 60)
    print("PROCESSING:", dataset_type.upper())
    print("YAML:", yaml_file)
    print("=" * 60)

    with open(yaml_file, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}

    source_names = get_class_names(data)

    print("Source classes:", len(source_names))

    for name in source_names:
        if normalize(name) not in CLASS_MAP:
            raise ValueError(
                f"Unmapped class '{name}' in {yaml_file}"
            )

    for output_split, possible_keys in SPLITS.items():

        split_key = next(
            (k for k in possible_keys if data.get(k)),
            None
        )

        if not split_key:
            print(f"{output_split}: not provided, skipping")
            continue

        image_dir = resolve_image_dir(
            yaml_file, data, split_key
        )

        label_dir = get_label_dir(image_dir)

        if not label_dir.is_dir():
            raise FileNotFoundError(
                f"Labels directory not found: {label_dir}"
            )

        out_images = OUTPUT / output_split / "images"
        out_labels = OUTPUT / output_split / "labels"

        out_images.mkdir(parents=True, exist_ok=True)
        out_labels.mkdir(parents=True, exist_ok=True)

        images = sorted(
            p for p in image_dir.iterdir()
            if p.is_file()
            and p.suffix.lower() in IMAGE_EXTENSIONS
        )

        print(
            f"\n{output_split}: {len(images)} images"
        )

        for index, image_file in enumerate(images, start=1):

            label_file = label_dir / (
                image_file.stem + ".txt"
            )

            # Unique name prevents collisions across datasets.
            digest = file_hash(image_file)[:12]

            new_name = (
                f"{dataset_prefix}_{index:06d}_"
                f"{digest}{image_file.suffix.lower()}"
            )

            destination_image = out_images / new_name

            destination_label = (
                out_labels / (Path(new_name).stem + ".txt")
            )

            counts, errors = process_label(
                label_file,
                source_names,
                dataset_type,
                destination_label
            )

            if errors:
                print(
                    "\nANNOTATION ERROR:",
                    image_file.name
                )

                for error in errors[:5]:
                    print("  -", error)

                if len(errors) > 5:
                    print(
                        "  ... and",
                        len(errors) - 5,
                        "more errors"
                    )

                raise RuntimeError(
                    "Fix annotation errors before training. "
                    "The merge was stopped."
                )

            shutil.copy2(image_file, destination_image)

            if index % 500 == 0:
                print(
                    f"Processed {index}/{len(images)} images"
                )

        print(
            f"Completed {output_split}: {len(images)} images"
        )


# ============================================================
# WRITE FINAL YAML
# ============================================================

def create_yaml():

    names_dict = {
        i: name for i, name in enumerate(CLASS_NAMES)
    }

    output_data = {
        "path": str(OUTPUT).replace("\\", "/"),
        "train": "train/images",
        "val": "valid/images",
        "test": "test/images",
        "nc": len(CLASS_NAMES),
        "names": names_dict
    }

    yaml_path = OUTPUT / "data.yaml"

    with open(yaml_path, "w", encoding="utf-8") as f:
        yaml.safe_dump(
            output_data,
            f,
            sort_keys=False,
            allow_unicode=True
        )

    print("\nCombined YAML created:", yaml_path)


# ============================================================
# FINAL REPORT
# ============================================================

def final_report():

    print("\n")
    print("=" * 60)
    print("COMBINED DATASET REPORT")
    print("=" * 60)

    for split in ["train", "valid", "test"]:

        image_dir = OUTPUT / split / "images"
        label_dir = OUTPUT / split / "labels"

        images = list(image_dir.glob("*")) if image_dir.exists() else []
        labels = list(label_dir.glob("*.txt")) if label_dir.exists() else []

        print(f"\n{split.upper()}")
        print("Images:", len(images))
        print("Label files:", len(labels))
        print("Images without label files:", len(images) - len(labels))

    print("\nFINAL CLASSES:", len(CLASS_NAMES))

    for i, name in enumerate(CLASS_NAMES):
        print(f"{i:02d}: {name}")

    print("\nOUTPUT:", OUTPUT)


# ============================================================
# MAIN
# ============================================================

def main():

    print("=" * 60)
    print("AI ANIMAL BREED DATASET MERGER")
    print("33 YOLO CLASSES")
    print("=" * 60)

    if not ROOT.is_dir():
        raise FileNotFoundError(
            f"Project folder not found: {ROOT}"
        )

    cattle_yaml = (
        Path(CATTLE_YAML)
        if CATTLE_YAML
        else discover_yaml(CATTLE_PROJECT)
    )

    buffalo_yaml = (
        Path(BUFFALO_YAML)
        if BUFFALO_YAML
        else discover_yaml(BUFFALO_PROJECT)
    )

    if not cattle_yaml.is_file():
        raise FileNotFoundError(
            f"Cattle YAML not found: {cattle_yaml}"
        )

    if not buffalo_yaml.is_file():
        raise FileNotFoundError(
            f"Buffalo YAML not found: {buffalo_yaml}"
        )

    print("\nCattle YAML:", cattle_yaml)
    print("Buffalo YAML:", buffalo_yaml)

    # Do not mix old results with a new merge.
    if OUTPUT.exists():
        shutil.rmtree(OUTPUT)

    OUTPUT.mkdir(parents=True)

    process_dataset(
        cattle_yaml,
        "cattle",
        "cattle"
    )

    process_dataset(
        buffalo_yaml,
        "buffalo",
        "buffalo"
    )

    create_yaml()
    final_report()

    print("\n" + "=" * 60)
    print("DATASET MERGING COMPLETED SUCCESSFULLY!")
    print("=" * 60)


if __name__ == "__main__":

    try:
        main()

    except Exception as error:

        print("\nERROR:", error)
        print(
            "\nPlease check the dataset paths and annotations."
        )

        input("\nPress ENTER to exit...")
