import sqlite3
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MIGRATION = ROOT / "migrations" / "001_farm_platform.sql"


class FarmPlatformSchemaTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.db.execute(
            """CREATE TABLE users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL
            )"""
        )
        self.db.executescript(MIGRATION.read_text(encoding="utf-8"))

    def tearDown(self):
        self.db.close()

    def test_all_module_tables_exist(self):
        expected = {
            "user_roles", "farmer_profiles", "community_posts", "post_media",
            "post_likes", "post_comments", "saved_posts", "community_groups",
            "group_members", "farmer_follows", "discussion_topics",
            "discussion_replies", "content_reports", "notifications", "animals",
            "animal_vaccinations", "animal_medical_records", "animal_milk_records",
            "animal_feeding_records", "animal_breeding_records",
            "animal_calving_records", "animal_documents", "veterinarian_profiles",
            "veterinarian_availability", "vet_appointments",
            "vet_consultation_messages", "vet_medical_reports", "vet_reviews",
            "emergency_vet_contacts", "marketplace_listings", "marketplace_wishlist",
            "marketplace_messages", "marketplace_listing_reports", "dairy_sales",
            "farm_expenses", "feed_purchases", "farm_employees", "farm_reminders",
            "educational_resources", "community_events", "event_attendees",
        }
        actual = {
            row[0] for row in self.db.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        self.assertTrue(expected.issubset(actual), expected - actual)

    def test_animal_records_are_owner_scoped_by_foreign_key(self):
        self.db.execute(
            "INSERT INTO users(name,email,password_hash,created_at) VALUES(?,?,?,?)",
            ("Test Farmer", "farmer@example.test", "hash", "2026-01-01")
        )
        user_id = self.db.execute("SELECT id FROM users").fetchone()[0]
        self.db.execute(
            "INSERT INTO animals(owner_id,animal_code,name,species) VALUES(?,?,?,?)",
            (user_id, "BW-TEST000001", "Gauri", "Cattle")
        )
        self.assertEqual(
            1, self.db.execute("SELECT COUNT(*) FROM animals WHERE owner_id=?", (user_id,)).fetchone()[0]
        )

    def test_milk_record_rejects_duplicate_session(self):
        self.db.execute(
            "INSERT INTO users(name,email,password_hash,created_at) VALUES(?,?,?,?)",
            ("Test Farmer", "farmer@example.test", "hash", "2026-01-01")
        )
        user_id = self.db.execute("SELECT id FROM users").fetchone()[0]
        self.db.execute(
            "INSERT INTO animals(owner_id,animal_code,name,species) VALUES(?,?,?,?)",
            (user_id, "BW-TEST000002", "Gauri", "Cattle")
        )
        animal_id = self.db.execute("SELECT id FROM animals").fetchone()[0]
        values = (animal_id, "2026-01-02", "morning", 5.0)
        self.db.execute(
            "INSERT INTO animal_milk_records(animal_id,record_date,session,quantity_litres) VALUES(?,?,?,?)",
            values
        )
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute(
                "INSERT INTO animal_milk_records(animal_id,record_date,session,quantity_litres) VALUES(?,?,?,?)",
                values
            )


if __name__ == "__main__":
    unittest.main()
