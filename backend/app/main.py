"""Orcanos Mail API (FastAPI). Run: uvicorn app.main:app --port 8040   (see run_dev.bat)

GMAIL_MODE=fake (default): synthetic mailbox in data/fake.db, rebuilt at every start.
GMAIL_MODE=live: data/mail.db built by scan.bat (read-only). Requires APP_ACCESS_KEY.
"""
import datetime as dt
import hmac
import json
import os
import re
import time
from collections import defaultdict
from pathlib import Path
from zoneinfo import ZoneInfo

from fastapi import Body, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import actions, analysis, playbook, review, topics
from .db import connect
from .gmail.base import WritesNotAllowed

VERSION = "0.1.0"
ROOT = Path(__file__).resolve().parents[2]
MODE = os.getenv("GMAIL_MODE", "fake").strip().lower()   # cmd `set X=y && ...` keeps a trailing space
ACCESS_KEY = os.getenv("APP_ACCESS_KEY", "")
TZ = os.getenv("MAIL_TZ", "America/New_York")


class State:
    con = None
    adapter = None
    user_id = mailbox_id = None
    my_emails: list[str] = []
    internal_domains: set[str] = set()
    today: dt.date | None = None
    live_writes_allowed = False     # runtime only: off after every restart (D12)
    insights_cache: dict = {}


S = State()


def boot():
    if MODE == "fake":
        from . import fixtures
        from .sync import ensure_mailbox, ensure_user, run_sync, seed_orgs
        path = str(ROOT / "backend" / "data" / "fake.db")
        for suffix in ("", "-wal", "-shm"):
            Path(path + suffix).unlink(missing_ok=True)
        S.con = connect(path)
        S.adapter = fixtures.build()
        S.user_id = ensure_user(S.con, fixtures.ME, "Zohar Peretz (demo)")
        S.mailbox_id = ensure_mailbox(S.con, S.user_id, fixtures.ME, "fake", TZ)
        seed_orgs(S.con, S.user_id, fixtures.ORG_SEED)
        playbook.seed(S.con, S.user_id)
        S.con.execute("INSERT OR IGNORE INTO sender_rules(user_id,match_type,pattern,treatment,note) VALUES "
                      "(?, 'domain', 'cloudbill.test', 'handled', 'Payment confirmations')", (S.user_id,))
        S.my_emails = [fixtures.ME]
        run_sync(S.con, S.adapter, S.mailbox_id, S.user_id, S.my_emails, "after:2026/01/01 -in:spam -in:trash")
        S.today = fixtures.TODAY
    elif MODE == "live":
        if not ACCESS_KEY:
            raise RuntimeError("GMAIL_MODE=live needs APP_ACCESS_KEY (your mail is on this server).")
        from .gmail.live import LiveGmailReadOnly, load_credentials
        S.con = connect(os.getenv("MAIL_DB") or str(ROOT / "backend" / "data" / "mail.db"))
        mb = S.con.execute("SELECT * FROM mailboxes WHERE mode='live' ORDER BY id LIMIT 1").fetchone()
        if not mb:
            raise RuntimeError("No scanned mailbox yet. Run scan.bat first.")
        S.user_id, S.mailbox_id = mb["user_id"], mb["id"]
        S.my_emails = [mb["email"]] + [e for e in os.getenv("MY_EMAILS", "").split(",") if e]
        try:
            S.adapter = LiveGmailReadOnly(load_credentials(interactive=False))
        except RuntimeError:
            S.adapter = None   # DB still browsable; previews need Gmail
        playbook.seed(S.con, S.user_id)
    else:
        raise RuntimeError(f"Unknown GMAIL_MODE {MODE}")
    S.internal_domains = {e.rsplit("@", 1)[-1] for e in S.my_emails}


app = FastAPI(title="Orcanos Mail", version=VERSION)


@app.on_event("startup")
def _startup():
    boot()


def today() -> dt.date:
    return S.today or dt.datetime.now(ZoneInfo(TZ)).date()


def now_ms() -> int:
    if S.today:
        return int(dt.datetime(S.today.year, S.today.month, S.today.day, 12, tzinfo=ZoneInfo(TZ)).timestamp() * 1000)
    return int(time.time() * 1000)


# ---------------- access ----------------
@app.middleware("http")
async def access(request: Request, call_next):
    p = request.url.path
    if ACCESS_KEY and p.startswith("/api/") and p not in ("/api/health", "/api/login"):
        given = request.cookies.get("om_key") or request.headers.get("x-access-key") or ""
        if not hmac.compare_digest(given, ACCESS_KEY):
            return JSONResponse({"detail": "Sign in required"}, status_code=401)
    return await call_next(request)


@app.get("/api/health")
def health():
    return {"ok": True, "version": VERSION, "mode": MODE}


@app.post("/api/login")
def login(body: dict = Body(...)):
    if ACCESS_KEY and not hmac.compare_digest(body.get("key", ""), ACCESS_KEY):
        raise HTTPException(401, "Wrong key")
    r = JSONResponse({"ok": True})
    if ACCESS_KEY:
        r.set_cookie("om_key", ACCESS_KEY, httponly=True, samesite="strict", max_age=30 * 86400)
    return r


@app.get("/api/status")
def status():
    mb = dict(S.con.execute("SELECT email, mode, timezone, last_sync_at, sync_status, handled_label_id FROM mailboxes WHERE id=?",
                            (S.mailbox_id,)).fetchone())
    c = S.con.execute("SELECT COUNT(*), SUM(excluded IS NULL) FROM threads WHERE mailbox_id=?", (S.mailbox_id,)).fetchone()
    return {**mb, "version": VERSION, "today": today().isoformat(), "threads": c[0], "kept_threads": c[1] or 0,
            "gmail_connected": S.adapter is not None, "gmail_can_write": bool(S.adapter and S.adapter.can_write),
            "live_writes_allowed": S.live_writes_allowed, "access_key_required": bool(ACCESS_KEY),
            "sends_email": False}


# ---------------- review ----------------
@app.get("/api/review")
def get_review(date: str | None = None, start: str | None = None, end: str | None = None, scope: str = "today"):
    if scope == "backlog":
        a, b = 0, 2 ** 62
    elif start and end:
        a = review.day_window(dt.date.fromisoformat(start), TZ)[0]
        b = review.day_window(dt.date.fromisoformat(end), TZ)[1]
        scope = "range"
    else:
        a, b = review.day_window(dt.date.fromisoformat(date) if date else today(), TZ)
    return review.run_review(S.con, S.user_id, S.mailbox_id, a, b, scope, S.internal_domains)


@app.get("/api/threads/{gid}")
def get_thread(gid: str):
    t = S.con.execute("SELECT t.*, o.name org, o.kind, o.id oid FROM threads t LEFT JOIN organizations o ON o.id=t.org_id "
                      "WHERE mailbox_id=? AND gmail_thread_id=?", (S.mailbox_id, gid)).fetchone()
    if not t:
        raise HTTPException(404)
    msgs = [dict(r) for r in S.con.execute(
        "SELECT m.gmail_message_id, m.internal_ms, m.direction, m.from_name, m.from_email, m.to_emails, m.cc_emails, "
        "m.subject, m.body_text, m.snippet, (SELECT group_concat(label_id) FROM message_labels l WHERE l.message_id=m.id) labels, "
        "p.importance, p.notes person_notes FROM messages m LEFT JOIN people p ON p.id=m.person_id "
        "WHERE m.thread_id=? AND m.direction!='draft' ORDER BY m.internal_ms", (t["id"],))]
    org = org_detail(t["oid"]) if t["oid"] else None
    tasks = [dict(r) for r in S.con.execute("SELECT * FROM tasks WHERE thread_id=? ORDER BY due_date", (t["id"],))]
    tone = S.con.execute("SELECT body_md FROM playbook_pages WHERE user_id=? AND key='tone'", (S.user_id,)).fetchone()
    return {"thread": dict(t), "messages": msgs, "org": org, "tasks": tasks, "tone": tone[0] if tone else ""}


@app.post("/api/actions/preview")
def post_preview(body: dict = Body(...)):
    if not S.adapter:
        raise HTTPException(409, "Gmail is not connected. Run scan.bat to sign in again.")
    items = body.get("items", [])
    if not items:
        raise HTTPException(400, "Nothing selected")
    return actions.preview(S.con, S.adapter, S.mailbox_id, items, actor=S.my_emails[0])


@app.post("/api/actions/execute")
def post_execute(body: dict = Body(...)):
    try:
        return actions.execute(S.con, S.adapter, int(body["batch_id"]), body.get("confirm_token"),
                               lambda: S.live_writes_allowed, S.user_id, S.my_emails)
    except WritesNotAllowed as e:
        raise HTTPException(403, str(e))


@app.get("/api/activity")
def activity():
    rows = S.con.execute(
        "SELECT b.id batch, b.status, b.approved_at, ai.action, ai.target_ids, ai.result, ai.result_detail, ai.finished_at, t.subject "
        "FROM action_items ai JOIN action_batches b ON b.id=ai.batch_id JOIN threads t ON t.id=ai.thread_id "
        "WHERE b.approved_at IS NOT NULL ORDER BY ai.id DESC LIMIT 300").fetchall()
    return [dict(r) for r in rows]


@app.post("/api/settings/live-writes")
def set_live_writes(body: dict = Body(...)):
    on = bool(body.get("enabled"))
    if on and body.get("confirm") != "ALLOW":
        raise HTTPException(400, "Type ALLOW to switch on live Gmail changes.")
    S.live_writes_allowed = on
    return {"live_writes_allowed": S.live_writes_allowed}


# ---------------- insights ----------------
@app.get("/api/insights")
def insights(year: int | None = None):
    y = year or today().year
    key = (y, S.con.execute("SELECT MAX(id) FROM messages").fetchone()[0], S.con.execute(
        "SELECT COUNT(*)||':'||COALESCE(MAX(id),0) FROM people WHERE importance='vip'").fetchone()[0])
    if key not in S.insights_cache:
        S.insights_cache = {key: analysis.analyze(S.con, S.mailbox_id, dt.date(y, 1, 1), dt.date(y + 1, 1, 1), now_ms(), TZ,
                                                  S.internal_domains)}
    out = dict(S.insights_cache[key])
    ex = S.con.execute("SELECT excluded, COUNT(*) FROM threads WHERE mailbox_id=? AND excluded IS NOT NULL GROUP BY excluded",
                       (S.mailbox_id,)).fetchall()
    out["excluded"] = {r[0]: r[1] for r in ex}
    out["noisiest_senders"] = [dict(r) for r in S.con.execute(
        "SELECT m.from_email sender, COUNT(DISTINCT t.id) threads, t.excluded reason FROM threads t JOIN messages m ON m.thread_id=t.id "
        "WHERE t.mailbox_id=? AND t.excluded IS NOT NULL AND m.direction='in' GROUP BY m.from_email ORDER BY threads DESC LIMIT 15",
        (S.mailbox_id,))]
    return out


# ---------------- CRM ----------------
@app.get("/api/orgs")
def orgs(kind: str | None = None, q: str | None = None):
    sql = ("SELECT o.*, COUNT(t.id) threads, MAX(t.latest_ms) last_ms, "
           "(SELECT subject FROM threads t2 WHERE t2.org_id=o.id AND t2.excluded IS NULL ORDER BY latest_ms DESC LIMIT 1) last_subject, "
           "(SELECT COUNT(*) FROM tasks k WHERE k.org_id=o.id AND k.status IN ('Open','Waiting')) open_tasks, "
           "(SELECT group_concat(domain) FROM org_domains d WHERE d.org_id=o.id) domains "
           "FROM organizations o LEFT JOIN threads t ON t.org_id=o.id AND t.excluded IS NULL WHERE o.user_id=? AND o.kind!='internal'")
    args = [S.user_id]
    if kind:
        sql += " AND o.kind=?"
        args.append(kind)
    if q:
        sql += " AND (o.name LIKE ? OR o.key LIKE ?)"
        args += [f"%{q}%"] * 2
    sql += " GROUP BY o.id HAVING threads>0 OR o.kind!='unknown' ORDER BY last_ms DESC NULLS LAST"
    return [dict(r) for r in S.con.execute(sql, args)]


def org_detail(oid):
    o = S.con.execute("SELECT * FROM organizations WHERE id=? AND user_id=?", (oid, S.user_id)).fetchone()
    if not o:
        raise HTTPException(404)
    people = [dict(r) for r in S.con.execute(
        "SELECT p.id, p.name, p.key email, p.role, p.importance, p.notes, MAX(m.internal_ms) last_ms, COUNT(m.id) messages "
        "FROM people p LEFT JOIN messages m ON m.person_id=p.id WHERE p.org_id=? GROUP BY p.id ORDER BY last_ms DESC", (oid,))]
    ths = S.con.execute("SELECT gmail_thread_id, subject, latest_ms, message_count FROM threads WHERE org_id=? AND excluded IS NULL "
                        "ORDER BY latest_ms DESC", (oid,)).fetchall()
    years = defaultdict(list)
    for r in ths:
        years[dt.datetime.fromtimestamp(r["latest_ms"] / 1000, ZoneInfo(TZ)).year].append(dict(r))
    tasks = [dict(r) for r in S.con.execute("SELECT * FROM tasks WHERE org_id=? ORDER BY status, due_date", (oid,))]
    return {**dict(o), "people": people, "tasks": tasks, "threads": len(ths),
            "years": [{"year": y, "count": len(v), "items": v[:25]} for y, v in sorted(years.items(), reverse=True)]}


@app.get("/api/orgs/{oid}")
def get_org(oid: int):
    return org_detail(oid)


@app.patch("/api/orgs/{oid}")
def patch_org(oid: int, body: dict = Body(...)):
    for f in ("name", "kind", "owner", "notes"):
        if f in body:
            S.con.execute(f"UPDATE organizations SET {f}=? WHERE id=? AND user_id=?", (body[f], oid, S.user_id))
    return org_detail(oid)


@app.get("/api/people")
def people(q: str | None = None, importance: str | None = None, limit: int = 200):
    sql = ("SELECT p.id, p.name, p.key email, p.role, p.importance, p.notes, o.name org, o.id org_id, o.kind, "
           "MAX(m.internal_ms) last_ms, COUNT(DISTINCT m.thread_id) threads, "
           "(SELECT MIN(confirmed) FROM person_emails pe WHERE pe.person_id=p.id) confirmed "
           "FROM people p LEFT JOIN organizations o ON o.id=p.org_id LEFT JOIN messages m ON m.person_id=p.id WHERE p.user_id=?")
    args = [S.user_id]
    if q:
        sql += " AND (p.name LIKE ? OR p.key LIKE ? OR o.name LIKE ?)"
        args += [f"%{q}%"] * 3
    if importance:
        sql += " AND p.importance=?"
        args.append(importance)
    sql += " GROUP BY p.id ORDER BY (p.importance='vip') DESC, last_ms DESC NULLS LAST LIMIT ?"
    args.append(limit)
    return [dict(r) for r in S.con.execute(sql, args)]


@app.patch("/api/people/{pid}")
def patch_person(pid: int, body: dict = Body(...)):
    if "importance" in body and body["importance"] not in ("vip", "normal", "low"):
        raise HTTPException(400, "importance must be vip, normal or low")
    for f in ("name", "role", "importance", "notes"):
        if f in body:
            S.con.execute(f"UPDATE people SET {f}=? WHERE id=? AND user_id=?", (body[f], pid, S.user_id))
    return dict(S.con.execute("SELECT id, name, key email, role, importance, notes FROM people WHERE id=?", (pid,)).fetchone())


# ---------------- tasks ----------------
@app.get("/api/tasks")
def tasks():
    return [dict(r) for r in S.con.execute(
        "SELECT k.*, o.name org, t.gmail_thread_id, t.subject thread_subject FROM tasks k LEFT JOIN organizations o ON o.id=k.org_id "
        "LEFT JOIN threads t ON t.id=k.thread_id WHERE k.user_id=? ORDER BY CASE status WHEN 'Open' THEN 0 WHEN 'Waiting' THEN 1 ELSE 2 END, "
        "priority, due_date", (S.user_id,))]


@app.post("/api/tasks")
def create_task(body: dict = Body(...)):
    """Tasks live in the DB only — no Gmail change."""
    tid = oid = None
    if body.get("gmail_thread_id"):
        r = S.con.execute("SELECT id, org_id FROM threads WHERE mailbox_id=? AND gmail_thread_id=?",
                          (S.mailbox_id, body["gmail_thread_id"])).fetchone()
        if r:
            tid, oid = r
    cur = S.con.execute("INSERT OR IGNORE INTO tasks(user_id,thread_id,source_message_id,org_id,title,next_action,priority,owner,due_date,"
                        "waiting_on,status,notes,dedup_key) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                        (S.user_id, tid, body.get("source_message_id"), body.get("org_id", oid), body["title"], body.get("next_action"),
                         body.get("priority", "P2"), body.get("owner"), body.get("due_date"), body.get("waiting_on"),
                         body.get("status", "Open"), body.get("notes"),
                         body.get("dedup_key") or f"manual:{body.get('gmail_thread_id')}:{body['title']}"))
    return {"id": cur.lastrowid, "created": cur.rowcount == 1}


@app.patch("/api/tasks/{kid}")
def patch_task(kid: int, body: dict = Body(...)):
    for f in ("title", "next_action", "priority", "owner", "due_date", "waiting_on", "status", "notes"):
        if f in body:
            S.con.execute(f"UPDATE tasks SET {f}=?, updated_at=strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE id=? AND user_id=?",
                          (body[f], kid, S.user_id))
    return dict(S.con.execute("SELECT * FROM tasks WHERE id=?", (kid,)).fetchone())


# ---------------- search ----------------
FILTERS = re.compile(r"\b(from|account|before|after):(\S+)")


@app.get("/api/search")
def search(q: str, mode: str = "smart", limit: int = 30):
    filt = dict(FILTERS.findall(q))
    words = [w for w in re.findall(r"[\w@.-]+", FILTERS.sub(" ", q)) if len(w) > 1]
    if not words and not filt:
        return {"results": [], "mode": mode}
    stop = {"what", "did", "we", "the", "a", "an", "about", "to", "of", "and", "is", "for", "on", "in", "with", "who", "how", "when"}
    terms = [w for w in words if w.lower() not in stop] or words
    if mode == "exact":
        fts = " ".join('"' + w.replace('"', "") + '"' for w in terms)
    else:  # smart: any term, prefix match, BM25-ranked; semantic (sqlite-vec) joins this in milestone 6
        fts = " OR ".join('"' + w.replace('"', "") + '"*' for w in terms)
    sql = ("SELECT m.gmail_message_id, t.gmail_thread_id, t.subject, m.from_name, m.internal_ms, o.name org, "
           "snippet(messages_fts, 1, '[', ']', ' … ', 18) snip, bm25(messages_fts) rank "
           "FROM messages_fts JOIN messages m ON m.id=messages_fts.rowid JOIN threads t ON t.id=m.thread_id "
           "LEFT JOIN organizations o ON o.id=t.org_id WHERE messages_fts MATCH ? AND m.mailbox_id=?")
    args = [fts, S.mailbox_id]
    if "from" in filt:
        sql += " AND (m.from_email LIKE ? OR m.from_name LIKE ?)"
        args += [f"%{filt['from']}%"] * 2
    if "account" in filt:
        sql += " AND o.name LIKE ?"
        args.append(f"%{filt['account']}%")
    for k, op in (("after", ">="), ("before", "<")):
        if k in filt:
            d = dt.date.fromisoformat(filt[k].replace("/", "-"))
            sql += f" AND m.internal_ms {op} ?"
            args.append(review.day_window(d, TZ)[0])
    sql += " ORDER BY rank LIMIT ?"
    args.append(limit * 3)
    seen, out = set(), []
    for r in S.con.execute(sql, args):
        if r["gmail_thread_id"] in seen:
            continue
        seen.add(r["gmail_thread_id"])
        out.append(dict(r))
        if len(out) >= limit:
            break
    return {"results": out, "mode": mode, "query": fts}


# ---------------- playbook ----------------
@app.get("/api/playbook")
def get_playbook():
    pages = [dict(r) for r in S.con.execute("SELECT * FROM playbook_pages WHERE user_id=? ORDER BY id", (S.user_id,))]
    rules = [dict(r) for r in S.con.execute("SELECT * FROM sender_rules WHERE user_id=? ORDER BY match_type, pattern", (S.user_id,))]
    vips = people(importance="vip")
    return {"pages": pages, "rules": rules, "vips": vips}


@app.put("/api/playbook/pages/{key}")
def put_page(key: str, body: dict = Body(...)):
    p = S.con.execute("SELECT id, version, body_md FROM playbook_pages WHERE user_id=? AND key=?", (S.user_id, key)).fetchone()
    if p:
        S.con.execute("INSERT INTO playbook_revisions(page_id,version,body_md) VALUES (?,?,?)", (p[0], p[1], p[2]))
        S.con.execute("UPDATE playbook_pages SET body_md=?, title=COALESCE(?,title), version=version+1, "
                      "updated_at=strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE id=?", (body.get("body_md", ""), body.get("title"), p[0]))
    else:
        S.con.execute("INSERT INTO playbook_pages(user_id,key,title,kind,body_md) VALUES (?,?,?,?,?)",
                      (S.user_id, key, body.get("title", key), body.get("kind", "general"), body.get("body_md", "")))
    return get_playbook()


@app.post("/api/playbook/rules")
def add_rule(body: dict = Body(...)):
    if body.get("match_type") not in ("email", "domain", "subject") or body.get("treatment") not in (
            "junk", "keep", "important", "handled", "trash") or not body.get("pattern", "").strip():
        raise HTTPException(400, "match_type, pattern and treatment are required")
    S.con.execute("INSERT OR REPLACE INTO sender_rules(user_id,match_type,pattern,treatment,note) VALUES (?,?,?,?,?)",
                  (S.user_id, body["match_type"], body["pattern"].strip().lower(), body["treatment"], body.get("note")))
    return get_playbook()


@app.patch("/api/playbook/rules/{rid}")
def patch_rule(rid: int, body: dict = Body(...)):
    for f in ("treatment", "note", "enabled", "pattern"):
        if f in body:
            S.con.execute(f"UPDATE sender_rules SET {f}=? WHERE id=? AND user_id=?", (body[f], rid, S.user_id))
    return get_playbook()


@app.delete("/api/playbook/rules/{rid}")
def delete_rule(rid: int):
    S.con.execute("DELETE FROM sender_rules WHERE id=? AND user_id=?", (rid, S.user_id))
    return get_playbook()


@app.get("/api/playbook/export")
def export_playbook():
    return playbook.export_markdown(S.con, S.user_id)


@app.post("/api/playbook/import-rules")
def import_rules(body: dict = Body(...)):
    """Preview by default; apply only with {"apply": true}. Imported text is data — it only adds sender rules."""
    try:
        rules = playbook.parse_sender_rules(body.get("md", ""))
    except ValueError as e:
        raise HTTPException(400, str(e))
    if body.get("apply"):
        for mt, pat, tr, note in rules:
            S.con.execute("INSERT OR REPLACE INTO sender_rules(user_id,match_type,pattern,treatment,note) VALUES (?,?,?,?,?)",
                          (S.user_id, mt, pat.lower(), tr, note))
    return {"rules": [dict(zip(("match_type", "pattern", "treatment", "note"), r)) for r in rules], "applied": bool(body.get("apply"))}


# ---------------- learned topics ----------------
@app.get("/api/topics")
def list_topics():
    out = []
    for r in S.con.execute("SELECT id, key, title, query, engine, learned_at, last_message_ms, version FROM topics "
                           "WHERE user_id=? ORDER BY learned_at DESC", (S.user_id,)):
        t = dict(r)
        t["new_emails"] = topics.stale(S.con, S.mailbox_id, t)
        out.append(t)
    return out


@app.get("/api/topics/{key}")
def get_topic(key: str):
    t = S.con.execute("SELECT * FROM topics WHERE user_id=? AND key=?", (S.user_id, key)).fetchone()
    if not t:
        raise HTTPException(404)
    t = dict(t)
    t["new_emails"] = topics.stale(S.con, S.mailbox_id, t)
    t["revisions"] = [dict(r) for r in S.con.execute("SELECT version, learned_at FROM topic_revisions WHERE topic_id=? "
                                                     "ORDER BY version DESC", (t["id"],))]
    return t


@app.post("/api/topics/learn")
def learn_topic(body: dict = Body(...)):
    """Reads mail and (if configured) calls Claude. Never writes to Gmail."""
    title = (body.get("title") or "").strip()
    if not title:
        raise HTTPException(400, "Give the topic a name")
    r = topics.learn(S.con, S.user_id, S.mailbox_id, title, body.get("query") or title, use_ai=body.get("use_ai"))
    if not r["ok"]:
        raise HTTPException(404, r["detail"])
    return r


@app.put("/api/topics/{key}")
def edit_topic(key: str, body: dict = Body(...)):
    """Your own edits to a brief are kept as a new version."""
    t = S.con.execute("SELECT id, version, brief_md, learned_at FROM topics WHERE user_id=? AND key=?", (S.user_id, key)).fetchone()
    if not t:
        raise HTTPException(404)
    S.con.execute("INSERT OR REPLACE INTO topic_revisions VALUES (?,?,?,?)", (t[0], t[1], t[2], t[3]))
    S.con.execute("UPDATE topics SET brief_md=?, engine='edited', version=version+1 WHERE id=?", (body.get("brief_md", ""), t[0]))
    return get_topic(key)


# ---------------- help + frontend ----------------
@app.get("/api/help")
def help_md():
    return {"markdown": (ROOT / "user-manual" / "HELP.md").read_text(encoding="utf-8")}


@app.get("/api/release-notes")
def release_notes():
    return json.loads((ROOT / "release_notes.json").read_text(encoding="utf-8"))


DIST = ROOT / "frontend" / "dist"
if DIST.exists():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/{path:path}")
    def spa(path: str):
        f = DIST / path
        return FileResponse(f if path and f.is_file() else DIST / "index.html")
