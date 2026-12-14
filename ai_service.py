
"""Memory-conscious cattle and buffalo breed identification."""

import os

# Limit CPU thread usage before importing PyTorch/Ultralytics.
os.environ["OMP_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"
os.environ["OPENBLAS_NUM_THREADS"] = "1"

import threading
from pathlib import Path

from PIL import Image

MIN_BREED_CONFIDENCE = 40.0
IMAGE_SIZE = 320

_model = None
_model_lock = threading.Lock()


def get_model(model_path):
    """Load the YOLO model once and reuse it."""
    global _model

    with _model_lock:
        if _model is None:
            from ultralytics import YOLO
            _model = YOLO(str(model_path))

        return _model


def identify_animal(image_path):
    from config import Config

    def fail(status, message):
        return {
            "animal_category": None,
            "breed": None,
            "confidence": None,
            "detection_confidence": None,
            "crossbreed": "Not assessed",
            "status": status,
            "message": message,
            "box": None
        }

    # 1. Validate uploaded image.
    try:
        with Image.open(image_path) as image:
            image.verify()
    except Exception:
        return fail(
            "invalid_image",
            "Invalid image file. Please upload a JPG, PNG or WEBP image."
        )

    # 2. Check trained model.
    model_path = Path(Config.YOLO_MODEL_PATH)

    if not model_path.exists():
        return fail(
            "detector_not_configured",
            f"YOLO model not found: {model_path}"
        )

    try:
        model = get_model(model_path)

        # 3. Run CPU inference using reduced image size.
        with _model_lock:
            prediction = model.predict(
                source=str(image_path),
                imgsz=IMAGE_SIZE,
                device="cpu",
                max_det=10,
                verbose=False,
                save=False
            )[0]

        if prediction.boxes is None or len(prediction.boxes) == 0:
            return fail(
                "invalid_record",
                "No supported cattle or buffalo detected. "
                "Please upload a clear cattle or buffalo photograph."
            )

        # 4. Select the highest-confidence prediction.
        best_index = int(prediction.boxes.conf.argmax().item())
        box = prediction.boxes[best_index]

        class_id = int(box.cls.item())
        confidence = float(box.conf.item())
        class_name = str(prediction.names[class_id]).strip()

        confidence_percent = round(confidence * 100, 2)

        if confidence_percent < MIN_BREED_CONFIDENCE:
            return fail(
                "invalid_record",
                f"Unsupported or unclear image. "
                f"Prediction confidence was {confidence_percent}%. "
                "Upload a clear, full-body cattle or buffalo image."
            )

        # 5. Identify animal category and breed.
        if class_name.startswith("Buffalo_"):
            category = "Buffalo"
            breed = class_name.replace("Buffalo_", "", 1)

        elif class_name.startswith("Cattle_"):
            category = "Cattle"
            breed = class_name.replace("Cattle_", "", 1)

        elif class_name.startswith("Exotic_"):
            category = "Cattle"
            breed = (
                class_name.replace("Exotic_", "", 1)
                + " (Exotic)"
            )

        else:
            return fail(
                "invalid_record",
                "Unsupported animal category. "
                "Only cattle and buffalo images are accepted."
            )

        coordinates = [
            int(value) for value in box.xyxy[0].tolist()
        ]

        return {
            "animal_category": category,
            "breed": breed,
            "confidence": confidence_percent,
            "detection_confidence": confidence_percent,
            "crossbreed": "Not assessed",
            "status": "prediction_available",
            "message": (
                "Preliminary AI breed prediction. "
                "Confidence does not prove breed purity. "
                "Confirm with an animal breed expert."
            ),
            "box": coordinates
        }

    except Exception as exc:
        return fail(
            "detector_error",
            f"YOLO prediction failed: {exc}"
        )
