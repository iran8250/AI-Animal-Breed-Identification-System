import sqlite3
from config import BASE_DIR

DB_PATH = BASE_DIR / "animal_breed.db"


def get_db():
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db


def init_db():
    db = get_db()

    db.executescript("""
    -- 1. Users table
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        created_at TEXT NOT NULL
    );

    -- 2. Animal identification history
    CREATE TABLE IF NOT EXISTS identifications (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        image_name TEXT NOT NULL,
        animal_category TEXT,
        breed TEXT,
        confidence REAL,
        status TEXT NOT NULL,
        created_at TEXT NOT NULL,
        FOREIGN KEY(user_id) REFERENCES users(id)
    );

    -- 3. Nearby verified animal breed records
    CREATE TABLE IF NOT EXISTS nearby_breed_records (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        animal_category TEXT NOT NULL,
        breed TEXT NOT NULL,
        village TEXT,
        district TEXT,
        state TEXT,
        latitude REAL NOT NULL,
        longitude REAL NOT NULL,
        source_name TEXT NOT NULL,
        verified INTEGER NOT NULL DEFAULT 0,
        updated_at TEXT NOT NULL
    );

    -- 4. Official India cattle and buffalo breed catalogue
    CREATE TABLE IF NOT EXISTS breed_catalog (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        animal_category TEXT NOT NULL,
        breed TEXT NOT NULL,
        home_tract TEXT,
        accession_number TEXT UNIQUE,
        breed_type TEXT,
        source_name TEXT,
        source_url TEXT,
        verification_status TEXT DEFAULT 'official_registry_listed',
        created_at TEXT NOT NULL
    );

    -- Indexes for faster searching
    CREATE INDEX IF NOT EXISTS idx_identifications_user
    ON identifications(user_id);

    CREATE INDEX IF NOT EXISTS idx_nearby_breed_location
    ON nearby_breed_records(state, district);

    CREATE INDEX IF NOT EXISTS idx_breed_catalog_category
    ON breed_catalog(animal_category);

    CREATE INDEX IF NOT EXISTS idx_breed_catalog_name
    ON breed_catalog(breed);
    """)

    # Apply the additive farm-platform schema. All statements use
    # CREATE TABLE/INDEX IF NOT EXISTS so app restarts are safe.
    migration_path = BASE_DIR / "migrations" / "001_farm_platform.sql"
    if migration_path.is_file():
        db.executescript(migration_path.read_text(encoding="utf-8"))

    db.commit()
    db.close()


if __name__ == "__main__":
    init_db()
    print("Database initialized successfully!")
    print("Database location:", DB_PATH)
