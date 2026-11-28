"""SQLite connection + forward-only migrations (app/migrations/NNN_*.sql)."""
import os
import sqlite3
from pathlib import Path

MIGRATIONS = Path(__file__).parent / "migrations"


def db_path() -> str:
    return os.getenv("MAIL_DB", str(Path(__file__).resolve().parents[1] / "data" / "mail.db"))


def connect(path: str | None = None) -> sqlite3.Connection:
    path = path or db_path()
    if path != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path, check_same_thread=False, isolation_level=None)  # autocommit; explicit BEGIN for txns
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    if path != ":memory:":
        con.execute("PRAGMA journal_mode = WAL")
    migrate(con)
    return con


def migrate(con: sqlite3.Connection) -> None:
    con.execute("CREATE TABLE IF NOT EXISTS schema_version (version INTEGER PRIMARY KEY, applied_at TEXT)")
    done = {r[0] for r in con.execute("SELECT version FROM schema_version")}
    for f in sorted(MIGRATIONS.glob("*.sql")):
        v = int(f.name.split("_", 1)[0])
        if v in done:
            continue
        con.execute("BEGIN")
        try:
            # executescript() would commit mid-way, so run statement by statement inside one transaction
            for stmt in _split(f.read_text(encoding="utf-8")):
                con.execute(stmt)
            con.execute("INSERT INTO schema_version VALUES (?, strftime('%Y-%m-%dT%H:%M:%SZ','now'))", (v,))
            con.execute("COMMIT")
        except Exception:
            con.execute("ROLLBACK")
            raise


def _split(sql: str):
    """Split a migration into statements (no triggers with inner ';' in our migrations)."""
    buf = ""
    for line in sql.splitlines():
        line = line.split("--", 1)[0]          # migrations never put '--' inside a string literal
        buf += line + "\n"
        if sqlite3.complete_statement(buf):
            if buf.strip().strip(";").strip():
                yield buf
            buf = ""
    if buf.strip():
        raise ValueError("Incomplete SQL statement at end of migration")


class Tx:
    """with Tx(con): ...  — BEGIN IMMEDIATE / COMMIT / ROLLBACK."""

    def __init__(self, con):
        self.con = con

    def __enter__(self):
        self.con.execute("BEGIN IMMEDIATE")
        return self.con

    def __exit__(self, exc_type, *_):
        self.con.execute("ROLLBACK" if exc_type else "COMMIT")
        return False
