
"""Cattle and buffalo breed identification with basic invalid-image checks."""

from pathlib import Path
from PIL import Image


# Initial minimum breed prediction confidence
MIN_BREED_CONFIDENCE = 40.0

# Confidence threshold for detecting a person
PERSON_CONFIDENCE = 0.45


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

    # 1. Validate image
    try:
        with Image.open(image_path) as image:
            image.verify()
    except Exception:
        return fail(
            "invalid_image",
            "Invalid image file. Please upload a JPG, PNG or WEBP image."
        )

    # 2. Check trained breed model
    model_path = Path(Config.YOLO_MODEL_PATH)

    if not model_path.exists():
        return fail(
            "detector_not_configured",
            f"YOLO model not found: {model_path}"
        )

    try:
        from ultralytics import YOLO

        # Load your trained 33-class breed model
        model = YOLO(str(model_path))

        prediction = model(str(image_path), verbose=False)[0]

        if prediction.boxes is None or len(prediction.boxes) == 0:
            return fail(
                "invalid_record",
                "No supported cattle or buffalo detected. "
                "Please upload a clear cattle or buffalo photograph."
            )

        # 3. Find highest-confidence breed detection
        best_index = int(prediction.boxes.conf.argmax().item())
        box = prediction.boxes[best_index]

        class_id = int(box.cls.item())
        confidence = float(box.conf.item())

        class_name = str(prediction.names[class_id]).strip()

        confidence_percent = round(confidence * 100, 2)

        # 4. Reject predictions below minimum confidence
        if confidence_percent < MIN_BREED_CONFIDENCE:
            return fail(
                "invalid_record",
                f"Unsupported or unclear image. "
                f"Prediction confidence was {confidence_percent}%. "
                "Upload a clear, full-body cattle or buffalo image."
            )

        # 5. Convert class name into category and breed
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

        # 6. Additional person detection using COCO YOLO model.
        # This is a basic rejection check, not a complete animal classifier.
        person_model_path = Path(__file__).resolve().parent / "yolov8n.pt"

        if person_model_path.exists():
            person_model = YOLO(str(person_model_path))
            person_result = person_model(
                str(image_path), verbose=False
            )[0]

            person_found = False

            if person_result.boxes is not None:
                for detected_box in person_result.boxes:
                    detected_class = int(detected_box.cls.item())
                    detected_conf = float(detected_box.conf.item())

                    # COCO class 0 = person
                    if detected_class == 0 and detected_conf >= PERSON_CONFIDENCE:
                        person_found = True
                        break

            # Reject a likely human-only image when breed confidence
            # is not strong enough.
            if person_found and confidence_percent < 50:
                return fail(
                    "invalid_record",
                    "Human detected instead of a clearly identifiable "
                    "cattle or buffalo. Please upload an animal photograph."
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
