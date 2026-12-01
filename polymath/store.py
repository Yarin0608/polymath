"""Optional SQLite storage for local runs.

Enabled only when POLYMATH_DB_PATH is set. On a shared host (such as Streamlit
Community Cloud) leave it unset: each visitor's progress then stays in their own
browser session, and they can export and import it as a JSON file.
"""

import json
import os
import sqlite3
from datetime import datetime, timezone


def db_path():
    return os.environ.get("POLYMATH_DB_PATH") or None


def _conn(path):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    c = sqlite3.connect(path)
    c.execute("CREATE TABLE IF NOT EXISTS learners (name TEXT PRIMARY KEY, state TEXT NOT NULL, updated_at TEXT NOT NULL)")
    return c


def save(state: dict, path=None):
    path = path or db_path()
    if not path:
        return False
    with _conn(path) as c:
        c.execute("INSERT INTO learners(name, state, updated_at) VALUES (?, ?, ?) "
                  "ON CONFLICT(name) DO UPDATE SET state=excluded.state, updated_at=excluded.updated_at",
                  (state["name"], json.dumps(state), datetime.now(timezone.utc).isoformat(timespec="seconds")))
    return True


def load(name: str, path=None):
    path = path or db_path()
    if not path:
        return None
    with _conn(path) as c:
        row = c.execute("SELECT state FROM learners WHERE name = ?", (name,)).fetchone()
    return json.loads(row[0]) if row else None


def names(path=None):
    path = path or db_path()
    if not path:
        return []
    with _conn(path) as c:
        return [r[0] for r in c.execute("SELECT name FROM learners ORDER BY updated_at DESC")]
