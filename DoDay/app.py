from flask import Flask, render_template, request, redirect, url_for, session, jsonify
from database import (
    reset_database,
    founder_get_all_users, founder_get_user, founder_change_username,
    founder_change_avatar, founder_add_habit, founder_delete_habit,
    founder_give_badge, founder_revoke_badge, founder_delete_user, founder_set_points,
    init_db, create_user, login_user, add_habit, get_habits,
    checkin_habit, delete_habit, get_leaderboard, get_user_stats,
    get_habit_checkins, pause_habit, get_all_badges_status,
    get_weekly_stats, HABIT_TEMPLATES, update_avatar, get_profile,
    AVATAR_EMOJIS, AVATAR_COLORS
)
import calendar as cal_module
import os
from datetime import date

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-locally")

def get_daily_quote():
    quotes_path = os.path.join(os.path.dirname(__file__), 'quotes.txt')
    try:
        with open(quotes_path, 'r') as f:
            quotes = [line.strip() for line in f if line.strip()]
        day_of_year = date.today().timetuple().tm_yday
        return quotes[day_of_year % len(quotes)]
    except Exception:
        return "Small steps every day lead to big changes over time."

@app.before_request
def setup():
    init_db()

def require_login():
    if "user_id" not in session:
        return redirect(url_for("login"))
    return None

# ── Auth ──────────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    return redirect(url_for("dashboard") if "user_id" in session else url_for("login"))

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        if not username or not password:
            return render_template("auth.html", page="register", error="All fields required")
        if len(password) < 6:
            return render_template("auth.html", page="register", error="Password must be 6+ characters")
        result = create_user(username, password)
        if result["success"]:
            session["user_id"] = result["user"]["id"]
            session["username"] = result["user"]["username"]
            return redirect(url_for("dashboard"))
        return render_template("auth.html", page="register", error=result["error"])
    return render_template("auth.html", page="register")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        result = login_user(username, password)
        if result["success"]:
            session["user_id"] = result["user"]["id"]
            session["username"] = result["user"]["username"]
            return redirect(url_for("dashboard"))
        return render_template("auth.html", page="login", error=result["error"])
    return render_template("auth.html", page="login")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

# ── Dashboard ─────────────────────────────────────────────────────────────────

@app.route("/dashboard")
def dashboard():
    redir = require_login()
    if redir: return redir
    habits = get_habits(session["user_id"])
    stats = get_user_stats(session["user_id"])
    weekly = get_weekly_stats(session["user_id"])
    return render_template("dashboard.html", habits=habits, stats=stats,
                           weekly=weekly, templates=HABIT_TEMPLATES,
                           username=session["username"], daily_quote=get_daily_quote())

# ── Habits API ────────────────────────────────────────────────────────────────

@app.route("/api/habits", methods=["POST"])
def api_add_habit():
    if "user_id" not in session:
        return jsonify({"success": False, "error": "Not logged in"}), 401
    data = request.get_json()
    name = (data.get("name") or "").strip()
    habit_type = data.get("habit_type", "build")
    if not name:
        return jsonify({"success": False, "error": "Habit name required"})
    return jsonify(add_habit(session["user_id"], name, habit_type))

@app.route("/api/habits/<int:habit_id>/checkin", methods=["POST"])
def api_checkin(habit_id):
    if "user_id" not in session:
        return jsonify({"success": False, "error": "Not logged in"}), 401
    data = request.get_json() or {}
    return jsonify(checkin_habit(session["user_id"], habit_id, data.get("note", "")))

@app.route("/api/habits/<int:habit_id>/pause", methods=["POST"])
def api_pause(habit_id):
    if "user_id" not in session:
        return jsonify({"success": False, "error": "Not logged in"}), 401
    return jsonify(pause_habit(session["user_id"], habit_id))

@app.route("/api/habits/<int:habit_id>", methods=["DELETE"])
def api_delete_habit(habit_id):
    if "user_id" not in session:
        return jsonify({"success": False, "error": "Not logged in"}), 401
    return jsonify(delete_habit(session["user_id"], habit_id))

@app.route("/api/avatar", methods=["POST"])
def api_avatar():
    if "user_id" not in session:
        return jsonify({"success": False, "error": "Not logged in"}), 401
    data = request.get_json()
    return jsonify(update_avatar(session["user_id"], data.get("emoji"), data.get("color")))

# ── Calendar ──────────────────────────────────────────────────────────────────

@app.route("/habit/<int:habit_id>/calendar")
def habit_calendar(habit_id):
    redir = require_login()
    if redir: return redir
    from datetime import date
    data = get_habit_checkins(session["user_id"], habit_id)
    if not data:
        return redirect(url_for("dashboard"))

    month_str = request.args.get("month", "")
    today = date.today()
    try:
        year, month = map(int, month_str.split("-"))
    except:
        year, month = today.year, today.month

    prev_month = f"{year-1}-12" if month == 1 else f"{year}-{month-1:02d}"
    next_month = f"{year+1}-01" if month == 12 else f"{year}-{month+1:02d}"
    cal = cal_module.monthcalendar(year, month)

    return render_template("calendar.html",
        habit=data["habit"],
        checkin_dates=data["checkin_dates"],
        checkins=data["checkins"][:20],
        calendar=cal,
        year=year, month=month,
        month_name=cal_module.month_name[month],
        prev_month=prev_month, next_month=next_month,
        today=today.isoformat(),
        username=session["username"]
    )

# ── Badges ────────────────────────────────────────────────────────────────────

@app.route("/badges")
def badges():
    redir = require_login()
    if redir: return redir
    all_badges = get_all_badges_status(session["user_id"])
    earned = [b for b in all_badges if b["earned"]]
    return render_template("badges.html", all_badges=all_badges,
                           earned_count=len(earned), total_count=len(all_badges),
                           username=session["username"])

# ── Leaderboard ───────────────────────────────────────────────────────────────

@app.route("/leaderboard")
def leaderboard():
    redir = require_login()
    if redir: return redir
    board = get_leaderboard()
    my_rank = next((i+1 for i, r in enumerate(board) if r["username"] == session["username"]), None)
    return render_template("leaderboard.html", board=board, my_rank=my_rank,
                           username=session["username"])

# ── Profile ───────────────────────────────────────────────────────────────────

@app.route("/u/<username>")
def profile(username):
    data = get_profile(username)
    if not data:
        return redirect(url_for("leaderboard"))
    is_own = "user_id" in session and session.get("username") == username
    return render_template("profile.html", data=data, is_own=is_own,
                           current_user=session.get("username", ""),
                           avatar_emojis=AVATAR_EMOJIS, avatar_colors=AVATAR_COLORS)



# ── Founder Admin Panel ────────────────────────────────────────────────────────

def require_founder():
    if "user_id" not in session or session.get("username") != "Founder":
        return redirect(url_for("dashboard"))
    return None

@app.route("/admin")
def admin():
    redir = require_login()
    if redir: return redir
    if session.get("username") != "Founder":
        return redirect(url_for("dashboard"))
    users = founder_get_all_users()
    return render_template("admin.html", username=session["username"], users=users)

@app.route("/admin/user/<int:user_id>")
def admin_user(user_id):
    redir = require_founder()
    if redir: return redir
    data = founder_get_user(user_id)
    if not data:
        return redirect(url_for("admin"))
    return render_template("admin_user.html", data=data, username=session["username"],
                           avatar_emojis=AVATAR_EMOJIS, avatar_colors=AVATAR_COLORS)

@app.route("/admin/reset", methods=["POST"])
def admin_reset():
    if "user_id" not in session or session.get("username") != "Founder":
        return jsonify({"success": False, "error": "Permission denied"}), 403
    confirm = request.get_json().get("confirm", "")
    if confirm != "RESET EVERYTHING":
        return jsonify({"success": False, "error": "Wrong confirmation text"})
    result = reset_database("Founder")
    if result["success"]:
        session.clear()
    return jsonify(result)

@app.route("/admin/api/user/<int:user_id>/username", methods=["POST"])
def admin_change_username(user_id):
    redir = require_founder()
    if redir: return jsonify({"success": False, "error": "Permission denied"}), 403
    data = request.get_json()
    return jsonify(founder_change_username(user_id, data.get("username", "")))

@app.route("/admin/api/user/<int:user_id>/avatar", methods=["POST"])
def admin_change_avatar(user_id):
    redir = require_founder()
    if redir: return jsonify({"success": False, "error": "Permission denied"}), 403
    data = request.get_json()
    return jsonify(founder_change_avatar(user_id, data.get("emoji"), data.get("color")))

@app.route("/admin/api/user/<int:user_id>/habit", methods=["POST"])
def admin_add_habit(user_id):
    redir = require_founder()
    if redir: return jsonify({"success": False, "error": "Permission denied"}), 403
    data = request.get_json()
    return jsonify(founder_add_habit(user_id, data.get("name",""), data.get("habit_type","build")))

@app.route("/admin/api/habit/<int:habit_id>", methods=["DELETE"])
def admin_delete_habit(habit_id):
    redir = require_founder()
    if redir: return jsonify({"success": False, "error": "Permission denied"}), 403
    return jsonify(founder_delete_habit(habit_id))

@app.route("/admin/api/user/<int:user_id>/badge", methods=["POST"])
def admin_give_badge(user_id):
    redir = require_founder()
    if redir: return jsonify({"success": False, "error": "Permission denied"}), 403
    data = request.get_json()
    return jsonify(founder_give_badge(user_id, data.get("badge_key","")))

@app.route("/admin/api/user/<int:user_id>/badge/<badge_key>", methods=["DELETE"])
def admin_revoke_badge(user_id, badge_key):
    redir = require_founder()
    if redir: return jsonify({"success": False, "error": "Permission denied"}), 403
    return jsonify(founder_revoke_badge(user_id, badge_key))

@app.route("/admin/api/user/<int:user_id>/points", methods=["POST"])
def admin_set_points(user_id):
    redir = require_founder()
    if redir: return jsonify({"success": False, "error": "Permission denied"}), 403
    data = request.get_json()
    return jsonify(founder_set_points(user_id, data.get("points", 0)))

@app.route("/admin/api/user/<int:user_id>", methods=["DELETE"])
def admin_delete_user(user_id):
    redir = require_founder()
    if redir: return jsonify({"success": False, "error": "Permission denied"}), 403
    return jsonify(founder_delete_user(user_id))

if __name__ == "__main__":
    init_db()
    print("🔥 DoDay running at http://localhost:5000")
    app.run(debug=True)