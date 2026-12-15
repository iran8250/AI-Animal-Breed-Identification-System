import os
from datetime import timedelta
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

IS_PRODUCTION = (
    os.getenv("RENDER", "").lower() == "true"
    or os.getenv("FLASK_ENV", "").lower() == "production"
    or bool(os.getenv("RAILWAY_ENVIRONMENT", "").strip())
)

_secret_key = os.getenv("SECRET_KEY", "").strip()
if IS_PRODUCTION and not _secret_key:
    raise RuntimeError(
        "SECRET_KEY is required in production. Add a long random SECRET_KEY "
        "to your hosting provider's environment variables."
    )

class Config:
    SECRET_KEY = _secret_key or "dev-only-change-this-secret-before-deployment"

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SECURE = IS_PRODUCTION
    SESSION_COOKIE_SAMESITE = "Lax"
    PERMANENT_SESSION_LIFETIME = timedelta(hours=8)
    SESSION_REFRESH_EACH_REQUEST = True

    UPLOAD_FOLDER = os.getenv("UPLOAD_FOLDER", str(BASE_DIR / "uploads"))
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)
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
