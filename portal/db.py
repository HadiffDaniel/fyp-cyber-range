"""SQLite storage: users, groups, evaluations and the audit log."""
import json
import os
import sqlite3
import time

BASE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("PORTAL_DB", os.path.join(BASE, "instance", "portal.db"))
NUM_GROUPS = int(os.environ.get("PORTAL_GROUPS", "5"))

SCHEMA = """
CREATE TABLE IF NOT EXISTS groups (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    vm_password TEXT,
    deployed_by TEXT,
    deployed_at TEXT
);
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    full_name TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('student', 'lecturer')),
    group_id INTEGER REFERENCES groups(id)
);
CREATE TABLE IF NOT EXISTS evaluations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    group_id INTEGER NOT NULL REFERENCES groups(id),
    scenario TEXT NOT NULL,
    checklist TEXT NOT NULL,
    verdict TEXT NOT NULL,
    comments TEXT,
    evaluator TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS audit (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    username TEXT,
    action TEXT NOT NULL,
    detail TEXT,
    ip TEXT
);
"""


def now():
    return time.strftime("%Y-%m-%d %H:%M:%S")


def connect():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    with connect() as conn:
        conn.executescript(SCHEMA)
        for gid in range(1, NUM_GROUPS + 1):
            conn.execute("INSERT OR IGNORE INTO groups (id, name) VALUES (?, ?)",
                         (gid, f"Group {gid}"))


def audit(conn, username, action, detail="", ip=""):
    conn.execute("INSERT INTO audit (ts, username, action, detail, ip) VALUES (?,?,?,?,?)",
                 (now(), username, action, detail, ip))


def latest_evaluation(conn, group_id):
    row = conn.execute("SELECT * FROM evaluations WHERE group_id = ? ORDER BY id DESC LIMIT 1",
                       (group_id,)).fetchone()
    if not row:
        return None
    ev = dict(row)
    ev["checklist"] = json.loads(ev["checklist"])
    return ev
