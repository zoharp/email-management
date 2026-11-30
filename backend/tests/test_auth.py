"""Google sign-in: signed session cookie, state check, allowed-address check (no network: Google's token call is faked)."""
import base64
import json
import time

import pytest

from app import auth


@pytest.fixture(autouse=True)
def _cfg(monkeypatch):
    monkeypatch.setenv("SESSION_SECRET", "test-secret")
    monkeypatch.setattr(auth, "client_config", lambda: {"client_id": "cid.test", "client_secret": "s"})


def _id_token(**claims):
    body = {"aud": "cid.test", "iss": "https://accounts.google.com", "email_verified": True,
            "exp": time.time() + 600, "email": "me@owner.test", **claims}
    seg = base64.urlsafe_b64encode(json.dumps(body).encode()).rstrip(b"=").decode()
    return f"x.{seg}.y"


class _Resp:
    def __init__(self, tok, code=200):
        self.status_code, self._tok = code, tok

    def json(self):
        return {"id_token": self._tok}


def test_session_cookie_roundtrip_and_tamper():
    c = auth.make_session("me@owner.test")
    assert auth.session_email(c) == "me@owner.test"
    assert auth.session_email(c.replace("me@", "eve@")) is None
    assert auth.session_email("me@owner.test|1|bad") is None
    assert auth.session_email(None) is None


def test_expired_session_rejected():
    body = f"me@owner.test|{int(time.time()) - 5}"
    assert auth.session_email(f"{body}|{auth._sign(body)}") is None


def test_start_asks_for_identity_only():
    url, _ = auth.start("http://localhost:3040/")
    assert "scope=openid+email" in url and "gmail" not in url and "code_challenge=" in url


def test_finish_owner_ok_stranger_and_bad_state_refused(monkeypatch):
    url, cookie = auth.start("http://localhost:3040/")
    state = cookie.split(".")[0]
    monkeypatch.setattr(auth.httpx, "post", lambda *a, **k: _Resp(_id_token()))
    assert auth.finish("c", state, cookie, "http://localhost:3040/", ["me@owner.test"])[0] == "me@owner.test"
    with pytest.raises(ValueError, match="not allowed"):
        auth.finish("c", state, cookie, "http://localhost:3040/", ["other@owner.test"])
    with pytest.raises(ValueError, match="expired"):
        auth.finish("c", "forged", cookie, "http://localhost:3040/", ["me@owner.test"])
    monkeypatch.setattr(auth.httpx, "post", lambda *a, **k: _Resp(_id_token(aud="someone-else")))
    with pytest.raises(ValueError, match="verified"):
        auth.finish("c", state, cookie, "http://localhost:3040/", ["me@owner.test"])


def test_connect_gmail_asks_read_only_offline():
    url, _ = auth.start("http://localhost:3040/", gmail=True)
    assert "gmail.readonly" in url and "access_type=offline" in url
    assert "gmail.modify" not in url and "gmail.send" not in url and "gmail.compose" not in url


def test_gmail_token_saved_only_when_read_only(monkeypatch, tmp_path):
    monkeypatch.setattr(auth, "SECRETS", tmp_path)
    base = {"access_token": "a", "refresh_token": "r"}
    assert auth.save_gmail_token({**base, "scope": "openid email"}) is False                 # sign-in only
    assert auth.save_gmail_token({**base, "scope": f"openid {auth.GMAIL_READONLY}"}) is True
    saved = json.loads((tmp_path / "token_readonly.json").read_text())
    assert saved["refresh_token"] == "r" and auth.GMAIL_READONLY in saved["scopes"]
    with pytest.raises(ValueError):
        auth.save_gmail_token({**base, "scope": f"{auth.GMAIL_READONLY} https://www.googleapis.com/auth/gmail.modify"})
