import os, uuid
from datetime import datetime
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from PIL import Image
from config import Config
from database import init_db, get_db
from ai_service import identify_animal
import requests
from math import radians, sin, cos, sqrt, atan2
from weather_service import get_weather, get_weather_for_native_region
import sqlite3

app = Flask(__name__)
app.config.from_object(Config)
os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
init_db()

ALLOWED = {"jpg", "jpeg", "png", "webp"}

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("user_id"):
            flash("Please log in to continue.", "warning")
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED

@app.route("/")
def home():
    if session.get("user_id"):
        return redirect(url_for("dashboard"))
    return render_template("landing.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if not name or not email or len(password) < 6:
            flash("Enter your name, a valid email and a password of at least 6 characters.", "danger")
            return render_template("auth.html", mode="register")
        db = get_db()
        try:
            db.execute(
                """
                INSERT INTO users(name, email, password_hash, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (
                    name,
                    email,
                    generate_password_hash(password),
                    datetime.utcnow().isoformat()
                )
            )

            db.commit()

            user = db.execute(
                "SELECT id, name FROM users WHERE email = ?",
                (email,)
            ).fetchone()

            session["user_id"] = user["id"]
            session["user_name"] = user["name"]

            return redirect(url_for("dashboard"))

        except sqlite3.IntegrityError as exc:
            db.rollback()
            app.logger.exception("Registration database integrity error")

            if "UNIQUE constraint failed: users.email" in str(exc):
                flash("This email is already registered. Please log in.", "warning")
            else:
                flash("Database constraint error. Please check Render logs.", "danger")

        except Exception:
            db.rollback()
            app.logger.exception("Unexpected registration error")
            flash("Registration failed due to a server error.", "danger")

        finally:
            db.close()

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        db = get_db()
        user = db.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        db.close()
        if user and check_password_hash(user["password_hash"], password):
            session["user_id"], session["user_name"] = user["id"], user["name"]
            return redirect(url_for("dashboard"))
        flash("Incorrect email or password.", "danger")
    return render_template("auth.html", mode="login")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))

@app.route("/dashboard")
@login_required
def dashboard():
    db = get_db()

    total = db.execute(
        "SELECT COUNT(*) n FROM identifications WHERE user_id=?",
        (session["user_id"],)
    ).fetchone()["n"]

    recent = db.execute(
        "SELECT * FROM identifications WHERE user_id=? ORDER BY id DESC LIMIT 5",
        (session["user_id"],)
    ).fetchall()

    db.close()

    # Check whether the configured YOLO model file exists
    model_ready = os.path.isfile(Config.YOLO_MODEL_PATH)

    return render_template(
        "dashboard.html",
        total=total,
        recent=recent,
        model_ready=model_ready
    )

@app.route("/identify", methods=["GET", "POST"])
@login_required
def identify():
    if request.method == "POST":
        file = request.files.get("animal_image")
        if not file or not file.filename:
            flash("Choose an image first.", "warning")
            return redirect(url_for("identify"))
        if not allowed_file(file.filename):
            flash("Supported formats: JPG, JPEG, PNG and WEBP.", "danger")
            return redirect(url_for("identify"))
        filename = f"{uuid.uuid4().hex}_{secure_filename(file.filename)}"
        path = os.path.join(app.config["UPLOAD_FOLDER"], filename)
        try:
            image = Image.open(file.stream).convert("RGB")
            if image.width < 80 or image.height < 80:
                raise ValueError("Image is too small. Upload a clearer image.")
            image.save(path, quality=92)
        except Exception as exc:
            flash(str(exc) or "Could not read this image.", "danger")
            return redirect(url_for("identify"))

        result = identify_animal(path)

        # Safely handle missing breed predictions
        breed_name = (
            (result.get("breed") or "")
            .replace(" (Exotic)", "")
            .strip()
        )

        # Default values
        profile = None
        breed_record = None

        # Search only when AI prediction is available
        if result.get("status") == "prediction_available" and breed_name:


            # Find official breed catalogue information
            db = get_db()

            try:
                breed_record = db.execute(
                    """
                    SELECT *
                    FROM breed_catalog
                    WHERE LOWER(TRIM(breed)) = LOWER(TRIM(?))
                    AND LOWER(TRIM(animal_category)) = LOWER(TRIM(?))
                    LIMIT 1
                    """,
                    (breed_name, result.get("animal_category", ""))
                ).fetchone()

            finally:
                db.close()

        db = get_db()

        user = db.execute(
            "SELECT id FROM users WHERE id = ?",
            (session["user_id"],)
        ).fetchone()

        if not user:
            db.close()
            session.clear()
            flash("Your session expired. Please log in again.", "warning")
            return redirect(url_for("login"))
                
        # Get official breed information from the catalogue
        breed_record = None

        if result.get("breed") and result.get("animal_category"):
            db = get_db()

            # Remove the display suffix used for exotic breeds
            breed_name = result["breed"].replace(" (Exotic)", "").strip()

            breed_record = db.execute(
                """
                SELECT *
                FROM breed_catalog
                WHERE LOWER(breed) = LOWER(?)
                AND animal_category = ?
                LIMIT 1
                """,
                (breed_name, result["animal_category"])
            ).fetchone()

            db.close()

        # Expert-reviewed physical reference information.
        # Add more breed profiles after verifying their descriptions.
        breed_profiles = {
            "Jaffarabadi": {
                "colour": "Generally black",
                "head": "Massive head with a broad forehead",
                "horns": "Heavy horns that curve downwards and then upwards/inwards",
                "body": "Large and massive body",
                "ears": "Observe ear size and position as supporting features",
                "note": "Compare several characteristics together. One feature alone cannot confirm a breed."
            }
        }

        # Safely handle missing breed predictions
        breed_name = (result.get("breed") or "").replace(" (Exotic)", "").strip()

        profile = None

        if result.get("status") == "prediction_available" and breed_name:
            profile = breed_profiles.get(breed_name)

        return render_template(
            "result.html",
            result=result,
            image_name=filename,
            record_id=record_id,
            breed_record=breed_record,
            profile=profile
        )

    return render_template("identify.html")

@app.route("/history")
@login_required
def history():
    db = get_db()
    rows = db.execute("SELECT * FROM identifications WHERE user_id=? ORDER BY id DESC",
                      (session["user_id"],)).fetchall()
    db.close()
    return render_template("history.html", rows=rows)

@app.route("/api/weather")
def weather():
    lat, lon = request.args.get("lat"), request.args.get("lon")

    if not lat or not lon:
        return jsonify({"error": "Location coordinates are required."}), 400

    try:
        data = get_weather(float(lat), float(lon))
        return jsonify(data)
    except Exception as exc:
        return jsonify({"error": str(exc)}), 502

@app.route("/api/breed-weather")
@login_required
def breed_weather_api():
    location = request.args.get("location", "").strip()

    if not location:
        return jsonify({
            "success": False,
            "error": "Breed native home tract is required."
        }), 400

    try:
        data = get_weather_for_native_region(location)
        status = 200 if data.get("success") else 404
        return jsonify(data), status
    except requests.RequestException as exc:
        app.logger.exception("Native-region weather API request failed")
        return jsonify({
            "success": False,
            "error": "Weather provider request failed. Please try again."
        }), 502
    except Exception:
        app.logger.exception("Native-region weather lookup failed")
        return jsonify({
            "success": False,
            "error": "Unable to retrieve native-region weather."
        }), 502



@app.route("/api/nearby-breeds")
@login_required
def nearby_breeds_api():
    try:
        lat,lon=float(request.args["lat"]),float(request.args["lon"]);radius=min(max(float(request.args.get("radius_km",50)),1),200)
    except (KeyError,ValueError): return jsonify({"error":"Valid latitude and longitude are required."}),400
    db=get_db();rows=db.execute("SELECT * FROM nearby_breed_records WHERE verified=1").fetchall();db.close();found=[]
    for r in rows:
        p1,p2=radians(lat),radians(r["latitude"]);dl,do=radians(r["latitude"]-lat),radians(r["longitude"]-lon);a=sin(dl/2)**2+cos(p1)*cos(p2)*sin(do/2)**2;dist=6371*2*atan2(sqrt(a),sqrt(1-a))
        if dist<=radius: found.append({"animal_category":r["animal_category"],"breed":r["breed"],"village":r["village"],"district":r["district"],"state":r["state"],"latitude":r["latitude"],"longitude":r["longitude"],"distance_km":round(dist,1),"source":r["source_name"]})
    found.sort(key=lambda x:x["distance_km"]);return jsonify({"records":found,"count":len(found),"radius_km":radius,"note":"Only verified records are returned."})

@app.route("/nearby")
@login_required
def nearby():
    return render_template("nearby.html")


@app.route("/breeds")
def breeds():
    db = get_db()

    search = request.args.get("q", "").strip()
    category = request.args.get("category", "all").strip().lower()

    conditions = []
    params = []

    # Search breed name and home tract
    if search:
        conditions.append(
            "(breed LIKE ? OR home_tract LIKE ? OR accession_number LIKE ?)"
        )
        keyword = f"%{search}%"
        params.extend([keyword, keyword, keyword])

    # Apply category filter
    if category == "cattle":
        conditions.append(
            "animal_category = 'Cattle' AND "
            "LOWER(COALESCE(breed_type, '')) NOT LIKE '%synthetic%'"
        )
    elif category == "buffalo":
        conditions.append("animal_category = 'Buffalo'")
    elif category == "synthetic":
        conditions.append(
            "LOWER(COALESCE(breed_type, '')) LIKE '%synthetic%'"
        )

    sql = "SELECT * FROM breed_catalog"

    if conditions:
        sql += " WHERE " + " AND ".join(conditions)

    sql += " ORDER BY animal_category, breed"

    rows = db.execute(sql, params).fetchall()

    # Dashboard counts
    total = db.execute(
        "SELECT COUNT(*) FROM breed_catalog"
    ).fetchone()[0]

    cattle_count = db.execute(
        """SELECT COUNT(*) FROM breed_catalog
           WHERE animal_category = 'Cattle'
           AND LOWER(COALESCE(breed_type, '')) NOT LIKE '%synthetic%'"""
    ).fetchone()[0]

    buffalo_count = db.execute(
        "SELECT COUNT(*) FROM breed_catalog WHERE animal_category = 'Buffalo'"
    ).fetchone()[0]

    synthetic_count = db.execute(
        """SELECT COUNT(*) FROM breed_catalog
           WHERE LOWER(COALESCE(breed_type, '')) LIKE '%synthetic%'"""
    ).fetchone()[0]

    db.close()

    return render_template(
        "breeds.html",
        breeds=rows,
        total=total,
        cattle_count=cattle_count,
        buffalo_count=buffalo_count,
        synthetic_count=synthetic_count,
        search=search,
        category=category
    )


@app.route("/uploads/<filename>")
@login_required
def uploaded_file(filename):
    # Serve only images belonging to the signed-in user's own records.
    db = get_db()
    row = db.execute("SELECT id FROM identifications WHERE user_id=? AND image_name=?",
                     (session["user_id"], filename)).fetchone()
    db.close()
    if not row:
        return "Not found", 404
    from flask import send_from_directory
    return send_from_directory(app.config["UPLOAD_FOLDER"], filename)

if __name__ == "__main__":
    app.run(debug=True)
