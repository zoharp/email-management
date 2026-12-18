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

from urllib.parse import quote
from . import actions, ai_usage, amounts, analysis, assistant, attachments, auth, brief, customers, cards, datasources, deals, charges, crm, drafts, groups, handling, keyfacts, links, notes, home, topic_extract, mailhtml, models, orgsite, orgsort, people_stats, person_brief, playbook, profiles, recipients, reminders, reply_style, review, sales, semantic, sending, signatures, smartsearch, spelling, summaries, tasklink, teach, topics, vip, wizard, writing_coach
from .db import ThreadCon, connect
from .gmail.base import GmailBusy, WritesNotAllowed
from .refresh import scanned_from as scan_start
from .syncjob import AutoRefresh, SyncJob

VERSION = "0.1.104"
ROOT = Path(__file__).resolve().parents[2]
MODE = os.getenv("GMAIL_MODE", "fake").strip().lower()   # cmd `set X=y && ...` keeps a trailing space
ACCESS_KEY = os.getenv("APP_ACCESS_KEY", "")
TZ = os.getenv("MAIL_TZ", "America/New_York")


class State:
    con = None
    adapter = None
    quick = None          # live: the connection for the user's clicks (no scan pauses)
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
        S.con = ThreadCon(db_file)                    # one connection per request thread (R109)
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
        from .shared_names import fix_people
        fix_people(S.con, S.user_id)                 # support@ / info@ named after the team, not one sender (R242)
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
    amounts.fix_saved(S.con, S.user_id)               # once: "19K EUR" → "19,000 EUR" in saved summaries (R208)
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
        # The user's clicks get their own connection: never queued behind the scan's "too fast" pauses
        S.quick = LiveGmail(creds, dcreds, mcreds, ocreds, notify=lambda t: None, quick=True)
    except Exception:  # noqa: BLE001 — no token, or Google revoked it: the app stays browsable
        S.adapter = S.quick = None
    return S.adapter is not None


def _click():
    """The Gmail connection for something the user just clicked (Send, previews, Move to Handled, Undo, Formatted)."""
    return getattr(S, "quick", None) or S.adapter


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


@app.exception_handler(GmailBusy)
def _gmail_busy(request, e):
    """A click's Gmail read was refused or got no answer: say so now instead of waiting minutes. Nothing changed."""
    return JSONResponse({"detail": str(e)}, status_code=503)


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
    outgoing=1 (Allow sending): asks for gmail.send only, kept as its own send token (D70)."""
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


def _first_days(body):
    """Review's period → days for SyncJob (R227): False = not given, None = all Inbox."""
    key = (body or {}).get("first")
    return {"today": 0, "7d": 7, "30d": 30, "90d": 90, "backlog": None}.get(key, False) if key else False


@app.post("/api/sync")
def start_sync(body: dict | None = Body(None)):
    """Scan now; with {"from": "YYYY-MM-DD"} reads the earlier mail back to that date (read-only).
    {"quiet": true} (Review opened, R148): a quick update from Gmail; the screens are not reloaded, Review drops
    conversations already moved to Trash / Handled. Skipped (no error) when one is running or the last ran < 2 min ago.
    {"first": "today" | "7d" | "30d" | "90d" | "backlog"} = Review's period: its Inbox mail is read first (R227)."""
    first = _first_days(body)
    if body and body.get("quiet"):
        st = sync_state()
        last = st.get("last_sync_at")
        recent = bool(last) and time.time() - dt.datetime.strptime(last[:19], "%Y-%m-%dT%H:%M:%S").replace(
            tzinfo=dt.timezone.utc).timestamp() < 120
        if st.get("running") or recent or (MODE == "live" and S.adapter is None) or not S.job.start("review", first_days=first):
            return {**sync_state(), "skipped": True}
        return sync_state()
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
    if not S.job.start("earlier" if since else "button", since=since, first_days=first):
        raise HTTPException(409, "A scan is already running.")
    if S.auto:
        S.auto.next_at = time.time() + S.auto.minutes * 60
    return sync_state()


@app.get("/api/stars")
def get_stars():
    """{gmail_thread_id: star type}; the screens show the icon wherever a conversation is listed (Star.jsx)."""
    return analysis.star_map(S.con, S.mailbox_id)


@app.get("/api/thread-topics")
def get_thread_topics():
    """{gmail_thread_id: topics}; the screens show the labels wherever a conversation is listed (TopicTag.jsx)."""
    return handling.topic_map(S.con, S.user_id)


@app.get("/api/thread-notes")
def get_thread_notes():
    """{gmail_thread_id: {note, updated_at}}: the user's own note on a conversation (NoteTag.jsx, R219)."""
    return notes.note_map(S.con, S.user_id)


@app.put("/api/thread-notes/{gid}")
def put_thread_note(gid: str, body: dict = Body(...)):
    """{note}: set the note of a conversation; empty text removes it. App only, never Gmail."""
    try:
        return {"note": notes.save(S.con, S.user_id, gid, body.get("note"))}
    except crm.EditError as e:
        raise HTTPException(e.status, str(e))


@app.get("/api/thread-roles")
def get_thread_roles():
    """{gmail_thread_id: 'to' | 'cc' | 'other'}: was I in To or only in Cc of the newest email I got (RoleTag.jsx, R173)."""
    return recipients.thread_map(S.con, S.mailbox_id, S.my_emails)


@app.get("/api/thread-customers")
def get_thread_customers():
    """{gmail_thread_id: [{id, name, kind}]}: which customer each conversation is about (CustomerTag.jsx, R168)."""
    return customers.thread_map(S.con, S.user_id, S.mailbox_id)


@app.get("/api/orgs/{oid}/brief")
def get_org_brief(oid: int):
    """The saved customer summary + how many of its conversations changed since. DB only."""
    v = customers.view(S.con, S.user_id, S.mailbox_id, oid)
    if v is None:
        raise HTTPException(404)
    return v


@app.post("/api/orgs/{oid}/brief")
def post_org_brief(oid: int, body: dict | None = Body(None)):
    """Update the customer summary. {click: true} = the user pressed Summarize; {first: true} = the customer's page may
    write the first one by itself (under the daily limit). Otherwise only a saved summary is brought up to date (D86)."""
    b = body or {}
    try:
        v = customers.update(S.con, S.user_id, S.mailbox_id, oid, click=bool(b.get("click")), first=bool(b.get("first")))
    except Exception as e:  # noqa: BLE001
        logging.getLogger(__name__).warning("customer summary failed: %s", type(e).__name__)
        raise HTTPException(502, "Claude could not write the customer summary. Try again.")
    if v is None:
        raise HTTPException(404)
    return v


# ---------------- links found in mail (R213) ----------------
@app.get("/api/threads/{gid}/links")
def get_thread_links(gid: str):
    """Every http(s) link in one conversation, first written first. Plain, DB only, no Claude."""
    v = links.for_thread(S.con, S.mailbox_id, gid)
    if v is None:
        raise HTTPException(404)
    return v


@app.get("/api/orgs/{oid}/links")
def get_org_links(oid: int, days: int = links.DAYS):
    """Links in the company's mail of the last `days` days (0 = all time), newest first. Plain, DB only."""
    v = links.for_org(S.con, S.user_id, S.mailbox_id, oid, days)
    if v is None:
        raise HTTPException(404)
    return v


@app.get("/api/people/{pid}/links")
def get_person_links(pid: int, days: int = links.DAYS):
    """Links in mail they wrote or you sent them, last `days` days (0 = all time), newest first. Plain, DB only."""
    v = links.for_person(S.con, S.user_id, pid, days)
    if v is None:
        raise HTTPException(404)
    return v


@app.get("/api/orgs/{oid}/deal")
def get_org_deal(oid: int):
    """The saved deal summary of a prospect + how many of its conversations changed since (R207, D100). DB only."""
    v = deals.view(S.con, S.user_id, S.mailbox_id, oid)
    if v is None:
        raise HTTPException(404)
    return v


@app.post("/api/orgs/{oid}/deal")
def post_org_deal(oid: int, body: dict | None = Body(None)):
    """Update the deal summary. {click: true} = the user asked; {first: true} = the Deal tab may write the first one by
    itself under the daily limit. Otherwise only a saved summary is brought up to date."""
    b = body or {}
    try:
        v = deals.update(S.con, S.user_id, S.mailbox_id, oid, click=bool(b.get("click")), first=bool(b.get("first")))
    except Exception as e:  # noqa: BLE001
        logging.getLogger(__name__).warning("deal summary failed: %s", type(e).__name__)
        raise HTTPException(502, "Claude could not write the deal summary. Try again.")
    if v is None:
        raise HTTPException(404)
    return v


@app.get("/api/deals")
def get_deals():
    """Every prospect with whether it has a deal summary and how many conversations changed (Prospects → Deal history for all)."""
    return deals.prospects(S.con, S.user_id, S.mailbox_id)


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
    sales.find(S.con, S.mailbox_id, S.user_id, S.internal_domains)   # and sales conversations (Sales topic / Sales?)
    return review.run_review(S.con, S.user_id, S.mailbox_id, a, b, scope, S.internal_domains, today(), S.my_emails)


@app.post("/api/sales/{gid}")
def post_sales(gid: str, body: dict = Body(...)):
    """Add to Sales (`add: true`) or Not sales (`add: false`) on a Review card (R165). App state only: never Gmail."""
    try:
        return sales.decide(S.con, S.user_id, S.mailbox_id, gid, bool(body.get("add")))
    except ValueError as e:
        raise HTTPException(404, str(e))


@app.post("/api/review/choice")
def post_review_choice(body: dict = Body(...)):
    """Remember the action picked on a Review card. App state only: never Gmail."""
    try:
        review.save_choice(S.con, S.user_id, S.mailbox_id, body.get("gmail_thread_id"), body.get("message_id"), body.get("action"))
    except ValueError as e:
        raise HTTPException(400, str(e))
    return {"ok": True}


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
def post_brief(gid: str, body: dict | None = Body(None)):
    """Add only what is new: reads missing history from Gmail once (read-only), sends Claude only uncovered emails.
    {click: true} = the user pressed Summarize; without it Claude runs only when the brief may write itself (D86)."""
    try:
        v = brief.update(S.con, S.user_id, S.mailbox_id, gid, S.adapter, click=bool((body or {}).get("click")))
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
        "SELECT m.gmail_message_id, m.internal_ms, m.direction, m.from_name, m.from_email, m.reply_to, m.to_emails, m.cc_emails, "
        "m.subject, m.body_text, m.snippet, m.attachments, (SELECT group_concat(label_id) FROM message_labels l WHERE l.message_id=m.id) labels, "
        "p.importance, p.instructions person_notes FROM messages m LEFT JOIN people p ON p.id=m.person_id "
        "WHERE m.thread_id=? AND m.direction!='draft' ORDER BY m.internal_ms", (t["id"],))]
    org = org_detail(t["oid"]) if t["oid"] else None
    tasks = [dict(r) for r in S.con.execute("SELECT * FROM tasks WHERE thread_id=? ORDER BY due_date", (t["id"],))]
    tone = S.con.execute("SELECT body_md FROM playbook_pages WHERE user_id=? AND key='tone'", (S.user_id,)).fetchone()
    names = analysis.label_names(S.con, S.mailbox_id)
    ids = sorted({x for m in msgs for x in (m["labels"] or "").split(",") if x})
    for m in msgs:
        m["label_names"] = analysis.display_labels((m["labels"] or "").split(","), names)
        m["attachments"] = None if m["attachments"] is None else json.loads(m["attachments"])   # None = not read yet (R152)
    notes = [dict(r) for r in S.con.execute("SELECT kind, status, note, updated_at FROM insight_marks WHERE user_id=? AND "
                                             "gmail_thread_id=? AND note IS NOT NULL AND note!=''", (S.user_id, gid))]
    in_topics = [dict(r) for r in S.con.execute("SELECT t.id, t.key, t.title, t.category, t.icon FROM topic_threads tt JOIN topics t ON "
                                                 "t.id=tt.topic_id WHERE tt.gmail_thread_id=? AND tt.excluded=0 AND t.user_id=?",
                                                 (gid, S.user_id))]
    taught = teach.relevant(S.con, S.user_id, t["subject"], *(m["body_text"] or m["snippet"] or "" for m in msgs))
    people_cards = cards.for_thread(S.con, S.user_id, msgs, S.my_emails)
    mine = recipients.my_addresses(S.con, S.mailbox_id, S.my_emails)
    for m in msgs:
        m["my_role"] = recipients.role(m["to_emails"], m["cc_emails"], mine) if m["direction"] == "in" else None
        m["rcpt"] = recipients.listing(S.con, m["to_emails"], m["cc_emails"], mine)
    return {"thread": dict(t), "messages": msgs, "labels": analysis.display_labels(ids, names), "notes": notes, "cards": people_cards,
            "topics": in_topics, "taught": taught, "org": org, "tasks": tasks, "tone": tone[0] if tone else ""}


@app.get("/api/messages/{mid}/formatted")
def message_formatted(mid: str):
    """The email as its sender formatted it, read from Gmail now and cleaned (D72). Nothing is stored."""
    if not S.con.execute("SELECT 1 FROM messages WHERE mailbox_id=? AND gmail_message_id=?", (S.mailbox_id, mid)).fetchone():
        raise HTTPException(404, "No such email")
    if not S.adapter:
        raise HTTPException(409, "Gmail is not connected. Connect it in Settings to see the formatted email.")
    try:
        out = mailhtml.view(_click(), mid)
    except KeyError:
        raise HTTPException(404, "This email is no longer in Gmail.")
    except Exception as e:  # noqa: BLE001 — error type only: no email content in logs
        logging.warning("formatted view failed: %s", type(e).__name__)
        raise HTTPException(502, "Gmail did not answer. Try again in a moment.")
    return JSONResponse(out, headers={"Cache-Control": "no-store"})


def _own_message(mid: str):
    if not S.con.execute("SELECT 1 FROM messages WHERE mailbox_id=? AND gmail_message_id=?", (S.mailbox_id, mid)).fetchone():
        raise HTTPException(404, "No such email")
    if not S.adapter:
        raise HTTPException(409, "Gmail is not connected. Connect it in Settings to open attachments.")


@app.get("/api/messages/{mid}/attachments")
def message_attachments(mid: str):
    """The files attached to an email (R152). Saved at scan time; email saved earlier is read from Gmail once, then saved."""
    have = attachments.load(S.con, S.mailbox_id, mid)
    if have is not None:
        return have
    _own_message(mid)
    try:
        return attachments.read_and_save(S.con, _click(), S.mailbox_id, mid)
    except KeyError:
        raise HTTPException(404, "This email is no longer in Gmail.")
    except GmailBusy:
        raise HTTPException(503, "Gmail is busy right now. Try again in a minute.")
    except Exception as e:  # noqa: BLE001 — error type only: no email content in logs
        logging.warning("attachment list failed: %s", type(e).__name__)
        raise HTTPException(502, "Gmail did not answer. Try again in a moment.")


@app.get("/api/messages/{mid}/attachments/{part}")
def message_attachment(mid: str, part: str, download: int = 0):
    """One attached file, read from Gmail now, never stored. PDFs, pictures and plain text open in the tab; anything else
    (HTML, SVG, Office files…) is downloaded, so no file ever runs as this app."""
    _own_message(mid)
    try:
        name, mime, data = attachments.fetch(_click(), mid, part)
    except KeyError:
        raise HTTPException(404, "This file is no longer in Gmail.")
    except GmailBusy:
        raise HTTPException(503, "Gmail is busy right now. Try again in a minute.")
    except Exception as e:  # noqa: BLE001
        logging.warning("attachment read failed: %s", type(e).__name__)
        raise HTTPException(502, "Gmail did not answer. Try again in a moment.")
    inline = mime in attachments.INLINE and not download
    ascii_name = re.sub(r'[^\x20-\x7e]|["\\]', "_", name) or "attachment"
    disp = f"{'inline' if inline else 'attachment'}; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(name)}"
    return Response(data, media_type=mime if inline else "application/octet-stream",
                    headers={"Content-Disposition": disp, "Cache-Control": "private, no-store",
                             "X-Content-Type-Options": "nosniff"})


@app.get("/api/messages/{mid}/attachments/{part}/view")
def message_attachment_view(mid: str, part: str):
    """Open a file online (R160). PDFs, pictures and text go to the file itself; Word, Excel, PowerPoint, CSV, HTML, an
    attached email and other text are shown as a read-only page (CSP sandbox: no scripts, nothing from the web);
    anything else gets a page with Download."""
    _own_message(mid)
    try:
        name, mime, data = attachments.fetch(_click(), mid, part)
    except KeyError:
        raise HTTPException(404, "This file is no longer in Gmail.")
    except GmailBusy:
        raise HTTPException(503, "Gmail is busy right now. Try again in a minute.")
    except Exception as e:  # noqa: BLE001
        logging.warning("attachment read failed: %s", type(e).__name__)
        raise HTTPException(502, "Gmail did not answer. Try again in a moment.")
    base = f"/api/messages/{quote(mid)}/attachments/{quote(part)}"
    if attachments.kind(name, mime) == "inline":
        return Response(data, media_type=mime, headers={
            "Content-Disposition": f"inline; filename*=UTF-8''{quote(name)}", "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff"})
    try:
        body = attachments.preview(name, mime, data)
    except Exception as e:  # noqa: BLE001 — a damaged file: the page says it can't be shown
        logging.warning("attachment preview failed: %s", type(e).__name__)
        body = None
    return Response(attachments.page(name, body, base + "?download=1"), media_type="text/html; charset=utf-8", headers={
        "Content-Security-Policy": "sandbox allow-downloads allow-popups allow-popups-to-escape-sandbox; default-src 'none'; "
                                   "style-src 'unsafe-inline'; img-src data:",
        "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"})


@app.post("/api/actions/preview")
def post_preview(body: dict = Body(...)):
    if not S.adapter:
        raise HTTPException(409, "Gmail is not connected. Run scan.bat to sign in again.")
    items = body.get("items", [])
    if not items:
        raise HTTPException(400, "Nothing selected")
    try:
        return actions.preview(S.con, _click(), S.mailbox_id, items, actor=S.my_emails[0])
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.post("/api/actions/execute")
def post_execute(body: dict = Body(...)):
    try:
        return actions.execute(S.con, _click(), int(body["batch_id"]), body.get("confirm_token"),
                               lambda: S.live_writes_allowed, S.user_id, S.my_emails, bodies=body.get("bodies"))
    except WritesNotAllowed as e:
        raise HTTPException(403, str(e))
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.post("/api/actions/undo")
def post_undo(body: dict = Body(...)):
    """Undo (D78): `item_ids` (Activity) or `batch_id` (the Done message) — every item that ran. Never a sent email."""
    ids = body.get("item_ids") or [r[0] for r in S.con.execute(
        "SELECT id FROM action_items WHERE batch_id=? AND result='done' AND undone_at IS NULL", (int(body.get("batch_id") or 0),))]
    if not ids:
        raise HTTPException(400, "Nothing to undo")
    try:
        return {"items": actions.undo(S.con, _click(), ids, lambda: S.live_writes_allowed, S.user_id, S.my_emails)}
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
                            extra=[*(body.get("extra_to") or []), *(body.get("extra_cc") or [])], to=body.get("to"),
                            mode=body.get("mode") or "improve")
    except LookupError as e:
        raise HTTPException(404, str(e))
    except ValueError as e:
        raise HTTPException(400, str(e))
    except RuntimeError as e:
        raise HTTPException(502, str(e))


@app.post("/api/drafts/revise")
def revise_draft(body: dict = Body(...)):
    """Rewrite an AI draft from your comment (R198). The comment is kept so the writing guide can learn. Never sends."""
    try:
        return drafts.revise(S.con, S.user_id, S.mailbox_id, int(body.get("request_id") or 0), body.get("comment"),
                             body.get("text"), tz=TZ, internal_domains=S.internal_domains, my_emails=S.my_emails,
                             extra=[*(body.get("extra_to") or []), *(body.get("extra_cc") or [])], to=body.get("to"),
                             reply_all=body.get("reply_all"), mode=body.get("mode"))
    except LookupError as e:
        raise HTTPException(404, str(e))
    except ValueError as e:
        raise HTTPException(400, str(e))
    except RuntimeError as e:
        raise HTTPException(502, str(e))


@app.post("/api/drafts/{rid}/final")
def draft_final(rid: int, body: dict = Body(...)):
    """The text you sent or saved as a Gmail draft (after your edits), so the writing guide can learn from the change.
    With 5 new comments / edits, suggests guide changes by itself under the daily limit (never applies them)."""
    try:
        drafts.final(S.con, S.user_id, rid, body.get("text"), body.get("how"))
    except LookupError as e:
        raise HTTPException(404, str(e))
    except ValueError as e:
        raise HTTPException(400, str(e))
    try:
        auto = writing_coach.maybe_auto(S.con, S.user_id)
    except Exception:  # noqa: BLE001 - learning must never fail the send / save that already happened
        logging.getLogger(__name__).warning("writing guide suggestions failed", exc_info=True)
        auto = False
    return {"ok": True, "suggested": auto}


# ---------------- Writing guide (R198, D94) ----------------
@app.get("/api/writing-guide")
def get_writing_guide():
    """The guide, open suggestions, and how many comments / edits wait to be learned from."""
    return writing_coach.state(S.con, S.user_id)


@app.put("/api/writing-guide")
def put_writing_guide(body: dict = Body(...)):
    playbook.save_page(S.con, S.user_id, playbook.GUIDE_KEY, body.get("body_md", ""), playbook.GUIDE_TITLE)
    return writing_coach.state(S.con, S.user_id)


@app.post("/api/writing-guide/suggest")
def suggest_guide():
    """Claude reads your new comments and edits and suggests guide changes. Nothing changes until you accept."""
    try:
        return writing_coach.suggest(S.con, S.user_id)
    except ValueError as e:
        raise HTTPException(400, str(e))
    except RuntimeError as e:
        raise HTTPException(502, str(e))


@app.post("/api/writing-guide/suggestions/{sid}")
def decide_guide(sid: int, body: dict = Body(...)):
    try:
        return writing_coach.decide(S.con, S.user_id, sid, bool(body.get("accept")), body.get("text"))
    except LookupError as e:
        raise HTTPException(404, str(e))
    except ValueError as e:
        raise HTTPException(409, str(e))


@app.delete("/api/settings/drafts")
def stop_drafts():
    """Turn drafts off: forget the drafts-only token. Reading and scanning keep working."""
    auth.remove_drafts_token()
    if MODE == "live":
        connect_gmail()
    return {"gmail_can_draft": MODE == "fake"}


@app.post("/api/send/preview")
def preview_outgoing(body: dict = Body(...)):
    """What Send would send, and to whom, read from Gmail now. Nothing goes out (D70)."""
    if not S.adapter:
        raise HTTPException(409, "Gmail is not connected. Settings > Connect Gmail.")
    try:
        return sending.prepare(S.con, _click(), S.mailbox_id, body.get("gmail_thread_id", ""), body.get("parent_id", ""),
                               body.get("body"), bool(body.get("reply_all")), body.get("extra_to"), body.get("extra_cc"),
                               actor=S.my_emails[0], to=body.get("to"),
                               forward=bool(body.get("forward")), skip=body.get("skip"))
    except WritesNotAllowed as e:
        raise HTTPException(403, str(e))
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.post("/api/send/approve")
def approve_outgoing(body: dict = Body(...)):
    """Sends the one email that was shown. Takes only its id and one-time token: the text cannot change here (D70)."""
    if not S.adapter:
        raise HTTPException(409, "Gmail is not connected. Settings > Connect Gmail.")
    try:
        r = sending.approve(S.con, _click(), int(body.get("id") or 0), body.get("confirm_token"), S.user_id, S.my_emails)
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
        "SELECT b.id batch, b.status, b.approved_at, ai.id item, ai.undone_at, ai.undo_detail, ai.action, ai.target_ids, ai.result, ai.result_detail, ai.finished_at, t.subject, t.gmail_thread_id "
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


@app.post("/api/usage/daily-limit")
def usage_daily_limit(body: dict = Body(...)):
    """{amount: 1} = automatic Claude calls stop for the day at $1; {amount: null} = back to the default (D86)."""
    amt = body.get("amount")
    try:
        return {"daily_limit": ai_usage.set_daily_limit(S.con, S.user_id, None if amt in (None, "") else float(amt))}
    except (TypeError, ValueError) as e:
        raise HTTPException(400, str(e) if isinstance(e, ValueError) and "negative" in str(e) else "Type an amount in dollars, e.g. 1.")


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
           "(SELECT gmail_thread_id FROM threads t2 WHERE t2.org_id=o.id AND t2.excluded IS NULL ORDER BY latest_ms DESC LIMIT 1) last_gid, "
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


@app.get("/api/orgs-for-emails")
def orgs_for_emails(emails: str = ""):
    """Company of each address (a known person's company, else the email domain's), for the small logo on To / Cc,
    and its colour: internal (us, purple), customer (green), other (yellow)."""
    from .classify import FREEMAIL, domain
    out = {}
    for e in {x.strip().lower() for x in emails.split(",") if x.strip()}:
        r = S.con.execute("SELECT o.id, o.name, o.kind FROM person_emails pe JOIN people p ON p.id=pe.person_id "
                          "JOIN organizations o ON o.id=p.org_id WHERE lower(pe.email)=? AND p.user_id=? LIMIT 1",
                          (e, S.user_id)).fetchone()
        d = domain(e)
        if not r and d and d not in FREEMAIL:
            r = S.con.execute("SELECT o.id, o.name, o.kind FROM org_domains od JOIN organizations o ON o.id=od.org_id "
                              "WHERE od.domain=? AND o.user_id=?", (d, S.user_id)).fetchone()
        kind = "internal" if d in S.internal_domains or (r and r["kind"] == "internal") else \
            "customer" if r and r["kind"] == "customer" else "other"
        out[e] = {"kind": kind}
        if r:
            i = orgsite.info(S.con, r["id"], r["name"])
            out[e].update(id=r["id"], name=i["display_name"], logo=i["logo"])
    return out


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
        "SELECT p.id, p.name, p.key email, p.role, p.importance, p.active, p.notes, p.instructions, p.category, p.relationship, MAX(m.internal_ms) last_ms, COUNT(m.id) messages "
        "FROM people p LEFT JOIN messages m ON m.person_id=p.id WHERE p.org_id=? GROUP BY p.id ORDER BY last_ms DESC", (oid,))]
    ths = S.con.execute("SELECT t.gmail_thread_id, t.subject, t.latest_ms, t.message_count, "
                        "(SELECT CASE WHEN m.direction='out' THEN 'You' ELSE COALESCE(NULLIF(m.from_name,''), m.from_email) END "
                        " FROM messages m WHERE m.thread_id=t.id AND m.direction IN ('in','out') ORDER BY m.internal_ms DESC LIMIT 1) last_from "
                        "FROM threads t WHERE t.org_id=? AND t.excluded IS NULL ORDER BY t.latest_ms DESC", (oid,)).fetchall()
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


# ---------------- data sources (R214, D102) ----------------
@app.get("/api/data-sources")
def get_data_sources(q: str = "", gid: str | None = None, limit: int = 50):
    """Search the library: every word must match (name weighs most). No words + a conversation: its own sources first."""
    return datasources.search(S.con, S.user_id, S.mailbox_id, q, gid, max(1, min(limit, 500)))


@app.get("/api/data-sources/keys")
def get_data_source_keys():
    """{url_key: id}: which links are kept already (the ＋ Source button on Links rows)."""
    return datasources.keys(S.con, S.user_id)


@app.get("/api/data-sources/{sid}")
def get_data_source(sid: int):
    return _crm(datasources.get, sid)


@app.post("/api/data-sources")
def add_data_source(body: dict = Body(...)):
    """{url, name?, description?, gmail_thread_id?}: the conversation gives the email line around the link."""
    try:
        return datasources.save(S.con, S.user_id, S.mailbox_id, body)
    except crm.EditError as e:
        raise HTTPException(e.status, str(e))


@app.patch("/api/data-sources/{sid}")
def patch_data_source(sid: int, body: dict = Body(...)):
    return _crm(datasources.update, sid, body)


@app.delete("/api/data-sources/{sid}")
def delete_data_source(sid: int):
    return _crm(datasources.delete, sid)


@app.post("/api/data-sources/{sid}/use")
def use_data_source(sid: int, body: dict = Body(default={})):
    """{gmail_thread_id?}: put into an email of that conversation (counted). Nothing is sent."""
    return _crm(datasources.use, sid, (body or {}).get("gmail_thread_id"))


@app.post("/api/data-sources/{sid}/describe")
def describe_data_source(sid: int, body: dict = Body(default={})):
    """Claude's search description (feature source_describe, Haiku). `auto`: only under the daily limit."""
    if (body or {}).get("auto") and not ai_usage.auto_ok(S.con, S.user_id):
        raise HTTPException(429, "Daily Claude limit reached")
    try:
        return datasources.describe(S.con, S.user_id, sid)
    except crm.EditError as e:
        raise HTTPException(e.status, str(e))
    except Exception as e:  # noqa: BLE001 - Claude down / bad key: say so, keep the source
        raise HTTPException(502, f"Claude did not answer: {type(e).__name__}")


@app.get("/api/key-facts")
def get_key_facts(person: int | None = None, org: int | None = None, topic: int | None = None):
    """Key facts & links of a person, a company (R195) or a topic (R201), in the user's order. App state only."""
    return _crm(keyfacts.items, person, org, topic)


@app.post("/api/key-facts")
def add_key_fact(body: dict = Body(...)):
    """{person | org | topic, text, url?} or {person | org | topic, from_text} (a line of a Claude summary: the link is taken out)."""
    return _crm(keyfacts.add, body)


@app.patch("/api/key-facts/{fid}")
def patch_key_fact(fid: int, body: dict = Body(...)):
    """{text?, url?} or {move: -1 | 1}. Returns the whole list."""
    return _crm(keyfacts.update, fid, body)


@app.delete("/api/key-facts/{fid}")
def delete_key_fact(fid: int):
    return _crm(keyfacts.delete, fid)


@app.get("/api/email-groups")
def email_groups():
    """Saved lists of addresses for a reply's To / Cc."""
    return groups.all_groups(S.con, S.user_id)


@app.post("/api/email-groups")
def add_email_group(body: dict = Body(...)):
    return _crm(groups.save, body)


@app.put("/api/email-groups/{gid}")
def put_email_group(gid: int, body: dict = Body(...)):
    return _crm(groups.save, body, gid)


@app.delete("/api/email-groups/{gid}")
def delete_email_group(gid: int):
    return _crm(groups.delete, gid)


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
           org_id: int | None = None, status: str | None = None, limit: int = 300):
    sql = ("SELECT p.id, p.name, p.key email, p.role, p.importance, p.notes, p.active, p.category, p.relationship, p.phone, "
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
    if status in ("active", "inactive"):           # R189
        sql += " AND p.active=?"
        args.append(1 if status == "active" else 0)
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
    r = S.con.execute("SELECT p.id, p.name, p.key email, p.role, p.importance, p.notes, p.instructions, p.active, p.category, p.relationship, p.phone, "
                      "p.updated_at, p.vip_set, p.vip_reason, p.linkedin_url, p.linkedin_src, o.name org, o.id org_id, o.kind FROM people p LEFT JOIN organizations o ON o.id=p.org_id "
                      "WHERE p.id=? AND p.user_id=?", (pid, S.user_id)).fetchone()
    if not r:
        raise HTTPException(404, "No such person")
    d = _person_row(r)
    d["emails"] = [dict(x) for x in S.con.execute("SELECT email, confirmed FROM person_emails WHERE person_id=? ORDER BY email", (pid,))]
    if not d["linkedin_url"] and not d["linkedin_src"] and profiles.find_linkedin(S.con, S.user_id, pid):   # from their signature
        d["linkedin_url"], d["linkedin_src"] = S.con.execute("SELECT linkedin_url, linkedin_src FROM people WHERE id=?", (pid,)).fetchone()
    if not d["internal"]:                                # what their signature says (quick: only newer mail is read, R180)
        signatures.find(S.con, S.user_id, S.internal_domains, pid)
        d["signature"] = signatures.get(S.con, pid)
        d["phone_src"], d["role_src"] = S.con.execute("SELECT phone_src, role_src FROM people WHERE id=?", (pid,)).fetchone()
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
    for f in ("phone", "role"):   # typed by hand: the signature never replaces it (empty = let the signature fill it again)
        if f in body:
            S.con.execute(f"UPDATE people SET {f}_src=? WHERE id=? AND user_id=?",
                          ("user" if (body[f] or "").strip() else None, pid, S.user_id))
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


@app.get("/api/people/{pid}/brief")
def get_person_brief(pid: int):
    """The saved "what to know" summary of a person + how many of their conversations changed since. DB only (R180)."""
    v = person_brief.view(S.con, S.user_id, pid)
    if v is None:
        raise HTTPException(404)
    return v


@app.post("/api/people/{pid}/brief")
def post_person_brief(pid: int, body: dict | None = Body(None)):
    """Update the person summary. {click: true} = the user asked; {first: true} = their page may write the first one by
    itself under the daily limit. Otherwise only a saved summary is brought up to date."""
    b = body or {}
    try:
        v = person_brief.update(S.con, S.user_id, pid, click=bool(b.get("click")), first=bool(b.get("first")))
    except Exception as e:  # noqa: BLE001
        logging.getLogger(__name__).warning("person summary failed: %s", type(e).__name__)
        raise HTTPException(502, "Claude could not write the summary. Try again.")
    if v is None:
        raise HTTPException(404)
    return v


@app.get("/api/profiles/candidates")
def profile_candidates(scope: str = "both"):
    """VIPs and / or leads (external) for a batch profile run; `fresh` = profiled in the last 90 days (skipped)."""
    rows = _crm(profiles.candidates, scope, S.internal_domains)
    return {"people": rows, "todo": sum(1 for r in rows if not r["fresh"]), "avg_usd": profiles.avg_cost(S.con, S.user_id),
            "ai_ready": bool(os.getenv("ANTHROPIC_API_KEY"))}


# ---------------- tasks ----------------
@app.get("/api/tasks")
def tasks():
    tasklink.merge_duplicates(S.con, S.user_id)          # open tasks of one conversation shown once
    rows = [dict(r) for r in S.con.execute(
        "SELECT k.*, o.name org, t.gmail_thread_id, t.subject thread_subject, t.latest_ms thread_last_ms FROM tasks k LEFT JOIN organizations o ON o.id=k.org_id "
        "LEFT JOIN threads t ON t.id=k.thread_id WHERE k.user_id=? ORDER BY CASE status WHEN 'Open' THEN 0 WHEN 'Waiting' THEN 1 ELSE 2 END, "
        "priority, due_date", (S.user_id,))]
    own = defaultdict(list)          # topics of tasks with no email (R170); a task with an email shows its conversation's
    for r in S.con.execute("SELECT tt.task_id, t.id, t.key, t.title, t.icon FROM task_topics tt JOIN topics t ON t.id=tt.topic_id "
                           "WHERE t.user_id=? ORDER BY t.title", (S.user_id,)):
        own[r["task_id"]].append({"id": r["id"], "key": r["key"], "title": r["title"], "icon": r["icon"]})
    for k in rows:
        k["topics"] = own.get(k["id"], [])
    return rows


@app.post("/api/tasks/{kid}/topics")
def task_topic(kid: int, body: dict = Body(...)):
    """Add a task to a topic (`key`, or a new one: `title` + optional `category`, `icon`, `words`), or take it out (`remove`).
    A task with an email: its conversation goes into the topic, as Add to topic on the email. A task with no email:
    the topic is kept on the task (task_topics). App only, never Gmail."""
    k = S.con.execute("SELECT k.id, t.gmail_thread_id gid FROM tasks k LEFT JOIN threads t ON t.id=k.thread_id "
                      "WHERE k.id=? AND k.user_id=?", (kid, S.user_id)).fetchone()
    if not k:
        raise HTTPException(404, "No such task")
    if body.get("key"):
        t = _topic(body["key"])
    else:
        title = (body.get("title") or "").strip()
        if not title:
            raise HTTPException(400, "Pick a topic or give a new one a name")
        have = topics.find_key(S.con, S.user_id, title)      # a taken name adds to that topic; its words stay
        if have:
            t = _topic(have)
        else:
            r = topics.learn(S.con, S.user_id, S.mailbox_id, title, (body.get("words") or "").strip(), use_ai=False,
                             pin=[k["gid"]] if k["gid"] else ())
            if not r["ok"]:
                raise HTTPException(404, r["detail"])
            t = r["topic"]
            if body.get("category"):
                S.con.execute("UPDATE topics SET category=? WHERE id=?", (body["category"], t["id"]))
            if body.get("icon"):
                S.con.execute("UPDATE topics SET icon=? WHERE id=?", (_icon(body["icon"]), t["id"]))
    if k["gid"]:
        S.con.execute("INSERT INTO topic_threads(topic_id,gmail_thread_id,excluded) VALUES (?,?,?) "
                      "ON CONFLICT(topic_id,gmail_thread_id) DO UPDATE SET excluded=excluded.excluded",
                      (t["id"], k["gid"], 1 if body.get("remove") else 0))
    elif body.get("remove"):
        S.con.execute("DELETE FROM task_topics WHERE task_id=? AND topic_id=?", (kid, t["id"]))
    else:
        S.con.execute("INSERT OR IGNORE INTO task_topics(task_id,topic_id) VALUES (?,?)", (kid, t["id"]))
    return {"topic": {"id": t["id"], "key": t["key"], "title": t["title"]}, "gmail_thread_id": k["gid"]}


@app.post("/api/tasks")
def create_task(body: dict = Body(...)):
    """Tasks live in the DB only — no Gmail change."""
    tid = oid = None
    if body.get("gmail_thread_id"):
        r = S.con.execute("SELECT id, org_id FROM threads WHERE mailbox_id=? AND gmail_thread_id=?",
                          (S.mailbox_id, body["gmail_thread_id"])).fetchone()
        if r:
            tid, oid = r
    open_task = tasklink.find_open(S.con, S.user_id, tid)
    if open_task:          # one open task per conversation: update it, link it to the newest thread
        kid = tasklink.update(S.con, open_task, thread_id=tid, source_message_id=body.get("source_message_id"), title=body["title"],
                              notes=body.get("notes"), priority=body.get("priority"), due_date=body.get("due_date"),
                              owner=body.get("owner"))
        return {"id": kid, "created": False, "updated": True}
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
    for f in ("title", "next_action", "priority", "owner", "due_date", "waiting_on", "status", "notes", "move_handled"):
        if f in body:
            v = (body[f] or None) if f == "due_date" else int(bool(body[f])) if f == "move_handled" else body[f]
            S.con.execute(f"UPDATE tasks SET {f}=?, updated_at=strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE id=? AND user_id=?",
                          (v, kid, S.user_id))   # cleared date = no date, not ''; move_handled 0/1 (R154)
    if "status" in body:
        reminders.task_status(S.con, S.user_id, kid, body["status"])   # Done closes its reminder (R211)
    return dict(S.con.execute("SELECT * FROM tasks WHERE id=?", (kid,)).fetchone())


# ---------------- Home ----------------
@app.get("/api/home")
def get_home():
    """Critical tasks, reminders and important emails for today and this week (home.py). No Gmail call, no Claude."""
    reminders.find(S.con, S.mailbox_id, S.user_id, _tz())
    charges.find(S.con, S.mailbox_id, S.user_id)
    me = S.con.execute("SELECT email FROM mailboxes WHERE id=?", (S.mailbox_id,)).fetchone()
    return home.build(S.con, S.user_id, S.mailbox_id, today(), _tz(), S.internal_domains, me[0] if me else None)


@app.get("/api/home/momentum")
def get_home_momentum():
    """Home momentum charts: per day new / closed / open items (open tasks + conversations waiting for me, counted once)."""
    return home.momentum(S.con, S.user_id, S.mailbox_id, today(), _tz())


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
FILTERS = re.compile(r"\b(from|to|account|customer|before|after):(\S+)", re.I)


SEARCH_DATE_POOL = 60     # Search "Newest first" (smart / meaning): how many best matches are put in date order
SEMANTIC_MAX_DISTANCE = float(os.getenv("SEMANTIC_MAX_DISTANCE", "0.55"))   # cosine; farther = not about this
COLS = "m.gmail_message_id, t.gmail_thread_id, t.subject, m.from_name, m.internal_ms, o.name org"
JOINS = "JOIN threads t ON t.id=m.thread_id LEFT JOIN organizations o ON o.id=t.org_id"


def _search_filters(filt):
    sql, args = "", []
    if "from" in filt:
        sql += " AND (m.from_email LIKE ? OR m.from_name LIKE ?)"
        args += [f"%{filt['from']}%"] * 2
    if "to" in filt:                                   # To or Cc (the autocomplete puts the address in)
        sql += " AND (m.to_emails LIKE ? OR m.cc_emails LIKE ?)"
        args += [f"%{filt['to']}%"] * 2
    for k in ("account", "customer"):                   # company name or one of its email domains (R238)
        if k in filt:
            v = filt[k].lstrip("@")
            sql += " AND (o.name LIKE ? OR t.org_id IN (SELECT org_id FROM org_domains WHERE domain LIKE ?))"
            args += [f"%{v.replace('_', ' ')}%", f"%{v}%"]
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


_TRACKING_HOSTS = re.compile(r"hubspotemail|bitly|ls-intel|bounce|sendgrid|mcsv|mailchimp|amazonses|mandrill|sparkpost|"
                             r"mailgun|rsgsv|ctct|exacttarget|msgfocus|emarsys", re.I)


def _machine_address(email: str) -> bool:
    """Bounce / tracking addresses (VERP like 1axc…-zoharp=orcanos.com@bf04.na2.hubspotemail.net) -> not a person."""
    local, _, domain = (email or "").partition("@")
    return ("=" in local or len(local) > 30 or bool(re.search(r"\d{5,}", domain))
            or bool(_TRACKING_HOSTS.search(domain)) or bool(re.search(r"[a-z]*\d[a-z\d]*\d[a-z\d]{10,}", local, re.I)))


@app.get("/api/search/suggest")
def search_suggest(field: str, q: str = "", limit: int = 8):
    """Search box autocomplete (R238): from: / to: -> people by name or address (most mail first); customer: / account:
    -> companies by name or email domain. `value` is what goes after the colon (an address, or a domain)."""
    term = q.strip().lstrip('@').lower()
    like = f"%{term}%"
    if field in ("from", "to"):
        rows = S.con.execute(
            "SELECT p.name, pe.email, o.name org, (SELECT COUNT(*) FROM messages m WHERE m.person_id=p.id) n "
            "FROM people p JOIN person_emails pe ON pe.person_id=p.id LEFT JOIN organizations o ON o.id=p.org_id "
            "WHERE p.user_id=? AND (p.name LIKE ? OR pe.email LIKE ?) ORDER BY n DESC, p.name LIMIT 400",
            (S.user_id, like, like)).fetchall()
        rows = [r for r in rows if not _machine_address(r["email"])]

        def starts(r):  # the name or the address starts with what was typed -> first
            words = [*(r["name"] or "").lower().split(), r["email"].lower()]
            return 0 if any(w.startswith(term) for w in words) else 1
        rows.sort(key=lambda r: (starts(r), -r["n"]))
        return [{"label": r["name"] or r["email"], "value": r["email"], "meta": r["email"] + (f" · {r['org']}" if r["org"] else "")}
                for r in rows[:limit]]
    if field in ("customer", "account"):
        rows = S.con.execute(
            "SELECT o.name, o.kind, (SELECT group_concat(domain, ', ') FROM org_domains d WHERE d.org_id=o.id) domains, "
            "(SELECT COUNT(*) FROM threads t WHERE t.org_id=o.id) n FROM organizations o WHERE o.user_id=? AND o.kind!='internal' "
            "AND (o.name LIKE ? OR o.id IN (SELECT org_id FROM org_domains WHERE domain LIKE ?)) ORDER BY n DESC, o.name LIMIT ?",
            (S.user_id, like, like, limit)).fetchall()
        return [{"label": r["name"], "value": (r["domains"] or "").split(", ")[0] or r["name"].replace(" ", "_"),
                 "meta": " · ".join(x for x in (r["domains"], r["kind"] if r["kind"] != "unknown" else None) if x)} for r in rows]
    raise HTTPException(400, "field must be from, to, customer or account")


@app.get("/api/search")
def search(q: str, mode: str = "smart", limit: int = 30, sort: str = "best", ask: str = "off"):
    """smart = words (any, prefix) + meaning, merged per conversation; exact = every word; meaning = by meaning only.
    sort=best: best match first. sort=date: newest first — exact = the newest conversations with every word; smart /
    meaning = the best SEARCH_DATE_POOL matches (relevance still picks them, so loose OR words don't flood in), newest first.
    ask=local|ai (R238): read q as a question first (smartsearch) — names, type, dates, direction become filters and
    the rest is searched inside them. Every answer carries `cost` (this search) and `today` (AI search spend today)."""
    by_date = sort == "date"
    if by_date and mode != "exact":
        limit = max(limit, SEARCH_DATE_POOL)
    filt = {k.lower(): v for k, v in FILTERS.findall(q)}
    plan = None
    if ask in ("local", "ai") and FILTERS.sub(" ", q).strip():
        plan = smartsearch.read(S.con, S.user_id, FILTERS.sub(" ", q), ask, today())
        about_words = [w for w in re.findall(r"[\w@.-]+", plan["about"]) if len(w) > 1]
        words = about_words if mode == "exact" else list(dict.fromkeys([*about_words, *plan["keywords"]]))
        meaning_q = plan["about"] or " ".join(words)
    else:
        words = [w for w in re.findall(r"[\w@.-]+", FILTERS.sub(" ", q)) if len(w) > 1]
        meaning_q = None
    sem_on = semantic.enabled(S.con, S.user_id) and S.embedder is not None
    if mode == "meaning" and not sem_on:
        mode = "smart"          # meaning is off or not ready: word matches instead
    cost = (plan or {}).pop("cost", None) or {"engine": "off", "usd": 0.0}
    info = {"mode": mode, "semantic": sem_on, "index": semantic.counts(S.con, S.mailbox_id) if sem_on else None,
            "plan": plan, "cost": cost, "today": smartsearch.today_spend(S.con, S.user_id)}
    if not words and not filt and not smartsearch.has_filter(plan):
        return {"results": [], **info}
    stop = {"what", "did", "we", "the", "a", "an", "about", "to", "of", "and", "is", "for", "on", "in", "with", "who", "how", "when"}
    terms = [w for w in words if w.lower() not in stop] or words
    fsql, fargs = _search_filters(filt)
    if plan:
        psql, pargs = smartsearch.filter_sql(plan, TZ)
        fsql, fargs = fsql + psql, fargs + pargs
    if not terms:               # only filters ("all mail from Halden last month"): newest first
        rows = S.con.execute(f"SELECT {COLS}, m.snippet snip FROM messages m {JOINS} WHERE m.mailbox_id=? "
                             f"AND m.direction!='draft'{fsql} ORDER BY m.internal_ms DESC LIMIT ?",
                             [S.mailbox_id, *fargs, limit * 3]).fetchall()
        return {"results": [{**r, "match": "filter"} for r in _per_thread(rows, limit)], "query": "", "fixed": {},
                "sort": "date", **info}
    extra, fixed = spelling.expand(S.con, terms) if mode != "meaning" else ({}, {})
    q_ = lambda w: '"' + w.replace('"', "") + '"'

    def run_kw(fts):
        # bm25 weights: subject 4, body 1, sender name 3 (R232) — a word in the subject or the sender counts more
        sql = (f"SELECT {COLS}, snippet(messages_fts, 1, '[', ']', ' … ', 18) snip, bm25(messages_fts, 4.0, 1.0, 3.0) rank "
               f"FROM messages_fts JOIN messages m ON m.id=messages_fts.rowid {JOINS} "
               f"WHERE messages_fts MATCH ? AND m.mailbox_id=?{fsql} "
               f"ORDER BY {'m.internal_ms DESC' if by_date and mode == 'exact' else 'rank'} LIMIT ?")
        return _per_thread(S.con.execute(sql, [fts, S.mailbox_id, *fargs, limit * 3]), limit)

    kw, fts = [], ""
    if mode != "meaning" and terms:
        if mode == "exact":
            fts = " ".join(q_(w) for w in terms)
            kw = run_kw(fts)
            if not kw and extra:      # nothing with every word as typed: try the spelling fixes (each word: typed OR fix)
                fts = " ".join("(" + " OR ".join(q_(x) for x in [w, *extra.get(w, [])]) + ")" for w in terms)
                kw = run_kw(fts)
            else:
                fixed = {}
        else:
            fts = " OR ".join(q_(x) + "*" for w in terms for x in [w, *extra.get(w, [])])
            kw = run_kw(fts)
    sem = []
    if mode in ("smart", "meaning") and sem_on and words:
        mq = meaning_q or " ".join(fixed.get(w, w) for w in words)
        ids = S.con.execute(f"SELECT m.id FROM messages m {JOINS} WHERE m.mailbox_id=?{fsql} LIMIT 60001",
                            [S.mailbox_id, *fargs]).fetchall() if fsql else None
        if ids is not None and len(ids) <= 60000:      # filtered: measure every email inside the filter (R238)
            near = semantic.nearest_in(S.con, S.embedder, [r[0] for r in ids], mq, k=limit * 4)
        else:
            near = semantic.nearest(S.con, S.embedder, S.mailbox_id, mq, k=200 if fsql else limit * 4)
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
    if by_date:
        out.sort(key=lambda r: -(r["internal_ms"] or 0))
    return {"results": out, "query": fts, "fixed": fixed, "sort": "date" if by_date else "best", **info}


@app.get("/api/settings/models")
def get_models():
    """Which Claude model each feature uses (D81)."""
    return models.status(S.con, S.user_id)


@app.post("/api/settings/models")
def set_models(body: dict = Body(...)):
    """{feature: model_id | "default"} or {"all": model_id}. Takes effect on the next Claude call."""
    try:
        return models.save(S.con, S.user_id, body)
    except ValueError as e:
        raise HTTPException(400, str(e))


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
    kind = body.get("kind", "general")
    if kind not in ("tone", "treatment", "spam", "people", "general"):
        raise HTTPException(400, "Unknown kind of page.")
    playbook.save_page(S.con, S.user_id, key, body.get("body_md", ""), body.get("title"), kind)
    return get_playbook()


@app.post("/api/playbook/rules")
def add_rule(body: dict = Body(...)):
    mt = body.get("match_type")
    pat = playbook.clean_pattern(mt, body.get("pattern", ""))
    if mt not in ("email", "domain", "subject", "text") or body.get("treatment") not in (
            "junk", "keep", "important", "handled", "trash") or not pat:
        raise HTTPException(400, "match_type, pattern and treatment are required")
    sender = playbook.clean_sender(body.get("sender") or "") if mt == "text" else ""
    S.con.execute("INSERT OR REPLACE INTO sender_rules(user_id,match_type,pattern,treatment,note,sender) VALUES (?,?,?,?,?,?)",
                  (S.user_id, mt, pat, body["treatment"], body.get("note"), sender))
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


@app.post("/api/assistant/rule")
def add_card_rule(body: dict = Body(...)):
    """A rule made on a Review card (From / Subject → priority, owner, task, Review step). Followed at once on recent mail."""
    iid = _assistant(assistant.rule_from_card, body)
    run = _assistant_run("instruction")
    r = S.con.execute("SELECT text, plan FROM assistant_instructions WHERE id=?", (iid,)).fetchone()
    return {"id": iid, "text": r["text"], "said": json.loads(r["plan"])["said"], "run": run}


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
        for mt, pat, tr, note, sender in rules:
            S.con.execute("INSERT OR REPLACE INTO sender_rules(user_id,match_type,pattern,treatment,note,sender) VALUES (?,?,?,?,?,?)",
                          (S.user_id, mt, pat, tr, note, sender))
        _rules_changed()
    return {"rules": [dict(zip(("match_type", "pattern", "treatment", "note", "sender"), r)) for r in rules],
            "applied": bool(body.get("apply"))}


# ---------------- learned topics ----------------
def _topic(key):
    t = S.con.execute("SELECT * FROM topics WHERE user_id=? AND key=?", (S.user_id, key)).fetchone()
    if not t:
        raise HTTPException(404, "No such topic")
    return dict(t)


@app.get("/api/topics")
def list_topics():
    out = []
    for r in S.con.execute("SELECT id, key, title, query, category, icon, engine, learned_at, last_message_ms, version FROM topics "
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
    t["tasks"] = _topic_tasks(t["id"], {r["gmail_thread_id"] for r in rows})
    return t


def _topic_tasks(topic_id, gids):
    """Tasks of a topic (R170): added to it with no email (task_topics), or on a conversation in it. Open first."""
    gids = list(gids)
    q = ",".join("?" * len(gids)) or "NULL"
    return [dict(r) for r in S.con.execute(
        "SELECT k.id, k.title, k.status, k.priority, k.due_date, k.owner, t.gmail_thread_id, t.subject thread_subject FROM tasks k "
        "LEFT JOIN threads t ON t.id=k.thread_id WHERE k.user_id=? AND k.status!='Canceled' AND "
        f"(k.id IN (SELECT task_id FROM task_topics WHERE topic_id=?) OR t.gmail_thread_id IN ({q})) "
        "ORDER BY CASE k.status WHEN 'Open' THEN 0 WHEN 'Waiting' THEN 1 ELSE 2 END, k.priority, k.due_date",
        (S.user_id, topic_id, *gids))]


@app.post("/api/topics/learn")
def learn_topic(body: dict = Body(...)):
    """Learn (or re-learn) a topic. `threads` pins conversations to it (e.g. Add to topic from Insights)."""
    # `key`: Learn again on an existing topic; its current name wins, so a page left open before a rename makes no copy.
    title = _topic(body["key"])["title"] if body.get("key") else (body.get("title") or "").strip()
    if not title:
        raise HTTPException(400, "Give the topic a name")
    if body.get("create") and topics.find_key(S.con, S.user_id, title):      # Topics → Create never overwrites a topic
        raise HTTPException(409, "A topic with this name already exists")
    have = topics.find_key(S.con, S.user_id, title) if body.get("add_if_exists") else None
    if have:                       # Add to topic → New topic with a taken name: add there, its words and category stay
        t = _topic(have)
        for g in body.get("threads") or ():
            S.con.execute("INSERT INTO topic_threads(topic_id,gmail_thread_id,excluded) VALUES (?,?,0) "
                          "ON CONFLICT(topic_id,gmail_thread_id) DO UPDATE SET excluded=0", (t["id"], g))
        return {"ok": True, "topic": t, "warning": None, "existed": True}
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
    if body.get("icon") is not None:
        S.con.execute("UPDATE topics SET icon=? WHERE id=?", (_icon(body["icon"]), r["topic"]["id"]))
        r["topic"]["icon"] = _icon(body["icon"])
    return r


def _icon(v):
    """A topic icon: one short emoji, or None for no icon."""
    v = (v or "").strip()
    return v[:16] or None


@app.post("/api/topics/brief")
def write_topic_brief(body: dict = Body(...)):
    """Second half of Add to topic → Create: the topic is saved, Claude writes its brief (by id: a rename may happen meanwhile)."""
    r = topics.write_brief(S.con, S.user_id, S.mailbox_id, body.get("id"))
    if not r["ok"]:
        raise HTTPException(502, r["detail"])
    return r


@app.put("/api/topics/{key}")
def edit_topic(key: str, body: dict = Body(...)):
    """Edit the brief (versioned), the category, the icon, what to look for, the instructions, or the name (`title`)."""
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
    if "icon" in body:
        S.con.execute("UPDATE topics SET icon=? WHERE id=?", (_icon(body["icon"]), t["id"]))
    if "query" in body:
        S.con.execute("UPDATE topics SET query=? WHERE id=?", ((body["query"] or "").strip(), t["id"]))
    if "instructions" in body:        # what the AI arranges for this topic (R201); used at the next Learn again
        text = (body.get("instructions") or "").strip()
        if len(text) > 3000:
            raise HTTPException(400, "Keep the instructions under 3,000 characters")
        S.con.execute("UPDATE topics SET instructions=? WHERE id=?", (text or None, t["id"]))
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


@app.post("/api/topics/{key}/analyses/{aid}/facts")
def analysis_facts(key: str, aid: int, body: dict = Body(default={})):
    """Candidate Key facts lines from one AI wizard result (R202). Nothing is saved: the user ticks lines and keeps them
    with POST /api/key-facts. Claude when a key is set (a short paid call, on click), else the bullets / table rows."""
    t = _topic(key)
    a = S.con.execute("SELECT * FROM topic_analyses WHERE id=? AND topic_id=?", (aid, t["id"])).fetchone()
    if not a:
        raise HTTPException(404, "No such analysis")
    kept = [f["text"] for f in keyfacts.items(S.con, S.user_id, topic=t["id"])]
    ai = bool(os.getenv("ANTHROPIC_API_KEY")) and not body.get("plain")
    try:
        return topic_extract.suggest(S.con, S.user_id, t, dict(a), use_ai=ai, kept=kept)
    except Exception as e:  # noqa: BLE001 — the plain lines still help; say why
        r = topic_extract.suggest(S.con, S.user_id, t, dict(a), use_ai=False, kept=kept)
        r["warning"] = f"Claude did not answer ({type(e).__name__}); showing the lines of the analysis."
        return r


@app.post("/api/topics/{key}/analyses/{aid}/questions")
def analysis_questions(key: str, aid: int):
    """The headings of the prompt used become the topic's Ask the AI lines (R202), added to the ones already there."""
    t = _topic(key)
    a = S.con.execute("SELECT prompt_body FROM topic_analyses WHERE id=? AND topic_id=?", (aid, t["id"])).fetchone()
    if not a:
        raise HTTPException(404, "No such analysis")
    have = [x for x in (t["instructions"] or "").splitlines() if x.strip()]
    new = [q for q in topic_extract.questions(a[0]).splitlines() if q.casefold() not in {h.casefold() for h in have}]
    if not have and not new:
        raise HTTPException(400, "This prompt has no ## headings to turn into questions")
    S.con.execute("UPDATE topics SET instructions=? WHERE id=?", ("\n".join(have + new)[:3000] or None, t["id"]))
    return get_topic(key)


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
