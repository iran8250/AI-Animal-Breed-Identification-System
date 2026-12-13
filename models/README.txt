MODEL FILES GO HERE

1. yolo_animal.pt
   YOLO weights fine-tuned to detect the animal categories you support.
   Standard COCO YOLO weights detect only a limited set of animal classes.

2. breed_efficientnet.pth
   EfficientNet-B0 state_dict trained on your breed dataset.

3. class_names.json
   JSON array in exactly the same class-index order used during training.
   Example: ["Gir", "Jersey", "Murrah"]

Do not rename classes or change their order after training.
No weights are included in this starter ZIP. Train/obtain and validate models first.
