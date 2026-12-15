from functools import wraps

from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from database import get_db

community_bp = Blueprint("community", __name__, url_prefix="/community")


def signed_in(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            flash("Please sign in to use the farmer community.", "warning")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


def _notify(db, user_id, actor_id, kind, message, target_type=None, target_id=None):
    if user_id and user_id != actor_id:
        db.execute(
            """INSERT INTO notifications
               (user_id, actor_id, kind, message, target_type, target_id)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (user_id, actor_id, kind, message, target_type, target_id)
        )


@community_bp.route("", methods=["GET", "POST"])
@signed_in
def feed():
    db = get_db()
    if request.method == "POST":
        body = request.form.get("body", "").strip()
        if not body or len(body) > 3000:
            flash("Write a post of up to 3,000 characters.", "warning")
        else:
            db.execute(
                "INSERT INTO community_posts(author_id, body) VALUES (?, ?)",
                (session["user_id"], body)
            )
            db.commit()
            flash("Your post has been published.", "success")
        db.close()
        return redirect(url_for("community.feed"))

    posts = db.execute(
        """SELECT p.*, u.name AS author_name,
                  (SELECT COUNT(*) FROM post_likes l WHERE l.post_id=p.id) AS like_count,
                  (SELECT COUNT(*) FROM post_comments c WHERE c.post_id=p.id) AS comment_count,
                  EXISTS(SELECT 1 FROM post_likes l WHERE l.post_id=p.id AND l.user_id=?) AS liked,
                  EXISTS(SELECT 1 FROM saved_posts s WHERE s.post_id=p.id AND s.user_id=?) AS saved,
                  EXISTS(SELECT 1 FROM farmer_follows f WHERE f.follower_id=? AND f.followed_id=p.author_id) AS following
           FROM community_posts p JOIN users u ON u.id=p.author_id
           ORDER BY p.created_at DESC LIMIT 100""",
        (session["user_id"], session["user_id"], session["user_id"])
    ).fetchall()
    unread = db.execute(
        "SELECT COUNT(*) FROM notifications WHERE user_id=? AND is_read=0",
        (session["user_id"],)
    ).fetchone()[0]
    db.close()
    return render_template("community/feed.html", posts=posts, unread=unread)


@community_bp.post("/posts/<int:post_id>/like")
@signed_in
def toggle_like(post_id):
    db = get_db()
    post = db.execute("SELECT id, author_id FROM community_posts WHERE id=?", (post_id,)).fetchone()
    if not post:
        db.close()
        return "Post not found", 404
    existing = db.execute(
        "SELECT 1 FROM post_likes WHERE post_id=? AND user_id=?",
        (post_id, session["user_id"])
    ).fetchone()
    if existing:
        db.execute("DELETE FROM post_likes WHERE post_id=? AND user_id=?", (post_id, session["user_id"]))
    else:
        db.execute("INSERT INTO post_likes(post_id,user_id) VALUES (?,?)", (post_id, session["user_id"]))
        _notify(db, post["author_id"], session["user_id"], "like", "Someone liked your post.", "post", post_id)
    db.commit()
    db.close()
    return redirect(url_for("community.feed"))


@community_bp.post("/posts/<int:post_id>/comment")
@signed_in
def add_comment(post_id):
    body = request.form.get("body", "").strip()
    if not body or len(body) > 1500:
        flash("Comment must contain 1–1,500 characters.", "warning")
        return redirect(url_for("community.feed"))
    db = get_db()
    post = db.execute("SELECT id, author_id FROM community_posts WHERE id=?", (post_id,)).fetchone()
    if not post:
        db.close()
        return "Post not found", 404
    db.execute(
        "INSERT INTO post_comments(post_id,author_id,body) VALUES (?,?,?)",
        (post_id, session["user_id"], body)
    )
    _notify(db, post["author_id"], session["user_id"], "comment", "Someone commented on your post.", "post", post_id)
    db.commit()
    db.close()
    flash("Comment added.", "success")
    return redirect(url_for("community.feed"))


@community_bp.post("/posts/<int:post_id>/save")
@signed_in
def toggle_save(post_id):
    db = get_db()
    exists = db.execute("SELECT id FROM community_posts WHERE id=?", (post_id,)).fetchone()
    if not exists:
        db.close()
        return "Post not found", 404
    saved = db.execute(
        "SELECT 1 FROM saved_posts WHERE user_id=? AND post_id=?",
        (session["user_id"], post_id)
    ).fetchone()
    if saved:
        db.execute("DELETE FROM saved_posts WHERE user_id=? AND post_id=?", (session["user_id"], post_id))
    else:
        db.execute("INSERT INTO saved_posts(user_id,post_id) VALUES (?,?)", (session["user_id"], post_id))
    db.commit()
    db.close()
    return redirect(url_for("community.feed"))


@community_bp.post("/users/<int:user_id>/follow")
@signed_in
def toggle_follow(user_id):
    if user_id == session["user_id"]:
        flash("You cannot follow your own account.", "warning")
        return redirect(url_for("community.feed"))
    db = get_db()
    target = db.execute("SELECT id FROM users WHERE id=?", (user_id,)).fetchone()
    if not target:
        db.close()
        return "User not found", 404
    existing = db.execute(
        "SELECT 1 FROM farmer_follows WHERE follower_id=? AND followed_id=?",
        (session["user_id"], user_id)
    ).fetchone()
    if existing:
        db.execute("DELETE FROM farmer_follows WHERE follower_id=? AND followed_id=?", (session["user_id"], user_id))
    else:
        db.execute("INSERT INTO farmer_follows(follower_id,followed_id) VALUES (?,?)", (session["user_id"], user_id))
        _notify(db, user_id, session["user_id"], "follow", "A farmer started following you.", "user", session["user_id"])
    db.commit()
    db.close()
    return redirect(url_for("community.feed"))


@community_bp.route("/groups", methods=["GET", "POST"])
@signed_in
def groups():
    db = get_db()
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        description = request.form.get("description", "").strip()
        if not name or len(name) > 100:
            flash("Group name is required (maximum 100 characters).", "warning")
        else:
            cursor = db.execute(
                "INSERT INTO community_groups(name,description,district,interest_tag,created_by) VALUES (?,?,?,?,?)",
                (name, description or None, request.form.get("district") or None,
                 request.form.get("interest_tag") or None, session["user_id"])
            )
            db.execute(
                "INSERT INTO group_members(group_id,user_id) VALUES (?,?)",
                (cursor.lastrowid, session["user_id"])
            )
            db.commit()
            flash("Community group created.", "success")
        db.close()
        return redirect(url_for("community.groups"))
    rows = db.execute(
        """SELECT g.*,
                  (SELECT COUNT(*) FROM group_members m WHERE m.group_id=g.id) AS member_count,
                  EXISTS(SELECT 1 FROM group_members m WHERE m.group_id=g.id AND m.user_id=?) AS joined
           FROM community_groups g ORDER BY g.created_at DESC""",
        (session["user_id"],)
    ).fetchall()
    db.close()
    return render_template("community/groups.html", groups=rows)


@community_bp.post("/groups/<int:group_id>/join")
@signed_in
def join_group(group_id):
    db = get_db()
    group = db.execute("SELECT id FROM community_groups WHERE id=?", (group_id,)).fetchone()
    if not group:
        db.close()
        return "Group not found", 404
    db.execute(
        "INSERT OR IGNORE INTO group_members(group_id,user_id) VALUES (?,?)",
        (group_id, session["user_id"])
    )
    db.commit()
    db.close()
    return redirect(url_for("community.groups"))


@community_bp.post("/report")
@signed_in
def report_content():
    target_type = request.form.get("target_type", "")
    try:
        target_id = int(request.form.get("target_id", ""))
    except ValueError:
        flash("Invalid report target.", "danger")
        return redirect(url_for("community.feed"))
    reason = request.form.get("reason", "").strip()
    if target_type not in ("post", "comment", "user") or not reason:
        flash("Choose a valid report type and provide a reason.", "warning")
        return redirect(url_for("community.feed"))
    db = get_db()
    db.execute(
        "INSERT INTO content_reports(reporter_id,target_type,target_id,reason) VALUES (?,?,?,?)",
        (session["user_id"], target_type, target_id, reason[:1000])
    )
    db.commit()
    db.close()
    flash("Report sent to the moderation queue.", "success")
    return redirect(url_for("community.feed"))


@community_bp.route("/notifications", methods=["GET", "POST"])
@signed_in
def notifications():
    db = get_db()
    if request.method == "POST":
        db.execute("UPDATE notifications SET is_read=1 WHERE user_id=?", (session["user_id"],))
        db.commit()
    rows = db.execute(
        "SELECT * FROM notifications WHERE user_id=? ORDER BY created_at DESC LIMIT 100",
        (session["user_id"],)
    ).fetchall()
    db.close()
    return render_template("community/notifications.html", notifications=rows)
