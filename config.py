
import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent

load_dotenv(BASE_DIR / ".env")

class Config:
    SECRET_KEY = os.getenv(
        "SECRET_KEY",
        "change-this-development-secret"
    )

    UPLOAD_FOLDER = str(BASE_DIR / "uploads")

    WEATHER_API_KEY = os.getenv("OPENWEATHER_API_KEY", "").strip()

    YOLO_MODEL_PATH = os.getenv(
        "YOLO_MODEL_PATH",
        str(BASE_DIR / "models" / "yolo_animal.pt")
    )

    BREED_MODEL_PATH = os.getenv(
        "BREED_MODEL_PATH",
        str(BASE_DIR / "models" / "breed_efficientnet.pth")
    )

    BREED_CLASSES_PATH = os.getenv(
        "BREED_CLASSES_PATH",
        str(BASE_DIR / "models" / "class_names.json")
    )

    MAX_CONTENT_LENGTH = 8 * 1024 * 1024
