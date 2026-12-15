import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from config import DB_FILE

_SCHEMA = """
CREATE TABLE IF NOT EXISTS vault (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    payload BLOB NOT NULL,
    updated_at TEXT NOT NULL
);
"""

_INITIALIZED: set[Path] = set()
_INIT_LOCK = threading.Lock()


def _connect(db_path: Path) -> sqlite3.Connection:
    """يفتح اتصالاً بقاعدة البيانات وينشئ الجدول عند أول استخدام."""
    path = Path(db_path).resolve()
    path.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(path, timeout=10)
    conn.execute("PRAGMA busy_timeout = 10000")

    with _INIT_LOCK:
        if path not in _INITIALIZED:
            with conn:
                conn.execute(_SCHEMA)
            _INITIALIZED.add(path)

    return conn


def read_vault_payload(db_path: Path = DB_FILE) -> bytes | None:
    """يعيد الحمولة المشفرة المخزنة في SQLite أو None إذا كانت الخزنة فارغة."""
    conn = _connect(db_path)
    try:
        row = conn.execute("SELECT payload FROM vault WHERE id = 1").fetchone()
        return bytes(row[0]) if row is not None else None
    finally:
        conn.close()


def write_vault_payload(payload: bytes, db_path: Path = DB_FILE) -> None:
    """يكتب الحمولة المشفرة في صف واحد داخل SQLite باستخدام Upsert."""
    conn = _connect(db_path)
    try:
        with conn:
            conn.execute(
                """
                INSERT INTO vault (id, payload, updated_at)
                VALUES (1, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    payload = excluded.payload,
                    updated_at = excluded.updated_at
                """,
                (
                    sqlite3.Binary(payload),
                    datetime.now(timezone.utc).isoformat(timespec="seconds"),
                ),
            )
    finally:
        conn.close()
