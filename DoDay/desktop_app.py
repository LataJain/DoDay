"""
DoDay Desktop App
Run: python desktop_app.py
Requires: tkinter (built-in), and database.py in the same folder
"""

import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
import sys, os

# Make sure database module is found
sys.path.insert(0, os.path.dirname(__file__))
from database import (
    init_db, create_user, login_user, add_habit, get_habits,
    checkin_habit, delete_habit, get_leaderboard, get_user_stats
)

# ── Colours & fonts ──────────────────────────────────────────────────────────
BG       = "#0a0a0f"
SURFACE  = "#111118"
SURFACE2 = "#16161f"
BORDER   = "#2a2a38"
ACCENT   = "#f5a623"
ACCENT2  = "#e8533a"
GREEN    = "#4ade80"
TEXT     = "#e8e8f0"
MUTED    = "#6b6b85"

FONT_H1  = ("Georgia", 22, "bold")
FONT_H2  = ("Georgia", 14, "bold")
FONT_H3  = ("Georgia", 11, "bold")
FONT_B   = ("Helvetica", 10)
FONT_S   = ("Helvetica", 9)
FONT_XS  = ("Helvetica", 8)


def styled_btn(parent, text, cmd, bg=ACCENT, fg="#000", font=FONT_B, width=None):
    kw = dict(text=text, command=cmd, bg=bg, fg=fg, font=font,
              relief="flat", cursor="hand2", bd=0,
              activebackground=ACCENT2, activeforeground="#fff",
              padx=14, pady=8)
    if width:
        kw["width"] = width
    return tk.Button(parent, **kw)


def card_frame(parent, **kw):
    f = tk.Frame(parent, bg=SURFACE, highlightbackground=BORDER,
                 highlightthickness=1, **kw)
    return f


# ── Main App ─────────────────────────────────────────────────────────────────
class DoDayApp(tk.Tk):
    def __init__(self):
        super().__init__()
        init_db()
        self.title("DoDay")
        self.geometry("900x660")
        self.minsize(720, 540)
        self.configure(bg=BG)
        self.user = None  # dict with id, username, total_points
        self._show_auth()

    # ── AUTH SCREEN ──────────────────────────────────────────────────────────
    def _show_auth(self):
        self._clear()
        outer = tk.Frame(self, bg=BG)
        outer.pack(expand=True)

        tk.Label(outer, text="DoDay", font=("Georgia", 32, "bold"),
                 fg=ACCENT, bg=BG).pack(pady=(0, 4))
        tk.Label(outer, text="Build streaks. Break habits. Dominate the board.",
                 font=FONT_S, fg=MUTED, bg=BG).pack(pady=(0, 28))

        card = card_frame(outer)
        card.pack(padx=20, pady=0, ipadx=30, ipady=24)

        # Tab row
        tab_row = tk.Frame(card, bg=SURFACE2)
        tab_row.pack(fill="x", pady=(0, 20))
        self._auth_mode = tk.StringVar(value="login")
        self._tab_login  = tk.Button(tab_row, text="Sign In",  font=FONT_B,
                                     bg=ACCENT, fg="#000", relief="flat", bd=0,
                                     cursor="hand2", pady=7,
                                     command=lambda: self._switch_tab("login"))
        self._tab_reg    = tk.Button(tab_row, text="Register", font=FONT_B,
                                     bg=SURFACE2, fg=MUTED, relief="flat", bd=0,
                                     cursor="hand2", pady=7,
                                     command=lambda: self._switch_tab("register"))
        self._tab_login.pack(side="left", fill="x", expand=True)
        self._tab_reg.pack(side="left", fill="x", expand=True)

        self._auth_err = tk.Label(card, text="", font=FONT_S, fg=ACCENT2, bg=SURFACE)
        self._auth_err.pack()

        # Fields
        for label_text, attr in [("Username", "_e_user"), ("Password", "_e_pass")]:
            tk.Label(card, text=label_text, font=FONT_XS, fg=MUTED, bg=SURFACE,
                     anchor="w").pack(fill="x", padx=4, pady=(6, 2))
            e = tk.Entry(card, bg=SURFACE2, fg=TEXT, insertbackground=TEXT,
                         relief="flat", font=FONT_B, bd=0,
                         highlightthickness=1, highlightbackground=BORDER,
                         highlightcolor=ACCENT,
                         show="*" if attr == "_e_pass" else "")
            e.pack(fill="x", ipady=8, pady=(0, 4))
            setattr(self, attr, e)

        self._auth_btn = styled_btn(card, "Sign In", self._do_auth, width=24)
        self._auth_btn.pack(pady=(16, 0))

    def _switch_tab(self, mode):
        self._auth_mode.set(mode)
        if mode == "login":
            self._tab_login.configure(bg=ACCENT, fg="#000")
            self._tab_reg.configure(bg=SURFACE2, fg=MUTED)
            self._auth_btn.configure(text="Sign In")
        else:
            self._tab_login.configure(bg=SURFACE2, fg=MUTED)
            self._tab_reg.configure(bg=ACCENT, fg="#000")
            self._auth_btn.configure(text="Create Account")
        self._auth_err.configure(text="")

    def _do_auth(self):
        u = self._e_user.get().strip()
        p = self._e_pass.get()
        if not u or not p:
            self._auth_err.configure(text="All fields required")
            return
        if self._auth_mode.get() == "register":
            if len(p) < 6:
                self._auth_err.configure(text="Password must be 6+ characters")
                return
            res = create_user(u, p)
        else:
            res = login_user(u, p)

        if res["success"]:
            self.user = res["user"]
            self._show_main()
        else:
            self._auth_err.configure(text=res["error"])

    # ── MAIN SCREEN ──────────────────────────────────────────────────────────
    def _show_main(self):
        self._clear()
        self._build_nav()
        self._content = tk.Frame(self, bg=BG)
        self._content.pack(fill="both", expand=True)
        self._show_dashboard()

    def _build_nav(self):
        nav = tk.Frame(self, bg=SURFACE, pady=10)
        nav.pack(fill="x")
        tk.Label(nav, text="DoDay", font=("Georgia", 16, "bold"),
                 fg=ACCENT, bg=SURFACE).pack(side="left", padx=20)
        right = tk.Frame(nav, bg=SURFACE)
        right.pack(side="right", padx=20)
        tk.Label(right, text=f"👤 {self.user['username']}", font=FONT_S,
                 fg=MUTED, bg=SURFACE).pack(side="left", padx=8)
        styled_btn(right, "Dashboard", self._show_dashboard,
                   bg=SURFACE2, fg=TEXT).pack(side="left", padx=4)
        styled_btn(right, "Leaderboard", self._show_leaderboard,
                   bg=SURFACE2, fg=TEXT).pack(side="left", padx=4)
        styled_btn(right, "Sign Out", self._logout,
                   bg=SURFACE2, fg=MUTED).pack(side="left", padx=4)

    def _show_dashboard(self):
        self._clear_content()
        stats = get_user_stats(self.user["id"])
        habits = get_habits(self.user["id"])

        # Stats row
        stats_row = tk.Frame(self._content, bg=BG)
        stats_row.pack(fill="x", padx=30, pady=(24, 0))

        for label, val, sub in [
            ("Total Points", str(stats["total_points"]), "all-time"),
            ("Global Rank",  f"#{stats['rank']}",        "leaderboard"),
            ("Best Streak",  f"{stats['best_streak']}d", "longest ever"),
            ("Habits",       str(stats["habit_count"]),  "active"),
        ]:
            c = card_frame(stats_row)
            c.pack(side="left", fill="both", expand=True, padx=6, pady=0, ipadx=12, ipady=12)
            tk.Label(c, text=label, font=FONT_XS, fg=MUTED, bg=SURFACE).pack(anchor="w")
            tk.Label(c, text=val, font=("Georgia", 22, "bold"),
                     fg=ACCENT, bg=SURFACE).pack(anchor="w")
            tk.Label(c, text=sub, font=FONT_XS, fg=MUTED, bg=SURFACE).pack(anchor="w")

        # Header row
        hdr = tk.Frame(self._content, bg=BG)
        hdr.pack(fill="x", padx=30, pady=(22, 10))
        tk.Label(hdr, text="My Habits", font=FONT_H2, fg=TEXT, bg=BG).pack(side="left")
        styled_btn(hdr, "+ Add Habit", self._add_habit_dialog).pack(side="right")

        # Scroll canvas for habits
        canvas = tk.Canvas(self._content, bg=BG, highlightthickness=0)
        sb = ttk.Scrollbar(self._content, orient="vertical", command=canvas.yview)
        scroll_frame = tk.Frame(canvas, bg=BG)
        scroll_frame.bind("<Configure>",
                          lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=scroll_frame, anchor="nw")
        canvas.configure(yscrollcommand=sb.set)
        canvas.pack(side="left", fill="both", expand=True, padx=24)
        sb.pack(side="right", fill="y")
        canvas.bind_all("<MouseWheel>",
                        lambda e: canvas.yview_scroll(-1*(e.delta//120), "units"))

        if not habits:
            tk.Label(scroll_frame, text="🎯  No habits yet — add your first!",
                     font=FONT_B, fg=MUTED, bg=BG).pack(pady=60)
        else:
            col_count = 3
            for i, h in enumerate(habits):
                row, col = divmod(i, col_count)
                c = self._habit_card(scroll_frame, h)
                c.grid(row=row, column=col, padx=8, pady=8, sticky="nsew")
            for c in range(col_count):
                scroll_frame.columnconfigure(c, weight=1)

    def _habit_card(self, parent, h):
        bg = SURFACE
        frame = card_frame(parent)
        frame.configure(bg=bg)

        # Type badge
        badge_text = "🌱 Build" if h["habit_type"] == "build" else "🔥 Remove"
        badge_fg = GREEN if h["habit_type"] == "build" else ACCENT2
        top = tk.Frame(frame, bg=bg)
        top.pack(fill="x", padx=12, pady=(12, 4))
        tk.Label(top, text=badge_text, font=FONT_XS, fg=badge_fg, bg=bg).pack(side="left")
        tk.Button(top, text="✕", font=FONT_XS, fg=MUTED, bg=bg, relief="flat",
                  cursor="hand2", bd=0,
                  command=lambda hid=h["id"]: self._delete_habit(hid)).pack(side="right")

        tk.Label(frame, text=h["name"], font=FONT_H3, fg=TEXT, bg=bg,
                 wraplength=180, justify="left").pack(anchor="w", padx=12, pady=(4, 8))

        streak_row = tk.Frame(frame, bg=bg)
        streak_row.pack(anchor="w", padx=12)
        tk.Label(streak_row, text=str(h["streak"]), font=("Georgia", 28, "bold"),
                 fg=ACCENT, bg=bg).pack(side="left")
        info = tk.Frame(streak_row, bg=bg)
        info.pack(side="left", padx=8)
        tk.Label(info, text="day streak", font=FONT_XS, fg=MUTED, bg=bg).pack(anchor="w")
        tk.Label(info, text=f"Best: {h['longest_streak']}d", font=FONT_XS,
                 fg=MUTED, bg=bg).pack(anchor="w")

        tk.Label(frame, text=f"Total: {h['total_points']} pts",
                 font=FONT_XS, fg=MUTED, bg=bg).pack(anchor="w", padx=12, pady=(6, 8))

        if h["checked_today"]:
            tk.Label(frame, text="✓ Done for today", font=FONT_S,
                     fg=GREEN, bg=bg).pack(pady=(0, 12))
        else:
            btn = styled_btn(frame, "Check In Today",
                             lambda hid=h["id"]: self._do_checkin(hid))
            btn.pack(fill="x", padx=12, pady=(0, 12))
            if h["streak_broken"]:
                tk.Label(frame, text="⚠ Streak reset — missed a day",
                         font=FONT_XS, fg=ACCENT2, bg=bg).pack(pady=(0, 6))

        return frame

    def _add_habit_dialog(self):
        dialog = tk.Toplevel(self)
        dialog.title("Add Habit")
        dialog.geometry("380x280")
        dialog.configure(bg=SURFACE)
        dialog.resizable(False, False)
        dialog.transient(self)
        dialog.grab_set()

        tk.Label(dialog, text="New Habit", font=FONT_H2, fg=TEXT,
                 bg=SURFACE).pack(pady=(20, 4))

        tk.Label(dialog, text="Habit Name", font=FONT_XS, fg=MUTED,
                 bg=SURFACE).pack(anchor="w", padx=24, pady=(12, 2))
        name_e = tk.Entry(dialog, bg=BG, fg=TEXT, insertbackground=TEXT,
                          relief="flat", font=FONT_B, bd=0,
                          highlightthickness=1, highlightbackground=BORDER)
        name_e.pack(fill="x", padx=24, ipady=8)
        name_e.focus()

        tk.Label(dialog, text="Type", font=FONT_XS, fg=MUTED,
                 bg=SURFACE).pack(anchor="w", padx=24, pady=(12, 2))
        htype = tk.StringVar(value="build")
        type_row = tk.Frame(dialog, bg=SURFACE)
        type_row.pack(fill="x", padx=24, pady=(0, 4))

        def make_type_btn(text, val):
            def pick():
                htype.set(val)
                for b, v in btns:
                    b.configure(bg=GREEN if v == "build" and htype.get() == "build"
                                else ACCENT2 if v == "remove" and htype.get() == "remove"
                                else BG,
                                fg="#000" if htype.get() == v else MUTED)
            b = tk.Button(type_row, text=text, font=FONT_S,
                          bg=GREEN if val == "build" else BG,
                          fg="#000" if val == "build" else MUTED,
                          relief="flat", bd=0, cursor="hand2",
                          padx=10, pady=7, command=pick)
            return b

        btns = []
        b1 = make_type_btn("🌱 Build", "build")
        b1.pack(side="left", fill="x", expand=True, padx=(0, 4))
        b2 = make_type_btn("🔥 Remove", "remove")
        b2.pack(side="left", fill="x", expand=True)
        btns = [(b1, "build"), (b2, "remove")]

        err = tk.Label(dialog, text="", font=FONT_XS, fg=ACCENT2, bg=SURFACE)
        err.pack()

        def submit():
            name = name_e.get().strip()
            if not name:
                err.configure(text="Enter a habit name")
                return
            res = add_habit(self.user["id"], name, htype.get())
            if res["success"]:
                dialog.destroy()
                self._show_dashboard()
            else:
                err.configure(text=res["error"])

        name_e.bind("<Return>", lambda e: submit())
        styled_btn(dialog, "Add Habit", submit).pack(pady=16, fill="x", padx=24)

    def _do_checkin(self, habit_id):
        res = checkin_habit(self.user["id"], habit_id)
        if res["success"]:
            messagebox.showinfo("🔥 Streak!",
                f"+{res['points_earned']} points earned!\n"
                f"{res['new_streak']} day streak!")
            self._show_dashboard()
        else:
            messagebox.showerror("Oops", res["error"])

    def _delete_habit(self, habit_id):
        if messagebox.askyesno("Remove Habit", "Remove this habit? Your points will remain."):
            delete_habit(self.user["id"], habit_id)
            self._show_dashboard()

    # ── LEADERBOARD ──────────────────────────────────────────────────────────
    def _show_leaderboard(self):
        self._clear_content()
        board = get_leaderboard()

        tk.Label(self._content, text="Global Leaderboard",
                 font=FONT_H1, fg=ACCENT, bg=BG).pack(pady=(28, 4))
        tk.Label(self._content, text="Ranked by total points",
                 font=FONT_S, fg=MUTED, bg=BG).pack(pady=(0, 20))

        # Table
        table = card_frame(self._content)
        table.pack(fill="both", expand=True, padx=40, pady=(0, 30))

        headers = ["Rank", "Player", "Points", "Best Streak", "Habits"]
        widths =  [6,       20,       12,        14,            10]
        hdr_row = tk.Frame(table, bg=SURFACE2)
        hdr_row.pack(fill="x")
        for h, w in zip(headers, widths):
            tk.Label(hdr_row, text=h, font=FONT_XS, fg=MUTED, bg=SURFACE2,
                     width=w, anchor="w").pack(side="left", padx=8, pady=8)

        scroll = tk.Frame(table, bg=SURFACE)
        scroll.pack(fill="both", expand=True)

        medals = ["🥇", "🥈", "🥉"]
        for i, row in enumerate(board):
            is_me = row["username"] == self.user["username"]
            row_bg = "#1a1508" if is_me else SURFACE
            r = tk.Frame(scroll, bg=row_bg, highlightbackground=BORDER,
                         highlightthickness=1)
            r.pack(fill="x", pady=1)

            rank_txt = medals[i] if i < 3 else f"#{i+1}"
            vals = [rank_txt, row["username"] + (" ← you" if is_me else ""),
                    str(row["total_points"]) + " pts",
                    f"🔥 {row['best_streak'] or 0}d",
                    f"{row['habit_count'] or 0} habits"]
            for v, w in zip(vals, widths):
                fg = ACCENT if v.endswith("pts") else (ACCENT if is_me else TEXT)
                tk.Label(r, text=v, font=FONT_B, fg=fg, bg=row_bg,
                         width=w, anchor="w").pack(side="left", padx=8, pady=10)

        if not board:
            tk.Label(scroll, text="No players yet.", font=FONT_B,
                     fg=MUTED, bg=SURFACE).pack(pady=40)

    # ── UTILS ─────────────────────────────────────────────────────────────────
    def _logout(self):
        self.user = None
        self._clear()
        self._show_auth()

    def _clear(self):
        for w in self.winfo_children():
            w.destroy()

    def _clear_content(self):
        for w in self._content.winfo_children():
            w.destroy()


if __name__ == "__main__":
    app = DoDayApp()
    app.mainloop()