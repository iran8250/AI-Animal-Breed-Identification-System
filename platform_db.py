"""Database bootstrap for the expanded BreedWise AI platform.

The existing SQLite database is retained for backward compatibility. The same
schema is SQLite-compatible and can later be ported to PostgreSQL.
"""
from pathlib import Path
from database import get_db
from config import BASE_DIR

SCHEMA_PATH = Path(BASE_DIR) / "platform_schema.sql"


def init_platform_db():
    db = get_db()
    try:
        columns = {row["name"] for row in db.execute("PRAGMA table_info(users)").fetchall()}
        if "role" not in columns:
            db.execute("ALTER TABLE users ADD COLUMN role TEXT NOT NULL DEFAULT 'farmer'")
        if "phone" not in columns:
            db.execute("ALTER TABLE users ADD COLUMN phone TEXT")
        schema = SCHEMA_PATH.read_text(encoding="utf-8")
        db.executescript(schema)
        admin_email = __import__("os").getenv("ADMIN_EMAIL", "").strip().lower()
        if admin_email:
            db.execute("UPDATE users SET role='admin' WHERE LOWER(email)=?", (admin_email,))
        db.commit()
    finally:
        db.close()
