"""Send a reply (D70): allowed once in Settings, each email shown and approved, sent at most once, exactly as shown."""
import base64
import email
import json
import os
import threading
from types import SimpleNamespace

import httpx
import pytest
from fastapi.testclient import TestClient

from app import actions, auth, sending
from app.gmail.base import NotSent, WritesNotAllowed
from app.gmail.fake import b64
from app.gmail.live import LiveGmail, LiveGmailReadOnly
from test_review_and_actions import _today

GID = "t-today-halden"


class LiveLike:
    def __init__(self, gm, can_send=True):
        self._gm, self.mode, self.can_write, self.can_draft, self.can_send = gm, "live", True, True, can_send

    def __getattr__(self, name):
        return getattr(self._gm, name)


def _prep(env, gm=None, body="Hi Dana, yes.", **kw):
    return sending.prepare(env.con, gm or env.gm, env.mid, GID, _today(env)[GID]["eligible_message_id"], body, **kw)


def _go(env, p, gm=None, token=None):
    return sending.approve(env.con, gm or env.gm, p["id"], token or p["confirm_token"], env.uid, env.me)


def _sent(env):
    return [w for w in env.gm.write_log if w[0] == "send"]


def test_what_is_shown_is_what_is_sent(env):
    p = _prep(env, extra_to=["new@example.test"], extra_cc=["boss@example.test"])
    assert env.gm.write_log == []                                              # the preview sends nothing
    assert p["to"] == ["dana.w@haldensurgical.test", "new@example.test"] and p["cc"] == ["boss@example.test"]
    r = _go(env, p)
    assert r["status"] == "sent"
    (_, _, gid, to, cc, subject, body), = _sent(env)
    assert (gid, list(to), list(cc), subject, body) == (GID, p["to"], p["cc"], p["subject"], p["body"])
    row = env.con.execute("SELECT direction FROM messages WHERE body_text LIKE '%Hi Dana, yes.%'").fetchone()
    assert row["direction"] == "out"                                            # shows in the conversation at once


def test_needs_the_settings_permission(env):
    off = LiveLike(env.gm, can_send=False)                                      # drafts + changes allowed, sending not
    with pytest.raises(WritesNotAllowed, match="Allow sending"):
        _prep(env, off)
    p = _prep(env, LiveLike(env.gm))
    with pytest.raises(WritesNotAllowed, match="Allow sending"):                # turned off after the preview
        _go(env, p, off)
    assert not _sent(env)


def test_token_belongs_to_one_email_and_works_once(env):
    a, b = _prep(env, body="A"), _prep(env, body="B")
    for bad in ("wrong", b["confirm_token"]):
        with pytest.raises(WritesNotAllowed):
            _go(env, a, token=bad)
    with pytest.raises(WritesNotAllowed):
        sending.approve(env.con, env.gm, a["id"], None, env.uid, env.me)
    assert not _sent(env)
    _go(env, a)
    with pytest.raises(WritesNotAllowed, match="already"):
        _go(env, a)
    assert len(_sent(env)) == 1


def test_double_click_sends_once(env):
    p, res = _prep(env), []

    def click():
        try:
            res.append(_go(env, p)["status"])
        except WritesNotAllowed:
            res.append("blocked")
    ts = [threading.Thread(target=click) for _ in range(4)]
    [t.start() for t in ts], [t.join() for t in ts]
    assert sorted(res) == ["blocked"] * 3 + ["sent"] and len(_sent(env)) == 1


def test_no_answer_is_unknown_and_never_retried(env):
    p = _prep(env)
    env.gm.fail_next["deliver"] = 1
    r = _go(env, p)
    assert r["status"] == "unknown" and "Gmail Sent" in r["detail"]
    sending._USED.clear()                                                       # as after a restart
    with pytest.raises(WritesNotAllowed, match="already"):
        _go(env, p)
    assert not _sent(env)
    h = sending.history(env.con, env.mid)[0]
    assert h["result"] == "unknown" and "dana.w@haldensurgical.test" in h["result_detail"]


def test_failed_reread_after_sending_still_says_sent(env, monkeypatch):
    p = _prep(env)
    monkeypatch.setattr(sending, "store_thread", lambda *a: 1 / 0)
    assert _go(env, p)["status"] == "sent"


def test_changed_conversation_or_old_preview_is_not_sent(env):
    p = _prep(env)
    env.gm.external_add_message({"id": "mN", "threadId": GID, "labelIds": ["INBOX"], "internalDate": str(env.now_ms + 10 ** 8),
                                 "snippet": "x", "payload": {"mimeType": "text/plain", "headers": [
                                     {"name": "From", "value": "dana.w@haldensurgical.test"}], "body": {"data": b64("Stop")}}})
    assert _go(env, p)["status"] == "changed"
    with pytest.raises(ValueError, match="newer email"):
        _prep(env)
    env2 = sending.prepare(env.con, env.gm, env.mid, GID, "mN", "ok")
    env.con.execute("UPDATE outbox SET created_ms=created_ms-16*60000 WHERE id=?", (env2["id"],))
    with pytest.raises(WritesNotAllowed, match="expired"):
        _go(env, env2)
    assert not _sent(env)


def test_bad_input_is_refused(env):
    for kw in ({"body": "  "}, {"body": None}, {"extra_to": ["Dana; evil@x.test"]}, {"extra_cc": ["a@b.test\nBcc: c@d.test"]}):
        with pytest.raises(ValueError):
            _prep(env, **kw)


def test_to_can_be_changed(env):
    p = _prep(env, to=["New@Example.test"])                                     # R124: the sender is replaced
    assert p["to"] == ["new@example.test"] and p["sender_left_out"] is True and p["goes_elsewhere"] is False
    _go(env, p)
    assert list(_sent(env)[0][3]) == ["new@example.test"]
    assert _prep(env)["sender_left_out"] is False


def test_reply_all_never_brings_a_removed_sender_back(env):
    raw = env.gm.get_thread(GID)
    for m in raw["messages"]:
        m["payload"]["headers"] = [h for h in m["payload"]["headers"] if h["name"].lower() != "cc"]
        m["payload"]["headers"].append({"name": "Cc", "value": "lee@example.test, new@example.test"})
    gm = LiveLike(env.gm)
    gm.get_thread = lambda gid: raw
    p = _prep(env, gm, reply_all=True, to=["new@example.test"])
    assert p["to"] == ["new@example.test"] and "lee@example.test" in p["cc"]
    assert not {"dana.w@haldensurgical.test", "new@example.test"} & set(p["cc"])


def test_changed_to_must_be_real_addresses(env):
    for bad in ([], "a@b.test", ["Dana; evil@x.test"], ["a@b.test\nBcc: c@d.test"]):
        with pytest.raises(ValueError):
            _prep(env, to=bad)
        with pytest.raises(ValueError):
            actions.preview(env.con, env.gm, env.mid, [{"gmail_thread_id": GID, "action": "reply", "draft_body": "Hi", "to": bad,
                                                        "eligible_message_id": _today(env)[GID]["eligible_message_id"]}], "me")


def test_reply_to_elsewhere_is_flagged(env):
    raw = env.gm.get_thread(GID)
    for m in raw["messages"]:
        m["payload"]["headers"].append({"name": "Reply-To", "value": "other@evil.test"})
    gm = LiveLike(env.gm)
    gm.get_thread = lambda gid: raw
    p = _prep(env, gm)
    assert p["to"] == ["other@evil.test"] and p["goes_elsewhere"] is True and _prep(env)["goes_elsewhere"] is False


def test_a_review_batch_cannot_send(env):
    for it in _today(env).values():
        with pytest.raises(Exception):
            actions.preview(env.con, env.gm, env.mid, [{"gmail_thread_id": it["gmail_thread_id"], "action": "send",
                                                        "eligible_message_id": it["eligible_message_id"]}], "me")
        break
    assert not _sent(env)


def test_live_adapter_posts_once():
    with pytest.raises(WritesNotAllowed):
        LiveGmailReadOnly(creds=None)._write_deliver("t", ["x@y.test"], [], "s", "b", None, None)
    with pytest.raises(WritesNotAllowed):                                        # compose + modify tokens are not enough
        tok = SimpleNamespace(valid=True, token="t")
        LiveGmail(None, tok, tok)._write_deliver("t", ["x@y.test"], [], "s", "b", None, None)
    seen = []

    def adapter(code, exc=None):
        a = LiveGmail(None, None, None, SimpleNamespace(valid=True, token="out-token"))
        a._pace = lambda u: None

        def post(url, **kw):
            seen.append((url, kw))
            if exc:
                raise exc
            return SimpleNamespace(status_code=code, json=lambda: {"id": "m1"}, text="")
        a.http = SimpleNamespace(post=post)
        return a
    args = ("t1", ["x@y.test"], ["c@y.test"], "Re: s", "body é", "<m@id>", "<m@id>")
    assert adapter(200)._write_deliver(*args) == "m1"
    url, kw = seen[0]
    m = email.message_from_bytes(base64.urlsafe_b64decode(kw["json"]["raw"]))
    assert url.endswith("/messages/send") and kw["json"]["threadId"] == "t1" and kw["headers"]["Authorization"] == "Bearer out-token"
    assert m["To"] == "x@y.test" and m["Cc"] == "c@y.test" and m["Bcc"] is None and m["In-Reply-To"] == "<m@id>"
    for code, exc, want in ((403, None, NotSent), (500, None, RuntimeError), (200, httpx.ReadTimeout("x"), httpx.ReadTimeout),
                            (200, httpx.ConnectError("x"), NotSent)):
        seen.clear()
        with pytest.raises(want) as e:
            adapter(code, exc)._write_deliver(*args)
        assert len(seen) == 1 and (want is NotSent) == isinstance(e.value, NotSent)


def test_send_token_is_send_only(monkeypatch, tmp_path):
    monkeypatch.setattr(auth, "SECRETS", tmp_path)
    monkeypatch.setattr(auth, "client_config", lambda: {"client_id": "cid.test", "client_secret": "s"})
    base = {"access_token": "a", "refresh_token": "r"}
    url, _ = auth.start("http://localhost:3040/", outgoing=True)
    assert "gmail.send" in url and "gmail.compose" not in url and "gmail.modify" not in url
    assert "access_type=offline" in url and "include_granted_scopes" not in url
    assert "gmail.send" not in auth.start("http://localhost:3040/", gmail=True)[0]
    tok = {**base, "scope": f"openid {auth.GMAIL_SEND}"}
    assert auth.save_outgoing_token(tok) is True
    assert not (auth.save_gmail_token(tok) or auth.save_drafts_token(tok) or auth.save_modify_token(tok))
    assert json.loads((tmp_path / "token_send.json").read_text())["scopes"] == sorted({auth.GMAIL_SEND, "openid"})
    assert auth.save_outgoing_token({**base, "scope": "openid email"}) is False
    for wider in (auth.GMAIL_COMPOSE, auth.GMAIL_MODIFY, "https://mail.google.com/"):
        with pytest.raises(ValueError):
            auth.save_outgoing_token({**base, "scope": f"{auth.GMAIL_SEND} {wider}"})
    auth.remove_outgoing_token()
    assert not (tmp_path / "token_send.json").exists()


@pytest.fixture(scope="module")
def client():
    os.environ["GMAIL_MODE"] = "fake"
    from app import main
    with TestClient(main.app) as c:
        yield c


def test_api(client):
    t = client.get(f"/api/threads/{GID}").json()
    pid = [m for m in t["messages"] if m["direction"] == "in"][-1]["gmail_message_id"]
    req = {"gmail_thread_id": GID, "parent_id": pid, "body": "Shown text"}
    assert client.post("/api/send/preview", json={**req, "body": ""}).status_code == 400
    p = client.post("/api/send/preview", json=req).json()
    assert client.post("/api/send/approve", json={"id": p["id"], "confirm_token": "x"}).status_code == 403
    assert client.post("/api/send/approve", json={}).status_code == 403
    # a text or recipient smuggled into the approval is ignored
    r = client.post("/api/send/approve", json={"id": p["id"], "confirm_token": p["confirm_token"], "body": "Other", "to": ["x@y.test"]})
    assert r.json()["status"] == "sent" and r.json()["to"] == p["to"]
    from app import main
    assert main.S.adapter.write_log[-1][-1] == p["body"] and p["body"].startswith("Shown text" + chr(10) * 2 + "On ")
    top = client.get("/api/activity").json()[0]
    assert top["action"] == "send" and top["result"] == "done" and json.loads(top["target_ids"])


def test_reply_keeps_the_conversation_under_it(env):
    """R151: a reply carries the email it answers, quoted as Gmail does, and the earlier emails when that one has none."""
    p = _prep(env, reply_all=True)
    text, _, quote = p["body"].partition("\n\n")
    assert text == "Hi Dana, yes." and quote.startswith("On ") and " wrote:\n> Can you give us a date" in quote
    assert "> On " in quote and ">> The support account was disabled" in quote                   # nested, newest first
    assert ">>> You will need the dedicated support account" in quote
    assert quote.index("support account was disabled") < quote.index("Next step on our side")
    _go(env, p)
    (_, _, _, _, _, _, body), = _sent(env)
    assert body == p["body"]                                                     # the quote is what was shown
