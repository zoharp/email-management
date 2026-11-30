"""Allow Gmail changes (D37): labels + Trash use their own gmail.modify token, only through the guard, never send/delete."""
import json
from types import SimpleNamespace

import pytest

from app import auth
from app.gmail.base import WritesNotAllowed
from app.gmail.guard import Guard
from app.gmail.live import MODIFY_SCOPE, LiveGmail


def test_changes_consent_is_modify_only_and_kept_apart(monkeypatch, tmp_path):
    monkeypatch.setattr(auth, "SECRETS", tmp_path)
    monkeypatch.setattr(auth, "client_config", lambda: {"client_id": "cid.test", "client_secret": "s"})
    base = {"access_token": "a", "refresh_token": "r"}
    url, _ = auth.start("http://localhost:3040/", modify=True)
    assert "gmail.modify" in url and "access_type=offline" in url and "include_granted_scopes" not in url
    assert "gmail.send" not in url and "gmail.compose" not in url and "gmail.readonly" not in url
    tok = {**base, "scope": f"openid {auth.GMAIL_MODIFY}"}
    assert auth.save_gmail_token(tok) is False and auth.save_drafts_token(tok) is False   # not stored as read / drafts
    assert auth.save_modify_token(tok) is True
    saved = json.loads((tmp_path / "token_modify.json").read_text())
    assert saved["scopes"] == sorted({auth.GMAIL_MODIFY, "openid"}) and MODIFY_SCOPE == auth.GMAIL_MODIFY
    assert auth.save_modify_token({**base, "scope": "openid email"}) is False
    for wider in (auth.GMAIL_COMPOSE, "https://www.googleapis.com/auth/gmail.send", "https://mail.google.com/"):
        with pytest.raises(ValueError):
            auth.save_modify_token({**base, "scope": f"{auth.GMAIL_MODIFY} {wider}"})
    auth.remove_modify_token()
    assert not (tmp_path / "token_modify.json").exists()


def test_live_adapter_changes_need_the_modify_token():
    a = LiveGmail(creds=None, draft_creds=None)
    assert a.can_write is False
    with pytest.raises(WritesNotAllowed):
        a._write_trash_message("m1")
    seen = []
    a = LiveGmail(creds=None, draft_creds=None, modify_creds=SimpleNamespace(valid=True, token="t"))
    a._pace = lambda units: None
    a.http = SimpleNamespace(post=lambda url, **kw: seen.append((url, kw)) or SimpleNamespace(status_code=204, content=b"",
                                                                                                json=lambda: {}))
    assert a.can_write is True and a.can_draft is False
    a._write_modify_messages([f"m{i}" for i in range(1500)], ["Label_9"], ["INBOX"])
    a._write_trash_message("m7")
    assert [u.rsplit("/users/me", 1)[1] for u, _ in seen] == ["/messages/batchModify"] * 2 + ["/messages/m7/trash"]
    assert len(seen[0][1]["json"]["ids"]) == 1000 and len(seen[1][1]["json"]["ids"]) == 500
    assert seen[0][1]["json"]["addLabelIds"] == ["Label_9"] and seen[0][1]["json"]["removeLabelIds"] == ["INBOX"]
    assert not any("delete" in u or "send" in u for u, _ in seen)


def test_guard_still_needs_allow_switch_and_approved_batch():
    on = {"v": False}
    g = Guard(SimpleNamespace(mode="live", can_write=True, can_draft=False), lambda: on["v"])
    with pytest.raises(WritesNotAllowed, match="switched off"):
        g.check(True)
    on["v"] = True
    g.check(True)
    with pytest.raises(WritesNotAllowed):
        g.check(False)
    with pytest.raises(WritesNotAllowed, match="Allow Gmail changes"):
        Guard(SimpleNamespace(mode="live", can_write=False), lambda: True).check(True)
