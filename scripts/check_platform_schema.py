"""Dependency-free smoke test for the expanded SQLite schema."""
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
db = sqlite3.connect(":memory:")
db.row_factory = sqlite3.Row
db.execute("PRAGMA foreign_keys = ON")
db.execute("""
CREATE TABLE users (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  email TEXT UNIQUE NOT NULL,
  password_hash TEXT NOT NULL,
  created_at TEXT NOT NULL
)
""")
db.executescript((ROOT / "platform_schema.sql").read_text(encoding="utf-8"))

required = {
    "farmer_profiles", "animals", "animal_documents", "vaccinations",
    "medical_records", "milk_records", "feeding_records", "breeding_records",
    "calving_records", "veterinarians", "vet_appointments", "vet_reports",
    "vet_reviews", "community_posts", "post_media", "post_comments",
    "post_likes", "farmer_follows", "saved_posts", "community_groups",
    "group_members", "discussions", "content_reports", "marketplace_listings",
    "listing_wishlist", "marketplace_messages", "dairy_sales", "farm_expenses",
    "feed_purchases", "farm_employees", "reminders", "notifications",
    "government_resources", "community_events"
}
actual = {row["name"] for row in db.execute(
    "SELECT name FROM sqlite_master WHERE type='table'"
)}
missing = required - actual
if missing:
    raise SystemExit(f"Missing schema tables: {sorted(missing)}")

db.execute(
    "INSERT INTO users(name,email,password_hash,created_at) VALUES(?,?,?,?)",
    ("Test Farmer", "farmer@example.test", "not-a-real-password-hash", "2026-01-01T00:00:00Z")
)
db.execute(
    """INSERT INTO animals(owner_id,animal_code,name,category,created_at,updated_at)
       VALUES(1,'BWA-TEST-0001','Test Cow','Cattle','now','now')"""
)
db.execute(
    """INSERT INTO milk_records(animal_id,owner_id,record_date,session,quantity_litres,created_at)
       VALUES(1,1,'2026-01-01','morning',4.5,'now')"""
)
try:
    db.execute(
        """INSERT INTO milk_records(animal_id,owner_id,record_date,session,quantity_litres,created_at)
           VALUES(1,1,'2026-01-01','morning',5.0,'now')"""
    )
except sqlite3.IntegrityError:
    pass
else:
    raise SystemExit("Milk record uniqueness constraint did not work")

print(f"Platform schema OK: {len(required)} required tables created; constraints checked.")
