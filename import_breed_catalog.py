
import csv
import sys
from datetime import datetime

from database import get_db, init_db


def main(path):
    init_db()
    db = get_db()
    imported = 0

    with open(path, newline="", encoding="utf-8-sig") as file:
        reader = csv.DictReader(file)

        required = [
            "animal_category",
            "breed",
            "home_tract",
            "accession_number"
        ]

        if not reader.fieldnames or any(
            field not in reader.fieldnames for field in required
        ):
            raise ValueError("CSV headers are invalid.")

        for row in reader:
            if not row["breed"] or not row["accession_number"]:
                continue

            db.execute("""
                INSERT INTO breed_catalog (
                    animal_category, breed, home_tract,
                    accession_number, breed_type, source_name,
                    source_url, verification_status, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(accession_number) DO UPDATE SET
                    animal_category=excluded.animal_category,
                    breed=excluded.breed,
                    home_tract=excluded.home_tract,
                    breed_type=excluded.breed_type,
                    source_name=excluded.source_name,
                    source_url=excluded.source_url,
                    verification_status=excluded.verification_status
            """, (
                row["animal_category"],
                row["breed"],
                row["home_tract"],
                row["accession_number"],
                row["breed_type"],
                row["source_name"],
                row["source_url"],
                row["verification_status"],
                datetime.utcnow().isoformat()
            ))

            imported += 1

    db.commit()

    total = db.execute(
        "SELECT COUNT(*) FROM breed_catalog"
    ).fetchone()[0]

    db.close()

    print("Breed catalogue import completed!")
    print("Rows processed:", imported)
    print("Total unique breeds in database:", total)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(
            "Usage: python import_breed_catalog.py data/india_cattle_buffalo_breed_catalog.csv"
        )

    main(sys.argv[1])
