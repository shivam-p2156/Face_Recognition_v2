"""
database.py — SQLite handler for users, attendance, subjects, and admin.
"""

import sqlite3
import os
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "attendance.db")


def get_connection():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Create all tables on first run."""
    conn = get_connection()
    c = conn.cursor()

    c.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            name          TEXT    NOT NULL,
            roll_no       TEXT    UNIQUE NOT NULL,
            branch        TEXT    DEFAULT 'CSE',
            semester      TEXT    DEFAULT '1',
            email         TEXT    DEFAULT '',
            registered_at TEXT    NOT NULL
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS subjects (
            id   INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            code TEXT UNIQUE NOT NULL
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS attendance (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id    INTEGER NOT NULL,
            name       TEXT    NOT NULL,
            roll_no    TEXT    NOT NULL,
            subject_id INTEGER DEFAULT 1,
            date       TEXT    NOT NULL,
            time       TEXT    NOT NULL,
            status     TEXT    DEFAULT 'Present',
            FOREIGN KEY (user_id)    REFERENCES users(id),
            FOREIGN KEY (subject_id) REFERENCES subjects(id)
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS admin (
            id       INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
    """)

    # Default admin
    c.execute("INSERT OR IGNORE INTO admin (username, password) VALUES (?, ?)",
              ("admin", "admin123"))

    # Default subjects
    default_subjects = [
        ("Mathematics",       "MATH101"),
        ("Data Structures",   "DS102"),
        ("Operating Systems", "OS103"),
        ("Computer Networks", "CN104"),
        ("DBMS",              "DB105"),
    ]
    for name, code in default_subjects:
        c.execute("INSERT OR IGNORE INTO subjects (name, code) VALUES (?, ?)", (name, code))

    conn.commit()
    conn.close()


# ── Admin ──────────────────────────────────────────────────────────────────────

def verify_admin(username: str, password: str) -> bool:
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT id FROM admin WHERE username=? AND password=?", (username, password))
    row = c.fetchone()
    conn.close()
    return row is not None

def change_password(username: str, new_password: str):
    conn = get_connection()
    c = conn.cursor()
    c.execute("UPDATE admin SET password=? WHERE username=?", (new_password, username))
    conn.commit()
    conn.close()


# ── Subjects ───────────────────────────────────────────────────────────────────

def get_all_subjects():
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT id, name, code FROM subjects ORDER BY name")
    rows = c.fetchall()
    conn.close()
    return [(r["id"], r["name"], r["code"]) for r in rows]

def add_subject(name: str, code: str):
    conn = get_connection()
    c = conn.cursor()
    try:
        c.execute("INSERT INTO subjects (name, code) VALUES (?, ?)", (name, code))
        conn.commit()
    except sqlite3.IntegrityError:
        raise ValueError(f"Subject '{name}' or code '{code}' already exists.")
    finally:
        conn.close()

def delete_subject(subject_id: int):
    conn = get_connection()
    c = conn.cursor()
    c.execute("DELETE FROM subjects WHERE id=?", (subject_id,))
    conn.commit()
    conn.close()


# ── Users ──────────────────────────────────────────────────────────────────────

def register_user(name: str, roll_no: str, branch: str = "CSE",
                  semester: str = "1", email: str = "") -> int:
    conn = get_connection()
    c = conn.cursor()
    try:
        c.execute(
            "INSERT INTO users (name, roll_no, branch, semester, email, registered_at) VALUES (?,?,?,?,?,?)",
            (name, roll_no, branch, semester, email,
             datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
        )
        conn.commit()
        return c.lastrowid
    except sqlite3.IntegrityError:
        raise ValueError(f"Roll number '{roll_no}' is already registered.")
    finally:
        conn.close()


def get_all_users():
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT id, name, roll_no, branch, semester, email, registered_at FROM users ORDER BY id")
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_user_by_id(uid: int):
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM users WHERE id=?", (uid,))
    row = c.fetchone()
    conn.close()
    return dict(row) if row else None


def delete_user(user_id: int):
    conn = get_connection()
    c = conn.cursor()
    c.execute("DELETE FROM attendance WHERE user_id=?", (user_id,))
    c.execute("DELETE FROM users WHERE id=?", (user_id,))
    conn.commit()
    conn.close()


# ── Attendance ─────────────────────────────────────────────────────────────────

def mark_attendance(user_id: int, name: str, roll_no: str, subject_id: int = 1) -> bool:
    today = datetime.now().strftime("%Y-%m-%d")
    now   = datetime.now().strftime("%H:%M:%S")
    conn  = get_connection()
    c     = conn.cursor()
    c.execute(
        "SELECT id FROM attendance WHERE user_id=? AND date=? AND subject_id=?",
        (user_id, today, subject_id),
    )
    if c.fetchone():
        conn.close()
        return False
    c.execute(
        "INSERT INTO attendance (user_id, name, roll_no, subject_id, date, time, status) VALUES (?,?,?,?,?,?,?)",
        (user_id, name, roll_no, subject_id, today, now, "Present"),
    )
    conn.commit()
    conn.close()
    return True


def get_attendance(date_filter=None, subject_id=None):
    conn = get_connection()
    c    = conn.cursor()
    q    = """SELECT a.name, a.roll_no, s.name as subject, a.date, a.time, a.status
              FROM attendance a
              LEFT JOIN subjects s ON a.subject_id = s.id
              WHERE 1=1"""
    params = []
    if date_filter:
        q += " AND a.date=?"; params.append(date_filter)
    if subject_id:
        q += " AND a.subject_id=?"; params.append(subject_id)
    q += " ORDER BY a.date DESC, a.time DESC"
    c.execute(q, params)
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_student_report(user_id: int):
    """Per-subject attendance count for one student."""
    conn = get_connection()
    c    = conn.cursor()
    c.execute("""
        SELECT s.name as subject, s.code,
               COUNT(a.id) as present,
               (SELECT COUNT(DISTINCT date) FROM attendance WHERE subject_id=s.id) as total_classes
        FROM subjects s
        LEFT JOIN attendance a ON a.subject_id=s.id AND a.user_id=?
        GROUP BY s.id
        ORDER BY s.name
    """, (user_id,))
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_monthly_report(year: int, month: int):
    """Attendance count per student for a given month."""
    conn   = get_connection()
    c      = conn.cursor()
    prefix = f"{year}-{month:02d}"
    c.execute("""
        SELECT u.name, u.roll_no, u.branch, u.semester,
               COUNT(a.id) as present
        FROM users u
        LEFT JOIN attendance a ON a.user_id=u.id AND a.date LIKE ?
        GROUP BY u.id
        ORDER BY u.roll_no
    """, (f"{prefix}%",))
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_attendance_summary():
    conn = get_connection()
    c    = conn.cursor()
    c.execute("""
        SELECT u.name, u.roll_no, u.branch, u.semester, COUNT(a.id) as total
        FROM users u
        LEFT JOIN attendance a ON u.id=a.user_id
        GROUP BY u.id ORDER BY u.name
    """)
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_daily_counts(last_n_days: int = 7):
    """Returns list of (date, count) for the last N days."""
    conn = get_connection()
    c    = conn.cursor()
    c.execute("""
        SELECT date, COUNT(DISTINCT user_id) as cnt
        FROM attendance
        GROUP BY date
        ORDER BY date DESC
        LIMIT ?
    """, (last_n_days,))
    rows = c.fetchall()
    conn.close()
    return [(r["date"], r["cnt"]) for r in reversed(rows)]


def get_subject_distribution():
    """Returns (subject_name, count) for pie chart."""
    conn = get_connection()
    c    = conn.cursor()
    c.execute("""
        SELECT s.name, COUNT(a.id) as cnt
        FROM subjects s
        LEFT JOIN attendance a ON a.subject_id=s.id
        GROUP BY s.id ORDER BY cnt DESC
    """)
    rows = c.fetchall()
    conn.close()
    return [(r["name"], r["cnt"]) for r in rows]


def get_top_students(limit: int = 5):
    conn = get_connection()
    c    = conn.cursor()
    c.execute("""
        SELECT u.name, u.roll_no, COUNT(a.id) as total
        FROM users u LEFT JOIN attendance a ON u.id=a.user_id
        GROUP BY u.id ORDER BY total DESC LIMIT ?
    """, (limit,))
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_low_attendance_students(threshold: int = 75):
    """Returns students whose attendance % is below threshold."""
    conn = get_connection()
    c    = conn.cursor()
    c.execute("SELECT COUNT(DISTINCT date) as total FROM attendance")
    total_row = c.fetchone()
    total_days = total_row["total"] if total_row and total_row["total"] else 1

    c.execute("""
        SELECT u.name, u.roll_no, u.email,
               COUNT(a.id) as present,
               ROUND(COUNT(a.id)*100.0/?, 1) as pct
        FROM users u
        LEFT JOIN attendance a ON u.id=a.user_id
        GROUP BY u.id
        HAVING pct < ? OR pct IS NULL
        ORDER BY pct ASC
    """, (total_days, threshold))
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_dashboard_stats():
    conn = get_connection()
    c    = conn.cursor()
    today = datetime.now().strftime("%Y-%m-%d")
    c.execute("SELECT COUNT(*) as n FROM users")
    total_students = c.fetchone()["n"]
    c.execute("SELECT COUNT(DISTINCT user_id) as n FROM attendance WHERE date=?", (today,))
    today_present = c.fetchone()["n"]
    c.execute("SELECT COUNT(*) as n FROM attendance")
    total_records = c.fetchone()["n"]
    c.execute("SELECT COUNT(*) as n FROM subjects")
    total_subjects = c.fetchone()["n"]
    conn.close()
    return {
        "total_students": total_students,
        "today_present":  today_present,
        "total_records":  total_records,
        "total_subjects": total_subjects,
    }
