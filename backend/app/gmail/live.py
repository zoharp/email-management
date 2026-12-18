"""Live Gmail adapter — READ-ONLY (scope gmail.readonly). Google itself rejects any change made with this token.

LiveGmail adds DRAFTS ONLY (D31): a second, separate token with scope gmail.compose (backend/secrets/token_compose.json,
from Settings > Allow drafts). It is used for drafts.create / drafts.update / drafts.list and nothing else.
LABELS + TRASH (D37): a third, separate token with scope gmail.modify (backend/secrets/token_modify.json, from
Settings > Allow Gmail changes), used for messages.batchModify and messages.trash only, and only through gmail/guard.py
(approved batch + ALLOW switch). Never messages.delete.
SEND (D70): a fourth, separate token with scope gmail.send (backend/secrets/token_send.json, from Settings > Allow
sending), used for one call only (users.messages, send), one approved email at a time through gmail/guard.py.
Calls (see ~/.claude/skills/gmail-api/): users.getProfile, users.labels.list, users.messages.list, users.threads.get,
users.history.list, users.messages.get, users.messages.attachments.get (formatted view, on click); drafts: users.drafts.list, users.drafts.create, users.drafts.update;
changes: users.messages.batchModify, users.messages.trash.
"""
import base64
from email.message import EmailMessage
import datetime as dt
import json
import random
import re
import secrets
import time
from pathlib import Path

import httpx

from .base import GmailBusy, NotSent, WritesNotAllowed

READONLY_SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]
COMPOSE_SCOPE = "https://www.googleapis.com/auth/gmail.compose"
MODIFY_SCOPE = "https://www.googleapis.com/auth/gmail.modify"
SEND_SCOPE = "https://www.googleapis.com/auth/gmail.send"
IDENTITY_SCOPES = {"openid", "email", "https://www.googleapis.com/auth/userinfo.email"}   # from in-app Connect Gmail
API = "https://gmail.googleapis.com/gmail/v1/users/me"
UPLOAD = "https://gmail.googleapis.com/upload/gmail/v1/users/me"    # same call, for emails with attachments
SECRETS = Path(__file__).resolve().parents[2] / "secrets"


def load_credentials(interactive: bool):
    """Installed-app OAuth (loopback). client_secret.json comes from Google Cloud Console (Desktop app client)."""
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials

    token_file = SECRETS / "token_readonly.json"
    creds = None
    if token_file.exists():
        creds = Credentials.from_authorized_user_file(str(token_file), READONLY_SCOPES)
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
    if not creds or not creds.valid:
        if not interactive:
            raise RuntimeError("Not connected to Google. Run scan.bat once to sign in.")
        from google_auth_oauthlib.flow import InstalledAppFlow
        secret = SECRETS / "client_secret.json"
        if not secret.exists():
            raise RuntimeError(f"Missing {secret}. See design/GOOGLE_SETUP.md.")
        flow = InstalledAppFlow.from_client_secrets_file(str(secret), READONLY_SCOPES)
        creds = flow.run_local_server(port=0, prompt="consent")
    if set(creds.scopes or []) - set(READONLY_SCOPES) - IDENTITY_SCOPES:
        raise RuntimeError("Token has more than read-only scope; refusing to use it for the scan.")
    SECRETS.mkdir(exist_ok=True)
    token_file.write_text(creds.to_json(), encoding="utf-8")
    return creds


class LiveGmailReadOnly:
    mode = "live"
    can_write = False
    can_send = False

    # Adaptive pace (quota units / second). Gmail's nominal per-user limit is 250, but it throttles bursts and
    # big format=full threads well below that. Start slow, halve on every refusal, creep back up after a quiet stretch.
    START_RATE, MIN_RATE, MAX_RATE = 40.0, 5.0, 120.0
    COST = {"/profile": 1, "/labels": 1, "/messages": 5, "/history": 2}   # threads.get = 10

    def __init__(self, creds, max_retries=10, notify=print, quick=False):
        self.creds = creds
        # quick = the user's clicks (Send, previews, Move to Handled, Undo): own connection, no pacing, never waits
        # behind the scan's long "too fast" pauses. One short retry, then GmailBusy so the screen can say so.
        self.quick = quick
        self.http = httpx.Client(timeout=httpx.Timeout(60, connect=15))
        self.max_retries = max_retries
        self.calls = 0
        self.refusals = 0
        self.last_reason = ""
        self.notify = notify
        self.rate = self.START_RATE
        self._ok_streak = 0
        self._next_t = time.monotonic()

    def _pace(self, units):
        """Space calls so that units / second stays at the current rate. Quick: a few calls per click, no spacing."""
        if self.quick:
            return
        now = time.monotonic()
        if self._next_t > now:
            time.sleep(self._next_t - now)
        self._next_t = max(now, self._next_t) + units / self.rate

    @staticmethod
    def _reason(r) -> str:
        """Google's own error reason/message (error JSON — never email content)."""
        try:
            err = r.json().get("error", {})
            reasons = ",".join(e.get("reason", "") for e in err.get("errors", []))
            return f"{reasons or err.get('status', '')}: {err.get('message', '')}"[:200]
        except Exception:  # noqa: BLE001
            return r.text[:200]

    @staticmethod
    def _retry_after(r) -> float | None:
        """Seconds Google asked us to wait: Retry-After header, or 'Retry after <ISO time>' in the error text."""
        h = r.headers.get("retry-after")
        if h:
            try:
                return float(h)
            except ValueError:
                pass
        m = re.search(r"Retry after (\d{4}-\d\d-\d\dT[\d:.]+Z)", r.text)
        if m:
            when = dt.datetime.fromisoformat(m.group(1).replace("Z", "+00:00"))
            return max(1.0, (when - dt.datetime.now(dt.timezone.utc)).total_seconds())
        return None

    def _get(self, path, params=None):
        from google.auth.transport.requests import Request
        units = self.COST.get(path, 10)
        for attempt in range(self.max_retries):
            self._pace(units)
            if not self.creds.valid:
                self.creds.refresh(Request())
            try:
                r = self.http.get(API + path, params=params, headers={"Authorization": f"Bearer {self.creds.token}"})
            except httpx.TransportError as e:          # network hiccup / timeout: retry
                if self.quick and attempt:
                    raise GmailBusy("Gmail did not answer. Try again in a moment.") from None
                wait = min(60, 2 ** attempt) + random.random()
                self.notify(f"  network problem ({type(e).__name__}), retrying in {wait:.0f} s")
                time.sleep(wait)
                continue
            self.calls += 1
            if r.status_code < 400:
                self._ok_streak += 1
                if self._ok_streak >= 300 and self.rate < self.MAX_RATE:      # quiet for a while: speed up a little
                    self.rate = min(self.MAX_RATE, self.rate * 1.25)
                    self._ok_streak = 0
                return r.json()
            self.last_reason = self._reason(r)
            limited = r.status_code == 429 or (r.status_code == 403 and "ratelimit" in self.last_reason.lower().replace("_", ""))
            if limited or r.status_code in (500, 502, 503, 504):
                self._ok_streak = 0
                if limited:
                    self.refusals += 1
                    self.rate = max(self.MIN_RATE, self.rate / 2)
                    wait = self._retry_after(r) or min(15 * 60, 30 * (attempt + 1))
                else:
                    wait = min(64, 2 ** attempt) + random.random()
                if self.quick:                         # the user is waiting: one short retry, never a long pause
                    if attempt or wait > 5:
                        raise GmailBusy("Gmail is busy right now (too many requests, often while a scan runs). "
                                        "Try again in a minute." if limited else "Gmail did not answer. Try again in a moment.")
                    wait = min(wait, 2.0)
                self.notify(f"  Google: {self.last_reason[:110]}\n  -> waiting {wait:.0f} s, then continuing slower "
                            f"({self.rate * 6:.0f} conversations/min)" if limited else f"  Google error {r.status_code}, retrying in {wait:.0f} s")
                time.sleep(wait)
                continue
            r.raise_for_status()                                       # other 4xx: not retryable, caller logs it
        raise RuntimeError(f"Gmail kept refusing after {self.max_retries} tries: {self.last_reason}")

    def profile(self):
        return self._get("/profile")

    def list_labels(self):
        return self._get("/labels").get("labels", [])

    def iter_thread_ids(self, query):
        seen, token = set(), None
        while True:
            page = self._get("/messages", {"q": query, "maxResults": 500, **({"pageToken": token} if token else {})})
            for m in page.get("messages", []):
                if m["threadId"] not in seen:
                    seen.add(m["threadId"])
                    yield m["threadId"]
            token = page.get("nextPageToken")
            if not token:
                return

    def get_thread(self, thread_id):
        return self._get(f"/threads/{thread_id}", {"format": "full"})

    def _get_now(self, path, params=None):
        """One try, no pacing or long waits: the user is looking at the screen. KeyError when it is no longer in Gmail."""
        from google.auth.transport.requests import Request
        if not self.creds.valid:
            self.creds.refresh(Request())
        r = self.http.get(API + path, params=params, headers={"Authorization": f"Bearer {self.creds.token}"})
        if r.status_code == 404:
            raise KeyError(path)
        r.raise_for_status()
        return r.json()

    def get_message(self, message_id):
        return self._get_now(f"/messages/{message_id}", {"format": "full"})

    def get_attachment(self, message_id, attachment_id):
        return self._get_now(f"/messages/{message_id}/attachments/{attachment_id}")

    def history_since(self, history_id, page_token=None):
        """One page of changes since history_id; None when Gmail no longer keeps that far back (404)."""
        try:
            return self._get("/history", {"startHistoryId": history_id, "maxResults": 500,
                                          **({"pageToken": page_token} if page_token else {})})
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                return None
            raise

    def list_draft_ids(self, thread_id):
        return []

    # Read-only: every write is refused here as well as by Google.
    def _write_modify_messages(self, *a, **k):
        raise WritesNotAllowed("Read-only connection.")

    _write_trash_message = _write_untrash_message = _write_delete_draft = _write_create_draft = _write_update_draft = _write_deliver = _write_modify_messages


def load_draft_credentials():
    """The drafts-only token, or None when drafts were never allowed (or were turned off)."""
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials

    f = SECRETS / "token_compose.json"
    if not f.exists():
        return None
    creds = Credentials.from_authorized_user_file(str(f), [COMPOSE_SCOPE])
    if set(creds.scopes or []) - {COMPOSE_SCOPE} - IDENTITY_SCOPES:
        raise RuntimeError("Drafts token has more than gmail.compose; refusing to use it.")
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
    return creds


def load_modify_credentials():
    """The labels/Trash token, or None when Gmail changes were never allowed (or were turned off)."""
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials

    f = SECRETS / "token_modify.json"
    if not f.exists():
        return None
    creds = Credentials.from_authorized_user_file(str(f), [MODIFY_SCOPE])
    if set(creds.scopes or []) - {MODIFY_SCOPE} - IDENTITY_SCOPES:
        raise RuntimeError("Changes token has more than gmail.modify; refusing to use it.")
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
    return creds


def load_outgoing_credentials():
    """The send-only token, or None when sending was never allowed (or was turned off)."""
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials

    f = SECRETS / "token_send.json"
    if not f.exists():
        return None
    creds = Credentials.from_authorized_user_file(str(f))        # the scopes saved in the file, so a wider token is seen
    if set(creds.scopes or []) - {SEND_SCOPE} - IDENTITY_SCOPES:
        raise RuntimeError("Send token has more than gmail.send; refusing to use it.")
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
    return creds


def build_raw(to, cc, subject, body, in_reply_to, references, files=()) -> str:
    m = EmailMessage()
    m["To"] = ", ".join(to)
    if cc:
        m["Cc"] = ", ".join(cc)
    m["Subject"] = subject
    if in_reply_to:
        m["In-Reply-To"] = in_reply_to
        m["References"] = references or in_reply_to
    from ..mailhtml import reply_html, reply_plain              # HTML part with **bold** *italic* __underline__ - lists
    m.set_content(reply_plain(body))
    m.add_alternative(reply_html(body), subtype="html")
    for name, mime, data in files:
        main, _, kind = (mime or "").lower().partition("/")
        if not re.fullmatch(r"[\w.+-]+", kind, re.A) or main not in ("application", "image", "audio", "video", "text"):
            main, kind = "application", "octet-stream"          # attached emails and odd types: bytes untouched
        m.add_attachment(data, maintype=main, subtype=kind, filename=name)
    return base64.urlsafe_b64encode(m.as_bytes()).decode()


class LiveGmail(LiveGmailReadOnly):
    """Reads with the read-only token; DRAFTS with the separate compose token; labels and Trash with the separate
    modify token; one approved email with the separate send token (each only when the user allowed it)."""

    def __init__(self, creds, draft_creds, modify_creds=None, out_creds=None, **kw):
        super().__init__(creds, **kw)
        self.draft_creds = draft_creds
        self.modify_creds = modify_creds
        self.out_creds = out_creds

    @property
    def can_send(self):
        return self.out_creds is not None

    def _write_deliver(self, thread_id, to, cc, subject, body, in_reply_to, references, files=()):
        """Sends. Exactly one POST, never repeated. NotSent = certainly not out; any other error = unknown."""
        from google.auth.transport.requests import Request
        if not self.out_creds:
            raise WritesNotAllowed("Sending is not allowed. Settings > Allow sending.")
        try:
            raw = build_raw(to, cc, subject, body, in_reply_to, references, files)
            base, head, kw = API, {}, {"json": {"raw": raw, "threadId": thread_id}}
            if files:
                cut = "om" + secrets.token_hex(16)
                base, head = UPLOAD, {"Content-Type": f"multipart/related; boundary={cut}"}
                kw = {"params": {"uploadType": "multipart"}, "content":
                      (f"--{cut}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n{json.dumps({'threadId': thread_id})}"
                       f"\r\n--{cut}\r\nContent-Type: message/rfc822\r\n\r\n").encode()
                      + base64.urlsafe_b64decode(raw) + f"\r\n--{cut}--\r\n".encode()}
            if not self.out_creds.valid:
                self.out_creds.refresh(Request())
        except Exception as e:  # noqa: BLE001 — before the call
            raise NotSent(f"The email could not be prepared ({type(e).__name__}).") from None
        self._pace(100)
        try:
            r = self.http.post(base + "/messages/send", headers={"Authorization": f"Bearer {self.out_creds.token}", **head}, **kw)
        except httpx.ConnectError:
            raise NotSent("No connection to Gmail.") from None
        self.calls += 1
        if 400 <= r.status_code < 500:
            raise NotSent(f"Gmail refused the email: {self._reason(r)}")
        if r.status_code != 200:
            raise RuntimeError("No clear answer after the email was handed over.")
        return r.json()["id"]

    @property
    def can_write(self):
        return self.modify_creds is not None

    def _modify_call(self, path, json, cost):
        from google.auth.transport.requests import Request
        if not self.modify_creds:
            raise WritesNotAllowed("Gmail changes are not allowed. Settings > Allow Gmail changes.")
        if not self.modify_creds.valid:
            self.modify_creds.refresh(Request())
        self._pace(cost)
        r = self.http.post(API + path, json=json, headers={"Authorization": f"Bearer {self.modify_creds.token}"})
        self.calls += 1
        if r.status_code >= 400:              # no automatic retry: execute re-checks Gmail and reports per item
            raise RuntimeError(f"Gmail refused the change: {self._reason(r)}")
        return r.json() if r.content else {}

    def _write_modify_messages(self, ids, add, remove):
        for i in range(0, len(ids), 1000):
            self._modify_call("/messages/batchModify", {"ids": list(ids[i:i + 1000]), "addLabelIds": list(add),
                                                        "removeLabelIds": list(remove)}, 50)

    def _write_trash_message(self, msg_id):
        self._modify_call(f"/messages/{msg_id}/trash", None, 5)   # recoverable for 30 days; never messages.delete

    def _write_untrash_message(self, msg_id):
        self._modify_call(f"/messages/{msg_id}/untrash", None, 5)  # Undo of a trash (D78)

    @property
    def can_draft(self):
        return self.draft_creds is not None

    def _drafts_call(self, method, path, json=None, params=None):
        from google.auth.transport.requests import Request
        if not self.draft_creds:
            raise WritesNotAllowed("Drafts are not allowed. Settings > Allow drafts.")
        if not self.draft_creds.valid:
            self.draft_creds.refresh(Request())
        self._pace(10)
        r = self.http.request(method, API + path, json=json, params=params,
                              headers={"Authorization": f"Bearer {self.draft_creds.token}"})
        self.calls += 1
        if r.status_code >= 400:              # no automatic retry: a retried create could leave two drafts
            raise RuntimeError(f"Gmail refused the draft: {self._reason(r)}")
        return {} if method == "DELETE" else r.json()   # drafts.delete answers with an empty body

    def list_draft_ids(self, thread_id):
        if not self.draft_creds:
            return []
        out, token = [], None
        while True:
            page = self._drafts_call("GET", "/drafts", params={"maxResults": 500, **({"pageToken": token} if token else {})})
            out += [d["id"] for d in page.get("drafts", []) if d.get("message", {}).get("threadId") == thread_id]
            token = page.get("nextPageToken")
            if not token:
                return out

    def _write_create_draft(self, thread_id, to, cc, subject, body, in_reply_to, references):
        raw = build_raw(to, cc, subject, body, in_reply_to, references)
        return self._drafts_call("POST", "/drafts", json={"message": {"raw": raw, "threadId": thread_id}})["id"]

    def _write_delete_draft(self, draft_id):
        self._drafts_call("DELETE", f"/drafts/{draft_id}")        # Undo of a saved draft (D78); gmail.compose allows it

    def _write_update_draft(self, draft_id, to, cc, subject, body, in_reply_to, references, thread_id=None):
        raw = build_raw(to, cc, subject, body, in_reply_to, references)
        msg = {"raw": raw, **({"threadId": thread_id} if thread_id else {})}
        return self._drafts_call("PUT", f"/drafts/{draft_id}", json={"id": draft_id, "message": msg})["id"]
