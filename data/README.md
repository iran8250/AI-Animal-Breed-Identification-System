Breed images: use train/ and val/ folders with class folder names such as Cattle__Gir, Buffalo__Murrah. Use expert-verified labels, legal data sources, balanced classes, and split by animal/farm to avoid near-duplicate leakage.

YOLO detection: annotate animal bounding boxes in YOLO format (class_id x_center y_center width height, normalized 0-1). Create dataset.yaml based on dataset.yaml.example. The detector class labels must map to cattle, buffalo, goat, sheep, dog, cat, horse. YOLO detects category/location, not breed.

Nearby records: use the CSV template only for documented records with traceable source. Do not invent sightings or coordinates. Set verified=1 only after checking provenance and publication permission.
