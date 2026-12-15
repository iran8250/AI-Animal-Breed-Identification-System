import uuid
from datetime import date, datetime
from functools import wraps

from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from database import get_db

farm_bp = Blueprint("farm", __name__)


def farmer_login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            flash("Please sign in to manage your farm.", "warning")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


def _owned_animal(db, animal_id):
    return db.execute(
        "SELECT * FROM animals WHERE id = ? AND owner_id = ?",
        (animal_id, session["user_id"])
    ).fetchone()


@farm_bp.route("/animals", methods=["GET", "POST"])
@farmer_login_required
def animals():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        species = request.form.get("species", "").strip()
        if not name or not species:
            flash("Animal name and species are required.", "danger")
            return redirect(url_for("farm.animals"))

        db = get_db()
        try:
            code = "BW-" + uuid.uuid4().hex[:10].upper()
            db.execute(
                """INSERT INTO animals
                   (owner_id, animal_code, name, species, breed, date_of_birth,
                    age_months, gender, color, weight_kg, notes)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    session["user_id"], code, name, species,
                    request.form.get("breed", "").strip() or None,
                    request.form.get("date_of_birth") or None,
                    int(request.form["age_months"]) if request.form.get("age_months") else None,
                    request.form.get("gender") or "unknown",
                    request.form.get("color", "").strip() or None,
                    float(request.form["weight_kg"]) if request.form.get("weight_kg") else None,
                    request.form.get("notes", "").strip() or None,
                )
            )
            db.commit()
            flash(f"{name} was registered. Animal ID: {code}", "success")
        except (ValueError, TypeError):
            db.rollback()
            flash("Check the age and weight values and try again.", "danger")
        finally:
            db.close()
        return redirect(url_for("farm.animals"))

    db = get_db()
    rows = db.execute(
        "SELECT * FROM animals WHERE owner_id = ? ORDER BY created_at DESC",
        (session["user_id"],)
    ).fetchall()
    db.close()
    return render_template("farm/animals.html", animals=rows)


@farm_bp.route("/animals/<int:animal_id>", methods=["GET", "POST"])
@farmer_login_required
def animal_detail(animal_id):
    db = get_db()
    animal = _owned_animal(db, animal_id)
    if not animal:
        db.close()
        flash("Animal record not found.", "warning")
        return redirect(url_for("farm.animals"))

    if request.method == "POST":
        action = request.form.get("action", "")
        try:
            if action == "vaccination":
                vaccine = request.form.get("vaccine_name", "").strip()
                administered = request.form.get("administered_on", "")
                if not vaccine or not administered:
                    raise ValueError("Vaccine name and administration date are required.")
                db.execute(
                    """INSERT INTO animal_vaccinations
                       (animal_id, vaccine_name, administered_on, next_due_on, notes)
                       VALUES (?, ?, ?, ?, ?)""",
                    (animal_id, vaccine, administered, request.form.get("next_due_on") or None,
                     request.form.get("notes", "").strip() or None)
                )
            elif action == "milk":
                record_date = request.form.get("record_date") or date.today().isoformat()
                session_name = request.form.get("session", "morning")
                quantity = float(request.form.get("quantity_litres", ""))
                if quantity < 0 or session_name not in ("morning", "evening"):
                    raise ValueError("Enter a valid milk quantity and session.")
                db.execute(
                    """INSERT INTO animal_milk_records
                       (animal_id, record_date, session, quantity_litres, fat_percent, snf_percent)
                       VALUES (?, ?, ?, ?, ?, ?)
                       ON CONFLICT(animal_id, record_date, session) DO UPDATE SET
                       quantity_litres=excluded.quantity_litres,
                       fat_percent=excluded.fat_percent, snf_percent=excluded.snf_percent""",
                    (animal_id, record_date, session_name, quantity,
                     float(request.form["fat_percent"]) if request.form.get("fat_percent") else None,
                     float(request.form["snf_percent"]) if request.form.get("snf_percent") else None)
                )
            elif action == "feeding":
                feed_name = request.form.get("feed_name", "").strip()
                quantity = float(request.form.get("quantity_kg", ""))
                if not feed_name or quantity < 0:
                    raise ValueError("Feed name and a valid quantity are required.")
                db.execute(
                    """INSERT INTO animal_feeding_records
                       (animal_id, fed_at, feed_name, quantity_kg, cost, notes)
                       VALUES (?, ?, ?, ?, ?, ?)""",
                    (animal_id, request.form.get("fed_at") or date.today().isoformat(),
                     feed_name, quantity, float(request.form.get("cost") or 0),
                     request.form.get("notes", "").strip() or None)
                )
            elif action == "medical":
                db.execute(
                    """INSERT INTO animal_medical_records
                       (animal_id, visit_date, diagnosis, treatment, clinic_name, cost, notes)
                       VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (animal_id, request.form.get("visit_date") or date.today().isoformat(),
                     request.form.get("diagnosis", "").strip() or None,
                     request.form.get("treatment", "").strip() or None,
                     request.form.get("clinic_name", "").strip() or None,
                     float(request.form.get("cost") or 0),
                     request.form.get("notes", "").strip() or None)
                )
            else:
                raise ValueError("Unknown animal record type.")
            db.commit()
            flash("Animal record saved successfully.", "success")
        except (ValueError, TypeError) as exc:
            db.rollback()
            flash(str(exc) or "Please check the submitted values.", "danger")
        finally:
            db.close()
        return redirect(url_for("farm.animal_detail", animal_id=animal_id))

    vaccinations = db.execute(
        "SELECT * FROM animal_vaccinations WHERE animal_id=? ORDER BY administered_on DESC",
        (animal_id,)
    ).fetchall()
    milk_records = db.execute(
        "SELECT * FROM animal_milk_records WHERE animal_id=? ORDER BY record_date DESC, session",
        (animal_id,)
    ).fetchall()
    feeding_records = db.execute(
        "SELECT * FROM animal_feeding_records WHERE animal_id=? ORDER BY fed_at DESC",
        (animal_id,)
    ).fetchall()
    medical_records = db.execute(
        "SELECT * FROM animal_medical_records WHERE animal_id=? ORDER BY visit_date DESC",
        (animal_id,)
    ).fetchall()
    db.close()
    return render_template(
        "farm/animal_detail.html", animal=animal, vaccinations=vaccinations,
        milk_records=milk_records, feeding_records=feeding_records,
        medical_records=medical_records, today=date.today().isoformat()
    )
