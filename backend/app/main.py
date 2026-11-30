"""Orcanos Mail API (FastAPI). Run: uvicorn app.main:app --port 8040   (see run_dev.bat)

GMAIL_MODE=fake (default): synthetic mailbox in data/fake.db, rebuilt at every start.
GMAIL_MODE=live: data/mail.db built by scan.bat (read-only). Sign in with Google (auth.py); APP_ACCESS_KEY optional.
"""
import datetime as dt
import hmac
import json
import logging
import os
import re
import time
from collections import defaultdict
from pathlib import Path
from zoneinfo import ZoneInfo

from fastapi import Body, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles

from . import actions, ai_usage, analysis, assistant, auth, brief, cards, charges, crm, drafts, handling, home, orgsite, orgsort, people_stats, playbook, profiles, reminders, reply_style, review, semantic, sending, summaries, teach, topics, vip, wizard
from .db import connect
from .gmail.base import WritesNotAllowed
from .refresh import scanned_from as scan_start
from .syncjob import AutoRefresh, SyncJob

VERSION = "0.1.37"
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
    live_writes_allowed = False     # remembered in settings 'live_writes' until switched off (D39)
    insights_cache: dict = {}
    job = None                      # syncjob.SyncJob: Scan now button + automatic update
    auto = None                     # syncjob.AutoRefresh (live only)
    embedder = None                 # semantic.LocalEmbedder (model loads on first use)
    indexer = None                  # semantic.Indexer: background vectors for search by meaning
    make_con = None                 # a new DB connection (live) or the shared one (demo)


S = State()


def boot():
    if MODE == "fake":
        from . import fixtures
        from .sync import ensure_mailbox, ensure_user, run_sync, seed_orgs
        # In memory: rebuilt at every start, and never collides with a running dev server or the tests.
        S.con = connect(":memory:")
        S.adapter = fixtures.build()
        S.user_id = ensure_user(S.con, fixtures.ME, "Zohar Peretz (demo)")
        S.mailbox_id = ensure_mailbox(S.con, S.user_id, fixtures.ME, "fake", TZ)
        seed_orgs(S.con, S.user_id, fixtures.ORG_SEED)
        playbook.seed(S.con, S.user_id)
        vip.seed(S.con, S.user_id)
        wizard.seed(S.con, S.user_id)
        S.con.execute("INSERT OR IGNORE INTO sender_rules(user_id,match_type,pattern,treatment,note) VALUES "
                      "(?, 'domain', 'cloudbill.test', 'handled', 'Payment confirmations')", (S.user_id,))
        S.my_emails = [fixtures.ME]
        run_sync(S.con, S.adapter, S.mailbox_id, S.user_id, S.my_emails, "after:2026/01/01 -in:spam -in:trash")
        S.today = fixtures.TODAY
        S.job = SyncJob(lambda: S.con, lambda notify: S.adapter, _ids, on_done=_after_refresh, own_con=False)
        make_con, own = (lambda: S.con), False
        S.make_con = make_con
    elif MODE == "live":
        if not ACCESS_KEY and not auth.client_config():
            raise RuntimeError("GMAIL_MODE=live needs Google sign-in (backend/secrets/client_secret.json) or APP_ACCESS_KEY.")
        from .gmail.live import LiveGmailReadOnly, load_credentials
        db_file = os.getenv("MAIL_DB") or str(ROOT / "backend" / "data" / "mail.db")
        S.con = connect(db_file)
        connect_gmail()
        mb = S.con.execute("SELECT * FROM mailboxes WHERE mode='live' ORDER BY id LIMIT 1").fetchone()
        if not mb and S.adapter:                       # Gmail connected but never scanned: set the mailbox up
            from .sync import ensure_mailbox, ensure_user
            email = S.adapter.profile()["emailAddress"].lower()
            ensure_mailbox(S.con, ensure_user(S.con, email), email, "live", TZ)
            mb = S.con.execute("SELECT * FROM mailboxes WHERE mode='live' ORDER BY id LIMIT 1").fetchone()
        if not mb:
            raise RuntimeError("No mailbox yet: connect Gmail once (scan.bat) so the app knows whose mail it is.")
        S.user_id, S.mailbox_id = mb["user_id"], mb["id"]
        S.my_emails = [mb["email"]] + [e for e in os.getenv("MY_EMAILS", "").split(",") if e]
        playbook.seed(S.con, S.user_id)
        vip.seed(S.con, S.user_id)
        wizard.seed(S.con, S.user_id)
        S.job = SyncJob(lambda: connect(db_file),
                        lambda notify: LiveGmailReadOnly(load_credentials(interactive=False), notify=notify),
                        _ids, on_done=_after_refresh, errlog=ROOT / "backend" / "data" / "reports" / "scan-errors.log")
        make_con, own = (lambda: connect(db_file)), True
        S.make_con = make_con
        minutes = float(os.getenv("AUTO_SCAN_MINUTES", "15"))
        if minutes > 0:
            S.auto = AutoRefresh(S.job, minutes)
            S.auto.start()
    else:
        raise RuntimeError(f"Unknown GMAIL_MODE {MODE}")
    S.internal_domains = {e.rsplit("@", 1)[-1] for e in S.my_emails}
    vip.apply(S.con, S.user_id, S.internal_domains)   # new rules / new people since the last run
    S.live_writes_allowed = _load_live_writes()
    if semantic.available(S.con):
        S.embedder = semantic.make_embedder()
        S.indexer = semantic.Indexer(make_con, S.embedder, S.mailbox_id, own_con=own)
        _index()


def _load_live_writes() -> bool:
    r = S.con.execute("SELECT value FROM settings WHERE user_id=? AND key='live_writes'", (S.user_id,)).fetchone()
    return bool(r and r["value"] == "1")


def _save_live_writes(on: bool):
    """The ALLOW switch stays on through restarts until the user turns it off (user, 2026-11-29, D39)."""
    S.live_writes_allowed = on
    S.con.execute("INSERT INTO settings(user_id,key,value) VALUES (?, 'live_writes', ?) "
                  "ON CONFLICT(user_id,key) DO UPDATE SET value=excluded.value", (S.user_id, "1" if on else "0"))


def _index():
    """Embed messages that have no vector yet (background; first run covers the whole mailbox)."""
    if S.indexer and semantic.enabled(S.con, S.user_id):
        # demo: one shared in-memory connection, so index in line (a few hundred messages) instead of beside requests
        S.indexer.start(wait=MODE == "fake")


def connect_gmail() -> bool:
    """(Re)load the Gmail connection from the stored tokens: read-only, plus the drafts-only token when drafts are
    allowed (D31), plus the labels/Trash token when Gmail changes are allowed (D37). False when there is no read token / it was revoked."""
    from .gmail.live import LiveGmail, load_credentials, load_draft_credentials, load_modify_credentials, load_outgoing_credentials
    try:
        creds = load_credentials(interactive=False)
        try:
            dcreds = load_draft_credentials()
        except Exception:  # noqa: BLE001 — drafts revoked: reading still works, drafts show as not allowed
            dcreds = None
        try:
            mcreds = load_modify_credentials()
        except Exception:  # noqa: BLE001 — changes revoked: labels / Trash show as not allowed
            mcreds = None
        try:
            ocreds = load_outgoing_credentials()
        except Exception:  # noqa: BLE001 — sending revoked: shows as not allowed
            ocreds = None
        S.adapter = LiveGmail(creds, dcreds, mcreds, ocreds, notify=lambda t: None)
    except Exception:  # noqa: BLE001 — no token, or Google revoked it: the app stays browsable
        S.adapter = None
    return S.adapter is not None


def _ids():
    return S.mailbox_id, S.user_id, S.my_emails


def _after_refresh():
    S.insights_cache = {}
    _index()
    try:                            # My assistant follows the instructions on the new mail (017); own connection when live
        _assistant_run("scan", S.make_con() if MODE == "live" else S.con)
    except Exception:  # noqa: BLE001 — the assistant must never break a scan
        logging.getLogger(__name__).warning("assistant run failed", exc_info=True)
    if MODE == "live" and S.adapter is None:
        connect_gmail()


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
OPEN_PATHS = ("/api/health", "/api/login", "/api/logout", "/api/auth/google", "/api/auth/google/finish")
FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:3040").rstrip("/")


def need_sign_in() -> bool:
    return MODE == "live" or bool(ACCESS_KEY)


def signed_in(request: Request) -> bool:
    if auth.session_email(request.cookies.get("om_session")) in [e.lower() for e in allowed_emails()]:
        return True
    given = request.cookies.get("om_key") or request.headers.get("x-access-key") or ""
    return bool(ACCESS_KEY) and hmac.compare_digest(given, ACCESS_KEY)


def allowed_emails() -> list[str]:
    extra = [e.strip() for e in os.getenv("ALLOWED_EMAILS", "").split(",") if e.strip()]
    return (S.my_emails[:1] if MODE == "live" else []) + extra


@app.middleware("http")
async def access(request: Request, call_next):
    p = request.url.path
    if need_sign_in() and p.startswith("/api/") and p not in OPEN_PATHS and not signed_in(request):
        return JSONResponse({"detail": "Sign in required"}, status_code=401)
    return await call_next(request)


@app.get("/api/health")
def health():
    return {"ok": True, "version": VERSION, "mode": MODE,
            "google_sign_in": MODE == "live" and auth.client_config() is not None, "key_sign_in": bool(ACCESS_KEY)}


@app.post("/api/login")
def login(body: dict = Body(...)):
    if ACCESS_KEY and not hmac.compare_digest(body.get("key", ""), ACCESS_KEY):
        raise HTTPException(401, "Wrong key")
    if not ACCESS_KEY and need_sign_in():
        raise HTTPException(400, "Use Sign in with Google")
    r = JSONResponse({"ok": True})
    if ACCESS_KEY:
        r.set_cookie("om_key", ACCESS_KEY, httponly=True, samesite="strict", max_age=30 * 86400)
    return r


@app.get("/api/auth/google")
def google_start(gmail: int = 0, drafts: int = 0, modify: int = 0, outgoing: int = 0):
    """Browser navigates here; we send it to Google, which returns it to FRONTEND_URL/?code=...&state=...
    gmail=1 (Connect Gmail): also asks for read-only Gmail access so the app can scan by itself.
    drafts=1 (Allow drafts): asks for gmail.compose only, kept as its own drafts-only token (D31).
    modify=1 (Allow Gmail changes): asks for gmail.modify only, kept as its own labels/Trash token (D37).
    outgoing=1 (Allow sending): asks for gmail.send only, kept as its own send token (D69)."""
    if not auth.client_config():
        raise HTTPException(400, "Google sign-in is not set up (backend/secrets/client_secret.json).")
    url, state_cookie = auth.start(FRONTEND_URL + "/", gmail=bool(gmail) and MODE == "live",
                                   drafts=bool(drafts) and MODE == "live", modify=bool(modify) and MODE == "live",
                                   outgoing=bool(outgoing) and MODE == "live")
    r = RedirectResponse(url, status_code=302)
    r.set_cookie("om_oauth", state_cookie, httponly=True, samesite="lax", max_age=600)
    return r


@app.post("/api/auth/google/finish")
def google_finish(request: Request, body: dict = Body(...)):
    try:
        email, tokens = auth.finish(body.get("code", ""), body.get("state", ""), request.cookies.get("om_oauth"),
                                    FRONTEND_URL + "/", allowed_emails())
        gmail = MODE == "live" and auth.save_gmail_token(tokens)
        drafts_ok = MODE == "live" and auth.save_drafts_token(tokens)
        modify_ok = MODE == "live" and auth.save_modify_token(tokens)
        out_ok = MODE == "live" and auth.save_outgoing_token(tokens)
    except ValueError as e:
        raise HTTPException(403, str(e))
    if drafts_ok or modify_ok or out_ok:
        connect_gmail()
    if gmail and connect_gmail():
        S.job.start("connected")                       # first update right after connecting
    r = JSONResponse({"ok": True, "email": email, "gmail_connected": bool(gmail), "drafts_allowed": bool(drafts_ok),
                      "changes_allowed": bool(modify_ok), "sending_allowed": bool(out_ok)})
    r.set_cookie("om_session", auth.make_session(email), httponly=True, samesite="lax", max_age=auth.SESSION_DAYS * 86400)
    r.delete_cookie("om_oauth")
    return r


@app.post("/api/logout")
def logout():
    r = JSONResponse({"ok": True})
    r.delete_cookie("om_session"); r.delete_cookie("om_key")
    return r


@app.get("/api/status")
def status():
    mb = dict(S.con.execute("SELECT email, mode, timezone, last_sync_at, sync_status, handled_label_id FROM mailboxes WHERE id=?",
                            (S.mailbox_id,)).fetchone())
    c = S.con.execute("SELECT COUNT(*), SUM(excluded IS NULL) FROM threads WHERE mailbox_id=?", (S.mailbox_id,)).fetchone()
    return {**mb, "version": VERSION, "today": today().isoformat(), "threads": c[0], "kept_threads": c[1] or 0,
            "gmail_connected": S.adapter is not None, "gmail_can_write": bool(S.adapter and S.adapter.can_write),
            "gmail_can_draft": bool(S.adapter and (S.adapter.mode == "fake" or getattr(S.adapter, "can_draft", False))),
            "live_writes_allowed": S.live_writes_allowed, "access_key_required": bool(ACCESS_KEY),
            "claude_ready": bool(os.getenv("ANTHROPIC_API_KEY")), "gmail_can_send": bool(S.adapter and getattr(S.adapter, "can_send", False))}


# ---------------- refresh from Gmail (read-only) ----------------
def sync_state():
    st = dict(S.job.state) if S.job else {"running": False}
    row = S.con.execute("SELECT last_sync_at, history_cursor IS NOT NULL FROM mailboxes WHERE id=?", (S.mailbox_id,)).fetchone()
    st.update(last_sync_at=row[0], scanned_before=bool(row[1]), gmail_connected=S.adapter is not None,
              scanned_from=scan_start(S.con, S.user_id).isoformat(),
              auto_minutes=S.auto.minutes if S.auto else 0,
              next_auto_in=max(0, round(S.auto.next_at - time.time())) if S.auto else None)
    return st


@app.get("/api/sync")
def get_sync():
    return sync_state()


@app.post("/api/sync")
def start_sync(body: dict | None = Body(None)):
    """Scan now; with {"from": "YYYY-MM-DD"} reads the earlier mail back to that date (read-only)."""
    since = None
    if body and body.get("from"):
        try:
            since = dt.date.fromisoformat(body["from"])
        except ValueError:
            raise HTTPException(400, "Pick a date.")
        if since >= scan_start(S.con, S.user_id):
            raise HTTPException(400, "That date is already scanned.")
        if since < dt.date(2000, 1, 1):
            raise HTTPException(400, "Pick a date after 2000.")
    if MODE == "live" and S.adapter is None and not connect_gmail():
        raise HTTPException(400, "Connect Gmail first.")
    if not S.job.start("earlier" if since else "button", since=since):
        raise HTTPException(409, "A scan is already running.")
    if S.auto:
        S.auto.next_at = time.time() + S.auto.minutes * 60
    return sync_state()


@app.get("/api/stars")
def get_stars():
    """{gmail_thread_id: star type}; the screens show the icon wherever a conversation is listed (Star.jsx)."""
    return analysis.star_map(S.con, S.mailbox_id)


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
    reminders.find(S.con, S.mailbox_id, S.user_id, _tz())        # new dates first, so the cards show them
    charges.find(S.con, S.mailbox_id, S.user_id)                 # and charges (💳 $4.99 · 4400)
    return review.run_review(S.con, S.user_id, S.mailbox_id, a, b, scope, S.internal_domains, today())


@app.post("/api/review/summaries")
def post_review_summaries(body: dict = Body(...)):
    """AI topic + one-line description for Review cards (cached until a new email comes). Reads the DB only; never Gmail."""
    gids = [str(g) for g in (body.get("gmail_thread_ids") or [])][:60]
    if not gids:
        return {"items": {}}
    q = ",".join("?" * len(gids))
    ids = {r["id"]: r["gmail_thread_id"] for r in S.con.execute(
        f"SELECT id, gmail_thread_id FROM threads WHERE mailbox_id=? AND gmail_thread_id IN ({q})", [S.mailbox_id, *gids])}
    try:
        got = summaries.summarize(S.con, list(ids))
    except Exception as e:  # noqa: BLE001 - the cards keep their plain summary
        raise HTTPException(502, f"AI summaries failed: {type(e).__name__}")
    return {"items": {ids[t]: {"topic": v["topic"], "gist": v["gist"], "engine": v["engine"]} for t, v in got.items()}}


# ---------------- conversation brief (D54) ----------------
@app.get("/api/threads/{gid}/brief")
def get_brief(gid: str):
    """The saved brief + the emails quoted inside the conversation. DB only."""
    v = brief.view(S.con, S.mailbox_id, gid, can_read=S.adapter is not None)
    if v is None:
        raise HTTPException(404)
    return v


@app.post("/api/threads/{gid}/brief")
def post_brief(gid: str):
    """Add only what is new: reads missing history from Gmail once (read-only), sends Claude only uncovered emails."""
    try:
        v = brief.update(S.con, S.user_id, S.mailbox_id, gid, S.adapter)
    except Exception as e:  # noqa: BLE001 - what is saved stays on screen
        logging.getLogger(__name__).warning("brief failed: %s", type(e).__name__)
        raise HTTPException(502, f"The AI could not write the summary: {type(e).__name__}")
    if v is None:
        raise HTTPException(404)
    return v


# ---------------- handling: priority, owners, work types (app state only, never Gmail) ----------------
@app.get("/api/handling/options")
def handling_options():
    return handling.options(S.con, S.user_id, sorted(S.internal_domains))


@app.post("/api/handling")
def post_handling(body: dict = Body(...)):
    """Set priority / owners / work type / topic for a conversation; remember=true teaches the work type for next time."""
    gid = body.get("gmail_thread_id")
    if not gid:
        raise HTTPException(400, "gmail_thread_id is required")
    try:
        return handling.save(S.con, S.user_id, S.mailbox_id, gid, priority=body.get("priority"), owners=body.get("owners") or "",
                             work_type=body.get("work_type"), topic=body.get("topic"), remember=bool(body.get("remember")),
                             match_domain=body.get("match_domain"), match_words=body.get("match_words") or "",
                             action=body.get("action"), subject=body.get("subject") or "",
                             source_message_id=body.get("source_message_id"))
    except ValueError as e:
        raise HTTPException(404, str(e))


@app.get("/api/work-types")
def list_work_types():
    return handling.work_types(S.con, S.user_id)


@app.put("/api/work-types/{wid}")
def edit_work_type(wid: int, body: dict = Body(...)):
    handling.update_type(S.con, S.user_id, wid, body)
    return handling.work_types(S.con, S.user_id)


@app.delete("/api/work-types/{wid}")
def delete_work_type(wid: int):
    S.con.execute("DELETE FROM work_types WHERE id=? AND user_id=?", (wid, S.user_id))
    return handling.work_types(S.con, S.user_id)


@app.get("/api/threads/{gid}")
def get_thread(gid: str):
    t = S.con.execute("SELECT t.*, o.name org, o.kind, o.id oid FROM threads t LEFT JOIN organizations o ON o.id=t.org_id "
                      "WHERE mailbox_id=? AND gmail_thread_id=?", (S.mailbox_id, gid)).fetchone()
    if not t:
        raise HTTPException(404)
    msgs = [dict(r) for r in S.con.execute(
        "SELECT m.gmail_message_id, m.internal_ms, m.direction, m.from_name, m.from_email, m.to_emails, m.cc_emails, "
        "m.subject, m.body_text, m.snippet, (SELECT group_concat(label_id) FROM message_labels l WHERE l.message_id=m.id) labels, "
        "p.importance, p.instructions person_notes FROM messages m LEFT JOIN people p ON p.id=m.person_id "
        "WHERE m.thread_id=? AND m.direction!='draft' ORDER BY m.internal_ms", (t["id"],))]
    org = org_detail(t["oid"]) if t["oid"] else None
    tasks = [dict(r) for r in S.con.execute("SELECT * FROM tasks WHERE thread_id=? ORDER BY due_date", (t["id"],))]
    tone = S.con.execute("SELECT body_md FROM playbook_pages WHERE user_id=? AND key='tone'", (S.user_id,)).fetchone()
    names = analysis.label_names(S.con, S.mailbox_id)
    ids = sorted({x for m in msgs for x in (m["labels"] or "").split(",") if x})
    for m in msgs:
        m["label_names"] = analysis.display_labels((m["labels"] or "").split(","), names)
    notes = [dict(r) for r in S.con.execute("SELECT kind, status, note, updated_at FROM insight_marks WHERE user_id=? AND "
                                             "gmail_thread_id=? AND note IS NOT NULL AND note!=''", (S.user_id, gid))]
    in_topics = [dict(r) for r in S.con.execute("SELECT t.key, t.title, t.category FROM topic_threads tt JOIN topics t ON "
                                                 "t.id=tt.topic_id WHERE tt.gmail_thread_id=? AND tt.excluded=0 AND t.user_id=?",
                                                 (gid, S.user_id))]
    taught = teach.relevant(S.con, S.user_id, t["subject"], *(m["body_text"] or m["snippet"] or "" for m in msgs))
    people_cards = cards.for_thread(S.con, S.user_id, msgs, S.my_emails)
    return {"thread": dict(t), "messages": msgs, "labels": analysis.display_labels(ids, names), "notes": notes, "cards": people_cards,
            "topics": in_topics, "taught": taught, "org": org, "tasks": tasks, "tone": tone[0] if tone else ""}


@app.post("/api/actions/preview")
def post_preview(body: dict = Body(...)):
    if not S.adapter:
        raise HTTPException(409, "Gmail is not connected. Run scan.bat to sign in again.")
    items = body.get("items", [])
    if not items:
        raise HTTPException(400, "Nothing selected")
    try:
        return actions.preview(S.con, S.adapter, S.mailbox_id, items, actor=S.my_emails[0])
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.post("/api/actions/execute")
def post_execute(body: dict = Body(...)):
    try:
        return actions.execute(S.con, S.adapter, int(body["batch_id"]), body.get("confirm_token"),
                               lambda: S.live_writes_allowed, S.user_id, S.my_emails, bodies=body.get("bodies"))
    except WritesNotAllowed as e:
        raise HTTPException(403, str(e))
    except ValueError as e:
        raise HTTPException(400, str(e))


# ---------------- AI reply drafts (D31) ----------------
@app.post("/api/drafts/write")
def write_draft(body: dict = Body(...)):
    """Claude writes the reply from your instruction. Returns text only: nothing is saved in Gmail until you click
    Save draft (preview + confirm). Never sends."""
    try:
        return drafts.write(S.con, S.user_id, S.mailbox_id, body.get("gmail_thread_id", ""), body.get("instruction"),
                            bool(body.get("reply_all")), tz=TZ, internal_domains=S.internal_domains, my_emails=S.my_emails,
                            extra=[*(body.get("extra_to") or []), *(body.get("extra_cc") or [])])
    except LookupError as e:
        raise HTTPException(404, str(e))
    except ValueError as e:
        raise HTTPException(400, str(e))
    except RuntimeError as e:
        raise HTTPException(502, str(e))


@app.delete("/api/settings/drafts")
def stop_drafts():
    """Turn drafts off: forget the drafts-only token. Reading and scanning keep working."""
    auth.remove_drafts_token()
    if MODE == "live":
        connect_gmail()
    return {"gmail_can_draft": MODE == "fake"}


@app.post("/api/send/preview")
def preview_outgoing(body: dict = Body(...)):
    """What Send would send, and to whom, read from Gmail now. Nothing goes out (D69)."""
    if not S.adapter:
        raise HTTPException(409, "Gmail is not connected. Settings > Connect Gmail.")
    try:
        return sending.prepare(S.con, S.adapter, S.mailbox_id, body.get("gmail_thread_id", ""), body.get("parent_id", ""),
                               body.get("body"), bool(body.get("reply_all")), body.get("extra_to"), body.get("extra_cc"),
                               actor=S.my_emails[0])
    except WritesNotAllowed as e:
        raise HTTPException(403, str(e))
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.post("/api/send/approve")
def approve_outgoing(body: dict = Body(...)):
    """Sends the one email that was shown. Takes only its id and one-time token: the text cannot change here (D69)."""
    if not S.adapter:
        raise HTTPException(409, "Gmail is not connected. Settings > Connect Gmail.")
    try:
        r = sending.approve(S.con, S.adapter, int(body.get("id") or 0), body.get("confirm_token"), S.user_id, S.my_emails)
    except (WritesNotAllowed, ValueError) as e:
        raise HTTPException(403, str(e))
    S.insights_cache = {}
    return r


@app.delete("/api/settings/sending")
def stop_sending():
    """Turn sending off: forget the send token. Reading, drafts and changes keep working."""
    auth.remove_outgoing_token()
    if MODE == "live":
        connect_gmail()
    return {"gmail_can_send": bool(S.adapter and getattr(S.adapter, "can_send", False))}


@app.delete("/api/settings/changes")
def stop_changes():
    """Turn Gmail changes off: forget the labels/Trash token and switch ALLOW off. Reading and drafts keep working."""
    auth.remove_modify_token()
    _save_live_writes(False)
    if MODE == "live":
        connect_gmail()
    return {"gmail_can_write": MODE == "fake"}


@app.get("/api/activity")
def activity():
    rows = S.con.execute(
        "SELECT b.id batch, b.status, b.approved_at, ai.action, ai.target_ids, ai.result, ai.result_detail, ai.finished_at, t.subject "
        "FROM action_items ai JOIN action_batches b ON b.id=ai.batch_id JOIN threads t ON t.id=ai.thread_id "
        "WHERE b.approved_at IS NOT NULL ORDER BY ai.id DESC LIMIT 300").fetchall()
    both = [dict(r) for r in rows] + sending.history(S.con, S.mailbox_id)
    return sorted(both, key=lambda r: r["finished_at"] or r["approved_at"] or "", reverse=True)[:300]


@app.post("/api/settings/live-writes")
def set_live_writes(body: dict = Body(...)):
    on = bool(body.get("enabled"))
    if on and body.get("confirm") != "ALLOW":
        raise HTTPException(400, "Type ALLOW to switch on live Gmail changes.")
    _save_live_writes(on)
    return {"live_writes_allowed": S.live_writes_allowed}


# ---------------- Claude usage and cost (D49) ----------------
@app.get("/api/usage/tile")
def usage_tile():
    return ai_usage.tile(S.con, S.user_id, today())


@app.get("/api/usage")
def usage(days: int = 30, source: str | None = None):
    return ai_usage.summary(S.con, S.user_id, today(), days=days if days > 0 else None, source=source or None)


@app.post("/api/usage/credit")
def usage_credit(body: dict = Body(...)):
    """{amount: 50} = the credit on the Anthropic account now; {amount: null} = stop tracking credit."""
    amt = body.get("amount")
    try:
        return {"credit": ai_usage.set_credit(S.con, S.user_id, None if amt in (None, "") else float(amt))}
    except (TypeError, ValueError) as e:
        raise HTTPException(400, str(e) if isinstance(e, ValueError) and "negative" in str(e) else "Type an amount in dollars, e.g. 50.")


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
    marks = {(r["kind"], r["gmail_thread_id"]): {"status": r["status"], "note": r["note"], "updated_at": r["updated_at"]}
             for r in S.con.execute("SELECT * FROM insight_marks WHERE user_id=?", (S.user_id,))}
    for kind, lists in (("overlooked", ("overlooked", "overlooked_handled")), ("waiting", ("waiting_on_them", "waiting_handled")),
                        ("long", ("long_threads",))):
        for name in lists:
            out[name] = [dict(x, mark=marks.get((kind, x["thread"]))) for x in out.get(name, [])]
    # The user's priority (Review → Handle) so the lists can be ordered by priority or date.
    lists = ("overlooked", "overlooked_handled", "waiting_on_them", "waiting_handled", "long_threads")
    prio = {g: h["priority"] for g, h in handling.for_threads(
        S.con, S.user_id, {x["thread"] for n in lists for x in out.get(n, [])}).items() if h["priority"]}
    for name in lists:
        out[name] = [dict(x, priority=prio.get(x["thread"])) for x in out[name]]
    # The task already made from each conversation (open ones first), so the card shows "Task" with a tick.
    made = {}
    for k in S.con.execute("SELECT k.id, k.status, k.title, t.gmail_thread_id g FROM tasks k JOIN threads t ON t.id=k.thread_id "
                           "WHERE k.user_id=? AND t.mailbox_id=? ORDER BY CASE k.status WHEN 'Open' THEN 0 WHEN 'Waiting' THEN 1 "
                           "ELSE 2 END, k.id DESC", (S.user_id, S.mailbox_id)):
        made.setdefault(k["g"], {"id": k["id"], "status": k["status"], "title": k["title"]})
    for name in lists:
        out[name] = [dict(x, task=made.get(x["thread"])) for x in out[name]]
    ex = S.con.execute("SELECT excluded, COUNT(*) FROM threads WHERE mailbox_id=? AND excluded IS NOT NULL GROUP BY excluded",
                       (S.mailbox_id,)).fetchall()
    out["excluded"] = {r[0]: r[1] for r in ex}
    out["noisiest_senders"] = [dict(r) for r in S.con.execute(
        "SELECT m.from_email sender, COUNT(DISTINCT t.id) threads, t.excluded reason FROM threads t JOIN messages m ON m.thread_id=t.id "
        "WHERE t.mailbox_id=? AND t.excluded IS NOT NULL AND m.direction='in' GROUP BY m.from_email ORDER BY threads DESC LIMIT 15",
        (S.mailbox_id,))]
    return out


INSIGHT_KINDS = ("overlooked", "waiting", "long")


@app.put("/api/insights/marks")
def put_insight_mark(body: dict = Body(...)):
    """Remove / restore an insight, or comment on it. App state only: never changes Gmail."""
    kind, gid = body.get("kind"), body.get("thread")
    if kind not in INSIGHT_KINDS or not gid:
        raise HTTPException(400, "kind (overlooked, waiting, long) and thread are required")
    status = body.get("status")
    if status is not None and status not in ("open", "removed"):
        raise HTTPException(400, "status must be open or removed")
    S.con.execute("INSERT INTO insight_marks(user_id,kind,gmail_thread_id,status,note) VALUES (?,?,?,COALESCE(?,'open'),?) "
                  "ON CONFLICT(user_id,kind,gmail_thread_id) DO UPDATE SET status=COALESCE(?,status), "
                  "note=CASE WHEN ? THEN ? ELSE note END, updated_at=strftime('%Y-%m-%dT%H:%M:%SZ','now')",
                  (S.user_id, kind, gid, status, body.get("note"), status, "note" in body, body.get("note")))
    r = S.con.execute("SELECT * FROM insight_marks WHERE user_id=? AND kind=? AND gmail_thread_id=?", (S.user_id, kind, gid)).fetchone()
    return dict(r)


# ---------------- CRM ----------------
@app.get("/api/orgs")
def orgs(kind: str | None = None, q: str | None = None):
    sql = ("SELECT o.*, COUNT(t.id) threads, MAX(t.latest_ms) last_ms, "
           "(SELECT subject FROM threads t2 WHERE t2.org_id=o.id AND t2.excluded IS NULL ORDER BY latest_ms DESC LIMIT 1) last_subject, "
           "(SELECT COUNT(*) FROM tasks k WHERE k.org_id=o.id AND k.status IN ('Open','Waiting')) open_tasks, "
           "(SELECT group_concat(domain) FROM org_domains d WHERE d.org_id=o.id) domains "
           "FROM organizations o LEFT JOIN threads t ON t.org_id=o.id AND t.excluded IS NULL WHERE o.user_id=? AND o.kind!='internal'")
    args = [S.user_id]
    if kind == "suggested":         # unsorted companies the app has a suggested type for
        sql += " AND o.kind='unknown'"
    elif kind and kind.startswith("t:") and kind[2:].isdigit():   # a company type the user added
        sql += " AND o.type_id=?"
        args.append(int(kind[2:]))
    elif kind:
        sql += " AND o.kind=? AND o.type_id IS NULL"
        args.append(kind)
    if q:
        sql += " AND (o.name LIKE ? OR o.key LIKE ? OR o.id IN (SELECT org_id FROM org_sites WHERE name LIKE ?))"
        args += [f"%{q}%"] * 3
    sql += " GROUP BY o.id HAVING threads>0 OR o.kind!='unknown' ORDER BY last_ms DESC NULLS LAST"
    sug = orgsort.suggestions(S.con, S.user_id, S.internal_domains)
    rows = []
    for r in S.con.execute(sql, args):
        d = dict(r)
        d["suggestion"] = sug.get(d["id"])
        if kind == "suggested" and not d["suggestion"]:
            continue
        d.update(orgsite.info(S.con, d["id"], d["name"]))
        rows.append(d)
    return rows


ORG_SITES = orgsite.Job()


@app.get("/api/orgs-info")
def orgs_info_state():
    return ORG_SITES.state


@app.post("/api/orgs-info")
def orgs_info_start():
    """Names, websites and logos for companies that have a type, from their own sites, in the background (022).
    The Customers screen calls it when it opens; nothing to do = ends at once. The demo never goes to the web."""
    if MODE == "live" and orgsite.todo(S.con, S.user_id):
        ORG_SITES.start(S.make_con, S.user_id)
    return ORG_SITES.state


@app.post("/api/orgs/{oid}/site")
def org_site_refresh(oid: int):
    """Look this company up on its website now (the user clicked)."""
    org_detail(oid)
    if MODE != "live":
        raise HTTPException(400, "The demo does not read websites")
    con = S.make_con()
    try:
        orgsite.refresh(con, oid)
    finally:
        con.close()
    return org_detail(oid)


@app.get("/api/orgs/{oid}/logo")
def org_logo(oid: int, v: str = ""):
    r = S.con.execute("SELECT s.logo, s.logo_type FROM org_sites s JOIN organizations o ON o.id=s.org_id "
                      "WHERE o.id=? AND o.user_id=? AND s.logo IS NOT NULL", (oid, S.user_id)).fetchone()
    if not r:
        raise HTTPException(404)
    # A logo is a file from the web: an SVG opened on its own must not run anything as this app.
    return Response(r["logo"], media_type=r["logo_type"], headers={
        "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; img-src data:; sandbox",
        "X-Content-Type-Options": "nosniff", 
        # Saved in the DB, its version in the address: the browser keeps it and never asks again ("0" = not versioned).
        "Cache-Control": "private, max-age=31536000, immutable" if v not in ("", "0") else "private, no-cache"})


@app.get("/api/orgs-sort")
def orgs_sort_state():
    """How many unsorted companies have a suggestion, and how many Claude has not looked at yet."""
    sug = orgsort.suggestions(S.con, S.user_id, S.internal_domains)
    return {"suggested": len(sug), "ai_todo": len(orgsort.ai_todo(S.con, S.user_id)), "ai_ready": orgsort.ai_ready(),
            "ai": ORG_AI.state}


ORG_AI = orgsort.AiJob()


@app.post("/api/orgs-sort/ai")
def orgs_sort_ai(body: dict = Body(default={})):
    """Ask Claude to suggest types for every unsorted company, in the background (the user clicked Ask Claude).
    {again: true} = read them all again (new instructions). Keeps running when the user leaves the page; progress in
    GET /api/orgs-sort `ai`. Suggestions only."""
    if not orgsort.ai_ready():
        raise HTTPException(400, "No Claude API key")
    if (body or {}).get("again") and not ORG_AI.state["running"]:
        orgsort.forget_ai(S.con, S.user_id)
    own = MODE == "live"
    ORG_AI.start(S.make_con, S.user_id, own_con=own)
    return ORG_AI.state


@app.get("/api/orgs-sort/instructions")
def orgs_sort_instructions():
    """Your instructions for sorting companies: plain 'domain is a type' lines apply at once; Claude reads all of it."""
    text = orgsort.instructions(S.con, S.user_id)
    return {"text": text, "default": orgsort.DEFAULT_INSTRUCTIONS,
            "domain_rules": [{"domain": d, "kind": k} for d, (k, _) in orgsort.domain_rules(text).items()]}


@app.put("/api/orgs-sort/instructions")
def orgs_sort_instructions_save(body: dict = Body(...)):
    orgsort.save_instructions(S.con, S.user_id, body.get("text") or "")
    return orgs_sort_instructions()


@app.post("/api/orgs-sort/accept-all")
def orgs_accept_all():
    """Accept every suggested type shown in To check (the user clicked Accept all). App state only."""
    sug = orgsort.suggestions(S.con, S.user_id, S.internal_domains)
    by_kind = {}
    for oid, s in sug.items():
        by_kind.setdefault(s["kind"], []).append(oid)
    n = 0
    for k, ids in by_kind.items():
        n += orgs_bulk({"ids": ids, "kind": k})["updated"]
    return {"updated": n}


@app.post("/api/orgs-sort/bulk")
def orgs_bulk(body: dict = Body(...)):
    """Set one type on many companies: {ids: [...], kind}. App state only."""
    ids = [int(i) for i in body.get("ids") or []]
    _crm(crm.resolve_kind, {"kind": body.get("kind")})     # 400 before touching anything
    for oid in ids:
        _crm(crm.update_org, oid, {"kind": body["kind"]})
    orgsort.clear(S.con, ids)
    vip.apply(S.con, S.user_id, S.internal_domains)   # a new type can make its people VIP (VIP rules)
    _rules_changed()
    return {"updated": len(ids)}


@app.post("/api/orgs/{oid}/suggestion/dismiss")
def orgs_dismiss(oid: int, body: dict = Body(...)):
    """The user said no to a suggested type: don't suggest that type again."""
    orgsort.dismiss(S.con, S.user_id, oid, body.get("kind") or "unknown")
    return {"ok": True}


def org_detail(oid):
    o = S.con.execute("SELECT * FROM organizations WHERE id=? AND user_id=?", (oid, S.user_id)).fetchone()
    if not o:
        raise HTTPException(404)
    people = [dict(r) for r in S.con.execute(
        "SELECT p.id, p.name, p.key email, p.role, p.importance, p.notes, p.instructions, p.category, p.relationship, MAX(m.internal_ms) last_ms, COUNT(m.id) messages "
        "FROM people p LEFT JOIN messages m ON m.person_id=p.id WHERE p.org_id=? GROUP BY p.id ORDER BY last_ms DESC", (oid,))]
    ths = S.con.execute("SELECT gmail_thread_id, subject, latest_ms, message_count FROM threads WHERE org_id=? AND excluded IS NULL "
                        "ORDER BY latest_ms DESC", (oid,)).fetchall()
    years = defaultdict(list)
    for r in ths:
        years[dt.datetime.fromtimestamp(r["latest_ms"] / 1000, ZoneInfo(TZ)).year].append(dict(r))
    tasks = [dict(r) for r in S.con.execute("SELECT * FROM tasks WHERE org_id=? ORDER BY status, due_date", (oid,))]
    domains = [r[0] for r in S.con.execute("SELECT domain FROM org_domains WHERE org_id=? ORDER BY domain", (oid,))]
    return {**dict(o), **orgsite.info(S.con, oid, o["name"]), "people": people, "tasks": tasks, "threads": len(ths), "domains": domains,
            "years": [{"year": y, "count": len(v), "items": v[:25]} for y, v in sorted(years.items(), reverse=True)]}


@app.get("/api/orgs/{oid}")
def get_org(oid: int):
    return org_detail(oid)


def _crm(fn, *a):
    try:
        return fn(S.con, S.user_id, *a)
    except crm.EditError as e:
        raise HTTPException(e.status, str(e))


@app.patch("/api/orgs/{oid}")
def patch_org(oid: int, body: dict = Body(...)):
    """Edit a company: name, type, owner, notes (About), instructions (How to work with them), since, add_domains / remove_domains. App state only."""
    _crm(crm.update_org, oid, body)
    if "website" in body:
        try:
            orgsite.set_website(S.con, oid, body["website"])
        except orgsite.SiteError as e:
            raise HTTPException(400, str(e))
    if "kind" in body:              # the type decides junk vs kept (customers are never junk): re-apply the rules (D42)
        orgsort.clear(S.con, [oid])
        vip.apply(S.con, S.user_id, S.internal_domains)
        _rules_changed()
    return org_detail(oid)


@app.get("/api/org-types")
def org_types():
    """Company types the user added, each working like a built-in type."""
    return crm.org_types(S.con, S.user_id)


@app.post("/api/org-types")
def add_org_type(body: dict = Body(...)):
    return _crm(crm.add_org_type, body.get("label"), body.get("base_kind") or "partner")


@app.patch("/api/org-types/{tid}")
def patch_org_type(tid: int, body: dict = Body(...)):
    _crm(crm.update_org_type, tid, body)
    if "base_kind" in body:         # its companies now work like another type: re-apply VIP + sender rules (D42)
        vip.apply(S.con, S.user_id, S.internal_domains)
        _rules_changed()
    return crm.org_types(S.con, S.user_id)


@app.delete("/api/org-types/{tid}")
def delete_org_type(tid: int):
    _crm(crm.delete_org_type, tid)
    return crm.org_types(S.con, S.user_id)


@app.get("/api/crm/options")
def crm_options():
    return {"categories": crm.CATEGORIES, "org_kinds": crm.ORG_KINDS, "org_types": crm.org_types(S.con, S.user_id),
            "periods": people_stats.PERIODS,
            "orgs": [dict(r) for r in S.con.execute("SELECT id, name, kind FROM organizations WHERE user_id=? ORDER BY lower(name)",
                                                    (S.user_id,))]}


def _person_row(r):
    d = dict(r)
    d["internal"] = crm.is_internal(d["email"], d["kind"], S.internal_domains)
    d["category_set"] = d["category"]
    d["category"] = crm.effective_category(d["category"], d["kind"], d["internal"])
    return d


@app.get("/api/people")
def people(q: str | None = None, importance: str | None = None, category: str | None = None, scope: str | None = None,
           org_id: int | None = None, limit: int = 300):
    sql = ("SELECT p.id, p.name, p.key email, p.role, p.importance, p.notes, p.category, p.relationship, p.phone, "
           "p.vip_set, p.vip_reason, p.linkedin_url, o.name org, o.id org_id, o.kind, MAX(m.internal_ms) last_ms, COUNT(DISTINCT m.thread_id) threads, "
           "(SELECT MIN(confirmed) FROM person_emails pe WHERE pe.person_id=p.id) confirmed "
           "FROM people p LEFT JOIN organizations o ON o.id=p.org_id LEFT JOIN messages m ON m.person_id=p.id WHERE p.user_id=?")
    args = [S.user_id]
    if q:
        sql += (" AND (p.name LIKE ? OR p.key LIKE ? OR o.name LIKE ? OR p.role LIKE ? OR p.relationship LIKE ? "
                "OR p.id IN (SELECT person_id FROM person_emails WHERE email LIKE ?))")
        args += [f"%{q}%"] * 6
    if importance:
        sql += " AND p.importance=?"
        args.append(importance)
    if org_id:
        sql += " AND p.org_id=?"
        args.append(org_id)
    sql += " GROUP BY p.id ORDER BY (p.importance='vip') DESC, last_ms DESC NULLS LAST"
    rows = [_person_row(r) for r in S.con.execute(sql, args)]
    if category:
        rows = [r for r in rows if r["category"] == category]
    if scope in ("internal", "external"):
        rows = [r for r in rows if r["internal"] == (scope == "internal")]
    return rows[:limit]


@app.get("/api/people/stats")
def get_people_stats(period: str = "12m", refresh: int = 0):
    """People dashboard. Served from cache; refresh=1 recounts only changed conversations (see people_stats)."""
    try:
        d = people_stats.get(S.con, S.mailbox_id, S.user_id, period, today(), now_ms(), TZ, S.internal_domains, bool(refresh))
    except ValueError as e:
        raise HTTPException(400, str(e))
    # months before this hold only older messages of conversations still active, so the chart marks them
    d["scanned_from"] = scan_start(S.con, S.user_id).isoformat() if MODE == "live" else None
    return d


@app.get("/api/people/stats.csv")
def people_stats_csv(period: str = "12m"):
    from fastapi.responses import Response
    try:
        d = people_stats.get(S.con, S.mailbox_id, S.user_id, period, today(), now_ms(), TZ, S.internal_domains)
    except ValueError as e:
        raise HTTPException(400, str(e))
    return Response(people_stats.to_csv(d), media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="people-{period}-{today().isoformat()}.csv"'})


def person_detail(pid):
    r = S.con.execute("SELECT p.id, p.name, p.key email, p.role, p.importance, p.notes, p.instructions, p.category, p.relationship, p.phone, "
                      "p.updated_at, p.vip_set, p.vip_reason, p.linkedin_url, p.linkedin_src, o.name org, o.id org_id, o.kind FROM people p LEFT JOIN organizations o ON o.id=p.org_id "
                      "WHERE p.id=? AND p.user_id=?", (pid, S.user_id)).fetchone()
    if not r:
        raise HTTPException(404, "No such person")
    d = _person_row(r)
    d["emails"] = [dict(x) for x in S.con.execute("SELECT email, confirmed FROM person_emails WHERE person_id=? ORDER BY email", (pid,))]
    if not d["linkedin_url"] and not d["linkedin_src"] and profiles.find_linkedin(S.con, S.user_id, pid):   # from their signature
        d["linkedin_url"], d["linkedin_src"] = S.con.execute("SELECT linkedin_url, linkedin_src FROM people WHERE id=?", (pid,)).fetchone()
    d["linkedin_search"] = profiles.search_link(d["name"], d["org"])
    d["profile"] = profiles.latest(S.con, pid)
    d["ai_ready"] = bool(os.getenv("ANTHROPIC_API_KEY"))
    people_stats.refresh_counts(S.con, S.mailbox_id, S.user_id, TZ)   # quick: only changed conversations
    d["stats"] = people_stats.person_stats(S.con, S.mailbox_id, pid, TZ)
    first = d["name"].split()[0] if d["name"] and "@" not in d["name"] else None
    d["maybe_same"] = [dict(x) for x in S.con.execute(
        "SELECT id, name, key email FROM people WHERE user_id=? AND id!=? AND (lower(name)=lower(?) OR (? IS NOT NULL AND name LIKE ? "
        "AND org_id IS ?)) LIMIT 5", (S.user_id, pid, d["name"], first, f"{first}%", d["org_id"]))] if d["name"] else []
    return d


@app.get("/api/people/{pid}")
def get_person(pid: int):
    return person_detail(pid)


@app.patch("/api/people/{pid}")
def patch_person(pid: int, body: dict = Body(...)):
    """Edit anything on a person: name, role, relationship, importance (vip/normal/low), category, phone, notes (About),
    instructions (How to work with them),
    company (org_id, or org_name to pick / create by name). App state only."""
    if body.get("importance") == "auto":   # "Let the rules decide": drop the hand mark, the VIP rules set it again
        body.pop("importance")
        S.con.execute("UPDATE people SET vip_set=NULL WHERE id=? AND user_id=?", (pid, S.user_id))
        vip.apply(S.con, S.user_id, S.internal_domains)
        _rules_changed()
    if "linkedin_url" in body:   # typed by hand (empty = clear); a typed link is never overwritten by the app
        _crm(profiles.set_linkedin, pid, body.pop("linkedin_url"))
    _crm(crm.update_person, pid, body)
    if "importance" in body:     # VIP counts as an "important" sender rule
        S.con.execute("UPDATE people SET vip_set='user', vip_reason=NULL WHERE id=?", (pid,))   # by hand: rules leave it
        _rules_changed()
    return person_detail(pid)


@app.post("/api/people/{pid}/emails")
def add_person_email(pid: int, body: dict = Body(...)):
    _crm(crm.add_email, pid, body.get("email"))
    return person_detail(pid)


@app.delete("/api/people/{pid}/emails/{email}")
def remove_person_email(pid: int, email: str):
    new = _crm(crm.remove_email, pid, email)
    return {**person_detail(pid), "split_to": new}


@app.post("/api/people/{pid}/merge")
def merge_person(pid: int, body: dict = Body(...)):
    into = body.get("into")
    if not isinstance(into, int):
        raise HTTPException(400, "into (person id) is required")
    _crm(crm.merge, pid, into)
    return person_detail(into)


@app.post("/api/people/{pid}/profile")
def post_person_profile(pid: int):
    """Write a profile of this person from the web (Claude + web search) and our mail. Costs a Claude call; only on click."""
    try:
        _crm(profiles.run, pid)
    except RuntimeError as e:
        raise HTTPException(409, str(e))
    return person_detail(pid)


@app.get("/api/profiles/candidates")
def profile_candidates(scope: str = "both"):
    """VIPs and / or leads (external) for a batch profile run; `fresh` = profiled in the last 90 days (skipped)."""
    rows = _crm(profiles.candidates, scope, S.internal_domains)
    return {"people": rows, "todo": sum(1 for r in rows if not r["fresh"]), "avg_usd": profiles.avg_cost(S.con, S.user_id),
            "ai_ready": bool(os.getenv("ANTHROPIC_API_KEY"))}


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
    dedup = body.get("dedup_key") or f"manual:{body.get('gmail_thread_id')}:{body['title']}"
    cur = S.con.execute("INSERT OR IGNORE INTO tasks(user_id,thread_id,source_message_id,org_id,title,next_action,priority,owner,due_date,"
                        "waiting_on,status,notes,dedup_key) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                        (S.user_id, tid, body.get("source_message_id"), body.get("org_id", oid), body["title"], body.get("next_action"),
                         body.get("priority", "P2"), body.get("owner"), body.get("due_date"), body.get("waiting_on"),
                         body.get("status", "Open"), body.get("notes"), dedup))
    if cur.rowcount == 1:
        return {"id": cur.lastrowid, "created": True}
    row = S.con.execute("SELECT id FROM tasks WHERE user_id=? AND dedup_key=?", (S.user_id, dedup)).fetchone()
    return {"id": row[0] if row else None, "created": False}


@app.patch("/api/tasks/{kid}")
def patch_task(kid: int, body: dict = Body(...)):
    for f in ("title", "next_action", "priority", "owner", "due_date", "waiting_on", "status", "notes"):
        if f in body:
            S.con.execute(f"UPDATE tasks SET {f}=?, updated_at=strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE id=? AND user_id=?",
                          ((body[f] or None) if f == "due_date" else body[f], kid, S.user_id))   # cleared date = no date, not ''
    return dict(S.con.execute("SELECT * FROM tasks WHERE id=?", (kid,)).fetchone())


# ---------------- Home ----------------
@app.get("/api/home")
def get_home():
    """Critical tasks, reminders and important emails for today and this week (home.py). No Gmail call, no Claude."""
    reminders.find(S.con, S.mailbox_id, S.user_id, _tz())
    charges.find(S.con, S.mailbox_id, S.user_id)
    me = S.con.execute("SELECT email FROM mailboxes WHERE id=?", (S.mailbox_id,)).fetchone()
    return home.build(S.con, S.user_id, S.mailbox_id, today(), _tz(), S.internal_domains, me[0] if me else None)


@app.get("/api/home/stats")
def get_home_stats():
    """Scorecards and charts on Home. Loaded after the lists: Overlooked / Waiting on them come from Insights (cached)."""
    me = S.con.execute("SELECT email FROM mailboxes WHERE id=?", (S.mailbox_id,)).fetchone()
    live = lambda xs: [x for x in xs if (x.get("mark") or {}).get("status") != "removed"]  # noqa: E731
    ins = insights()
    return {**home.stats(S.con, S.user_id, S.mailbox_id, today(), _tz(), me[0] if me else None),
            "overlooked": len(live(ins["overlooked"])), "waiting": len(live(ins["waiting_on_them"])),
            "longest_wait": max((x["waiting_days"] for x in live(ins["waiting_on_them"])), default=None)}


@app.get("/api/home/plan/{gid}")
def get_home_plan(gid: str):
    return {"plan": home.get_plan(S.con, S.user_id, gid, today())}


@app.put("/api/home/plan/{gid}")
def put_home_plan(gid: str, body: dict = Body(...)):
    """Today / This week for one conversation. App state only: never changes Gmail."""
    try:
        return home.set_plan(S.con, S.user_id, S.mailbox_id, gid, body.get("when"), today(), now_ms())
    except ValueError as e:
        raise HTTPException(400, str(e))


# ---------------- reminders (Coming up) ----------------
def _tz():
    r = S.con.execute("SELECT timezone FROM mailboxes WHERE id=?", (S.mailbox_id,)).fetchone()
    return (r[0] if r else None) or TZ


@app.get("/api/reminders")
def get_reminders():
    """Dates found in new mail since the last look (plain matching, fast), then the list. No Gmail call."""
    found = reminders.find(S.con, S.mailbox_id, S.user_id, _tz())
    charges.find(S.con, S.mailbox_id, S.user_id)                 # amount + card labels on the cards
    me = S.con.execute("SELECT email FROM mailboxes WHERE id=?", (S.mailbox_id,)).fetchone()
    return {"today": today().isoformat(), "found": found,
            "items": reminders.listing(S.con, S.user_id, today(), me=me[0] if me else None)}


@app.post("/api/reminders")
def add_reminder(body: dict = Body(...)):
    try:
        return reminders.add(S.con, S.user_id, S.mailbox_id, body)
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.post("/api/reminders/find-again")
def find_reminders_again():
    """Read all kept mail again for dates (after a finder change or Scan earlier mail)."""
    return reminders.find(S.con, S.mailbox_id, S.user_id, _tz(), again=True)


@app.patch("/api/reminders/{rid}")
def patch_reminder(rid: int, body: dict = Body(...)):
    try:
        r = reminders.update(S.con, S.user_id, rid, body)
    except ValueError as e:
        raise HTTPException(400, str(e))
    if not r:
        raise HTTPException(404, "No such reminder.")
    return r


@app.post("/api/reminders/{rid}/task")
def reminder_task(rid: int):
    r = reminders.make_task(S.con, S.user_id, rid)
    if not r:
        raise HTTPException(404, "No such reminder.")
    return r


@app.post("/api/reminders/{rid}/skip")
def reminder_skip(rid: int):
    try:
        return reminders.skip_like(S.con, S.user_id, rid)
    except ValueError as e:
        raise HTTPException(400, str(e))


# ---------------- search ----------------
FILTERS = re.compile(r"\b(from|account|before|after):(\S+)")


SEMANTIC_MAX_DISTANCE = float(os.getenv("SEMANTIC_MAX_DISTANCE", "0.55"))   # cosine; farther = not about this
COLS = "m.gmail_message_id, t.gmail_thread_id, t.subject, m.from_name, m.internal_ms, o.name org"
JOINS = "JOIN threads t ON t.id=m.thread_id LEFT JOIN organizations o ON o.id=t.org_id"


def _search_filters(filt):
    sql, args = "", []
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
    return sql, args


def _per_thread(rows, limit):
    seen, out = set(), []
    for r in rows:
        if r["gmail_thread_id"] not in seen:
            seen.add(r["gmail_thread_id"])
            out.append(dict(r))
            if len(out) >= limit:
                break
    return out


@app.get("/api/search")
def search(q: str, mode: str = "smart", limit: int = 30):
    """smart = words (any, prefix) + meaning, merged per conversation; exact = every word; meaning = by meaning only."""
    filt = dict(FILTERS.findall(q))
    words = [w for w in re.findall(r"[\w@.-]+", FILTERS.sub(" ", q)) if len(w) > 1]
    sem_on = semantic.enabled(S.con, S.user_id) and S.embedder is not None
    if mode == "meaning" and not sem_on:
        mode = "smart"          # meaning is off or not ready: word matches instead
    info = {"mode": mode, "semantic": sem_on, "index": semantic.counts(S.con, S.mailbox_id) if sem_on else None}
    if not words and not filt:
        return {"results": [], **info}
    stop = {"what", "did", "we", "the", "a", "an", "about", "to", "of", "and", "is", "for", "on", "in", "with", "who", "how", "when"}
    terms = [w for w in words if w.lower() not in stop] or words
    fsql, fargs = _search_filters(filt)
    kw, fts = [], ""
    if mode != "meaning" and terms:
        if mode == "exact":
            fts = " ".join('"' + w.replace('"', "") + '"' for w in terms)
        else:
            fts = " OR ".join('"' + w.replace('"', "") + '"*' for w in terms)
        sql = (f"SELECT {COLS}, snippet(messages_fts, 1, '[', ']', ' … ', 18) snip, bm25(messages_fts) rank "
               f"FROM messages_fts JOIN messages m ON m.id=messages_fts.rowid {JOINS} "
               f"WHERE messages_fts MATCH ? AND m.mailbox_id=?{fsql} ORDER BY rank LIMIT ?")
        kw = _per_thread(S.con.execute(sql, [fts, S.mailbox_id, *fargs, limit * 3]), limit)
    sem = []
    if mode in ("smart", "meaning") and sem_on and words:
        near = semantic.nearest(S.con, S.embedder, S.mailbox_id, " ".join(words), k=200 if filt else limit * 4)
        cap = SEMANTIC_MAX_DISTANCE if mode == "smart" else SEMANTIC_MAX_DISTANCE + 0.15
        near = [(mid, d) for mid, d in near if d <= cap]
        if near:
            dist = dict(near)
            rows = S.con.execute(f"SELECT m.id, {COLS}, m.snippet snip FROM messages m {JOINS} "
                                 f"WHERE m.id IN ({','.join('?' * len(near))}) AND m.mailbox_id=?{fsql}",
                                 [*dist, S.mailbox_id, *fargs]).fetchall()
            rows = sorted(rows, key=lambda r: dist[r["id"]])
            sem = _per_thread(rows, limit)
            for r in sem:
                r["distance"] = round(dist[r.pop("id")], 3)
    if mode == "exact" or not sem:
        out = [{**r, "match": "words"} for r in kw]
    elif mode == "meaning" or not kw:
        out = [{**r, "match": "meaning"} for r in sem]
    else:   # reciprocal-rank fusion per conversation (D7); keep the keyword row for its highlighted snippet
        score, best, how = defaultdict(float), {}, defaultdict(set)
        for name, lst in (("words", kw), ("meaning", sem)):
            for n, r in enumerate(lst):
                score[r["gmail_thread_id"]] += 1 / (60 + n)
                best.setdefault(r["gmail_thread_id"], r)
                how[r["gmail_thread_id"]].add(name)
        order = sorted(score, key=lambda t: -score[t])[:limit]
        out = [{**best[t], "match": "both" if len(how[t]) == 2 else next(iter(how[t]))} for t in order]
    return {"results": out, "query": fts, **info}


@app.post("/api/settings/semantic")
def set_semantic(body: dict = Body(...)):
    """Search by meaning on/off (D8). Off = keyword only; vectors already made are kept."""
    if not semantic.available(S.con):
        raise HTTPException(400, "Search by meaning is not available on this server.")
    semantic.set_enabled(S.con, S.user_id, bool(body.get("enabled")))
    _index()
    return semantic_status()


@app.get("/api/settings/semantic")
def semantic_status():
    st = dict(S.indexer.state) if S.indexer else {}
    return {"available": semantic.available(S.con), "enabled": semantic.enabled(S.con, S.user_id),
            "model": S.embedder.name if S.embedder else None, **semantic.counts(S.con, S.mailbox_id),
            "running": st.get("running", False), "error": st.get("error")}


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
    _rules_changed()
    return get_playbook()


@app.patch("/api/playbook/rules/{rid}")
def patch_rule(rid: int, body: dict = Body(...)):
    for f in ("treatment", "note", "enabled", "pattern"):
        if f in body:
            S.con.execute(f"UPDATE sender_rules SET {f}=? WHERE id=? AND user_id=?", (body[f], rid, S.user_id))
    _rules_changed()
    return get_playbook()


@app.delete("/api/playbook/rules/{rid}")
def delete_rule(rid: int):
    S.con.execute("DELETE FROM sender_rules WHERE id=? AND user_id=?", (rid, S.user_id))
    _rules_changed()
    return get_playbook()


# ---------------- My assistant (017) ----------------
def _assistant_run(trigger, con=None):
    con = con or S.con
    res = assistant.run(con, S.user_id, S.mailbox_id, S.internal_domains, now_ms(), trigger)
    if set(res.get("changed") or ()) & {"vip", "company_type"}:
        vip.apply(con, S.user_id, S.internal_domains)    # a new company type can make its people VIP
        _rules_changed()
    elif res.get("changed"):
        S.insights_cache = {}
    return res


def _assistant(fn, *a):
    try:
        return fn(S.con, S.user_id, *a)
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.get("/api/assistant")
def get_assistant():
    """My assistant: instructions, what it did (with Undo), ideas, the daily Claude cap and today's spend."""
    return assistant.state(S.con, S.user_id)


@app.put("/api/assistant/settings")
def assistant_settings(body: dict = Body(...)):
    """{on: bool, cap: dollars per day for Claude}."""
    _assistant(assistant.settings, body)
    return get_assistant()


@app.post("/api/assistant/understand")
def assistant_understand(body: dict = Body(...)):
    """How the plain rules read a sentence (shown before it is saved)."""
    p = assistant.understand(S.con, S.user_id, body.get("text", ""))
    return {"said": p["said"], "clear": p["clear"]}


@app.post("/api/assistant/instructions")
def add_instruction(body: dict = Body(...)):
    """Add an instruction and follow it at once on recent mail. App state only; Gmail steps wait in Review."""
    _assistant(assistant.add, body.get("text"), body.get("engine", "auto"))
    run = _assistant_run("instruction")
    return {**get_assistant(), "run": run}


@app.patch("/api/assistant/instructions/{iid}")
def patch_instruction(iid: int, body: dict = Body(...)):
    _assistant(assistant.update, iid, body)
    run = _assistant_run("instruction")
    return {**get_assistant(), "run": run}


@app.delete("/api/assistant/instructions/{iid}")
def delete_instruction(iid: int):
    _assistant(assistant.delete, iid)
    return get_assistant()


@app.post("/api/assistant/run")
def run_assistant():
    run = _assistant_run("button")
    return {**get_assistant(), "run": run}


@app.post("/api/assistant/actions/{aid}/undo")
def undo_assistant(aid: int):
    kind = _assistant(assistant.undo, aid)
    if kind in ("vip", "company_type"):
        vip.apply(S.con, S.user_id, S.internal_domains)
        _rules_changed()
    S.insights_cache = {}
    return get_assistant()


@app.post("/api/assistant/ideas/dismiss")
def dismiss_assistant_idea(body: dict = Body(...)):
    _assistant(assistant.dismiss_idea, body.get("text", ""))
    return get_assistant()


# ---------------- VIP rules (automatic VIP) ----------------
@app.get("/api/vip")
def get_vip():
    """Playbook → Important people: your VIP rules, the app's suggested rules, who is VIP and why."""
    return vip.state(S.con, S.user_id, S.internal_domains)


def _vip_do(fn, *a):
    try:
        fn(S.con, S.user_id, *a)
    except vip.RuleError as e:
        raise HTTPException(400, str(e))
    changed = vip.apply(S.con, S.user_id, S.internal_domains)
    if changed["added"] or changed["removed"]:
        _rules_changed()             # VIP mail is never junk: re-check saved mail (D42)
    return {**get_vip(), "changed": changed}


@app.post("/api/vip/rules")
def add_vip_rule(body: dict = Body(...)):
    """{match_type: org|domain|role|org_kind|writes_often, value, note?, source?}. App state only."""
    return _vip_do(vip.add_rule, body.get("match_type"), body.get("value"), body.get("note"),
                   "app" if body.get("source") == "app" else "user")


@app.patch("/api/vip/rules/{rid}")
def patch_vip_rule(rid: int, body: dict = Body(...)):
    return _vip_do(vip.update_rule, rid, body)


@app.delete("/api/vip/rules/{rid}")
def delete_vip_rule(rid: int):
    return _vip_do(vip.delete_rule, rid)


@app.post("/api/vip/suggestions/dismiss")
def dismiss_vip_suggestion(body: dict = Body(...)):
    return _vip_do(vip.dismiss, body.get("match_type"), body.get("value"))


@app.post("/api/vip/understand")
def understand_vip(body: dict = Body(...)):
    """Plain words → proposed rules with who they would add. Nothing is saved until the user adds one."""
    return {"rules": vip.understand(S.con, S.user_id, body.get("text", ""), S.internal_domains)}


def _rules_changed():
    """Re-apply the sender rules to every saved conversation in the background (D42): junk / kept, Insights, People."""
    S.insights_cache = {}
    if S.job:
        S.job.start("rules")


@app.post("/api/playbook/apply-rules")
def apply_rules_now():
    """Re-apply the rules now (also runs on its own after every rule change and every update)."""
    if S.job and not S.job.start("rules"):
        return {**sync_state(), "queued": True}
    return sync_state()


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
        _rules_changed()
    return {"rules": [dict(zip(("match_type", "pattern", "treatment", "note"), r)) for r in rules], "applied": bool(body.get("apply"))}


# ---------------- learned topics ----------------
def _topic(key):
    t = S.con.execute("SELECT * FROM topics WHERE user_id=? AND key=?", (S.user_id, key)).fetchone()
    if not t:
        raise HTTPException(404, "No such topic")
    return dict(t)


@app.get("/api/topics")
def list_topics():
    out = []
    for r in S.con.execute("SELECT id, key, title, query, category, engine, learned_at, last_message_ms, version FROM topics "
                           "WHERE user_id=? ORDER BY COALESCE(category,'~'), title", (S.user_id,)):
        t = dict(r)
        rows = topics.topic_rows(S.con, S.mailbox_id, t)
        t["new_emails"] = topics.stale(S.con, S.mailbox_id, t, rows)
        f = topics.facts(S.con, S.mailbox_id, rows, S.my_emails, topics.hidden_people(S.con, t["id"]))
        t["summary"] = {k: f[k] for k in ("last_ms", "last_from", "first_ms", "emails", "conversations", "open")} if f else None
        if f:
            t["summary"]["people"] = [p["name"] for p in f["people"][:4]]
        t["analyses"] = S.con.execute("SELECT COUNT(*) FROM topic_analyses WHERE topic_id=?", (t["id"],)).fetchone()[0]
        out.append(t)
    return out


@app.get("/api/topics/{key}")
def get_topic(key: str):
    t = _topic(key)
    rows = topics.topic_rows(S.con, S.mailbox_id, t)
    t["new_emails"] = topics.stale(S.con, S.mailbox_id, t, rows)
    t["facts"] = topics.facts(S.con, S.mailbox_id, rows, S.my_emails, topics.hidden_people(S.con, t["id"]))
    if t["facts"]:
        for p in t["facts"]["people"] + t["facts"]["hidden_people"]:
            p["category"] = crm.effective_category(p["category_set"], p["kind"],
                                                   crm.is_internal(p["email"], p["kind"], S.internal_domains))
    pinned, taken_out = topics.topic_threads(S.con, t["id"])
    t["pinned"], t["taken_out"] = pinned, sorted(taken_out)
    t["revisions"] = [dict(r) for r in S.con.execute("SELECT version, learned_at FROM topic_revisions WHERE topic_id=? "
                                                     "ORDER BY version DESC", (t["id"],))]
    t["analyses"] = [dict(r) for r in S.con.execute("SELECT * FROM topic_analyses WHERE topic_id=? ORDER BY id DESC", (t["id"],))]
    return t


@app.post("/api/topics/learn")
def learn_topic(body: dict = Body(...)):
    """Learn (or re-learn) a topic. `threads` pins conversations to it (e.g. Add to topic from Insights)."""
    # `key`: Learn again on an existing topic; its current name wins, so a page left open before a rename makes no copy.
    title = _topic(body["key"])["title"] if body.get("key") else (body.get("title") or "").strip()
    if not title:
        raise HTTPException(400, "Give the topic a name")
    if body.get("create") and topics.find_key(S.con, S.user_id, title):      # Topics → Create never overwrites a topic
        raise HTTPException(409, "A topic with this name already exists")
    query = body.get("query")
    if not (query or "").strip():
        # No words: an existing topic keeps its own (a "new" topic with a taken name must not wipe them; Remove word
        # matches = PUT). Empty words never fall back to the name:
        # "Deel Expenses" as words matched every email about any expenses (user, 2026-11-29).
        old = S.con.execute("SELECT query FROM topics WHERE user_id=? AND key=?", (S.user_id, topics.find_key(S.con, S.user_id, title))).fetchone()
        query = old[0] if old else ""
    r = topics.learn(S.con, S.user_id, S.mailbox_id, title, query.strip(), use_ai=body.get("use_ai"),
                     pin=body.get("threads") or ())
    if not r["ok"]:
        raise HTTPException(404, r["detail"])
    if body.get("category") is not None:
        S.con.execute("UPDATE topics SET category=? WHERE id=?", (body["category"] or None, r["topic"]["id"]))
        r["topic"]["category"] = body["category"] or None
    return r


@app.put("/api/topics/{key}")
def edit_topic(key: str, body: dict = Body(...)):
    """Edit the brief (versioned), the category, what to look for, or the name (`title`)."""
    t = _topic(key)
    if "title" in body:
        title = (body.get("title") or "").strip()
        if not title:
            raise HTTPException(400, "Give the topic a name")
        if topics.find_key(S.con, S.user_id, title) not in (None, key):
            raise HTTPException(409, "Another topic already has this name")
        new_key = topics.free_key(S.con, S.user_id, title, own=key)      # the key follows the name
        S.con.execute("UPDATE topics SET title=?, key=? WHERE id=?", (title, new_key, t["id"]))
        S.con.execute("UPDATE work_types SET topic_key=? WHERE user_id=? AND topic_key=?", (new_key, S.user_id, key))
        key = new_key
    if "brief_md" in body:
        S.con.execute("INSERT OR REPLACE INTO topic_revisions VALUES (?,?,?,?)", (t["id"], t["version"], t["brief_md"], t["learned_at"]))
        S.con.execute("UPDATE topics SET brief_md=?, engine='edited', version=version+1 WHERE id=?", (body["brief_md"], t["id"]))
    if "category" in body:
        S.con.execute("UPDATE topics SET category=? WHERE id=?", (body["category"] or None, t["id"]))
    if "query" in body:
        S.con.execute("UPDATE topics SET query=? WHERE id=?", ((body["query"] or "").strip(), t["id"]))
    return get_topic(key)


@app.post("/api/topics/{key}/threads")
def topic_thread(key: str, body: dict = Body(...)):
    """Add a conversation to a topic, or take it out (`remove: true`) when the words matched it by mistake."""
    t = _topic(key)
    gid = body.get("gmail_thread_id")
    if not gid:
        raise HTTPException(400, "gmail_thread_id is required")
    S.con.execute("INSERT INTO topic_threads(topic_id,gmail_thread_id,excluded) VALUES (?,?,?) "
                  "ON CONFLICT(topic_id,gmail_thread_id) DO UPDATE SET excluded=excluded.excluded",
                  (t["id"], gid, 1 if body.get("remove") else 0))
    return get_topic(key)


@app.post("/api/topics/{key}/people")
def topic_person(key: str, body: dict = Body(...)):
    """One person on a topic's People involved. `action`:
    hide / show — list them apart (their conversations stay);
    take_out — take out every conversation of this topic they are in (and hide them);
    move — the same, and add those conversations to the topic `to` (by key)."""
    t = _topic(key)
    email = (body.get("email") or "").strip().lower()
    action = body.get("action")
    if not email or action not in ("hide", "show", "take_out", "move"):
        raise HTTPException(400, "email and action (hide, show, take_out, move) are required")
    if action == "show":
        S.con.execute("DELETE FROM topic_people_hidden WHERE topic_id=? AND email=?", (t["id"], email))
        return get_topic(key)
    to = _topic(body.get("to") or "") if action == "move" else None      # check before anything is changed
    if to and to["id"] == t["id"]:
        raise HTTPException(400, "Pick another topic")
    S.con.execute("INSERT OR IGNORE INTO topic_people_hidden(topic_id,email) VALUES (?,?)", (t["id"], email))
    if action in ("take_out", "move"):
        f = topics.facts(S.con, S.mailbox_id, topics.topic_rows(S.con, S.mailbox_id, t), S.my_emails)
        gids = next((p["threads"] for p in (f["people"] if f else []) if p["email"] == email), [])
        for g in gids:
            S.con.execute("INSERT INTO topic_threads(topic_id,gmail_thread_id,excluded) VALUES (?,?,1) "
                          "ON CONFLICT(topic_id,gmail_thread_id) DO UPDATE SET excluded=1", (t["id"], g))
            if to:
                S.con.execute("INSERT INTO topic_threads(topic_id,gmail_thread_id,excluded) VALUES (?,?,0) "
                              "ON CONFLICT(topic_id,gmail_thread_id) DO UPDATE SET excluded=0", (to["id"], g))
    return get_topic(key)


@app.delete("/api/topics/{key}")
def delete_topic(key: str):
    t = _topic(key)
    S.con.execute("DELETE FROM topics WHERE id=?", (t["id"],))
    return {"deleted": key}


# ---------------- Teach AI ----------------
@app.get("/api/teach")
def list_teachings():
    return teach.all_(S.con, S.user_id)


@app.get("/api/teach/lookup")
def teach_lookup(term: str):
    """What the app already knows about a term: your teaching, a learned topic, emails that mention it."""
    return teach.lookup(S.con, S.user_id, S.mailbox_id, term)


@app.post("/api/teach")
def post_teach(body: dict = Body(...)):
    """Save what the AI should know about a term (versioned). App state only — never changes Gmail."""
    try:
        return teach.save(S.con, S.user_id, body.get("term"), body.get("body_md"), body.get("aliases") or "",
                          body.get("gmail_thread_id"), body.get("kind") or "term")
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.delete("/api/teach/{key}")
def delete_teach(key: str):
    S.con.execute("DELETE FROM teachings WHERE user_id=? AND key=?", (S.user_id, key))
    return {"deleted": key}


# ---------------- How I reply (learned from sent mail) ----------------
@app.get("/api/style")
def get_style():
    """What the app counted from the mail you sent (no AI), plus the style it learned. Never changes Gmail."""
    return reply_style.get(S.con, S.mailbox_id, S.user_id, S.internal_domains, S.my_emails, TZ, now_ms())


@app.post("/api/style/learn")
def learn_style():
    """Claude reads a sample of your replies and saves your style as 'How I write' lessons (facts only without an API
    key). Text only: nothing is written to Gmail."""
    try:
        return reply_style.learn(S.con, S.mailbox_id, S.user_id, S.internal_domains, S.my_emails, TZ, now_ms=now_ms())
    except ValueError as e:
        raise HTTPException(400, str(e))
    except RuntimeError as e:
        raise HTTPException(502, str(e))


# ---------------- Knowledge pages (teach from sources) ----------------
def _knowledge_call(fn, *a, **kw):
    from . import knowledge
    try:
        out = getattr(knowledge, fn)(S.con, S.user_id, *a, **kw)
    except LookupError as e:
        raise HTTPException(404, str(e))
    except ValueError as e:
        raise HTTPException(400, str(e))
    return out


@app.get("/api/knowledge/{key}")
def get_knowledge(key: str):
    out = _knowledge_call("detail", key)
    if not out:
        raise HTTPException(404, "Nothing taught under that name yet.")
    return out


@app.post("/api/knowledge")
def start_knowledge(body: dict = Body(...)):
    """Create (or open) the knowledge page for a term, even before you write notes."""
    return _knowledge_call("ensure", body.get("term"))


@app.post("/api/knowledge/{key}/sources")
def add_knowledge_source(key: str, body: dict = Body(...)):
    """Add a local file, a folder (its files that name the term, unless only_matching is false) or a web page.
    Read-only: the app only reads the file or page."""
    return _knowledge_call("add_source", key, body.get("location") or "", bool(body.get("only_matching", True)))


@app.delete("/api/knowledge/{key}/sources/{sid}")
def delete_knowledge_source(key: str, sid: int):
    _knowledge_call("remove_source", key, sid)
    return _knowledge_call("detail", key)


@app.post("/api/knowledge/{key}/learn")
def learn_knowledge(key: str, body: dict = Body(default={})):
    """Re-read the sources and write the knowledge page (Claude when ANTHROPIC_API_KEY is set)."""
    return _knowledge_call("learn", S.mailbox_id, key, use_ai=(body or {}).get("use_ai"))


@app.put("/api/knowledge/{key}/page")
def edit_knowledge_page(key: str, body: dict = Body(...)):
    return _knowledge_call("edit_page", key, body.get("page_md") or "")


# ---------------- AI wizard ----------------
@app.get("/api/wizard/prompts")
def wizard_prompts():
    return {"prompts": [dict(r) for r in S.con.execute("SELECT * FROM ai_prompts WHERE user_id=? ORDER BY id", (S.user_id,))],
            "categories": wizard.CATEGORIES, "ai_ready": bool(os.getenv("ANTHROPIC_API_KEY"))}


@app.put("/api/wizard/prompts/{key}")
def put_wizard_prompt(key: str, body: dict = Body(...)):
    """Create or change one of your prompts. Body: title, body, category, web."""
    if not (body.get("title") or "").strip() or not (body.get("body") or "").strip():
        raise HTTPException(400, "A prompt needs a title and text")
    key = re.sub(r"[^a-z0-9_]+", "_", key.lower()).strip("_") or "prompt"
    S.con.execute("INSERT INTO ai_prompts(user_id,key,title,category,body,web) VALUES (?,?,?,?,?,?) "
                  "ON CONFLICT(user_id,key) DO UPDATE SET title=excluded.title, category=excluded.category, body=excluded.body, "
                  "web=excluded.web, version=version+1, updated_at=strftime('%Y-%m-%dT%H:%M:%SZ','now')",
                  (S.user_id, key, body["title"].strip(), body.get("category") or None, body["body"], int(bool(body.get("web")))))
    return wizard_prompts()


@app.delete("/api/wizard/prompts/{key}")
def delete_wizard_prompt(key: str):
    S.con.execute("DELETE FROM ai_prompts WHERE user_id=? AND key=?", (S.user_id, key))
    return wizard_prompts()


@app.post("/api/topics/{key}/analyze")
def analyze_topic(key: str, body: dict = Body(...)):
    """Run a wizard prompt over the topic's emails (Claude; reads only). Body: prompt_key, title, body, web."""
    t = _topic(key)
    p = S.con.execute("SELECT * FROM ai_prompts WHERE user_id=? AND key=?", (S.user_id, body.get("prompt_key"))).fetchone()
    text = body.get("body") or (p["body"] if p else "")
    title = body.get("title") or (p["title"] if p else "Custom prompt")
    web = body.get("web", bool(p["web"]) if p else False)
    if not text.strip():
        raise HTTPException(400, "Pick a prompt or write one")
    try:
        a = wizard.run(S.con, S.mailbox_id, t, title, text, web=web, my_emails=S.my_emails, prompt_key=body.get("prompt_key"))
    except RuntimeError as e:
        raise HTTPException(409, str(e))
    return a


@app.delete("/api/topics/{key}/analyses/{aid}")
def delete_analysis(key: str, aid: int):
    t = _topic(key)
    S.con.execute("DELETE FROM topic_analyses WHERE id=? AND topic_id=?", (aid, t["id"]))
    return get_topic(key)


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
