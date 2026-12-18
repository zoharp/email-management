"""Search by meaning (D7, D8, D33): a local embedding model + sqlite-vec in the same mail.db.

- The model runs inside the app (fastembed / ONNX, CPU). No email text leaves the machine (or the Fly machine later).
- One vector per message: subject + sender + the start of the new text. Stored in the `message_vec` vec0 table,
  rowid = messages.id, with the Gmail message id beside it (sync re-inserts a changed thread's messages under new
  ids, so a vector whose Gmail id moved is re-attached instead of re-embedded).
- Indexing runs on a background thread after start and after every scan/update; only messages without a vector are
  embedded. Search embeds the query once (~20-50 ms).
- EMBED_MODEL=hash: a tiny deterministic word-hash embedder for tests (no download). SEMANTIC=off: keyword only.
"""
import hashlib
import math
import os
import re
import threading
import time
from pathlib import Path

MODEL = os.getenv("EMBED_MODEL", "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2").strip()
DIM = 384
TEXT_CHARS = 1200      # the model reads ~128 tokens; more text only costs time
BATCH = 64
CACHE = str(Path(__file__).resolve().parents[1] / "data" / "models")   # git-ignored; Docker sets EMBED_CACHE


def available(con) -> bool:
    return bool(getattr(con, "vec", False)) and os.getenv("SEMANTIC", "on").strip().lower() != "off"


def enabled(con, user_id) -> bool:
    """Settings switch (D8). Default on."""
    r = con.execute("SELECT value FROM settings WHERE user_id=? AND key='semantic_search'", (user_id,)).fetchone()
    return available(con) and (r is None or r[0] != "0")


def set_enabled(con, user_id, on: bool):
    con.execute("INSERT INTO settings(user_id,key,value) VALUES (?, 'semantic_search', ?) "
                "ON CONFLICT(user_id,key) DO UPDATE SET value=excluded.value", (user_id, "1" if on else "0"))


# ---------------- embedders ----------------
class HashEmbedder:
    """Tests only: words hashed into DIM buckets, L2-normalised. Same words -> close vectors."""
    name = "hash"

    def embed(self, texts, query=False):
        out = []
        for t in texts:
            v = [0.0] * DIM
            for w in re.findall(r"\w+", t.lower()):
                v[int(hashlib.md5(w.encode()).hexdigest(), 16) % DIM] += 1.0
            n = math.sqrt(sum(x * x for x in v)) or 1.0
            out.append([x / n for x in v])
        return out


class LocalEmbedder:
    """fastembed model, loaded on first use (download ~220 MB once into the fastembed cache)."""

    def __init__(self, name=MODEL):
        self.name, self._model, self._lock = name, None, threading.Lock()

    def _get(self):
        with self._lock:
            if self._model is None:
                from fastembed import TextEmbedding
                os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")   # Windows without symlinks: harmless
                cache = os.getenv("EMBED_CACHE") or CACHE
                try:
                    self._model = TextEmbedding(self.name, cache_dir=cache)
                except Exception as e:  # noqa: BLE001 — a cut-off download leaves a broken file: fetch it again, once
                    if not _broken_download(e):
                        raise
                    _clear_model(cache, self.name)
                    self._model = TextEmbedding(self.name, cache_dir=cache)
            return self._model

    def embed(self, texts, query=False):
        return [list(map(float, v)) for v in self._get().embed(list(texts), batch_size=BATCH)]


def _broken_download(e) -> bool:
    text = f"{type(e).__name__} {e}"
    return any(k in text for k in ("INVALID_PROTOBUF", "InvalidProtobuf", "NO_SUCHFILE", "corrupted", "Protobuf parsing"))


def _clear_model(cache, name):
    """Delete only this model's folder in the cache (fastembed keeps it as models--<org>--<name>...)."""
    import shutil
    stem = name.split("/")[-1].lower()
    root = Path(cache)
    for d in root.glob("models--*") if root.is_dir() else []:
        if stem in d.name.lower():
            shutil.rmtree(d, ignore_errors=True)


def make_embedder():
    return HashEmbedder() if MODEL == "hash" else LocalEmbedder()


# ---------------- storage ----------------
def ensure_table(con):
    con.execute(f"CREATE VIRTUAL TABLE IF NOT EXISTS message_vec USING vec0("
                f"embedding float[{DIM}] distance_metric=cosine, +gid TEXT)")
    con.execute("CREATE TABLE IF NOT EXISTS vec_meta (key TEXT PRIMARY KEY, value TEXT)")


def _model_check(con, name):
    """A different model means different vectors: start the index over."""
    r = con.execute("SELECT value FROM vec_meta WHERE key='model'").fetchone()
    if r and r[0] == name:
        return
    con.execute("BEGIN IMMEDIATE")
    try:
        con.execute("DELETE FROM message_vec")
        con.execute("INSERT INTO vec_meta VALUES ('model', ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (name,))
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise


def _ser(v):
    import sqlite_vec
    return sqlite_vec.serialize_float32(v)


def doc_text(subject, from_name, body):
    return f"{subject or ''}\n{from_name or ''}\n{(body or '')[:TEXT_CHARS]}".strip()


def counts(con, mailbox_id) -> dict:
    total = con.execute("SELECT COUNT(*) FROM messages WHERE mailbox_id=?", (mailbox_id,)).fetchone()[0]
    if not getattr(con, "vec", False):
        return {"total": total, "indexed": 0}
    ensure_table(con)
    done = con.execute("SELECT COUNT(*) FROM message_vec v JOIN messages m ON m.id=v.rowid AND m.gmail_message_id=v.gid "
                       "WHERE m.mailbox_id=?", (mailbox_id,)).fetchone()[0]
    return {"total": total, "indexed": done}


def index_pending(con, embedder, mailbox_id, progress=None, stop=None) -> int:
    """Give every message of the mailbox a vector. Returns how many were embedded (re-attached ones not counted)."""
    ensure_table(con)
    _model_check(con, embedder.name)
    have = {rid: gid for rid, gid in con.execute("SELECT rowid, gid FROM message_vec")}
    msgs = con.execute("SELECT id, gmail_message_id FROM messages WHERE mailbox_id=? ORDER BY internal_ms DESC",
                       (mailbox_id,)).fetchall()
    live = {r[0]: r[1] for r in msgs}
    stale = [rid for rid, gid in have.items() if live.get(rid) != gid]
    by_gid = {have[rid]: rid for rid in stale}
    todo = [(mid, gid) for mid, gid in live.items() if have.get(mid) != gid]
    # 1) re-attach vectors whose message only got a new row id (thread re-synced), drop the rest
    if stale or todo:
        con.execute("BEGIN IMMEDIATE")
        try:
            moves = [(mid, by_gid[gid]) for mid, gid in todo if gid in by_gid]
            for mid, old in moves:
                emb = con.execute("SELECT embedding FROM message_vec WHERE rowid=?", (old,)).fetchone()[0]
                con.execute("DELETE FROM message_vec WHERE rowid=?", (mid,))
                con.execute("INSERT INTO message_vec(rowid, embedding, gid) VALUES (?,?,?)", (mid, emb, live[mid]))
            moved = {m for m, _ in moves}
            for rid in stale:
                if rid not in moved:
                    con.execute("DELETE FROM message_vec WHERE rowid=?", (rid,))
            con.execute("COMMIT")
        except Exception:
            con.execute("ROLLBACK")
            raise
        todo = [t for t in todo if t[0] not in moved]
    # 2) embed the rest, newest first, in batches
    done = 0
    for i in range(0, len(todo), BATCH):
        if stop and stop.is_set():
            break
        ids = [t[0] for t in todo[i:i + BATCH]]
        q = ",".join("?" * len(ids))
        rows = con.execute(f"SELECT id, gmail_message_id, subject, from_name, body_text, snippet FROM messages WHERE id IN ({q})",
                           ids).fetchall()
        vecs = embedder.embed([doc_text(r[2], r[3], r[4] or r[5]) for r in rows])
        con.execute("BEGIN IMMEDIATE")
        try:
            for r, v in zip(rows, vecs):
                con.execute("DELETE FROM message_vec WHERE rowid=?", (r[0],))
                con.execute("INSERT INTO message_vec(rowid, embedding, gid) VALUES (?,?,?)", (r[0], _ser(v), r[1]))
            con.execute("COMMIT")
        except Exception:
            con.execute("ROLLBACK")
            raise
        done += len(rows)
        if progress:
            progress(done, len(todo))
    return done


def nearest(con, embedder, mailbox_id, query, k=60):
    """[(message_id, distance)] closest first. Cosine distance: 0 = same meaning, 1 = unrelated."""
    ensure_table(con)
    v = embedder.embed([query], query=True)[0]
    rows = con.execute("SELECT v.rowid, v.distance FROM message_vec v WHERE v.embedding MATCH ? AND k = ?",
                       (_ser(v), k)).fetchall()
    if not rows:
        return []
    ids = [r[0] for r in rows]
    ok = {r[0] for r in con.execute(f"SELECT id FROM messages WHERE mailbox_id=? AND id IN ({','.join('?' * len(ids))})",
                                    [mailbox_id, *ids])}
    return [(r[0], r[1]) for r in rows if r[0] in ok]


def nearest_in(con, embedder, ids, query, k=60):
    """Like nearest(), but only among these message ids (a customer's mail, a date range): exact distances, so a
    filter never hides a close match the way "nearest 200 of everything, then filter" did (R238)."""
    ensure_table(con)
    if not ids:
        return []
    v = _ser(embedder.embed([query], query=True)[0])
    out = []
    ids = list(ids)
    for i in range(0, len(ids), 5000):
        part = ids[i:i + 5000]
        out += con.execute(f"SELECT rowid, vec_distance_cosine(embedding, ?) FROM message_vec "
                           f"WHERE rowid IN ({','.join('?' * len(part))})", [v, *part]).fetchall()
    out.sort(key=lambda r: r[1])
    return [(r[0], r[1]) for r in out[:k]]


# ---------------- background indexer ----------------
class Indexer:
    """One indexing run at a time on its own thread. make_con() -> connection (closed after unless own_con=False)."""

    def __init__(self, make_con, embedder, mailbox_id, own_con=True):
        self.make_con, self.embedder, self.mailbox_id, self.own_con = make_con, embedder, mailbox_id, own_con
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self.state = {"running": False, "done": 0, "todo": 0, "error": None, "finished_at": None}

    def start(self, wait=False) -> bool:
        if not self._lock.acquire(blocking=False):
            self.state["again"] = True          # new mail arrived mid-run: run once more afterwards
            return False
        self.state.update(running=True, done=0, todo=0, error=None, again=False)
        t = threading.Thread(target=self._run, name="mail-embed", daemon=True)
        t.start()
        if wait:
            t.join()
        return True

    def _prog(self, done, todo):
        self.state.update(done=done, todo=todo)

    def _run(self):
        con = None
        try:
            con = self.make_con()
            while True:
                index_pending(con, self.embedder, self.mailbox_id, self._prog, self._stop)
                if not self.state.pop("again", False):
                    break
                self.state["again"] = False
        except Exception as e:  # noqa: BLE001 — shown in Settings; keyword search keeps working
            self.state["error"] = f"{type(e).__name__}: {str(e)[:160]}"
        finally:
            if con is not None and self.own_con:
                try:
                    con.close()
                except Exception:  # noqa: BLE001
                    pass
            self.state.update(running=False, finished_at=time.time())
            self._lock.release()
