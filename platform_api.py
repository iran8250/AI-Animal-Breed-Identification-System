"""Authenticated JSON API for the BreedWise AI livestock platform.

All SQL is parameterized. Every farmer-owned record is scoped to session user_id.
File uploads are limited to validated platform media/documents; payment-card processing is intentionally out of scope.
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


# EXTENDED FARMER PROFILE, SOCIAL GRAPH, GROUPS AND SAVED CONTENT
@platform_api.route("/profile", methods=["GET", "POST"])
@api_login_required
def farmer_profile():
    db = get_db()
    try:
        uid = current_user_id()
        if request.method == "GET":
            row = db.execute("SELECT u.name,u.email,u.phone,p.* FROM users u LEFT JOIN farmer_profiles p ON p.user_id=u.id WHERE u.id=?", (uid,)).fetchone()
            return jsonify({"success": True, "profile": dict(row) if row else {}})
        data = payload()
        db.execute("""INSERT INTO farmer_profiles(user_id,phone,village,district,state,farm_name,farm_size_acres,farm_details,created_at,updated_at)
          VALUES(?,?,?,?,?,?,?,?,?,?) ON CONFLICT(user_id) DO UPDATE SET phone=excluded.phone,village=excluded.village,
          district=excluded.district,state=excluded.state,farm_name=excluded.farm_name,farm_size_acres=excluded.farm_size_acres,
          farm_details=excluded.farm_details,updated_at=excluded.updated_at""",
          (uid,data.get("phone"),data.get("village"),data.get("district"),data.get("state"),data.get("farm_name"),
           data.get("farm_size_acres") or None,data.get("farm_details"),now(),now()))
        if data.get("phone") is not None:
            db.execute("UPDATE users SET phone=? WHERE id=?", (data.get("phone"),uid))
        db.commit()
        return jsonify({"success": True})
    finally:
        db.close()


@platform_api.post("/farmers/<int:farmer_id>/follow")
@api_login_required
def toggle_follow(farmer_id):
    uid=current_user_id()
    if farmer_id == uid: return bad("You cannot follow your own profile.")
    db=get_db()
    try:
        if not db.execute("SELECT id FROM users WHERE id=?", (farmer_id,)).fetchone(): return bad("Farmer not found.",404)
        found=db.execute("SELECT 1 FROM farmer_follows WHERE follower_id=? AND followed_id=?", (uid,farmer_id)).fetchone()
        if found:
            db.execute("DELETE FROM farmer_follows WHERE follower_id=? AND followed_id=?", (uid,farmer_id)); following=False
        else:
            db.execute("INSERT INTO farmer_follows(follower_id,followed_id,created_at) VALUES(?,?,?)",(uid,farmer_id,now())); following=True
        db.commit()
        return jsonify({"success":True,"following":following})
    finally: db.close()


@platform_api.route("/groups", methods=["GET","POST"])
@api_login_required
def groups():
    db=get_db()
    try:
        if request.method=="GET":
            rows=db.execute("""SELECT g.*,u.name AS owner_name,(SELECT COUNT(*) FROM group_members m WHERE m.group_id=g.id) AS member_count
              FROM community_groups g JOIN users u ON u.id=g.owner_id ORDER BY g.id DESC""").fetchall()
            return jsonify({"success":True,"groups":[dict(r) for r in rows]})
        d=payload(); name=str(d.get("name","")).strip()
        if not name: return bad("Group name is required.")
        cur=db.execute("INSERT INTO community_groups(owner_id,name,description,district,interest_tag,created_at) VALUES(?,?,?,?,?,?)",
          (current_user_id(),name,d.get("description"),d.get("district"),d.get("interest_tag"),now()))
        db.execute("INSERT INTO group_members(group_id,user_id,joined_at) VALUES(?,?,?)",(cur.lastrowid,current_user_id(),now()))
        db.commit(); return jsonify({"success":True,"group_id":cur.lastrowid}),201
    finally: db.close()


@platform_api.post("/groups/<int:group_id>/join")
@api_login_required
def join_group(group_id):
    db=get_db()
    try:
        if not db.execute("SELECT id FROM community_groups WHERE id=?",(group_id,)).fetchone(): return bad("Group not found.",404)
        db.execute("INSERT OR IGNORE INTO group_members(group_id,user_id,joined_at) VALUES(?,?,?)",(group_id,current_user_id(),now()))
        db.commit(); return jsonify({"success":True,"joined":True})
    finally: db.close()


@platform_api.route("/saved-posts", methods=["GET","POST"])
@api_login_required
def saved_posts():
    db=get_db()
    try:
        uid=current_user_id()
        if request.method=="GET":
            rows=db.execute("""SELECT p.*,u.name AS author FROM saved_posts s JOIN community_posts p ON p.id=s.post_id
              JOIN users u ON u.id=p.author_id WHERE s.user_id=? ORDER BY s.created_at DESC""",(uid,)).fetchall()
            return jsonify({"success":True,"posts":[dict(r) for r in rows]})
        post_id=payload().get("post_id")
        try: post_id=int(post_id)
        except (TypeError,ValueError): return bad("A valid post_id is required.")
        if not db.execute("SELECT id FROM community_posts WHERE id=?",(post_id,)).fetchone(): return bad("Post not found.",404)
        db.execute("INSERT OR IGNORE INTO saved_posts(user_id,post_id,created_at) VALUES(?,?,?)",(uid,post_id,now()))
        db.commit(); return jsonify({"success":True})
    finally: db.close()


@platform_api.delete("/saved-posts/<int:post_id>")
@api_login_required
def unsave_post(post_id):
    db=get_db()
    try:
        db.execute("DELETE FROM saved_posts WHERE user_id=? AND post_id=?",(current_user_id(),post_id))
        db.commit(); return jsonify({"success":True})
    finally: db.close()


# ANIMAL HEALTH, FEEDING, BREEDING AND CALVING RECORDS
@platform_api.post("/animals/<int:animal_id>/records/<record_type>")
@api_login_required
def add_animal_record(animal_id,record_type):
    allowed={
      "medical":("medical_records",("visit_date","veterinarian","diagnosis","treatment","follow_up_on","notes"),("visit_date",)),
      "feeding":("feeding_records",("record_date","feed_name","quantity_kg","cost","notes"),("record_date","feed_name","quantity_kg")),
      "breeding":("breeding_records",("event_type","event_date","sire_or_bull","insemination_type","pregnancy_check_date","result","expected_calving_date","notes"),("event_type","event_date")),
      "calving":("calving_records",("calving_date","calf_code","calf_gender","complications","notes"),("calving_date",))
    }
    if record_type not in allowed: return bad("Unsupported animal record type.")
    table,fields,required=allowed[record_type]; d=payload()
    if any(not str(d.get(k,"")).strip() for k in required): return bad("Complete all required record fields.")
    db=get_db()
    try:
        if not db.execute("SELECT id FROM animals WHERE id=? AND owner_id=?",(animal_id,current_user_id())).fetchone(): return bad("Animal not found.",404)
        cols=("animal_id","owner_id")+fields+("created_at",)
        vals=(animal_id,current_user_id())+tuple(d.get(k) or None for k in fields)+(now(),)
        marks=",".join("?" for _ in cols)
        cur=db.execute("INSERT INTO "+table+"("+",".join(cols)+") VALUES("+marks+")",vals)
        db.commit(); return jsonify({"success":True,"record_id":cur.lastrowid}),201
    finally: db.close()


# MARKETPLACE WISHLIST AND REPORTING
@platform_api.post("/marketplace/listings/<int:listing_id>/wishlist")
@api_login_required
def toggle_wishlist(listing_id):
    db=get_db()
    try:
        if not db.execute("SELECT id FROM marketplace_listings WHERE id=? AND status='active'",(listing_id,)).fetchone(): return bad("Listing not found.",404)
        uid=current_user_id()
        exists=db.execute("SELECT 1 FROM listing_wishlist WHERE user_id=? AND listing_id=?",(uid,listing_id)).fetchone()
        if exists:
            db.execute("DELETE FROM listing_wishlist WHERE user_id=? AND listing_id=?",(uid,listing_id)); saved=False
        else:
            db.execute("INSERT INTO listing_wishlist(user_id,listing_id,created_at) VALUES(?,?,?)",(uid,listing_id,now())); saved=True
        db.commit(); return jsonify({"success":True,"saved":saved})
    finally: db.close()


@platform_api.post("/reports")
@api_login_required
def report_content():
    d=payload(); target=str(d.get("target_type","")).strip(); reason=str(d.get("reason","")).strip()
    if target not in {"post","listing","user","comment"} or not reason: return bad("Choose a valid report type and provide a reason.")
    try: target_id=int(d.get("target_id"))
    except (TypeError,ValueError): return bad("A valid target_id is required.")
    db=get_db()
    try:
        cur=db.execute("INSERT INTO content_reports(reporter_id,target_type,target_id,reason,details,created_at) VALUES(?,?,?,?,?,?)",
          (current_user_id(),target,target_id,reason,d.get("details"),now()))
        db.commit(); return jsonify({"success":True,"report_id":cur.lastrowid}),201
    finally: db.close()


# VETERINARY APPOINTMENT LIFECYCLE
@platform_api.get("/appointments")
@api_login_required
def list_appointments():
    db=get_db()
    try:
        rows=db.execute("""SELECT a.*,v.user_id AS veterinarian_user_id,u.name AS veterinarian_name
          FROM vet_appointments a JOIN veterinarians v ON v.id=a.vet_id JOIN users u ON u.id=v.user_id
          WHERE a.farmer_id=? ORDER BY a.appointment_at DESC""",(current_user_id(),)).fetchall()
        return jsonify({"success":True,"appointments":[dict(r) for r in rows]})
    finally: db.close()


@platform_api.post("/appointments/<int:appointment_id>/cancel")
@api_login_required
def cancel_appointment(appointment_id):
    db=get_db()
    try:
        cur=db.execute("UPDATE vet_appointments SET status='cancelled',updated_at=? WHERE id=? AND farmer_id=? AND status IN ('pending','accepted')",
          (now(),appointment_id,current_user_id()))
        db.commit()
        if not cur.rowcount: return bad("Appointment cannot be cancelled or was not found.",404)
        return jsonify({"success":True,"status":"cancelled"})
    finally: db.close()


@platform_api.post("/appointments/<int:appointment_id>/status")
@admin_required
def update_appointment_status(appointment_id):
    status=str(payload().get("status","")).strip()
    if status not in {"accepted","rejected","rescheduled","completed"}: return bad("Invalid appointment status.")
    db=get_db()
    try:
        cur=db.execute("UPDATE vet_appointments SET status=?,updated_at=? WHERE id=?",(status,now(),appointment_id))
        db.commit()
        if not cur.rowcount: return bad("Appointment not found.",404)
        return jsonify({"success":True,"status":status})
    finally: db.close()


# DAIRY BUSINESS RECORDS
@platform_api.post("/dairy/sales")
@api_login_required
def add_dairy_sale():
    d=payload()
    try: qty=float(d.get("quantity_litres")); rate=float(d.get("rate_per_litre"))
    except (TypeError,ValueError): return bad("Enter valid milk quantity and rate.")
    if qty<0 or rate<0 or not d.get("sale_date"): return bad("Enter a valid sale date and non-negative quantity/rate.")
    db=get_db()
    try:
        cur=db.execute("""INSERT INTO dairy_sales(owner_id,sale_date,quantity_litres,rate_per_litre,buyer_name,payment_status,notes,created_at)
          VALUES(?,?,?,?,?,?,?,?)""",(current_user_id(),d["sale_date"],qty,rate,d.get("buyer_name"),d.get("payment_status") or "pending",d.get("notes"),now()))
        db.commit(); return jsonify({"success":True,"sale_id":cur.lastrowid}),201
    finally: db.close()


@platform_api.post("/dairy/expenses")
@api_login_required
def add_farm_expense():
    d=payload()
    try: amount=float(d.get("amount"))
    except (TypeError,ValueError): return bad("Enter a valid expense amount.")
    if amount<0 or not d.get("expense_date") or not str(d.get("category","")).strip(): return bad("Date, category and non-negative amount are required.")
    db=get_db()
    try:
        cur=db.execute("INSERT INTO farm_expenses(owner_id,expense_date,category,description,amount,created_at) VALUES(?,?,?,?,?,?)",
          (current_user_id(),d["expense_date"],d["category"],d.get("description"),amount,now()))
        db.commit(); return jsonify({"success":True,"expense_id":cur.lastrowid}),201
    finally: db.close()


@platform_api.post("/dairy/feed-purchases")
@api_login_required
def add_feed_purchase():
    d=payload()
    try: qty=float(d.get("quantity_kg")); cost=float(d.get("total_cost"))
    except (TypeError,ValueError): return bad("Enter valid feed quantity and total cost.")
    if qty<0 or cost<0 or not d.get("purchase_date") or not str(d.get("feed_name","")).strip(): return bad("Date, feed name, quantity and cost are required.")
    db=get_db()
    try:
        cur=db.execute("INSERT INTO feed_purchases(owner_id,purchase_date,feed_name,quantity_kg,total_cost,supplier,created_at) VALUES(?,?,?,?,?,?,?)",
          (current_user_id(),d["purchase_date"],d["feed_name"],qty,cost,d.get("supplier"),now()))
        db.commit(); return jsonify({"success":True,"purchase_id":cur.lastrowid}),201
    finally: db.close()


@platform_api.route("/dairy/employees",methods=["GET","POST"])
@api_login_required
def dairy_employees():
    db=get_db()
    try:
        uid=current_user_id()
        if request.method=="GET":
            rows=db.execute("SELECT * FROM farm_employees WHERE owner_id=? AND active=1 ORDER BY name",(uid,)).fetchall()
            return jsonify({"success":True,"employees":[dict(r) for r in rows]})
        d=payload(); name=str(d.get("name","")).strip()
        if not name: return bad("Employee name is required.")
        try: salary=float(d.get("salary") or 0)
        except (TypeError,ValueError): return bad("Enter a valid salary.")
        if salary<0: return bad("Salary cannot be negative.")
        cur=db.execute("INSERT INTO farm_employees(owner_id,name,role,phone,salary,joined_on) VALUES(?,?,?,?,?,?)",
          (uid,name,d.get("role"),d.get("phone"),salary,d.get("joined_on")))
        db.commit(); return jsonify({"success":True,"employee_id":cur.lastrowid}),201
    finally: db.close()


@platform_api.get("/dairy/report")
@api_login_required
def dairy_report():
    month=str(request.args.get("month","")).strip()
    if len(month)!=7 or month[4]!="-": return bad("Provide month as YYYY-MM.")
    db=get_db()
    try:
        uid=current_user_id()
        milk=db.execute("SELECT COALESCE(SUM(quantity_litres),0) FROM milk_records WHERE owner_id=? AND record_date LIKE ?",(uid,month+"-%")).fetchone()[0]
        sales=db.execute("SELECT COALESCE(SUM(quantity_litres*rate_per_litre),0) FROM dairy_sales WHERE owner_id=? AND sale_date LIKE ?",(uid,month+"-%")).fetchone()[0]
        expenses=db.execute("SELECT COALESCE(SUM(amount),0) FROM farm_expenses WHERE owner_id=? AND expense_date LIKE ?",(uid,month+"-%")).fetchone()[0]
        feed=db.execute("SELECT COALESCE(SUM(total_cost),0) FROM feed_purchases WHERE owner_id=? AND purchase_date LIKE ?",(uid,month+"-%")).fetchone()[0]
        return jsonify({"success":True,"month":month,"milk_litres":milk,"sales":sales,"expenses":expenses,"feed_cost":feed,"net":round(sales-expenses-feed,2)})
    finally: db.close()


# ADMIN PUBLISHING AND MODERATION
@platform_api.post("/admin/resources")
@admin_required
def admin_create_resource():
    d=payload(); title=str(d.get("title","")).strip(); kind=str(d.get("resource_type","")).strip()
    if not title or not kind: return bad("Resource title and type are required.")
    db=get_db()
    try:
        cur=db.execute("""INSERT INTO government_resources(author_id,resource_type,title,summary,eligibility,application_process,official_url,published,verified_on,created_at,updated_at)
          VALUES(?,?,?,?,?,?,?,?,?,?,?)""",(current_user_id(),kind,title,d.get("summary"),d.get("eligibility"),d.get("application_process"),d.get("official_url"),1 if d.get("published") else 0,d.get("verified_on"),now(),now()))
        db.commit(); return jsonify({"success":True,"resource_id":cur.lastrowid}),201
    finally: db.close()


@platform_api.post("/admin/events")
@admin_required
def admin_create_event():
    d=payload(); title=str(d.get("title","")).strip(); starts=str(d.get("starts_at","")).strip()
    if not title or not starts: return bad("Event title and start date/time are required.")
    db=get_db()
    try:
        cur=db.execute("INSERT INTO community_events(author_id,title,description,venue,district,starts_at,ends_at,contact_info,published,created_at) VALUES(?,?,?,?,?,?,?,?,?,?)",
          (current_user_id(),title,d.get("description"),d.get("venue"),d.get("district"),starts,d.get("ends_at"),d.get("contact_info"),1 if d.get("published") else 0,now()))
        db.commit(); return jsonify({"success":True,"event_id":cur.lastrowid}),201
    finally: db.close()


@platform_api.get("/admin/reports")
@admin_required
def admin_reports():
    db=get_db()
    try:
        rows=db.execute("SELECT * FROM content_reports WHERE status='open' ORDER BY created_at").fetchall()
        return jsonify({"success":True,"reports":[dict(r) for r in rows]})
    finally: db.close()


@platform_api.post("/admin/reports/<int:report_id>/resolve")
@admin_required
def resolve_report(report_id):
    db=get_db()
    try:
        cur=db.execute("UPDATE content_reports SET status='resolved',reviewed_by=?,reviewed_at=? WHERE id=? AND status='open'",
          (current_user_id(),now(),report_id))
        db.commit()
        if not cur.rowcount: return bad("Open report not found.",404)
        return jsonify({"success":True,"status":"resolved"})
    finally: db.close()


# SECURE UPLOADS, QR CODES, DOCUMENT ACCESS AND MEDIA
import os
import uuid
from pathlib import Path
from flask import current_app, send_file
from werkzeug.utils import secure_filename
from PIL import Image
from io import BytesIO

IMAGE_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}
DOCUMENT_EXTENSIONS = {"pdf", "jpg", "jpeg", "png", "webp"}
MEDIA_EXTENSIONS = IMAGE_EXTENSIONS | {"mp4", "webm", "mov"}


def store_upload(file_storage, folder, allowed):
    if not file_storage or not file_storage.filename:
        return None, "Choose a file."
    original = secure_filename(file_storage.filename)
    if "." not in original:
        return None, "File extension is required."
    ext = original.rsplit(".", 1)[1].lower()
    if ext not in allowed:
        return None, "This file type is not allowed."
    root = Path(current_app.config["UPLOAD_FOLDER"]).resolve()
    target_dir = (root / "platform" / folder).resolve()
    if root not in target_dir.parents:
        return None, "Invalid upload location."
    target_dir.mkdir(parents=True, exist_ok=True)
    name = uuid.uuid4().hex + "." + ext
    target = target_dir / name
    try:
        if ext in IMAGE_EXTENSIONS:
            image = Image.open(file_storage.stream)
            image.verify()
            file_storage.stream.seek(0)
        elif ext == "pdf":
            head = file_storage.stream.read(5)
            file_storage.stream.seek(0)
            if head != b"%PDF-":
                return None, "The uploaded PDF file is invalid."
        elif ext in {"mp4", "mov"}:
            head = file_storage.stream.read(16)
            file_storage.stream.seek(0)
            if b"ftyp" not in head:
                return None, "The uploaded video file is invalid."
        file_storage.save(str(target))
        return str(target.relative_to(root)), None
    except Exception:
        try:
            target.unlink(missing_ok=True)
        except Exception:
            pass
        return None, "The uploaded file could not be validated."


@platform_api.post("/animals/<int:animal_id>/documents")
@api_login_required
def upload_animal_document(animal_id):
    title = str(request.form.get("title", "")).strip()
    if not title or len(title) > 120:
        return bad("Document title is required (maximum 120 characters).")
    db = get_db()
    try:
        if not db.execute("SELECT id FROM animals WHERE id=? AND owner_id=?", (animal_id,current_user_id())).fetchone():
            return bad("Animal not found.",404)
        relative, error = store_upload(request.files.get("file"), "animal-documents", DOCUMENT_EXTENSIONS)
        if error: return bad(error)
        cur = db.execute("INSERT INTO animal_documents(animal_id,owner_id,title,document_type,file_path,created_at) VALUES(?,?,?,?,?,?)",
                         (animal_id,current_user_id(),title,request.form.get("document_type"),relative,now()))
        db.commit()
        return jsonify({"success":True,"document_id":cur.lastrowid}),201
    finally: db.close()


@platform_api.get("/animals/<int:animal_id>/qr")
@api_login_required
def animal_qr_code(animal_id):
    db=get_db()
    try:
        animal=db.execute("SELECT animal_code,name,category,breed FROM animals WHERE id=? AND owner_id=?",(animal_id,current_user_id())).fetchone()
        if not animal: return bad("Animal not found.",404)
        import qrcode
        qr=qrcode.make("BreedWise AI Animal Record\nID: "+animal["animal_code"]+"\nName: "+animal["name"]+"\nCategory: "+animal["category"]+"\nBreed: "+str(animal["breed"] or "Not recorded"))
        output=BytesIO(); qr.save(output,format="PNG"); output.seek(0)
        return send_file(output,mimetype="image/png",download_name=animal["animal_code"]+"-QR.png")
    finally: db.close()


@platform_api.post("/community/posts/<int:post_id>/media")
@api_login_required
def upload_post_media(post_id):
    db=get_db()
    try:
        if not db.execute("SELECT id FROM community_posts WHERE id=? AND author_id=?",(post_id,current_user_id())).fetchone():
            return bad("Post not found or you cannot edit it.",404)
        relative,error=store_upload(request.files.get("file"),"community-media",MEDIA_EXTENSIONS)
        if error: return bad(error)
        ext=relative.rsplit(".",1)[-1]
        media_type="image" if ext in IMAGE_EXTENSIONS else "video"
        db.execute("INSERT INTO post_media(post_id,media_path,media_type) VALUES(?,?,?)",(post_id,relative,media_type))
        db.commit()
        return jsonify({"success":True,"media_type":media_type}),201
    finally: db.close()


@platform_api.get("/files/<int:file_id>")
@api_login_required
def get_owned_file(file_id):
    db=get_db()
    try:
        uid=current_user_id()
        row=db.execute("""SELECT file_path AS path,'document' AS kind FROM animal_documents WHERE id=? AND owner_id=?
          UNION ALL SELECT report_path AS path,'vet-report' AS kind FROM vet_reports WHERE id=? AND uploaded_by=?
          UNION ALL SELECT m.media_path AS path,'media' AS kind FROM post_media m JOIN community_posts p ON p.id=m.post_id
          WHERE m.rowid=? AND (p.author_id=? OR p.visibility='public') LIMIT 1""",
          (file_id,uid,file_id,uid,file_id,uid)).fetchone()
        if not row: return bad("File not found or access denied.",404)
        root=Path(current_app.config["UPLOAD_FOLDER"]).resolve()
        target=(root/row["path"]).resolve()
        if root not in target.parents or not target.is_file(): return bad("File not available.",404)
        return send_file(str(target),as_attachment=True,download_name=target.name)
    finally: db.close()


# VETERINARIAN DASHBOARD, APPOINTMENT RESPONSE, REPORTS AND REVIEWS
@platform_api.get("/vet/appointments")
@api_login_required
def vet_appointments():
    db=get_db()
    try:
        vet=db.execute("SELECT id FROM veterinarians WHERE user_id=?",(current_user_id(),)).fetchone()
        if not vet: return bad("Veterinarian profile not found.",404)
        rows=db.execute("""SELECT a.*,u.name AS farmer_name,an.name AS animal_name FROM vet_appointments a
          JOIN users u ON u.id=a.farmer_id LEFT JOIN animals an ON an.id=a.animal_id
          WHERE a.vet_id=? ORDER BY a.appointment_at DESC""",(vet["id"],)).fetchall()
        return jsonify({"success":True,"appointments":[dict(r) for r in rows]})
    finally: db.close()


@platform_api.post("/vet/appointments/<int:appointment_id>/status")
@api_login_required
def vet_update_appointment(appointment_id):
    status=str(payload().get("status","")).strip()
    if status not in {"accepted","rejected","rescheduled","completed"}: return bad("Invalid appointment status.")
    db=get_db()
    try:
        vet=db.execute("SELECT id FROM veterinarians WHERE user_id=? AND verification_status='verified'",(current_user_id(),)).fetchone()
        if not vet: return bad("A verified veterinarian profile is required.",403)
        cur=db.execute("UPDATE vet_appointments SET status=?,vet_note=?,updated_at=? WHERE id=? AND vet_id=?",
          (status,payload().get("vet_note"),now(),appointment_id,vet["id"]))
        db.commit()
        if not cur.rowcount: return bad("Appointment not found.",404)
        return jsonify({"success":True,"status":status})
    finally: db.close()


@platform_api.post("/vet/appointments/<int:appointment_id>/reports")
@api_login_required
def upload_vet_report(appointment_id):
    db=get_db()
    try:
        vet=db.execute("SELECT id FROM veterinarians WHERE user_id=? AND verification_status='verified'",(current_user_id(),)).fetchone()
        appt=db.execute("SELECT id FROM vet_appointments WHERE id=? AND vet_id=?",(appointment_id,vet["id"] if vet else -1)).fetchone()
        if not appt: return bad("Verified veterinarian appointment not found.",404)
        relative,error=store_upload(request.files.get("file"),"vet-reports",{"pdf"})
        if error: return bad(error)
        cur=db.execute("INSERT INTO vet_reports(appointment_id,uploaded_by,report_path,description,created_at) VALUES(?,?,?,?,?)",
          (appointment_id,current_user_id(),relative,request.form.get("description"),now()))
        db.commit(); return jsonify({"success":True,"report_id":cur.lastrowid}),201
    finally: db.close()


@platform_api.post("/appointments/<int:appointment_id>/reviews")
@api_login_required
def review_vet(appointment_id):
    d=payload()
    try: rating=int(d.get("rating"))
    except (TypeError,ValueError): return bad("Rating must be between 1 and 5.")
    if rating not in range(1,6): return bad("Rating must be between 1 and 5.")
    db=get_db()
    try:
        appt=db.execute("SELECT vet_id,status FROM vet_appointments WHERE id=? AND farmer_id=?",(appointment_id,current_user_id())).fetchone()
        if not appt or appt["status"]!="completed": return bad("Only completed appointments can be reviewed.",400)
        db.execute("INSERT INTO vet_reviews(appointment_id,farmer_id,vet_id,rating,review,created_at) VALUES(?,?,?,?,?,?)",
          (appointment_id,current_user_id(),appt["vet_id"],rating,str(d.get("review",""))[:1500],now()))
        db.commit(); return jsonify({"success":True}),201
    except sqlite3.IntegrityError: return bad("You have already reviewed this appointment.")
    finally: db.close()


# MARKETPLACE PRIVATE MESSAGING
@platform_api.route("/marketplace/listings/<int:listing_id>/messages",methods=["GET","POST"])
@api_login_required
def listing_messages(listing_id):
    db=get_db()
    try:
        listing=db.execute("SELECT seller_id,status FROM marketplace_listings WHERE id=?",(listing_id,)).fetchone()
        if not listing: return bad("Listing not found.",404)
        uid=current_user_id()
        if uid==listing["seller_id"]: partner=request.args.get("user_id",type=int) if request.method=="GET" else payload().get("receiver_id")
        else: partner=listing["seller_id"]
        if request.method=="GET":
            if not partner: return bad("Select a conversation participant.")
            rows=db.execute("""SELECT m.*,u.name AS sender_name FROM marketplace_messages m JOIN users u ON u.id=m.sender_id
              WHERE m.listing_id=? AND ((m.sender_id=? AND m.receiver_id=?) OR (m.sender_id=? AND m.receiver_id=?))
              ORDER BY m.id ASC LIMIT 200""",(listing_id,uid,partner,partner,uid)).fetchall()
            return jsonify({"success":True,"messages":[dict(r) for r in rows]})
        body=str(payload().get("body","")).strip()
        try: receiver=int(partner)
        except (TypeError,ValueError): return bad("A valid recipient is required.")
        if receiver==uid or not body or len(body)>2000: return bad("Message must contain 1–2000 characters and have another recipient.")
        if not db.execute("SELECT id FROM users WHERE id=?",(receiver,)).fetchone(): return bad("Recipient not found.",404)
        if uid!=listing["seller_id"] and receiver!=listing["seller_id"]: return bad("Messages must be sent to the listing owner.",403)
        if uid==listing["seller_id"]:
            participant=db.execute("""SELECT id FROM marketplace_messages WHERE listing_id=?
              AND ((sender_id=? AND receiver_id=?) OR (sender_id=? AND receiver_id=?)) LIMIT 1""",
              (listing_id,receiver,uid,uid,receiver)).fetchone()
            if not participant: return bad("A seller can reply only to a buyer who has already contacted them.",403)
        cur=db.execute("INSERT INTO marketplace_messages(listing_id,sender_id,receiver_id,body,created_at) VALUES(?,?,?,?,?)",
          (listing_id,uid,receiver,body,now()))
        db.commit(); return jsonify({"success":True,"message_id":cur.lastrowid}),201
    finally: db.close()


# DATA EXPORTS: CSV is not required; provide PDF and XLSX for the signed-in farmer.
@platform_api.get("/exports/animals.xlsx")
@api_login_required
def export_animals_xlsx():
    from openpyxl import Workbook
    db=get_db()
    try:
        rows=db.execute("SELECT animal_code,name,category,breed,birth_date,age_months,gender,status FROM animals WHERE owner_id=? ORDER BY id",(current_user_id(),)).fetchall()
    finally: db.close()
    wb=Workbook(); ws=wb.active; ws.title="Animals"
    ws.append(["Animal ID","Name","Category","Breed","Birth date","Age months","Gender","Status"])
    for row in rows: ws.append(list(row))
    output=BytesIO(); wb.save(output); output.seek(0)
    return send_file(output,mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",as_attachment=True,download_name="breedwise-animals.xlsx")


@platform_api.get("/exports/dairy.pdf")
@api_login_required
def export_dairy_pdf():
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    db=get_db()
    try:
        uid=current_user_id()
        milk=db.execute("SELECT record_date,session,quantity_litres,fat_percent,snf_percent FROM milk_records WHERE owner_id=? ORDER BY record_date DESC LIMIT 500",(uid,)).fetchall()
        sales=db.execute("SELECT sale_date,quantity_litres,rate_per_litre,buyer_name FROM dairy_sales WHERE owner_id=? ORDER BY sale_date DESC LIMIT 300",(uid,)).fetchall()
        expenses=db.execute("SELECT expense_date,category,amount FROM farm_expenses WHERE owner_id=? ORDER BY expense_date DESC LIMIT 300",(uid,)).fetchall()
    finally: db.close()
    output=BytesIO(); pdf=canvas.Canvas(output,pagesize=A4); width,height=A4; y=height-48
    pdf.setTitle("BreedWise Dairy Report")
    pdf.setFont("Helvetica-Bold",16); pdf.drawString(42,y,"BreedWise AI - Dairy Farm Report"); y-=28
    pdf.setFont("Helvetica",9); pdf.drawString(42,y,"Generated: "+now()[:19]); y-=24
    for heading,items in (("Milk records",milk),("Milk sales",sales),("Farm expenses",expenses)):
        if y<90: pdf.showPage(); y=height-48
        pdf.setFont("Helvetica-Bold",12); pdf.drawString(42,y,heading); y-=18
        pdf.setFont("Helvetica",8)
        for item in items:
            line=" | ".join(str(v if v is not None else "-") for v in item)
            pdf.drawString(46,y,line[:115]); y-=12
            if y<45: pdf.showPage(); y=height-48; pdf.setFont("Helvetica",8)
        y-=12
    pdf.save(); output.seek(0)
    return send_file(output,mimetype="application/pdf",as_attachment=True,download_name="breedwise-dairy-report.pdf")


# DUE REMINDER PROCESSOR: creates each in-app alert once when the farmer opens reminders.
@platform_api.post("/reminders/process-due")
@api_login_required
def process_due_reminders():
    db=get_db()
    try:
        uid=current_user_id()
        due=db.execute("SELECT id,title,due_at FROM reminders WHERE user_id=? AND status='pending' AND due_at<=?",
          (uid,now())).fetchall()
        created=0
        for item in due:
            exists=db.execute("SELECT id FROM notifications WHERE user_id=? AND notification_type='reminder_due' AND target_url=?",
              (uid,"/platform?reminder="+str(item["id"]))).fetchone()
            if not exists:
                db.execute("INSERT INTO notifications(user_id,notification_type,message,target_url,created_at) VALUES(?,?,?,?,?)",
                  (uid,"reminder_due","Reminder due: "+item["title"],"/platform?reminder="+str(item["id"]),now()))
                created+=1
        db.commit()
        return jsonify({"success":True,"notifications_created":created,"due_count":len(due)})
    finally: db.close()


@platform_api.get("/admin/vets/pending")
@admin_required
def admin_pending_vets():
    db=get_db()
    try:
        rows=db.execute("""SELECT v.*,u.name,u.email FROM veterinarians v JOIN users u ON u.id=v.user_id
          WHERE v.verification_status='pending' ORDER BY v.created_at""").fetchall()
        return jsonify({"success":True,"veterinarians":[dict(r) for r in rows]})
    finally: db.close()
