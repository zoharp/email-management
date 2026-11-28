"""Live Gmail adapter — READ-ONLY (scope gmail.readonly). Google itself rejects any change made with this token.

Write access (gmail.modify + gmail.compose; the send scope is never requested) is a later, separate consent (D12, D13).
Calls (see ~/.claude/skills/gmail-api/): users.getProfile, users.labels.list, users.messages.list, users.threads.get.
"""
import json
import random
import time
from pathlib import Path

import httpx

from .base import WritesNotAllowed

READONLY_SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]
API = "https://gmail.googleapis.com/gmail/v1/users/me"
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
    if set(creds.scopes or []) - set(READONLY_SCOPES):
        raise RuntimeError("Token has more than read-only scope; refusing to use it for the scan.")
    SECRETS.mkdir(exist_ok=True)
    token_file.write_text(creds.to_json(), encoding="utf-8")
    return creds


class LiveGmailReadOnly:
    mode = "live"
    can_write = False

    def __init__(self, creds, max_retries=6):
        self.creds = creds
        self.http = httpx.Client(timeout=60)
        self.max_retries = max_retries
        self.calls = 0

    def _get(self, path, params=None):
        from google.auth.transport.requests import Request
        for attempt in range(self.max_retries):
            if not self.creds.valid:
                self.creds.refresh(Request())
            r = self.http.get(API + path, params=params, headers={"Authorization": f"Bearer {self.creds.token}"})
            self.calls += 1
            if r.status_code in (429, 500, 502, 503, 504) or (r.status_code == 403 and "rateLimitExceeded" in r.text):
                time.sleep(min(64, 2 ** attempt) + random.random())   # bounded exponential backoff + jitter
                continue
            r.raise_for_status()
            return r.json()
        r.raise_for_status()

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

    def history_since(self, history_id):
        return self._get("/history", {"startHistoryId": history_id})

    def list_draft_ids(self, thread_id):
        return []

    # Read-only: every write is refused here as well as by Google.
    def _write_modify_messages(self, *a, **k):
        raise WritesNotAllowed("Read-only connection.")

    _write_trash_message = _write_create_draft = _write_update_draft = _write_modify_messages
