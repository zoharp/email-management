"""Google sign-in for the web app. Normal sign-in asks for identity only (`openid email`). "Connect Gmail" asks once
more for `gmail.readonly` (offline) and the backend keeps that token in backend/secrets/token_readonly.json, so the
app can scan by itself. Allow drafts (gmail.compose) and Allow Gmail changes (gmail.modify) are separate consents with
their own token files; neither is ever merged into the read token. Allow sending (gmail.send, D69) is a
fourth, separate consent and token file.

Uses the same Desktop OAuth client as the scan (backend/secrets/client_secret.json). Desktop clients accept a
loopback redirect, so Google sends the browser back to the app's own page (http://localhost:3040/?code=...),
the page posts the code to /api/auth/google/finish, and the backend swaps it for an ID token at Google's token
endpoint (TLS, direct server-to-server — so the token's payload is trusted without re-checking its signature,
per OpenID Connect Core 3.1.3.7). Only allowed addresses (the scanned mailbox's owner) get a session.

Session = signed cookie `om_session` = "<email>|<expiry>|<hmac>". Key in backend/secrets/session_key (made once).
"""
import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from pathlib import Path
from urllib.parse import urlencode

import httpx

SECRETS = Path(__file__).resolve().parents[1] / "secrets"
AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
SESSION_DAYS = 30


def client_config() -> dict | None:
    f = SECRETS / "client_secret.json"
    if not f.exists():
        return None
    d = json.loads(f.read_text(encoding="utf-8"))
    return d.get("installed") or d.get("web")


def _key() -> bytes:
    env = os.getenv("SESSION_SECRET")
    if env:
        return env.encode()
    f = SECRETS / "session_key"
    if not f.exists():
        SECRETS.mkdir(exist_ok=True)
        f.write_text(secrets.token_hex(32), encoding="utf-8")
    return f.read_text(encoding="utf-8").strip().encode()


def _sign(text: str) -> str:
    return hmac.new(_key(), text.encode(), hashlib.sha256).hexdigest()


def make_session(email: str) -> str:
    body = f"{email}|{int(time.time()) + SESSION_DAYS * 86400}"
    return f"{body}|{_sign(body)}"


def session_email(cookie: str | None) -> str | None:
    if not cookie or cookie.count("|") != 2:
        return None
    email, exp, sig = cookie.split("|")
    if not hmac.compare_digest(sig, _sign(f"{email}|{exp}")) or not exp.isdigit() or int(exp) < time.time():
        return None
    return email


GMAIL_READONLY = "https://www.googleapis.com/auth/gmail.readonly"
GMAIL_COMPOSE = "https://www.googleapis.com/auth/gmail.compose"     # drafts only in this app (D31)
GMAIL_MODIFY = "https://www.googleapis.com/auth/gmail.modify"       # labels + Trash only in this app (D37)
GMAIL_SEND = "https://www.googleapis.com/auth/gmail.send"           # one approved email at a time (D69)


def start(redirect_uri: str, gmail: bool = False, drafts: bool = False, modify: bool = False,
          outgoing: bool = False) -> tuple[str, str]:
    """Returns (Google URL, signed state cookie). PKCE verifier travels in the signed cookie.
    gmail=True also asks for read-only Gmail access with a refresh token (consent screen shown once).
    drafts=True asks for gmail.compose only (Allow drafts), as its own token: never merged with the read-only one.
    modify=True asks for gmail.modify only (Allow Gmail changes: labels, Trash), as its own token too (D37).
    outgoing=True asks for gmail.send only (Allow sending), as its own token too (D69)."""
    cfg = client_config()
    state, verifier = secrets.token_urlsafe(24), secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    extra = f" {GMAIL_SEND}" if outgoing else f" {GMAIL_MODIFY}" if modify else f" {GMAIL_COMPOSE}" if drafts else (f" {GMAIL_READONLY}" if gmail else "")
    offline = {"access_type": "offline"} if (drafts or modify or outgoing) else         ({"access_type": "offline", "include_granted_scopes": "true"} if gmail else {})
    url = AUTH_URL + "?" + urlencode({
        "client_id": cfg["client_id"], "redirect_uri": redirect_uri, "response_type": "code",
        "scope": "openid email" + extra, "state": state,
        "prompt": "consent select_account" if (gmail or drafts or modify or outgoing) else "select_account",
        "code_challenge": challenge, "code_challenge_method": "S256", **offline,
    })
    body = f"{state}.{verifier}"
    return url, f"{body}.{_sign(body)}"


def finish(code: str, state: str, state_cookie: str | None, redirect_uri: str, allowed: list[str]) -> tuple[str, dict]:
    """Swaps the code for (the user's email, Google's token response). Raises ValueError with a plain-English reason."""
    parts = (state_cookie or "").split(".")
    if len(parts) != 3 or not hmac.compare_digest(parts[2], _sign(f"{parts[0]}.{parts[1]}")) \
            or not hmac.compare_digest(parts[0], state or ""):
        raise ValueError("Sign-in expired. Try again.")
    cfg = client_config()
    r = httpx.post(TOKEN_URL, timeout=20, data={
        "code": code, "client_id": cfg["client_id"], "client_secret": cfg.get("client_secret", ""),
        "redirect_uri": redirect_uri, "grant_type": "authorization_code", "code_verifier": parts[1],
    })
    if r.status_code != 200:
        raise ValueError("Google refused the sign-in. Try again.")
    tokens = r.json()
    claims = decode_id_token(tokens.get("id_token", ""))
    if claims.get("aud") != cfg["client_id"] or claims.get("iss") not in ("https://accounts.google.com", "accounts.google.com") \
            or not claims.get("email_verified") or claims.get("exp", 0) < time.time():
        raise ValueError("Google sign-in could not be verified.")
    email = claims["email"].lower()
    if email not in [a.lower() for a in allowed]:
        raise ValueError(f"{email} is not allowed to open this mailbox.")
    return email, tokens


def save_drafts_token(tokens: dict) -> bool:
    """Keeps the drafts-only token (gmail.compose) in token_compose.json. Refuses modify, send or full-mail scopes."""
    granted = set(tokens.get("scope", "").split())
    if GMAIL_COMPOSE not in granted or not tokens.get("refresh_token"):
        return False
    if any("gmail" in g or "mail.google.com" in g for g in granted - {GMAIL_COMPOSE, GMAIL_READONLY}):
        raise ValueError("Google granted more than drafts access; not stored.")
    cfg = client_config()
    SECRETS.mkdir(exist_ok=True)
    (SECRETS / "token_compose.json").write_text(json.dumps({
        "token": tokens.get("access_token"), "refresh_token": tokens["refresh_token"], "client_id": cfg["client_id"],
        "client_secret": cfg.get("client_secret", ""), "token_uri": TOKEN_URL,
        "scopes": sorted(granted & {GMAIL_COMPOSE, "openid", "email", "https://www.googleapis.com/auth/userinfo.email"}),
    }), encoding="utf-8")
    return True


def remove_drafts_token() -> None:
    (SECRETS / "token_compose.json").unlink(missing_ok=True)


def save_modify_token(tokens: dict) -> bool:
    """Keeps the labels/Trash token (gmail.modify) in token_modify.json. Refuses compose, send or full-mail scopes."""
    granted = set(tokens.get("scope", "").split())
    if GMAIL_MODIFY not in granted or not tokens.get("refresh_token"):
        return False
    if any("gmail" in g or "mail.google.com" in g for g in granted - {GMAIL_MODIFY, GMAIL_READONLY}):
        raise ValueError("Google granted more than label and Trash access; not stored.")
    cfg = client_config()
    SECRETS.mkdir(exist_ok=True)
    (SECRETS / "token_modify.json").write_text(json.dumps({
        "token": tokens.get("access_token"), "refresh_token": tokens["refresh_token"], "client_id": cfg["client_id"],
        "client_secret": cfg.get("client_secret", ""), "token_uri": TOKEN_URL,
        "scopes": sorted(granted & {GMAIL_MODIFY, "openid", "email", "https://www.googleapis.com/auth/userinfo.email"}),
    }), encoding="utf-8")
    return True


def remove_modify_token() -> None:
    (SECRETS / "token_modify.json").unlink(missing_ok=True)


def save_outgoing_token(tokens: dict) -> bool:
    """Keeps the send-only token (gmail.send) in token_send.json. Refuses anything wider."""
    granted = set(tokens.get("scope", "").split())
    if GMAIL_SEND not in granted or not tokens.get("refresh_token"):
        return False
    if any("gmail" in g or "mail.google.com" in g for g in granted - {GMAIL_SEND}):
        raise ValueError("Google granted more than sending; not stored.")
    cfg = client_config()
    SECRETS.mkdir(exist_ok=True)
    (SECRETS / "token_send.json").write_text(json.dumps({
        "token": tokens.get("access_token"), "refresh_token": tokens["refresh_token"], "client_id": cfg["client_id"],
        "client_secret": cfg.get("client_secret", ""), "token_uri": TOKEN_URL,
        "scopes": sorted(granted & {GMAIL_SEND, "openid", "email", "https://www.googleapis.com/auth/userinfo.email"}),
    }), encoding="utf-8")
    return True


def remove_outgoing_token() -> None:
    (SECRETS / "token_send.json").unlink(missing_ok=True)


def save_gmail_token(tokens: dict) -> bool:
    """Keeps a read-only Gmail token (authorized-user format, as google-auth reads it). Refuses anything wider."""
    granted = set(tokens.get("scope", "").split())
    if GMAIL_COMPOSE in granted:          # a drafts consent: handled by save_drafts_token, never stored as the read token
        return False
    if GMAIL_READONLY not in granted or not tokens.get("refresh_token"):
        return False
    if any("gmail" in g and g != GMAIL_READONLY for g in granted):
        raise ValueError("Google granted more than read-only Gmail access; not stored.")
    cfg = client_config()
    SECRETS.mkdir(exist_ok=True)
    (SECRETS / "token_readonly.json").write_text(json.dumps({
        "token": tokens.get("access_token"), "refresh_token": tokens["refresh_token"], "client_id": cfg["client_id"],
        "client_secret": cfg.get("client_secret", ""), "token_uri": TOKEN_URL, "scopes": sorted(granted),
    }), encoding="utf-8")
    return True


def decode_id_token(tok: str) -> dict:
    try:
        payload = tok.split(".")[1]
        return json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
    except Exception:
        return {}
