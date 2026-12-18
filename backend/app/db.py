"""SQLite connection + forward-only migrations (app/migrations/NNN_*.sql)."""
import os
import sqlite3
from pathlib import Path

MIGRATIONS = Path(__file__).parent / "migrations"


def db_path() -> str:
    return os.getenv("MAIL_DB", str(Path(__file__).resolve().parents[1] / "data" / "mail.db"))


class Conn(sqlite3.Connection):
    """sqlite3 connection that can carry flags (`vec`: sqlite-vec loaded, search by meaning possible)."""
    vec = False


def _load_vec(con) -> bool:
    try:
        import sqlite_vec
        con.enable_load_extension(True)
        sqlite_vec.load(con)
        con.enable_load_extension(False)
        return True
    except Exception:  # noqa: BLE001 — no extension: keyword search only
        return False


def connect(path: str | None = None) -> sqlite3.Connection:
    path = path or db_path()
    if path != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path, check_same_thread=False, isolation_level=None, factory=Conn,
                          cached_statements=0)  # autocommit; explicit BEGIN
    con.vec = _load_vec(con)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.execute("PRAGMA busy_timeout = 15000")   # the background refresh writes while the app reads/writes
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


class ThreadCon:
    """One connection per thread behind one object (R109). The API's worker threads used to share one sqlite3
    connection: under parallel requests (app start, a running scan) a query on one thread could see another's
    half-read cursor or transaction → random 500s on Review / Home. Each thread now opens its own on first use
    (WAL + busy_timeout let them work side by side). The object itself is shared, so `id(con)` keys stay stable."""

    def __init__(self, path: str):
        import threading
        self._path = path
        self._local = threading.local()
        self._get()                     # open (and migrate) once now, on the starting thread

    def _get(self):
        c = getattr(self._local, "con", None)
        if c is None:
            c = self._local.con = connect(self._path)
        return c

    def __getattr__(self, name):
        return getattr(self._get(), name)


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
