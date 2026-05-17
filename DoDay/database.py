import sqlite3
import hashlib
import os
from datetime import date, timedelta

DB_PATH = os.path.join(os.path.dirname(__file__), "doday.db")

AVATAR_EMOJIS = ["😊","🔥","⚡","🚀","🦁","🐯","🦊","🐺","🦅","🎯",
                 "💎","👑","🏆","⭐","🌟","💪","🧠","🎮","🎸","🌈"]
AVATAR_COLORS = ["#f5a623","#e8533a","#4ade80","#60a5fa","#a78bfa",
                 "#f472b6","#fb923c","#34d399","#818cf8","#f87171"]

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_db():
    conn = get_db()
    c = conn.cursor()
    # Safe migrations
    for m in [
        "ALTER TABLE habits ADD COLUMN difficulty TEXT NOT NULL DEFAULT 'medium'",
        "ALTER TABLE habits ADD COLUMN is_paused INTEGER DEFAULT 0",
        "ALTER TABLE checkins ADD COLUMN note TEXT DEFAULT ''",
        "ALTER TABLE users ADD COLUMN avatar_color TEXT DEFAULT '#f5a623'",
        "ALTER TABLE users ADD COLUMN avatar_emoji TEXT DEFAULT '😊'",
    ]:
        try: conn.execute(m); conn.commit()
        except: pass

    c.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            total_points INTEGER DEFAULT 0,
            avatar_color TEXT DEFAULT '#f5a623',
            avatar_emoji TEXT DEFAULT '😊',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS habits (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            habit_type TEXT NOT NULL CHECK(habit_type IN ('build', 'remove')),
            difficulty TEXT NOT NULL DEFAULT 'medium',
            streak INTEGER DEFAULT 0,
            longest_streak INTEGER DEFAULT 0,
            total_points INTEGER DEFAULT 0,
            last_checked TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            is_active INTEGER DEFAULT 1,
            is_paused INTEGER DEFAULT 0,
            FOREIGN KEY (user_id) REFERENCES users(id)
        );
        CREATE TABLE IF NOT EXISTS checkins (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            habit_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            checked_date TEXT NOT NULL,
            points_earned INTEGER NOT NULL,
            streak_at_checkin INTEGER NOT NULL,
            note TEXT DEFAULT '',
            FOREIGN KEY (habit_id) REFERENCES habits(id),
            FOREIGN KEY (user_id) REFERENCES users(id),
            UNIQUE(habit_id, checked_date)
        );
        CREATE TABLE IF NOT EXISTS badges (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            badge_key TEXT NOT NULL,
            earned_at TEXT DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(user_id, badge_key),
            FOREIGN KEY (user_id) REFERENCES users(id)
        );
    """)
    conn.commit()
    conn.close()


def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()


def create_user(username, password):
    conn = get_db()
    try:
        conn.execute("INSERT INTO users (username, password_hash) VALUES (?, ?)",
                     (username.strip(), hash_password(password)))
        conn.commit()
        user = conn.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
        return {"success": True, "user": dict(user)}
    except sqlite3.IntegrityError:
        return {"success": False, "error": "Username already taken"}
    finally:
        conn.close()


def login_user(username, password):
    conn = get_db()
    user = conn.execute(
        "SELECT * FROM users WHERE username=? AND password_hash=?",
        (username.strip(), hash_password(password))
    ).fetchone()
    conn.close()
    if user:
        return {"success": True, "user": dict(user)}
    return {"success": False, "error": "Invalid username or password"}


def update_avatar(user_id, emoji, color):
    if emoji not in AVATAR_EMOJIS: emoji = "😊"
    if color not in AVATAR_COLORS: color = "#f5a623"
    conn = get_db()
    conn.execute("UPDATE users SET avatar_emoji=?, avatar_color=? WHERE id=?", (emoji, color, user_id))
    conn.commit()
    conn.close()
    return {"success": True}


def calculate_points(streak, difficulty="medium"):
    base = 10 + min(streak, 30) * 5
    mult = {"easy": 1.0, "medium": 1.5, "hard": 2.0}.get(difficulty, 1.5)
    return int(base * mult)


HABIT_TEMPLATES = {
    "build": [
        "Read 30 minutes", "Drink 8 glasses of water", "Exercise for 30 minutes",
        "Meditate 10 minutes", "Sleep by 11pm", "Journal before bed",
        "Walk 10,000 steps", "Eat a healthy breakfast", "Learn something new", "Practice gratitude",
    ],
    "remove": [
        "No junk food", "No social media before noon", "No phone in bed",
        "No skipping meals", "No late-night snacking", "No procrastinating tasks",
        "Quit smoking", "No alcohol", "No energy drinks", "No negative self-talk",
    ]
}


def add_habit(user_id, name, habit_type, difficulty="medium"):
    if habit_type not in ("build", "remove"):
        return {"success": False, "error": "Invalid habit type"}
    if difficulty not in ("easy", "medium", "hard"):
        difficulty = "medium"
    conn = get_db()
    try:
        conn.execute(
            "INSERT INTO habits (user_id, name, habit_type, difficulty) VALUES (?, ?, ?, ?)",
            (user_id, name.strip(), habit_type, difficulty)
        )
        conn.commit()
        habit = conn.execute(
            "SELECT * FROM habits WHERE user_id=? ORDER BY id DESC LIMIT 1", (user_id,)
        ).fetchone()
        return {"success": True, "habit": dict(habit)}
    finally:
        conn.close()


def get_habits(user_id):
    conn = get_db()
    today = date.today().isoformat()
    # Checked today first, then by streak desc
    habits = conn.execute(
        """SELECT * FROM habits WHERE user_id=? AND is_active=1
           ORDER BY (last_checked=?) DESC, streak DESC, created_at DESC""",
        (user_id, today)
    ).fetchall()
    result = []
    for h in habits:
        d = dict(h)
        d["checked_today"] = d["last_checked"] == today
        d["streak_broken"] = _is_streak_broken(d["last_checked"]) and not d["is_paused"]
        created = date.fromisoformat(d["created_at"][:10])
        days_since = max((date.today() - created).days + 1, 1)
        cnt = conn.execute("SELECT COUNT(*) as c FROM checkins WHERE habit_id=?", (d["id"],)).fetchone()["c"]
        d["success_rate"] = min(100, int(cnt / days_since * 100))
        d["total_checkins"] = cnt
        result.append(d)
    conn.close()
    return result


def _is_streak_broken(last_checked):
    if not last_checked:
        return False
    return (date.today() - date.fromisoformat(last_checked)).days > 1


def pause_habit(user_id, habit_id):
    conn = get_db()
    habit = conn.execute(
        "SELECT * FROM habits WHERE id=? AND user_id=? AND is_active=1", (habit_id, user_id)
    ).fetchone()
    if not habit:
        conn.close()
        return {"success": False, "error": "Habit not found"}
    new_paused = 0 if habit["is_paused"] else 1
    conn.execute("UPDATE habits SET is_paused=? WHERE id=?", (new_paused, habit_id))
    conn.commit()
    conn.close()
    return {"success": True, "paused": bool(new_paused)}


def checkin_habit(user_id, habit_id, note=""):
    today = date.today().isoformat()
    conn = get_db()
    habit = conn.execute(
        "SELECT * FROM habits WHERE id=? AND user_id=? AND is_active=1", (habit_id, user_id)
    ).fetchone()
    if not habit:
        conn.close()
        return {"success": False, "error": "Habit not found"}
    habit = dict(habit)
    if habit["is_paused"]:
        conn.close()
        return {"success": False, "error": "Habit is paused — resume it first"}
    if habit["last_checked"] == today:
        conn.close()
        return {"success": False, "error": "Already checked in today!"}

    last = habit["last_checked"]
    if last:
        diff = (date.today() - date.fromisoformat(last)).days
        new_streak = habit["streak"] + 1 if diff == 1 else 1
    else:
        new_streak = 1

    points = calculate_points(new_streak, habit["difficulty"])
    new_longest = max(habit["longest_streak"], new_streak)
    new_total = habit["total_points"] + points
    milestone = new_streak if new_streak in (7, 14, 30, 50, 100) else None

    try:
        conn.execute(
            "INSERT INTO checkins (habit_id, user_id, checked_date, points_earned, streak_at_checkin, note) VALUES (?,?,?,?,?,?)",
            (habit_id, user_id, today, points, new_streak, note.strip())
        )
        conn.execute(
            "UPDATE habits SET streak=?, longest_streak=?, total_points=?, last_checked=? WHERE id=?",
            (new_streak, new_longest, new_total, today, habit_id)
        )
        conn.execute("UPDATE users SET total_points = total_points + ? WHERE id=?", (points, user_id))
        conn.commit()
        new_badges = _check_and_award_badges(conn, user_id, habit_id, new_streak)
        return {"success": True, "points_earned": points, "new_streak": new_streak,
                "total_habit_points": new_total, "milestone": milestone, "new_badges": new_badges}
    except sqlite3.IntegrityError:
        return {"success": False, "error": "Already checked in today"}
    finally:
        conn.close()


def delete_habit(user_id, habit_id):
    conn = get_db()
    conn.execute("UPDATE habits SET is_active=0 WHERE id=? AND user_id=?", (habit_id, user_id))
    conn.commit()
    conn.close()
    return {"success": True}


ALL_BADGES = {
    "first_checkin":  {"name": "First Step",       "icon": "👣", "desc": "Complete your first check-in"},
    "streak_7":       {"name": "Week Warrior",      "icon": "🔥", "desc": "Reach a 7-day streak"},
    "streak_14":      {"name": "Two Weeks Strong",  "icon": "💪", "desc": "Reach a 14-day streak"},
    "streak_30":      {"name": "Month Master",      "icon": "🏆", "desc": "Reach a 30-day streak"},
    "streak_100":     {"name": "Century Club",      "icon": "💯", "desc": "Reach a 100-day streak"},
    "points_100":     {"name": "Century Points",    "icon": "⭐", "desc": "Earn 100 total points"},
    "points_500":     {"name": "High Scorer",       "icon": "🌟", "desc": "Earn 500 total points"},
    "points_1000":    {"name": "Point Legend",      "icon": "🚀", "desc": "Earn 1000 total points"},
    "habit_3":        {"name": "Habit Collector",   "icon": "📚", "desc": "Track 3 or more habits"},
    "first_remove":   {"name": "Breaking Bad",      "icon": "⚡", "desc": "Add a habit to remove"},
}


def _check_and_award_badges(conn, user_id, habit_id, new_streak):
    earned = []
    def award(key):
        try:
            conn.execute("INSERT INTO badges (user_id, badge_key) VALUES (?, ?)", (user_id, key))
            conn.commit()
            earned.append({**ALL_BADGES[key], "key": key})
        except sqlite3.IntegrityError:
            pass

    user = conn.execute("SELECT total_points FROM users WHERE id=?", (user_id,)).fetchone()
    total_pts = user["total_points"]
    cnt = conn.execute("SELECT COUNT(*) as c FROM checkins WHERE habit_id=?", (habit_id,)).fetchone()["c"]

    if cnt == 1:       award("first_checkin")
    if new_streak >= 7:   award("streak_7")
    if new_streak >= 14:  award("streak_14")
    if new_streak >= 30:  award("streak_30")
    if new_streak >= 100: award("streak_100")
    if total_pts >= 100:  award("points_100")
    if total_pts >= 500:  award("points_500")
    if total_pts >= 1000: award("points_1000")
    hc = conn.execute("SELECT COUNT(*) as c FROM habits WHERE user_id=? AND is_active=1", (user_id,)).fetchone()["c"]
    if hc >= 3: award("habit_3")
    ht = conn.execute("SELECT habit_type FROM habits WHERE id=?", (habit_id,)).fetchone()
    if ht and ht["habit_type"] == "remove": award("first_remove")
    return earned


def get_all_badges_status(user_id):
    conn = get_db()
    earned_keys = {r["badge_key"] for r in conn.execute(
        "SELECT badge_key FROM badges WHERE user_id=?", (user_id,)
    ).fetchall()}
    conn.close()
    return [{**badge, "key": key, "earned": key in earned_keys} for key, badge in ALL_BADGES.items()]


def get_weekly_stats(user_id):
    conn = get_db()
    today = date.today()
    result = []
    for i in range(6, -1, -1):
        d = today - timedelta(days=i)
        row = conn.execute(
            "SELECT COALESCE(SUM(points_earned),0) as pts FROM checkins WHERE user_id=? AND checked_date=?",
            (user_id, d.isoformat())
        ).fetchone()
        result.append({"date": d.isoformat(), "day": d.strftime("%a"), "points": row["pts"]})
    conn.close()
    return result


def get_habit_checkins(user_id, habit_id):
    conn = get_db()
    habit = conn.execute("SELECT * FROM habits WHERE id=? AND user_id=?", (habit_id, user_id)).fetchone()
    if not habit:
        conn.close()
        return None
    checkins = conn.execute(
        "SELECT checked_date, points_earned, streak_at_checkin, note FROM checkins WHERE habit_id=? ORDER BY checked_date DESC",
        (habit_id,)
    ).fetchall()
    conn.close()
    cl = [dict(c) for c in checkins]
    # Pass as list of strings for easy Jinja set lookup
    return {"habit": dict(habit), "checkins": cl, "checkin_dates": [c["checked_date"] for c in cl]}


def get_leaderboard(limit=20):
    conn = get_db()
    rows = conn.execute(
        """SELECT u.username, u.total_points, u.avatar_emoji, u.avatar_color,
           COUNT(DISTINCT h.id) as habit_count,
           MAX(h.longest_streak) as best_streak
           FROM users u
           LEFT JOIN habits h ON h.user_id = u.id AND h.is_active=1
           GROUP BY u.id ORDER BY u.total_points DESC LIMIT ?""",
        (limit,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_profile(username):
    conn = get_db()
    user = conn.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
    if not user:
        conn.close()
        return None
    user = dict(user)
    habits = conn.execute(
        "SELECT * FROM habits WHERE user_id=? AND is_active=1 ORDER BY streak DESC", (user["id"],)
    ).fetchall()
    badges = conn.execute(
        "SELECT badge_key FROM badges WHERE user_id=? ORDER BY earned_at DESC", (user["id"],)
    ).fetchall()
    rank = conn.execute(
        "SELECT COUNT(*)+1 as r FROM users WHERE total_points > ?", (user["total_points"],)
    ).fetchone()["r"]
    conn.close()
    earned_badges = [{**ALL_BADGES[r["badge_key"]], "key": r["badge_key"]}
                     for r in badges if r["badge_key"] in ALL_BADGES]
    return {
        "user": user,
        "habits": [dict(h) for h in habits],
        "badges": earned_badges,
        "rank": rank,
    }


def get_user_stats(user_id):
    conn = get_db()
    user = conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
    habits = conn.execute("SELECT * FROM habits WHERE user_id=? AND is_active=1", (user_id,)).fetchall()
    rank = conn.execute(
        "SELECT COUNT(*)+1 as r FROM users WHERE total_points > (SELECT total_points FROM users WHERE id=?)",
        (user_id,)
    ).fetchone()["r"]
    total_checkins = conn.execute("SELECT COUNT(*) as c FROM checkins WHERE user_id=?", (user_id,)).fetchone()["c"]
    badge_count = conn.execute("SELECT COUNT(*) as c FROM badges WHERE user_id=?", (user_id,)).fetchone()["c"]
    conn.close()
    best_streak = max((h["longest_streak"] for h in habits), default=0)
    return {
        "username": user["username"], "total_points": user["total_points"],
        "avatar_emoji": user["avatar_emoji"], "avatar_color": user["avatar_color"],
        "rank": rank, "habit_count": len(habits),
        "best_streak": best_streak, "total_checkins": total_checkins, "badge_count": badge_count,
    }


def reset_database(username):
    """Wipe all data. Only works if username is exactly 'Founder'."""
    if username != "Founder":
        return {"success": False, "error": "Permission denied"}
    conn = get_db()
    # Delete everything except the Founder account itself
    founder = conn.execute("SELECT id FROM users WHERE username='Founder'").fetchone()
    if founder:
        fid = founder['id']
        conn.execute('DELETE FROM badges WHERE user_id != ?', (fid,))
        conn.execute('DELETE FROM checkins WHERE user_id != ?', (fid,))
        conn.execute('DELETE FROM habits WHERE user_id != ?', (fid,))
        conn.execute('DELETE FROM users WHERE username != ?', ('Founder',))
        # Also wipe Founder's habits/badges/checkins but keep account
        conn.execute('DELETE FROM badges WHERE user_id = ?', (fid,))
        conn.execute('DELETE FROM checkins WHERE user_id = ?', (fid,))
        conn.execute('DELETE FROM habits WHERE user_id = ?', (fid,))
        conn.execute('UPDATE users SET total_points = 0 WHERE id = ?', (fid,))
    else:
        conn.executescript("""
            DELETE FROM badges;
            DELETE FROM checkins;
            DELETE FROM habits;
            DELETE FROM users;
        """)
    conn.commit()
    conn.close()
    return {"success": True}


# ── Founder Admin Functions ───────────────────────────────────────────────────

def founder_get_all_users():
    conn = get_db()
    rows = conn.execute("""
        SELECT u.id, u.username, u.total_points, u.avatar_emoji, u.avatar_color,
               u.password_hash, u.created_at,
               COUNT(DISTINCT h.id) as habit_count,
               (SELECT COUNT(*)+1 FROM users u2 WHERE u2.total_points > u.total_points) as rank
        FROM users u
        LEFT JOIN habits h ON h.user_id = u.id AND h.is_active=1
        WHERE u.username != 'Founder'
        GROUP BY u.id
        ORDER BY u.total_points DESC
    """).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def founder_get_user(user_id):
    conn = get_db()
    user = conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
    if not user:
        conn.close()
        return None
    habits = conn.execute(
        "SELECT * FROM habits WHERE user_id=? AND is_active=1 ORDER BY streak DESC", (user_id,)
    ).fetchall()
    badges = conn.execute(
        "SELECT badge_key, earned_at FROM badges WHERE user_id=? ORDER BY earned_at DESC", (user_id,)
    ).fetchall()
    rank = conn.execute(
        "SELECT COUNT(*)+1 as r FROM users WHERE total_points > (SELECT total_points FROM users WHERE id=?)",
        (user_id,)
    ).fetchone()["r"]
    conn.close()
    earned_badges = [{**ALL_BADGES[r["badge_key"]], "key": r["badge_key"], "earned_at": r["earned_at"]}
                     for r in badges if r["badge_key"] in ALL_BADGES]
    return {
        "user": dict(user),
        "habits": [dict(h) for h in habits],
        "badges": earned_badges,
        "rank": rank,
        "all_badges": ALL_BADGES,
    }


def founder_change_username(user_id, new_username):
    if new_username.strip() == "Founder":
        return {"success": False, "error": "Cannot use reserved username"}
    conn = get_db()
    try:
        conn.execute("UPDATE users SET username=? WHERE id=?", (new_username.strip(), user_id))
        conn.commit()
        return {"success": True}
    except Exception as e:
        return {"success": False, "error": str(e)}
    finally:
        conn.close()


def founder_change_avatar(user_id, emoji, color):
    conn = get_db()
    conn.execute("UPDATE users SET avatar_emoji=?, avatar_color=? WHERE id=?", (emoji, color, user_id))
    conn.commit()
    conn.close()
    return {"success": True}


def founder_add_habit(user_id, name, habit_type):
    return add_habit(user_id, name, habit_type, "medium")


def founder_delete_habit(habit_id):
    conn = get_db()
    conn.execute("UPDATE habits SET is_active=0 WHERE id=?", (habit_id,))
    conn.commit()
    conn.close()
    return {"success": True}


def founder_give_badge(user_id, badge_key):
    if badge_key not in ALL_BADGES:
        return {"success": False, "error": "Invalid badge"}
    conn = get_db()
    try:
        conn.execute("INSERT INTO badges (user_id, badge_key) VALUES (?,?)", (user_id, badge_key))
        conn.commit()
        return {"success": True, "badge": ALL_BADGES[badge_key]}
    except Exception:
        return {"success": False, "error": "Badge already earned"}
    finally:
        conn.close()


def founder_revoke_badge(user_id, badge_key):
    conn = get_db()
    conn.execute("DELETE FROM badges WHERE user_id=? AND badge_key=?", (user_id, badge_key))
    conn.commit()
    conn.close()
    return {"success": True}


def founder_delete_user(user_id):
    conn = get_db()
    user = conn.execute("SELECT username FROM users WHERE id=?", (user_id,)).fetchone()
    if not user or user["username"] == "Founder":
        conn.close()
        return {"success": False, "error": "Cannot delete this user"}
    conn.execute("DELETE FROM badges WHERE user_id=?", (user_id,))
    conn.execute("DELETE FROM checkins WHERE user_id=?", (user_id,))
    conn.execute("UPDATE habits SET is_active=0 WHERE user_id=?", (user_id,))
    conn.execute("DELETE FROM users WHERE id=?", (user_id,))
    conn.commit()
    conn.close()
    return {"success": True}


def founder_set_points(user_id, points):
    conn = get_db()
    conn.execute("UPDATE users SET total_points=? WHERE id=?", (max(0, int(points)), user_id))
    conn.commit()
    conn.close()
    return {"success": True}