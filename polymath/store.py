"""Optional database storage for learners.

- DATABASE_URL (for example a free Supabase Postgres database) keeps progress for signed-in users on a
  hosted app. On Streamlit Community Cloud, put it at the top level of the app's secrets.
- POLYMATH_DB_PATH keeps progress in a local SQLite file when running on your own computer.
- With neither, progress lives in the browser session and can be downloaded as JSON.

Rows are keyed by learner id: the Google account email when signed in, otherwise the learner's name.
API keys that signed-in users choose to save live in a separate table, api_keys, already encrypted
(see vault.py), so they never appear in a learner's progress or in a downloaded progress file.
"""

import json
import logging
import os
import re
from datetime import datetime, timezone

log = logging.getLogger("polymath.store")

_engine = None
_engine_url = None


def db_url():
    url = os.environ.get("DATABASE_URL", "").strip()
    if url:
        # Name the driver we install (psycopg2): SQLAlchemy 2.1 otherwise defaults to psycopg 3.
        for prefix in ("postgres://", "postgresql://"):
            if url.startswith(prefix):
                return "postgresql+psycopg2://" + url[len(prefix):]
        return url
    path = os.environ.get("POLYMATH_DB_PATH", "").strip()
    if path:
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        return f"sqlite:///{path}"
    return None


def enabled():
    return db_url() is not None


def is_shared():
    """True when the database is a hosted one shared by every visitor."""
    return bool(os.environ.get("DATABASE_URL", "").strip())


def _eng():
    global _engine, _engine_url
    from sqlalchemy import create_engine, text
    url = db_url()
    if url is None:
        return None
    if _engine is None or _engine_url != url:
        _engine = create_engine(url, pool_pre_ping=True)
        _engine_url = url
        with _engine.begin() as c:
            c.execute(text("CREATE TABLE IF NOT EXISTS learner_state (id VARCHAR(320) PRIMARY KEY, "
                           "name VARCHAR(200) NOT NULL, state TEXT NOT NULL, updated_at VARCHAR(40) NOT NULL)"))
            c.execute(text("CREATE TABLE IF NOT EXISTS api_keys (id VARCHAR(320) PRIMARY KEY, "
                           "token TEXT NOT NULL, updated_at VARCHAR(40) NOT NULL)"))
    return _engine


def save(state: dict, learner_id: str | None = None) -> bool:
    from sqlalchemy import text
    eng = _eng()
    if eng is None:
        return False
    lid = learner_id or state["name"]
    row = {"id": lid, "name": state["name"], "state": json.dumps(state),
           "t": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    with eng.begin() as c:
        n = c.execute(text("UPDATE learner_state SET name=:name, state=:state, updated_at=:t WHERE id=:id"), row).rowcount
        if not n:
            c.execute(text("INSERT INTO learner_state (id, name, state, updated_at) VALUES (:id, :name, :state, :t)"), row)
    return True


def load(learner_id: str):
    from sqlalchemy import text
    eng = _eng()
    if eng is None:
        return None
    with eng.begin() as c:
        row = c.execute(text("SELECT state FROM learner_state WHERE id=:id"), {"id": learner_id}).fetchone()
    return json.loads(row[0]) if row else None


def ids() -> list:
    """Saved learner ids, newest first. Only shown in the app for a local, single-user database."""
    from sqlalchemy import text
    eng = _eng()
    if eng is None:
        return []
    with eng.begin() as c:
        return [r[0] for r in c.execute(text("SELECT id FROM learner_state ORDER BY updated_at DESC"))]


def save_key(account: str, token: str) -> bool:
    """Store an already-encrypted key record for an account, replacing any earlier one."""
    from sqlalchemy import text
    eng = _eng()
    if eng is None:
        return False
    row = {"id": account, "token": token, "t": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    with eng.begin() as c:
        if not c.execute(text("UPDATE api_keys SET token=:token, updated_at=:t WHERE id=:id"), row).rowcount:
            c.execute(text("INSERT INTO api_keys (id, token, updated_at) VALUES (:id, :token, :t)"), row)
    return True


def load_key(account: str):
    from sqlalchemy import text
    eng = _eng()
    if eng is None:
        return None
    with eng.begin() as c:
        row = c.execute(text("SELECT token FROM api_keys WHERE id=:id"), {"id": account}).fetchone()
    return row[0] if row else None


def delete_key(account: str):
    from sqlalchemy import text
    eng = _eng()
    if eng is None:
        return
    with eng.begin() as c:
        c.execute(text("DELETE FROM api_keys WHERE id=:id"), {"id": account})


def delete_progress(account: str):
    """Remove an account's progress and everything in it (name, scores, lessons, answers, people researched),
    but keep its saved, encrypted API key."""
    from sqlalchemy import text
    eng = _eng()
    if eng is None:
        return
    with eng.begin() as c:
        c.execute(text("DELETE FROM learner_state WHERE id=:id"), {"id": account})


def delete_account(account: str):
    """Remove everything kept for an account: progress and any saved key."""
    from sqlalchemy import text
    eng = _eng()
    if eng is None:
        return
    with eng.begin() as c:
        c.execute(text("DELETE FROM api_keys WHERE id=:id"), {"id": account})
        c.execute(text("DELETE FROM learner_state WHERE id=:id"), {"id": account})


def describe_error(e: Exception) -> str:
    """A short, password-free reason a database call failed, for logs and the sidebar."""
    msg = " ".join(str(getattr(e, "orig", None) or e).split())
    msg = re.sub(r"://[^@\s]+@", "://***@", msg)       # never show credentials in a URL
    msg = re.sub(r"password=\S+", "password=***", msg)
    return f"{type(getattr(e, 'orig', None) or e).__name__}: {msg[:220]}"


def ping():
    """None if the database answers, otherwise a short reason. Also creates the tables on first use."""
    from sqlalchemy import text
    try:
        eng = _eng()
        if eng is None:
            return "No database is configured."
        with eng.begin() as c:
            c.execute(text("SELECT 1"))
        return None
    except Exception as e:  # noqa: BLE001 - reported to the owner, not raised
        global _engine, _engine_url
        _engine = _engine_url = None  # try again from scratch next time
        reason = describe_error(e)
        log.warning("Database unreachable: %s", reason)
        return reason
