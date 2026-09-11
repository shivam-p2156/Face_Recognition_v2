"""
gui.py — Full Tkinter GUI v2.0
Tabs: Login → Dashboard → Register → Attendance → Analytics → Reports → Students/Admin
"""

import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import threading
import os
import subprocess
import sys
import cv2
from PIL import Image, ImageTk
from datetime import datetime

from app import database as db
from app import face_engine as fe
from app import analytics
from app import exporter

# ── Palette ────────────────────────────────────────────────────────────────────
BG      = "#0f172a"
PANEL   = "#1e293b"
CARD    = "#243044"
ACCENT  = "#6366f1"
ACCENT2 = "#22d3ee"
SUCCESS = "#22c55e"
DANGER  = "#ef4444"
WARN    = "#f59e0b"
TEXT    = "#f1f5f9"
SUBTEXT = "#94a3b8"
BORDER  = "#334155"
ENTRY   = "#1e293b"


def _lbl(p, text, size=11, color=TEXT, bold=False, bg=PANEL, **kw):
    return tk.Label(p, text=text, bg=bg, fg=color,
                    font=("Segoe UI", size, "bold" if bold else "normal"), **kw)

def _entry(p, var=None, width=28, show=None):
    kw = dict(textvariable=var, width=width, bg=ENTRY, fg=TEXT,
              insertbackground=TEXT, relief="flat",
              font=("Segoe UI", 11),
              highlightthickness=1, highlightbackground=BORDER,
              highlightcolor=ACCENT)
    if show: kw["show"] = show
    return tk.Entry(p, **kw)

def _btn(p, text, cmd, color=ACCENT, fg=TEXT, width=16, pady=6):
    return tk.Button(p, text=text, command=cmd, bg=color, fg=fg,
                     activebackground=ACCENT2, activeforeground=BG,
                     relief="flat", font=("Segoe UI", 11, "bold"),
                     width=width, cursor="hand2", pady=pady)

def _combo(p, var, values, width=20):
    cb = ttk.Combobox(p, textvariable=var, values=values, width=width,
                      font=("Segoe UI", 11), state="readonly")
    return cb

def _tree_style(name="Custom"):
    style = ttk.Style()
    style.configure(f"{name}.Treeview",
                    background=BG, foreground=TEXT,
                    fieldbackground=BG, rowheight=30,
                    font=("Segoe UI", 10))
    style.configure(f"{name}.Treeview.Heading",
                    background=ACCENT, foreground="white",
                    font=("Segoe UI", 10, "bold"))
    style.map(f"{name}.Treeview", background=[("selected", ACCENT)])
    return f"{name}.Treeview"

def _card(parent, title, value, color=ACCENT, col=0, row=0):
    f = tk.Frame(parent, bg=color, bd=0)
    f.grid(row=row, column=col, padx=10, pady=10, sticky="nsew", ipadx=14, ipady=10)
    tk.Label(f, text=value, bg=color, fg="white",
             font=("Segoe UI", 28, "bold")).pack()
    tk.Label(f, text=title, bg=color, fg="white",
             font=("Segoe UI", 10)).pack()
    return f


# ══════════════════════════════════════════════════════════════════════════════
class AttendanceApp:

    def __init__(self, root: tk.Tk):
        self.root = root
        root.title("Face Recognition Attendance System v2.0")
        root.geometry("1200x720")
        root.configure(bg=BG)
        root.resizable(True, True)

        db.init_db()

        self._cap         = None
        self._running     = False
        self._last_marked = {}
        self._logged_in   = False
        self._current_subject_id = tk.IntVar(value=1)

        self._show_login()

    # ════════════════════════════════════════════════════════════════════════
    #  LOGIN SCREEN
    # ════════════════════════════════════════════════════════════════════════

    def _show_login(self):
        for w in self.root.winfo_children():
            w.destroy()

        frame = tk.Frame(self.root, bg=BG)
        frame.place(relx=0.5, rely=0.5, anchor="center")

        tk.Label(frame, text="🎓", bg=BG, font=("Segoe UI", 48)).pack(pady=(0, 8))
        tk.Label(frame, text="Face Attendance System",
                 bg=BG, fg=TEXT, font=("Segoe UI", 20, "bold")).pack()
        tk.Label(frame, text="Admin Login", bg=BG, fg=SUBTEXT,
                 font=("Segoe UI", 12)).pack(pady=(4, 24))

        box = tk.Frame(frame, bg=PANEL, padx=36, pady=32)
        box.pack()

        _lbl(box, "Username").pack(anchor="w")
        self._login_user = tk.StringVar(value="admin")
        _entry(box, self._login_user, width=28).pack(anchor="w", pady=(4, 14))

        _lbl(box, "Password").pack(anchor="w")
        self._login_pass = tk.StringVar()
        _entry(box, self._login_pass, width=28, show="•").pack(anchor="w", pady=(4, 20))

        _btn(box, "🔐  Login", self._do_login, width=28, pady=10).pack(fill="x")

        self._login_err = tk.Label(box, text="", bg=PANEL, fg=DANGER,
                                   font=("Segoe UI", 10))
        self._login_err.pack(pady=(8, 0))

        tk.Label(frame, text="Default: admin / admin123",
                 bg=BG, fg=SUBTEXT, font=("Segoe UI", 9)).pack(pady=(10, 0))

        self.root.bind("<Return>", lambda e: self._do_login())

    def _do_login(self):
        u = self._login_user.get().strip()
        p = self._login_pass.get().strip()
        if db.verify_admin(u, p):
            self._logged_in = True
            self._admin_username = u
            self.root.unbind("<Return>")
            self._build_main()
        else:
            self._login_err.config(text="❌  Invalid username or password.")

    # ════════════════════════════════════════════════════════════════════════
    #  MAIN WINDOW (post-login)
    # ════════════════════════════════════════════════════════════════════════

    def _build_main(self):
        for w in self.root.winfo_children():
            w.destroy()

        # Header
        hdr = tk.Frame(self.root, bg=ACCENT, height=52)
        hdr.pack(fill="x")
        tk.Label(hdr, text="🎓  Face Recognition Attendance System v2.0",
                 bg=ACCENT, fg="white",
                 font=("Segoe UI", 15, "bold")).pack(side="left", padx=20, pady=10)
        tk.Label(hdr, text=f"Logged in as: {self._admin_username}",
                 bg=ACCENT, fg="#c7d2fe",
                 font=("Segoe UI", 10)).pack(side="right", padx=10)
        _btn(hdr, "Logout", self._show_login, color="#4f46e5",
             fg="white", width=8, pady=4).pack(side="right", padx=4)

        # Notebook
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TNotebook",     background=BG, borderwidth=0)
        style.configure("TNotebook.Tab", background=PANEL, foreground=SUBTEXT,
                        font=("Segoe UI", 10, "bold"), padding=[14, 7])
        style.map("TNotebook.Tab",
                  background=[("selected", ACCENT)],
                  foreground=[("selected", "white")])

        nb = ttk.Notebook(self.root)
        nb.pack(fill="both", expand=True)

        tabs = {
            "dashboard":  tk.Frame(nb, bg=PANEL),
            "register":   tk.Frame(nb, bg=PANEL),
            "attendance": tk.Frame(nb, bg=PANEL),
            "analytics":  tk.Frame(nb, bg=PANEL),
            "reports":    tk.Frame(nb, bg=PANEL),
            "students":   tk.Frame(nb, bg=PANEL),
            "admin":      tk.Frame(nb, bg=PANEL),
        }
        labels = {
            "dashboard":  "  🏠  Dashboard  ",
            "register":   "  ➕  Register  ",
            "attendance": "  📷  Attendance  ",
            "analytics":  "  📊  Analytics  ",
            "reports":    "  📄  Reports  ",
            "students":   "  👥  Students  ",
            "admin":      "  ⚙️  Admin  ",
        }
        for key, frame in tabs.items():
            nb.add(frame, text=labels[key])

        self._tabs = tabs
        nb.bind("<<NotebookTabChanged>>", self._on_tab_change)

        self._build_dashboard()
        self._build_register()
        self._build_attendance()
        self._build_analytics()
        self._build_reports()
        self._build_students()
        self._build_admin()

    def _on_tab_change(self, event):
        idx = event.widget.index("current")
        names = list(self._tabs.keys())
        name  = names[idx]
        if name != "attendance":
            self._stop_camera()
        if name == "dashboard":
            self._refresh_dashboard()
        if name == "students":
            self._refresh_students()
        if name == "reports":
            self._refresh_student_combo()

    # ════════════════════════════════════════════════════════════════════════
    #  TAB 1 — DASHBOARD
    # ════════════════════════════════════════════════════════════════════════

    def _build_dashboard(self):
        outer = self._tabs["dashboard"]
        outer.columnconfigure((0,1,2,3), weight=1)
        outer.rowconfigure(1, weight=1)

        # Stat cards row
        self._dash_cards_frame = tk.Frame(outer, bg=PANEL)
        self._dash_cards_frame.grid(row=0, column=0, columnspan=4,
                                     sticky="ew", padx=20, pady=(18,6))
        for i in range(4):
            self._dash_cards_frame.columnconfigure(i, weight=1)

        self._dash_card_widgets = {}
        card_info = [
            ("total_students", "Total Students",  ACCENT),
            ("today_present",  "Present Today",   SUCCESS),
            ("total_records",  "Total Records",   "#0ea5e9"),
            ("total_subjects", "Subjects",         WARN),
        ]
        for i, (key, title, color) in enumerate(card_info):
            f = tk.Frame(self._dash_cards_frame, bg=color, bd=0)
            f.grid(row=0, column=i, padx=8, pady=6, sticky="nsew", ipadx=10, ipady=10)
            val_lbl = tk.Label(f, text="0", bg=color, fg="white",
                               font=("Segoe UI", 26, "bold"))
            val_lbl.pack()
            tk.Label(f, text=title, bg=color, fg="white",
                     font=("Segoe UI", 10)).pack()
            self._dash_card_widgets[key] = val_lbl

        # Bottom: recent attendance + low attendance alert
        bottom = tk.Frame(outer, bg=PANEL)
        bottom.grid(row=1, column=0, columnspan=4, sticky="nsew", padx=20, pady=(6,16))
        bottom.columnconfigure(0, weight=3)
        bottom.columnconfigure(1, weight=2)
        bottom.rowconfigure(0, weight=1)

        # Recent records
        left = tk.Frame(bottom, bg=CARD)
        left.grid(row=0, column=0, sticky="nsew", padx=(0,10))
        left.rowconfigure(1, weight=1)
        left.columnconfigure(0, weight=1)

        _lbl(left, "  Recent Attendance", 12, bold=True, bg=CARD).grid(
            row=0, column=0, sticky="w", pady=(10,4), padx=10)

        style_name = _tree_style("Dash")
        cols = ("Name", "Roll No", "Subject", "Date", "Time")
        self._dash_tree = ttk.Treeview(left, columns=cols, show="headings",
                                        style=f"Dash.Treeview", height=8)
        for col in cols:
            self._dash_tree.heading(col, text=col)
            self._dash_tree.column(col, anchor="center",
                                    width=130 if col=="Name" else 90)
        self._dash_tree.grid(row=1, column=0, sticky="nsew", padx=10, pady=(0,10))

        vsb = ttk.Scrollbar(left, orient="vertical", command=self._dash_tree.yview)
        self._dash_tree.configure(yscrollcommand=vsb.set)
        vsb.grid(row=1, column=1, sticky="ns", pady=(0,10))

        # Low attendance alert
        right = tk.Frame(bottom, bg=CARD)
        right.grid(row=0, column=1, sticky="nsew")
        right.rowconfigure(1, weight=1)
        right.columnconfigure(0, weight=1)

        _lbl(right, "  ⚠️  Low Attendance (<75%)", 11, bold=True,
             bg=CARD, color=WARN).grid(row=0, column=0, sticky="w", pady=(10,4), padx=10)

        cols2 = ("Name", "Roll No", "Present", "%")
        self._low_tree = ttk.Treeview(right, columns=cols2, show="headings",
                                       style="Dash.Treeview", height=8)
        for col in cols2:
            self._low_tree.heading(col, text=col)
            self._low_tree.column(col, anchor="center", width=90)
        self._low_tree.grid(row=1, column=0, sticky="nsew", padx=10, pady=(0,10))

        self._refresh_dashboard()

    def _refresh_dashboard(self):
        stats = db.get_dashboard_stats()
        for key, lbl in self._dash_card_widgets.items():
            lbl.config(text=str(stats.get(key, 0)))

        for item in self._dash_tree.get_children():
            self._dash_tree.delete(item)
        for rec in db.get_attendance()[:20]:
            self._dash_tree.insert("", "end", values=(
                rec["name"], rec["roll_no"],
                rec.get("subject","—"), rec["date"], rec["time"]
            ))

        for item in self._low_tree.get_children():
            self._low_tree.delete(item)
        for rec in db.get_low_attendance_students(75):
            self._low_tree.insert("", "end",
                                   values=(rec["name"], rec["roll_no"],
                                           rec["present"], f"{rec['pct']}%"))

    # ════════════════════════════════════════════════════════════════════════
    #  TAB 2 — REGISTER
    # ════════════════════════════════════════════════════════════════════════

    def _build_register(self):
        outer = self._tabs["register"]
        outer.columnconfigure(0, weight=1)
        outer.columnconfigure(1, weight=1)

        form = tk.Frame(outer, bg=PANEL)
        form.grid(row=0, column=0, sticky="nsew", padx=40, pady=24)

        _lbl(form, "Register New Student", 15, bold=True).pack(anchor="w", pady=(0,18))

        fields = [
            ("Full Name *",     "_reg_name"),
            ("Roll Number *",   "_reg_roll"),
            ("Branch",          "_reg_branch"),
            ("Semester",        "_reg_sem"),
            ("Email (optional)","_reg_email"),
        ]
        for label, attr in fields:
            _lbl(form, label).pack(anchor="w")
            var = tk.StringVar()
            setattr(self, attr, var)
            _entry(form, var).pack(anchor="w", pady=(4,12))

        _lbl(form, "Face Samples to Capture").pack(anchor="w")
        self._reg_samples = tk.IntVar(value=60)
        tk.Scale(form, from_=30, to=120, orient="horizontal",
                 variable=self._reg_samples, bg=PANEL, fg=TEXT,
                 troughcolor=BORDER, highlightthickness=0,
                 font=("Segoe UI", 10)).pack(anchor="w", fill="x", pady=(4,18))

        _btn(form, "📸  Start Registration", self._start_registration, color=ACCENT).pack(anchor="w")

        self._reg_progress_var = tk.IntVar()
        ttk.Progressbar(form, variable=self._reg_progress_var,
                        maximum=100, length=320).pack(anchor="w", pady=(14,4))
        self._reg_status = _lbl(form, "", color=SUBTEXT)
        self._reg_status.pack(anchor="w")

        # Info side
        info = tk.Frame(outer, bg=BG)
        info.grid(row=0, column=1, sticky="nsew", padx=40, pady=24)
        _lbl(info, "Registration Steps", 13, bold=True, bg=BG).pack(anchor="w", pady=(0,10))
        steps = [
            "1️⃣  Fill in student details",
            "2️⃣  Click 'Start Registration'",
            "3️⃣  Face the webcam — stay still",
            "4️⃣  60 photos are captured",
            "5️⃣  Model auto-trains after capture",
            "6️⃣  Student is ready for attendance!",
        ]
        for s in steps:
            tk.Label(info, text=s, bg=BG, fg=SUBTEXT,
                     font=("Segoe UI", 11), anchor="w").pack(anchor="w", pady=4)

        tk.Frame(info, bg=BORDER, height=1).pack(fill="x", pady=16)
        _lbl(info, "Tips for Better Accuracy", 11, bold=True, bg=BG).pack(anchor="w")
        tips = [
            "✅  Good lighting on face",
            "✅  Look straight at camera",
            "✅  Slightly turn head during capture",
            "✅  Avoid glasses glare",
            "✅  Use 80–100 samples for best results",
        ]
        for t in tips:
            tk.Label(info, text=t, bg=BG, fg=SUBTEXT,
                     font=("Segoe UI", 10), anchor="w").pack(anchor="w", pady=2)

    def _start_registration(self):
        name    = self._reg_name.get().strip()
        roll_no = self._reg_roll.get().strip()
        branch  = self._reg_branch.get().strip() or "CSE"
        sem     = self._reg_sem.get().strip() or "1"
        email   = self._reg_email.get().strip()

        if not name or not roll_no:
            messagebox.showwarning("Missing Info", "Name and Roll Number are required.")
            return

        try:
            user_id = db.register_user(name, roll_no, branch, sem, email)
        except ValueError as e:
            messagebox.showerror("Duplicate", str(e))
            return

        samples = self._reg_samples.get()
        self._reg_status.config(text="Opening webcam…", fg=ACCENT2)
        self.root.update()

        def progress_cb(cur, total):
            self._reg_progress_var.set(int(cur/total*100))
            self._reg_status.config(text=f"Capturing {cur}/{total}…", fg=ACCENT2)
            self.root.update_idletasks()

        def run():
            try:
                captured = fe.capture_face_samples(user_id, name, samples, progress_cb)
                if captured < 5:
                    db.delete_user(user_id)
                    self.root.after(0, lambda: messagebox.showwarning(
                        "Too Few", f"Only {captured} samples. Registration cancelled."))
                    return
                self.root.after(0, lambda: self._reg_status.config(
                    text="Training model…", fg=ACCENT2))
                fe.train_model()
                self.root.after(0, self._on_register_done)
            except RuntimeError as e:
                db.delete_user(user_id)
                self.root.after(0, lambda: messagebox.showerror("Camera Error", str(e)))

        threading.Thread(target=run, daemon=True).start()

    def _on_register_done(self):
        self._reg_status.config(text="✅  Registration complete! Model retrained.", fg=SUCCESS)
        self._reg_progress_var.set(100)
        for attr in ("_reg_name","_reg_roll","_reg_branch","_reg_sem","_reg_email"):
            getattr(self, attr).set("")
        messagebox.showinfo("Success", "Student registered and model trained successfully!")
        self._refresh_dashboard()

    # ════════════════════════════════════════════════════════════════════════
    #  TAB 3 — ATTENDANCE
    # ════════════════════════════════════════════════════════════════════════

    def _build_attendance(self):
        outer = self._tabs["attendance"]
        outer.columnconfigure(0, weight=3)
        outer.columnconfigure(1, weight=2)
        outer.rowconfigure(0, weight=1)

        # Camera side
        cam_frame = tk.Frame(outer, bg=BG)
        cam_frame.grid(row=0, column=0, sticky="nsew", padx=(20,8), pady=14)
        cam_frame.rowconfigure(0, weight=1)
        cam_frame.columnconfigure(0, weight=1)

        self._cam_label = tk.Label(cam_frame, bg=BG, text="Camera feed appears here",
                                    fg=SUBTEXT, font=("Segoe UI", 13))
        self._cam_label.grid(row=0, column=0, sticky="nsew")

        ctrl = tk.Frame(cam_frame, bg=BG)
        ctrl.grid(row=1, column=0, pady=8)

        # Subject selector
        subj_frame = tk.Frame(ctrl, bg=BG)
        subj_frame.pack(side="left", padx=8)
        _lbl(subj_frame, "Subject:", bg=BG).pack(side="left")
        subjects = db.get_all_subjects()
        subj_names = [f"{s[1]} ({s[2]})" for s in subjects]
        self._att_subj_var  = tk.StringVar()
        self._att_subj_ids  = {f"{s[1]} ({s[2]})": s[0] for s in subjects}
        if subj_names:
            self._att_subj_var.set(subj_names[0])
        subj_cb = ttk.Combobox(subj_frame, textvariable=self._att_subj_var,
                                values=subj_names, width=22,
                                font=("Segoe UI", 10), state="readonly")
        subj_cb.pack(side="left", padx=6)

        _btn(ctrl, "▶  Start", self._start_camera, color=SUCCESS, width=10).pack(side="left", padx=4)
        _btn(ctrl, "⏹  Stop",  self._stop_camera,  color=DANGER,  width=10).pack(side="left", padx=4)

        # Right: live log
        log_frame = tk.Frame(outer, bg=PANEL)
        log_frame.grid(row=0, column=1, sticky="nsew", padx=(8,20), pady=14)
        log_frame.rowconfigure(1, weight=1)
        log_frame.columnconfigure(0, weight=1)

        _lbl(log_frame, "  📋  Today's Log", 12, bold=True).grid(
            row=0, column=0, sticky="w", pady=(10,4), padx=10)

        self._att_log = tk.Listbox(log_frame, bg=BG, fg=SUCCESS,
                                    font=("Consolas", 10), relief="flat",
                                    borderwidth=0, selectbackground=ACCENT,
                                    highlightthickness=0)
        self._att_log.grid(row=1, column=0, sticky="nsew", padx=10, pady=(0,4))

        self._att_status = _lbl(log_frame, "Camera is off", color=SUBTEXT)
        self._att_status.grid(row=2, column=0, sticky="w", padx=12, pady=(0,10))

    def _get_selected_subject_id(self):
        sel = self._att_subj_var.get()
        return self._att_subj_ids.get(sel, 1)

    def _start_camera(self):
        if self._running:
            return
        if not fe.model_exists():
            messagebox.showwarning("No Model",
                                   "No model found. Register at least one student first.")
            return
        # Refresh subject list
        subjects = db.get_all_subjects()
        subj_names = [f"{s[1]} ({s[2]})" for s in subjects]
        self._att_subj_ids = {f"{s[1]} ({s[2]})": s[0] for s in subjects}

        self._cap     = cv2.VideoCapture(0)
        self._running = True
        self._att_status.config(text="🔴  Live — recognising faces…", fg=ACCENT2)
        threading.Thread(target=self._camera_loop, daemon=True).start()

    def _stop_camera(self):
        self._running = False
        if self._cap:
            self._cap.release()
            self._cap = None
        self._cam_label.config(image="", text="Camera stopped.", fg=SUBTEXT)
        self._att_status.config(text="Camera is off", fg=SUBTEXT)

    def _camera_loop(self):
        COOLDOWN = 10
        all_users = {u["id"]: u for u in db.get_all_users()}
        subj_id   = self._get_selected_subject_id()

        while self._running:
            if not self._cap or not self._cap.isOpened():
                break
            ret, frame = self._cap.read()
            if not ret:
                break

            uid, conf, annotated = fe.recognize_face(frame)

            if uid is not None:
                now  = datetime.now()
                last = self._last_marked.get(uid)
                if last is None or (now - last).total_seconds() > COOLDOWN:
                    user = all_users.get(uid)
                    if user:
                        marked = db.mark_attendance(uid, user["name"],
                                                     user["roll_no"], subj_id)
                        self._last_marked[uid] = now
                        if marked:
                            entry = f"✅  {user['name']} ({user['roll_no']})  {now.strftime('%H:%M:%S')}"
                            self.root.after(0, lambda e=entry: self._att_log.insert(0, e))
                        else:
                            entry = f"ℹ️  {user['name']} — already marked"
                            self.root.after(0, lambda e=entry: self._att_log.insert(0, e))

            h, w = annotated.shape[:2]
            scale = min(640/w, 460/h)
            disp  = cv2.resize(annotated, (int(w*scale), int(h*scale)))
            rgb   = cv2.cvtColor(disp, cv2.COLOR_BGR2RGB)
            img   = ImageTk.PhotoImage(Image.fromarray(rgb))
            self.root.after(0, lambda i=img: self._update_cam(i))

        self.root.after(0, lambda: self._att_status.config(
            text="Camera stopped.", fg=SUBTEXT))

    def _update_cam(self, img):
        self._cam_label.config(image=img, text="")
        self._cam_label.image = img

    # ════════════════════════════════════════════════════════════════════════
    #  TAB 4 — ANALYTICS
    # ════════════════════════════════════════════════════════════════════════

    def _build_analytics(self):
        outer = self._tabs["analytics"]
        outer.rowconfigure(0, weight=1)
        outer.rowconfigure(1, weight=1)
        outer.columnconfigure(0, weight=1)
        outer.columnconfigure(1, weight=1)

        titles = ["Daily Attendance", "Subject Distribution",
                  "Top Students", "Monthly Trend"]
        builders = [analytics.daily_bar_chart, analytics.subject_pie_chart,
                    analytics.top_students_chart, analytics.monthly_trend_chart]

        positions = [(0,0),(0,1),(1,0),(1,1)]

        for (row, col), title, builder in zip(positions, titles, builders):
            card = tk.Frame(outer, bg=CARD, bd=0)
            card.grid(row=row, column=col, sticky="nsew", padx=10, pady=10)
            card.rowconfigure(1, weight=1)
            card.columnconfigure(0, weight=1)
            _lbl(card, f"  {title}", 11, bold=True, bg=CARD).grid(
                row=0, column=0, sticky="w", padx=10, pady=(8,0))
            chart_frame = tk.Frame(card, bg=BG)
            chart_frame.grid(row=1, column=0, sticky="nsew", padx=6, pady=6)
            try:
                builder(chart_frame)
            except Exception as e:
                tk.Label(chart_frame, text=f"Chart error:\n{e}",
                         bg=BG, fg=DANGER, font=("Segoe UI", 9)).pack(expand=True)

        # Refresh button
        _btn(outer, "🔄  Refresh All Charts", self._refresh_analytics,
             color=ACCENT, width=20).grid(row=2, column=0, columnspan=2, pady=8)

    def _refresh_analytics(self):
        outer = self._tabs["analytics"]
        for w in outer.winfo_children():
            w.destroy()
        self._build_analytics()

    # ════════════════════════════════════════════════════════════════════════
    #  TAB 5 — REPORTS
    # ════════════════════════════════════════════════════════════════════════

    def _build_reports(self):
        outer = self._tabs["reports"]
        outer.columnconfigure(0, weight=1)
        outer.columnconfigure(1, weight=1)
        outer.rowconfigure(1, weight=1)

        # Header
        hdr = tk.Frame(outer, bg=PANEL)
        hdr.grid(row=0, column=0, columnspan=2, sticky="ew", padx=20, pady=(16,8))
        _lbl(hdr, "Export Attendance Reports", 14, bold=True).pack(side="left", padx=4)

        # ── Left: Daily / Monthly export ──────────────────────────────────
        left = tk.Frame(outer, bg=CARD)
        left.grid(row=1, column=0, sticky="nsew", padx=(20,8), pady=(0,16))
        left.columnconfigure(0, weight=1)

        _lbl(left, "  📅  Daily Attendance Report", 12, bold=True, bg=CARD).grid(
            row=0, column=0, sticky="w", padx=10, pady=(12,6))

        f1 = tk.Frame(left, bg=CARD)
        f1.grid(row=1, column=0, sticky="ew", padx=10, pady=4)
        _lbl(f1, "Date (YYYY-MM-DD):", bg=CARD).pack(side="left")
        self._rep_date = tk.StringVar(value=datetime.now().strftime("%Y-%m-%d"))
        _entry(f1, self._rep_date, width=14).pack(side="left", padx=8)

        f2 = tk.Frame(left, bg=CARD)
        f2.grid(row=2, column=0, sticky="ew", padx=10, pady=4)
        _lbl(f2, "Subject:", bg=CARD).pack(side="left")
        subjects = db.get_all_subjects()
        subj_opts = ["All Subjects"] + [f"{s[1]} ({s[2]})" for s in subjects]
        self._rep_subj_var = tk.StringVar(value="All Subjects")
        self._rep_subj_ids = {"All Subjects": None}
        self._rep_subj_ids.update({f"{s[1]} ({s[2]})": s[0] for s in subjects})
        _combo(f2, self._rep_subj_var, subj_opts, width=22).pack(side="left", padx=8)

        btn_row1 = tk.Frame(left, bg=CARD)
        btn_row1.grid(row=3, column=0, sticky="ew", padx=10, pady=8)
        _btn(btn_row1, "📊  Export Excel", self._export_daily_excel, color=SUCCESS, width=16).pack(side="left", padx=4)
        _btn(btn_row1, "📄  Export CSV",   self._export_csv,         color="#0ea5e9", width=14).pack(side="left", padx=4)

        tk.Frame(left, bg=BORDER, height=1).grid(row=4, column=0, sticky="ew", padx=10, pady=12)

        _lbl(left, "  📆  Monthly Attendance Report", 12, bold=True, bg=CARD).grid(
            row=5, column=0, sticky="w", padx=10, pady=(0,6))

        f3 = tk.Frame(left, bg=CARD)
        f3.grid(row=6, column=0, sticky="ew", padx=10, pady=4)
        _lbl(f3, "Year:", bg=CARD).pack(side="left")
        self._rep_year = tk.StringVar(value=str(datetime.now().year))
        _entry(f3, self._rep_year, width=6).pack(side="left", padx=6)
        _lbl(f3, "Month:", bg=CARD).pack(side="left")
        months = [str(i) for i in range(1, 13)]
        self._rep_month = tk.StringVar(value=str(datetime.now().month))
        _combo(f3, self._rep_month, months, width=4).pack(side="left", padx=6)

        _btn(left, "📊  Export Monthly Excel", self._export_monthly_excel,
             color=SUCCESS, width=22).grid(row=7, column=0, padx=10, pady=8, sticky="w")

        self._rep_status = _lbl(left, "", color=SUBTEXT, bg=CARD)
        self._rep_status.grid(row=8, column=0, padx=10, pady=4, sticky="w")

        # ── Right: Student-wise report ────────────────────────────────────
        right = tk.Frame(outer, bg=CARD)
        right.grid(row=1, column=1, sticky="nsew", padx=(8,20), pady=(0,16))
        right.columnconfigure(0, weight=1)
        right.rowconfigure(3, weight=1)

        _lbl(right, "  👤  Student-wise Report", 12, bold=True, bg=CARD).grid(
            row=0, column=0, sticky="w", padx=10, pady=(12,6))

        f4 = tk.Frame(right, bg=CARD)
        f4.grid(row=1, column=0, sticky="ew", padx=10, pady=4)
        _lbl(f4, "Select Student:", bg=CARD).pack(side="left")
        self._rep_student_var = tk.StringVar()
        self._rep_student_map = {}
        self._rep_student_cb = _combo(f4, self._rep_student_var, [], width=24)
        self._rep_student_cb.pack(side="left", padx=8)

        btn_row2 = tk.Frame(right, bg=CARD)
        btn_row2.grid(row=2, column=0, sticky="ew", padx=10, pady=8)
        _btn(btn_row2, "👁  Preview Report", self._preview_student_report,
             color=ACCENT, width=16).pack(side="left", padx=4)
        _btn(btn_row2, "📊  Export Excel", self._export_student_excel,
             color=SUCCESS, width=14).pack(side="left", padx=4)

        # Preview tree
        style_name = _tree_style("Rep")
        cols = ("Subject", "Code", "Present", "Total", "Percentage")
        self._rep_tree = ttk.Treeview(right, columns=cols, show="headings",
                                       style="Rep.Treeview", height=10)
        for col in cols:
            self._rep_tree.heading(col, text=col)
            self._rep_tree.column(col, anchor="center",
                                   width=150 if col == "Subject" else 80)
        self._rep_tree.grid(row=3, column=0, sticky="nsew", padx=10, pady=(0,10))

        vsb = ttk.Scrollbar(right, orient="vertical", command=self._rep_tree.yview)
        self._rep_tree.configure(yscrollcommand=vsb.set)
        vsb.grid(row=3, column=1, sticky="ns", pady=(0,10))

        self._refresh_student_combo()

    def _refresh_student_combo(self):
        users = db.get_all_users()
        opts  = [f"{u['name']} — {u['roll_no']}" for u in users]
        self._rep_student_map = {
            f"{u['name']} — {u['roll_no']}": u["id"] for u in users
        }
        self._rep_student_cb["values"] = opts
        if opts:
            self._rep_student_var.set(opts[0])

    def _preview_student_report(self):
        sel = self._rep_student_var.get()
        uid = self._rep_student_map.get(sel)
        if not uid:
            messagebox.showwarning("Select Student", "Please select a student.")
            return
        report = db.get_student_report(uid)
        for item in self._rep_tree.get_children():
            self._rep_tree.delete(item)
        for row in report:
            held = row.get("total_classes") or 1
            pct  = round(row["present"] * 100 / held, 1) if held else 0
            tag  = "low" if pct < 75 else "ok"
            self._rep_tree.insert("", "end",
                                   values=(row["subject"], row["code"],
                                           row["present"], held, f"{pct}%"),
                                   tags=(tag,))
        self._rep_tree.tag_configure("low", foreground=DANGER)
        self._rep_tree.tag_configure("ok",  foreground=SUCCESS)

    def _export_daily_excel(self):
        date_str = self._rep_date.get().strip()
        subj_sel = self._rep_subj_var.get()
        subj_id  = self._rep_subj_ids.get(subj_sel)
        try:
            path = exporter.export_daily_excel(date_str or None, subj_id)
            self._rep_status.config(text=f"✅  Saved: {os.path.basename(path)}", fg=SUCCESS)
            self._open_file(path)
        except Exception as e:
            messagebox.showerror("Export Error", str(e))

    def _export_monthly_excel(self):
        try:
            y = int(self._rep_year.get())
            m = int(self._rep_month.get())
            path = exporter.export_monthly_excel(y, m)
            self._rep_status.config(text=f"✅  Saved: {os.path.basename(path)}", fg=SUCCESS)
            self._open_file(path)
        except Exception as e:
            messagebox.showerror("Export Error", str(e))

    def _export_student_excel(self):
        sel = self._rep_student_var.get()
        uid = self._rep_student_map.get(sel)
        if not uid:
            messagebox.showwarning("Select Student", "Please select a student.")
            return
        try:
            path = exporter.export_student_excel(uid)
            self._rep_status.config(text=f"✅  Saved: {os.path.basename(path)}", fg=SUCCESS)
            self._open_file(path)
        except Exception as e:
            messagebox.showerror("Export Error", str(e))

    def _export_csv(self):
        date_str = self._rep_date.get().strip()
        try:
            path = exporter.export_csv(date_str or None)
            self._rep_status.config(text=f"✅  Saved: {os.path.basename(path)}", fg=SUCCESS)
            self._open_file(path)
        except Exception as e:
            messagebox.showerror("Export Error", str(e))

    def _open_file(self, path):
        try:
            if sys.platform == "win32":
                os.startfile(path)
            elif sys.platform == "darwin":
                subprocess.call(["open", path])
            else:
                subprocess.call(["xdg-open", path])
        except Exception:
            pass

    # ════════════════════════════════════════════════════════════════════════
    #  TAB 6 — STUDENTS
    # ════════════════════════════════════════════════════════════════════════

    def _build_students(self):
        outer = self._tabs["students"]
        outer.rowconfigure(1, weight=1)
        outer.columnconfigure(0, weight=1)

        top = tk.Frame(outer, bg=PANEL)
        top.grid(row=0, column=0, sticky="ew", padx=20, pady=(16,6))
        _lbl(top, "Registered Students", 14, bold=True).pack(side="left")
        _btn(top, "🔄  Refresh",       self._refresh_students, width=12).pack(side="right")
        _btn(top, "🗑  Delete Selected", self._delete_student, color=DANGER, width=16).pack(side="right", padx=6)

        style_name = _tree_style("Stu")
        cols = ("ID","Name","Roll No","Branch","Semester","Email","Registered At","Total Attendance")
        tree_frame = tk.Frame(outer, bg=PANEL)
        tree_frame.grid(row=1, column=0, sticky="nsew", padx=20, pady=(0,16))
        tree_frame.rowconfigure(0, weight=1)
        tree_frame.columnconfigure(0, weight=1)

        self._stu_tree = ttk.Treeview(tree_frame, columns=cols, show="headings",
                                       style="Stu.Treeview")
        widths = [40,160,100,80,70,160,140,110]
        for col, w in zip(cols, widths):
            self._stu_tree.heading(col, text=col)
            self._stu_tree.column(col, anchor="center", width=w)

        vsb = ttk.Scrollbar(tree_frame, orient="vertical", command=self._stu_tree.yview)
        hsb = ttk.Scrollbar(tree_frame, orient="horizontal", command=self._stu_tree.xview)
        self._stu_tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        self._stu_tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")

        self._refresh_students()

    def _refresh_students(self):
        summary = {s["roll_no"]: s["total"] for s in db.get_attendance_summary()}
        for item in self._stu_tree.get_children():
            self._stu_tree.delete(item)
        for u in db.get_all_users():
            self._stu_tree.insert("", "end", iid=str(u["id"]),
                                   values=(u["id"], u["name"], u["roll_no"],
                                           u.get("branch","—"), u.get("semester","—"),
                                           u.get("email","—"), u["registered_at"],
                                           summary.get(u["roll_no"], 0)))

    def _delete_student(self):
        sel = self._stu_tree.selection()
        if not sel:
            messagebox.showwarning("No Selection", "Select a student to delete.")
            return
        uid  = int(sel[0])
        name = self._stu_tree.item(sel[0])["values"][1]
        if not messagebox.askyesno("Confirm", f"Delete {name} and all records?"):
            return
        db.delete_user(uid)
        fe.delete_user_data(uid)
        self._refresh_students()
        self._refresh_dashboard()
        messagebox.showinfo("Deleted", f"{name} removed successfully.")

    # ════════════════════════════════════════════════════════════════════════
    #  TAB 7 — ADMIN
    # ════════════════════════════════════════════════════════════════════════

    def _build_admin(self):
        outer = self._tabs["admin"]
        outer.columnconfigure(0, weight=1)
        outer.columnconfigure(1, weight=1)

        # Change Password
        left = tk.Frame(outer, bg=CARD)
        left.grid(row=0, column=0, sticky="nsew", padx=(30,12), pady=30)

        _lbl(left, "🔑  Change Admin Password", 13, bold=True, bg=CARD).pack(anchor="w", padx=16, pady=(14,10))

        for label, attr, show in [
            ("Current Password",   "_adm_curr", "•"),
            ("New Password",       "_adm_new",  "•"),
            ("Confirm Password",   "_adm_conf", "•"),
        ]:
            _lbl(left, label, bg=CARD).pack(anchor="w", padx=16)
            var = tk.StringVar()
            setattr(self, attr, var)
            _entry(left, var, show=show).pack(anchor="w", padx=16, pady=(4,10))

        _btn(left, "💾  Update Password", self._change_password, color=ACCENT, width=20).pack(anchor="w", padx=16, pady=8)
        self._adm_msg = _lbl(left, "", color=SUBTEXT, bg=CARD)
        self._adm_msg.pack(anchor="w", padx=16)

        # Manage Subjects
        right = tk.Frame(outer, bg=CARD)
        right.grid(row=0, column=1, sticky="nsew", padx=(12,30), pady=30)
        right.rowconfigure(3, weight=1)
        right.columnconfigure(0, weight=1)

        _lbl(right, "📚  Manage Subjects", 13, bold=True, bg=CARD).grid(
            row=0, column=0, columnspan=2, sticky="w", padx=16, pady=(14,10))

        f = tk.Frame(right, bg=CARD)
        f.grid(row=1, column=0, sticky="ew", padx=16, pady=4)
        _lbl(f, "Subject Name:", bg=CARD).pack(side="left")
        self._subj_name = tk.StringVar()
        _entry(f, self._subj_name, width=14).pack(side="left", padx=6)
        _lbl(f, "Code:", bg=CARD).pack(side="left")
        self._subj_code = tk.StringVar()
        _entry(f, self._subj_code, width=8).pack(side="left", padx=6)

        btn_row = tk.Frame(right, bg=CARD)
        btn_row.grid(row=2, column=0, sticky="ew", padx=16, pady=6)
        _btn(btn_row, "➕  Add Subject",    self._add_subject,    color=SUCCESS, width=14).pack(side="left", padx=4)
        _btn(btn_row, "🗑  Delete Selected", self._delete_subject, color=DANGER,  width=14).pack(side="left", padx=4)

        style_name = _tree_style("Subj")
        self._subj_tree = ttk.Treeview(right, columns=("ID","Name","Code"),
                                        show="headings", style="Subj.Treeview", height=8)
        for col, w in [("ID",40),("Name",160),("Code",80)]:
            self._subj_tree.heading(col, text=col)
            self._subj_tree.column(col, anchor="center", width=w)
        self._subj_tree.grid(row=3, column=0, sticky="nsew", padx=16, pady=(0,16))

        self._refresh_subjects()

    def _change_password(self):
        curr = self._adm_curr.get()
        new  = self._adm_new.get()
        conf = self._adm_conf.get()
        if not db.verify_admin(self._admin_username, curr):
            self._adm_msg.config(text="❌  Current password is wrong.", fg=DANGER)
            return
        if len(new) < 6:
            self._adm_msg.config(text="❌  New password must be 6+ chars.", fg=DANGER)
            return
        if new != conf:
            self._adm_msg.config(text="❌  Passwords do not match.", fg=DANGER)
            return
        db.change_password(self._admin_username, new)
        self._adm_msg.config(text="✅  Password changed successfully!", fg=SUCCESS)
        for attr in ("_adm_curr","_adm_new","_adm_conf"):
            getattr(self, attr).set("")

    def _add_subject(self):
        name = self._subj_name.get().strip()
        code = self._subj_code.get().strip().upper()
        if not name or not code:
            messagebox.showwarning("Missing", "Enter both subject name and code.")
            return
        try:
            db.add_subject(name, code)
            self._subj_name.set("")
            self._subj_code.set("")
            self._refresh_subjects()
        except ValueError as e:
            messagebox.showerror("Duplicate", str(e))

    def _delete_subject(self):
        sel = self._subj_tree.selection()
        if not sel:
            messagebox.showwarning("Select", "Select a subject to delete.")
            return
        sid  = int(self._subj_tree.item(sel[0])["values"][0])
        name = self._subj_tree.item(sel[0])["values"][1]
        if not messagebox.askyesno("Confirm", f"Delete subject '{name}'?"):
            return
        db.delete_subject(sid)
        self._refresh_subjects()

    def _refresh_subjects(self):
        for item in self._subj_tree.get_children():
            self._subj_tree.delete(item)
        for s in db.get_all_subjects():
            self._subj_tree.insert("", "end", iid=str(s[0]),
                                    values=(s[0], s[1], s[2]))
