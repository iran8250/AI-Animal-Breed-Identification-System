"""Authenticated JSON API for the BreedWise AI livestock platform.

All SQL is parameterized. Every farmer-owned record is scoped to session user_id.
This API deliberately does not expose file upload or payment endpoints yet.
"""
from datetime import datetime, timezone
from functools import wraps
import sqlite3

from flask import Blueprint, jsonify, request, session
from flask_wtf.csrf import generate_csrf

from database import get_db

platform_api = Blueprint("platform_api", __name__, url_prefix="/api/platform")


def now():
    return datetime.now(timezone.utc).isoformat()


def current_user_id():
    return session.get("user_id")


def api_login_required(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if not current_user_id():
            return jsonify({"success": False, "error": "Authentication required."}), 401
        return fn(*args, **kwargs)
    return wrapped


def admin_required(fn):
    @wraps(fn)
    @api_login_required
    def wrapped(*args, **kwargs):
        db = get_db()
        try:
            row = db.execute("SELECT role FROM users WHERE id=?", (current_user_id(),)).fetchone()
        finally:
            db.close()
        if not row or row["role"] != "admin":
            return jsonify({"success": False, "error": "Administrator access required."}), 403
        return fn(*args, **kwargs)
    return wrapped


def payload():
    return request.get_json(silent=True) or request.form


def bad(message, status=400):
    return jsonify({"success": False, "error": message}), status


@platform_api.get("/csrf")
@api_login_required
def csrf_token():
    return jsonify({"success": True, "csrf_token": generate_csrf()})


@platform_api.get("/health")
def health():
    return jsonify({"success": True, "module": "BreedWise platform API"})


# ANIMAL MANAGEMENT
@platform_api.route("/animals", methods=["GET", "POST"])
@api_login_required
def animals():
    db = get_db()
    try:
        if request.method == "GET":
            rows = db.execute(
                "SELECT * FROM animals WHERE owner_id=? AND status='active' ORDER BY id DESC",
                (current_user_id(),)
            ).fetchall()
            return jsonify({"success": True, "animals": [dict(r) for r in rows]})
        data = payload()
        name = str(data.get("name", "")).strip()
        category = str(data.get("category", "Cattle")).strip()
        if not name or category not in {"Cattle", "Buffalo", "Goat", "Sheep", "Other"}:
            return bad("Enter an animal name and a supported category.")
        code = "BWA-" + datetime.now(timezone.utc).strftime("%y%m%d") + "-" + __import__("uuid").uuid4().hex[:8].upper()
        cur = db.execute(
            """INSERT INTO animals(owner_id,animal_code,name,category,breed,birth_date,age_months,gender,notes,created_at,updated_at)
               VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
            (current_user_id(), code, name, category, data.get("breed"), data.get("birth_date"),
             data.get("age_months") or None, data.get("gender"), data.get("notes"), now(), now())
        )
        db.commit()
        row = db.execute("SELECT * FROM animals WHERE id=? AND owner_id=?", (cur.lastrowid, current_user_id())).fetchone()
        return jsonify({"success": True, "animal": dict(row)}), 201
    except sqlite3.IntegrityError:
        db.rollback()
        return bad("Animal could not be saved. Check the supplied values.")
    finally:
        db.close()


@platform_api.get("/animals/<int:animal_id>")
@api_login_required
def animal_detail(animal_id):
    db = get_db()
    try:
        animal = db.execute("SELECT * FROM animals WHERE id=? AND owner_id=?", (animal_id, current_user_id())).fetchone()
        if not animal:
            return bad("Animal not found.", 404)
        sections = {}
        for table in ("vaccinations", "medical_records", "milk_records", "feeding_records", "breeding_records", "calving_records"):
            sections[table] = [dict(r) for r in db.execute(
                f"SELECT * FROM {table} WHERE animal_id=? AND owner_id=? ORDER BY id DESC",
                (animal_id, current_user_id())
            ).fetchall()]
        return jsonify({"success": True, "animal": dict(animal), "records": sections})
    finally:
        db.close()


@platform_api.post("/animals/<int:animal_id>/vaccinations")
@api_login_required
def add_vaccination(animal_id):
    data = payload()
    vaccine = str(data.get("vaccine_name", "")).strip()
    if not vaccine:
        return bad("Vaccine name is required.")
    db = get_db()
    try:
        exists = db.execute("SELECT id FROM animals WHERE id=? AND owner_id=?", (animal_id, current_user_id())).fetchone()
        if not exists:
            return bad("Animal not found.", 404)
        cur = db.execute(
            """INSERT INTO vaccinations(animal_id,owner_id,vaccine_name,administered_on,next_due_on,veterinarian,notes,created_at)
               VALUES(?,?,?,?,?,?,?,?)""",
            (animal_id,current_user_id(),vaccine,data.get("administered_on"),data.get("next_due_on"),
             data.get("veterinarian"),data.get("notes"),now())
        )
        db.commit()
        return jsonify({"success": True, "id": cur.lastrowid}), 201
    finally:
        db.close()


@platform_api.post("/animals/<int:animal_id>/milk")
@api_login_required
def add_milk_record(animal_id):
    data = payload()
    try:
        quantity = float(data.get("quantity_litres", 0))
        if quantity < 0 or data.get("session") not in {"morning", "evening"}:
            raise ValueError
    except (TypeError, ValueError):
        return bad("Enter a non-negative quantity and morning/evening session.")
    db = get_db()
    try:
        exists = db.execute("SELECT id FROM animals WHERE id=? AND owner_id=?", (animal_id, current_user_id())).fetchone()
        if not exists:
            return bad("Animal not found.", 404)
        db.execute(
            """INSERT INTO milk_records(animal_id,owner_id,record_date,session,quantity_litres,fat_percent,snf_percent,sale_rate,notes,created_at)
               VALUES(?,?,?,?,?,?,?,?,?,?)""",
            (animal_id,current_user_id(),data.get("record_date") or now()[:10],data["session"],quantity,
             data.get("fat_percent") or None,data.get("snf_percent") or None,data.get("sale_rate") or None,data.get("notes"),now())
        )
        db.commit()
        return jsonify({"success": True, "message": "Milk record saved."}), 201
    except sqlite3.IntegrityError:
        db.rollback()
        return bad("A milk record already exists for this animal, date and session.")
    finally:
        db.close()


# FARMER COMMUNITY
@platform_api.route("/community/posts", methods=["GET", "POST"])
@api_login_required
def community_posts():
    db = get_db()
    try:
        if request.method == "GET":
            rows = db.execute(
                """SELECT p.*, u.name AS author,
                   (SELECT COUNT(*) FROM post_likes l WHERE l.post_id=p.id) AS like_count,
                   (SELECT COUNT(*) FROM post_comments c WHERE c.post_id=p.id) AS comment_count,
                   EXISTS(SELECT 1 FROM post_likes l WHERE l.post_id=p.id AND l.user_id=?) AS liked
                   FROM community_posts p JOIN users u ON u.id=p.author_id
                   WHERE p.visibility='public' ORDER BY p.id DESC LIMIT 100""",
                (current_user_id(),)
            ).fetchall()
            return jsonify({"success": True, "posts": [dict(r) for r in rows]})
        body = str(payload().get("body", "")).strip()
        if not body or len(body) > 5000:
            return bad("Post text must contain 1–5000 characters.")
        cur = db.execute(
            "INSERT INTO community_posts(author_id,body,created_at,updated_at) VALUES(?,?,?,?)",
            (current_user_id(), body, now(), now())
        )
        db.commit()
        return jsonify({"success": True, "post_id": cur.lastrowid}), 201
    finally:
        db.close()


@platform_api.post("/community/posts/<int:post_id>/like")
@api_login_required
def toggle_like(post_id):
    db = get_db()
    try:
        if not db.execute("SELECT id FROM community_posts WHERE id=?", (post_id,)).fetchone():
            return bad("Post not found.", 404)
        existing = db.execute("SELECT 1 FROM post_likes WHERE post_id=? AND user_id=?", (post_id,current_user_id())).fetchone()
        if existing:
            db.execute("DELETE FROM post_likes WHERE post_id=? AND user_id=?", (post_id,current_user_id()))
            liked = False
        else:
            db.execute("INSERT INTO post_likes(post_id,user_id,created_at) VALUES(?,?,?)", (post_id,current_user_id(),now()))
            liked = True
        db.commit()
        return jsonify({"success": True, "liked": liked})
    finally:
        db.close()


@platform_api.post("/community/posts/<int:post_id>/comments")
@api_login_required
def add_comment(post_id):
    body = str(payload().get("body", "")).strip()
    if not body or len(body) > 2000:
        return bad("Comment must contain 1–2000 characters.")
    db = get_db()
    try:
        if not db.execute("SELECT id FROM community_posts WHERE id=?", (post_id,)).fetchone():
            return bad("Post not found.", 404)
        cur = db.execute("INSERT INTO post_comments(post_id,author_id,body,created_at) VALUES(?,?,?,?)",
                         (post_id,current_user_id(),body,now()))
        db.commit()
        return jsonify({"success": True, "comment_id": cur.lastrowid}), 201
    finally:
        db.close()


# LIVESTOCK / PRODUCT MARKETPLACE
@platform_api.route("/marketplace/listings", methods=["GET", "POST"])
@api_login_required
def marketplace_listings():
    db = get_db()
    try:
        if request.method == "GET":
            kind = request.args.get("type")
            sql = """SELECT l.*,u.name AS seller_name FROM marketplace_listings l
                     JOIN users u ON u.id=l.seller_id WHERE l.status='active'"""
            args = []
            if kind in {"animal", "product"}:
                sql += " AND l.listing_type=?"; args.append(kind)
            district = request.args.get("district", "").strip()
            if district:
                sql += " AND LOWER(COALESCE(l.district,''))=LOWER(?)"; args.append(district)
            sql += " ORDER BY l.id DESC LIMIT 100"
            return jsonify({"success": True, "listings": [dict(r) for r in db.execute(sql,args).fetchall()]})
        data = payload()
        title = str(data.get("title", "")).strip()
        kind = data.get("listing_type")
        try:
            price = float(data.get("price", 0))
        except (TypeError, ValueError):
            return bad("Enter a valid price.")
        if not title or kind not in {"animal", "product"} or price < 0:
            return bad("Enter a title, listing type and valid non-negative price.")
        cur = db.execute(
            """INSERT INTO marketplace_listings(seller_id,listing_type,title,description,category,breed,age_months,gender,price,village,district,created_at,updated_at)
               VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (current_user_id(),kind,title,data.get("description"),data.get("category"),data.get("breed"),
             data.get("age_months") or None,data.get("gender"),price,data.get("village"),data.get("district"),now(),now())
        )
        db.commit()
        return jsonify({"success": True, "listing_id": cur.lastrowid}), 201
    finally:
        db.close()


# VETERINARY SERVICES
@platform_api.post("/vets/profile")
@api_login_required
def create_vet_profile():
    data = payload()
    qualification = str(data.get("qualification", "")).strip()
    if not qualification:
        return bad("Veterinary qualification is required.")
    db = get_db()
    try:
        db.execute(
            """INSERT INTO veterinarians(user_id,qualification,specialization,registration_number,village,district,phone,bio,created_at,updated_at)
               VALUES(?,?,?,?,?,?,?,?,?,?)
               ON CONFLICT(user_id) DO UPDATE SET qualification=excluded.qualification,
               specialization=excluded.specialization, registration_number=excluded.registration_number,
               village=excluded.village,district=excluded.district,phone=excluded.phone,bio=excluded.bio,updated_at=excluded.updated_at""",
            (current_user_id(),qualification,data.get("specialization"),data.get("registration_number"),
             data.get("village"),data.get("district"),data.get("phone"),data.get("bio"),now(),now())
        )
        db.commit()
        return jsonify({"success": True, "verification_status": "pending"}), 201
    finally:
        db.close()


@platform_api.get("/vets")
@api_login_required
def find_vets():
    district = request.args.get("district", "").strip()
    db = get_db()
    try:
        rows = db.execute(
            """SELECT v.id,v.qualification,v.specialization,v.village,v.district,v.phone,v.verification_status,u.name
               FROM veterinarians v JOIN users u ON u.id=v.user_id
               WHERE v.verification_status='verified' AND (?='' OR LOWER(v.district)=LOWER(?))
               ORDER BY u.name LIMIT 100""", (district,district)
        ).fetchall()
        return jsonify({"success": True, "veterinarians": [dict(r) for r in rows]})
    finally:
        db.close()


@platform_api.post("/appointments")
@api_login_required
def book_appointment():
    data = payload()
    try:
        vet_id = int(data.get("vet_id"))
    except (TypeError, ValueError):
        return bad("Select a veterinarian.")
    reason = str(data.get("reason", "")).strip()
    appointment_at = str(data.get("appointment_at", "")).strip()
    if not reason or not appointment_at:
        return bad("Appointment date/time and reason are required.")
    db = get_db()
    try:
        vet = db.execute("SELECT id FROM veterinarians WHERE id=? AND verification_status='verified'", (vet_id,)).fetchone()
        if not vet:
            return bad("Verified veterinarian not found.", 404)
        cur = db.execute(
            """INSERT INTO vet_appointments(farmer_id,vet_id,animal_id,appointment_at,mode,reason,created_at,updated_at)
               VALUES(?,?,?,?,?,?,?,?)""",
            (current_user_id(),vet_id,data.get("animal_id") or None,appointment_at,data.get("mode") or "in_person",reason,now(),now())
        )
        db.commit()
        return jsonify({"success": True, "appointment_id": cur.lastrowid}), 201
    finally:
        db.close()


# DAIRY FARM DASHBOARD
@platform_api.get("/dairy/summary")
@api_login_required
def dairy_summary():
    db = get_db()
    try:
        uid = current_user_id()
        milk = db.execute("SELECT COALESCE(SUM(quantity_litres),0) AS litres FROM milk_records WHERE owner_id=?", (uid,)).fetchone()["litres"]
        sales = db.execute("SELECT COALESCE(SUM(quantity_litres*rate_per_litre),0) AS amount FROM dairy_sales WHERE owner_id=?", (uid,)).fetchone()["amount"]
        expenses = db.execute("SELECT COALESCE(SUM(amount),0) AS amount FROM farm_expenses WHERE owner_id=?", (uid,)).fetchone()["amount"]
        feed = db.execute("SELECT COALESCE(SUM(total_cost),0) AS amount FROM feed_purchases WHERE owner_id=?", (uid,)).fetchone()["amount"]
        return jsonify({"success": True, "total_milk_litres": milk, "milk_sales": sales,
                        "farm_expenses": expenses, "feed_purchases": feed,
                        "estimated_net": round(sales-expenses-feed,2)})
    finally:
        db.close()


# REMINDERS AND IN-APP NOTIFICATIONS
@platform_api.route("/reminders", methods=["GET", "POST"])
@api_login_required
def reminders():
    db = get_db()
    try:
        if request.method == "GET":
            rows = db.execute("SELECT * FROM reminders WHERE user_id=? ORDER BY due_at", (current_user_id(),)).fetchall()
            return jsonify({"success": True, "reminders": [dict(r) for r in rows]})
        data = payload()
        title, due = str(data.get("title","")).strip(), str(data.get("due_at","")).strip()
        if not title or not due:
            return bad("Reminder title and due date/time are required.")
        cur = db.execute(
            "INSERT INTO reminders(user_id,animal_id,reminder_type,title,due_at,details,created_at) VALUES(?,?,?,?,?,?,?)",
            (current_user_id(),data.get("animal_id") or None,data.get("reminder_type") or "general",title,due,data.get("details"),now())
        )
        db.commit()
        return jsonify({"success": True, "reminder_id": cur.lastrowid}), 201
    finally:
        db.close()


@platform_api.get("/notifications")
@api_login_required
def get_notifications():
    db = get_db()
    try:
        rows = db.execute("SELECT * FROM notifications WHERE user_id=? ORDER BY id DESC LIMIT 100", (current_user_id(),)).fetchall()
        return jsonify({"success": True, "notifications": [dict(r) for r in rows]})
    finally:
        db.close()


@platform_api.post("/notifications/<int:notification_id>/read")
@api_login_required
def mark_notification_read(notification_id):
    db = get_db()
    try:
        cur = db.execute("UPDATE notifications SET read_at=? WHERE id=? AND user_id=?",
                         (now(),notification_id,current_user_id()))
        db.commit()
        if not cur.rowcount:
            return bad("Notification not found.", 404)
        return jsonify({"success": True})
    finally:
        db.close()


# GOVERNMENT RESOURCES AND COMMUNITY EVENTS
@platform_api.get("/resources")
@api_login_required
def resources():
    db = get_db()
    try:
        rows = db.execute("SELECT * FROM government_resources WHERE published=1 ORDER BY updated_at DESC").fetchall()
        return jsonify({"success": True, "resources": [dict(r) for r in rows]})
    finally:
        db.close()


@platform_api.get("/events")
@api_login_required
def events():
    db = get_db()
    try:
        rows = db.execute("SELECT * FROM community_events WHERE published=1 ORDER BY starts_at").fetchall()
        return jsonify({"success": True, "events": [dict(r) for r in rows]})
    finally:
        db.close()


@platform_api.get("/admin/overview")
@admin_required
def admin_overview():
    db = get_db()
    try:
        tables = ("users","animals","veterinarians","community_posts","marketplace_listings",
                  "vet_appointments","content_reports","government_resources","community_events")
        counts = {table: db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] for table in tables}
        return jsonify({"success": True, "counts": counts})
    finally:
        db.close()


@platform_api.post("/admin/vets/<int:vet_id>/verify")
@admin_required
def verify_vet(vet_id):
    db = get_db()
    try:
        cur = db.execute("UPDATE veterinarians SET verification_status='verified',updated_at=? WHERE id=?", (now(),vet_id))
        db.commit()
        if not cur.rowcount:
            return bad("Veterinarian not found.", 404)
        return jsonify({"success": True, "verification_status": "verified"})
    finally:
        db.close()
