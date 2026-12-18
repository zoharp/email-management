"""Forward an email (D74): same approval and single path as a reply; text and attachments exactly as shown, or no email."""
import base64
import email
import json
from types import SimpleNamespace

import pytest

from app import forwarding, sending
from app.gmail.base import WritesNotAllowed
from app.gmail.fake import b64
from app.gmail.live import LiveGmail
from test_review_and_actions import _today
from test_sending import GID, LiveLike, _go, _sent

PDF = b"%PDF-1.4 \x00\xff original bytes"


def _b(data):
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def _pid(env):
    return _today(env)[GID]["eligible_message_id"]


def _attach(env):
    """The newest email gets a body in two formats, a PDF (by id) and a small calendar file (inline data)."""
    pid = _pid(env)
    m = env.gm.messages[pid]
    env.gm.attachments["a1"] = {"size": len(PDF), "data": _b(PDF)}
    plain = "Plain text\n\nOn Mon, Dana wrote:\n> earlier"
    m["payload"] = {"mimeType": "multipart/mixed", "headers": m["payload"]["headers"], "body": {}, "parts": [
        {"partId": "0", "mimeType": "multipart/alternative", "body": {}, "parts": [
            {"partId": "0.0", "mimeType": "text/plain", "filename": "", "body": {"data": b64(plain)}},
            {"partId": "0.1", "mimeType": "text/html", "filename": "", "body": {"data": b64("<p>HTML text</p>")}}]},
        {"partId": "1", "mimeType": "application/pdf", "filename": "Quote.pdf", "body": {"attachmentId": "a1", "size": len(PDF)}},
        {"partId": "2", "mimeType": "text/calendar", "filename": "invite.ics", "body": {"data": b64("ICS"), "size": 3}}]}
    return pid


def _prep(env, pid, gm=None, note="FYI", to=("shir@orcanos.test",), **kw):
    return sending.prepare(env.con, gm or env.gm, env.mid, GID, pid, note, to=list(to), forward=True, **kw)


def test_shown_is_sent_with_attachments(env):
    p = _prep(env, _attach(env), extra_cc=["boss@example.test", "shir@orcanos.test"])
    assert not _sent(env) and p["to"] == ["shir@orcanos.test"] and p["cc"] == ["boss@example.test"]   # never the sender
    assert p["subject"].startswith("Fwd: ") and not p["goes_elsewhere"]
    assert p["body"].startswith("FYI\n\n---------- Forwarded message ---------\nFrom: ")
    assert "Plain text" in p["body"] and "> earlier" in p["body"] and "HTML text" not in p["body"]
    assert [(f["name"], f["on"]) for f in p["files"]] == [("Quote.pdf", True), ("invite.ics", True)]
    assert _go(env, p)["status"] == "sent"
    (_, mid, gid, to, cc, subject, body), = _sent(env)
    assert (gid, list(to), list(cc), subject, body) == (GID, p["to"], p["cc"], p["subject"], p["body"])
    assert env.gm.sent_files[mid] == [("Quote.pdf", "application/pdf", PDF), ("invite.ics", "text/calendar", b"ICS")]
    assert "Forwarded to: shir@orcanos.test" in sending.history(env.con, env.mid)[0]["result_detail"]


def test_unticked_attachment_stays_out(env):
    p = _prep(env, _attach(env), skip=["1"])
    assert [f["on"] for f in p["files"]] == [False, True]
    _go(env, p)
    assert [f[0] for f in env.gm.sent_files[_sent(env)[0][1]]] == ["invite.ics"]


def test_no_note_needed_but_a_recipient_is(env):
    pid = _pid(env)
    assert _prep(env, pid, note="")["body"].startswith("---------- Forwarded")
    for kw in ({"to": ()}, {"to": ("Dana; x@y.test",)}, {"extra_cc": ["a@b.test\nBcc: c@d.test"]}, {"note": None}):
        with pytest.raises(ValueError):
            _prep(env, pid, **kw)
    with pytest.raises(ValueError):
        _prep(env, "nope")
    with pytest.raises(WritesNotAllowed, match="Allow sending"):
        _prep(env, pid, LiveLike(env.gm, can_send=False))
    assert not _sent(env)


def test_missing_changed_or_unreadable_attachment_stops_it(env):
    pid = _attach(env)
    a = _prep(env, pid)
    was = env.gm.attachments.pop("a1")                       # Gmail does not give it
    r = _go(env, a)
    env.gm.attachments["a1"] = was
    assert r["status"] == "refused" and "attachments" in r["detail"]
    b = _prep(env, pid)
    env.gm.messages[pid]["payload"]["parts"][1]["body"]["size"] += 1
    assert _go(env, b)["status"] == "refused"
    c = _prep(env, pid)
    env.gm.attachments["a1"] = {"size": 0, "data": ""}
    assert _go(env, c)["status"] == "refused"
    assert not _sent(env)


def test_too_big_is_shown_and_refused(env, monkeypatch):
    pid = _attach(env)
    monkeypatch.setattr(forwarding, "MAX_BYTES", 10)
    p = _prep(env, pid)
    assert p["too_big"] and _go(env, p)["status"] == "refused" and not _sent(env)
    assert not _prep(env, pid, skip=["1"])["too_big"]


def test_once_only_and_changed_conversation(env):
    pid = _pid(env)
    p = _prep(env, pid)
    _go(env, p)
    with pytest.raises(WritesNotAllowed, match="already"):
        _go(env, p)
    p = _prep(env, pid)
    env.gm.external_add_message({"id": "mN", "threadId": GID, "labelIds": ["INBOX"], "internalDate": str(env.now_ms + 10 ** 8),
                                 "snippet": "x", "payload": {"mimeType": "text/plain", "headers": [
                                     {"name": "From", "value": "dana.w@haldensurgical.test"}], "body": {"data": b64("New")}}})
    assert _go(env, p)["status"] == "changed" and len(_sent(env)) == 1
    assert _prep(env, pid)["forward"]                    # an older email may be forwarded; a reply to it may not


def test_no_answer_is_unknown_and_never_retried(env):
    p = _prep(env, _attach(env))
    env.gm.fail_next["deliver"] = 1
    assert _go(env, p)["status"] == "unknown"
    with pytest.raises(WritesNotAllowed, match="already"):
        _go(env, p)
    assert not _sent(env)


def test_reading_the_email():
    def msg(payload):
        return forwarding.read({"id": "m", "payload": payload})
    text, _ = msg({"mimeType": "text/html", "body": {"data": b64('<p>See <a href="https://x.test/?a=1&amp;b=2">here</a></p>')}})
    assert "here (https://x.test/?a=1&b=2)" in " ".join(text.split())
    text, files = msg({"mimeType": "multipart/mixed", "parts": [
        {"partId": "0", "mimeType": "text/plain", "body": {"data": b64("Body")}},
        {"partId": "1", "mimeType": "text/plain", "filename": "notes.txt", "body": {"data": b64("File"), "size": 4}},
        {"partId": "2", "mimeType": "message/rfc822", "filename": "", "body": {"attachmentId": "z", "size": 9},
         "parts": [{"partId": "2.0", "mimeType": "text/plain", "body": {"data": b64("Inner")}}]}]})
    assert text == "Body" and [f["name"] for f in files] == ["notes.txt", "attachment-2.eml"]


def test_live_adapter_uploads_once_with_the_files():
    seen = []

    def post(url, **kw):
        seen.append((url, kw))
        return SimpleNamespace(status_code=200, json=lambda: {"id": "m1"})
    a = LiveGmail(None, None, None, SimpleNamespace(valid=True, token="out-token"))
    a._pace = lambda u: None
    a.http = SimpleNamespace(post=post)
    files = [("הצעה.pdf", "application/pdf", PDF), ("fwd.eml", "message/rfc822", b"From: a\r\n\r\nx"), ("n.txt", "text/plain", b"a\nb")]
    assert a._write_deliver("t1", ["x@y.test"], [], "Fwd: s", "body é", "<m@id>", "<m@id>", files) == "m1"
    (url, kw), = seen
    assert "/upload/" in url and kw["params"] == {"uploadType": "multipart"} and kw["headers"]["Authorization"] == "Bearer out-token"
    whole = email.message_from_bytes(b"Content-Type: " + kw["headers"]["Content-Type"].encode() + b"\r\n\r\n" + kw["content"])
    meta, inner = whole.get_payload()
    assert json.loads(meta.get_payload()) == {"threadId": "t1"} and inner.get_content_type() == "message/rfc822"
    m = inner.get_payload(0)
    assert m["To"] == "x@y.test" and m["Subject"] == "Fwd: s"
    got = [(p.get_filename(), p.get_payload(decode=True)) for p in m.walk() if p.get_content_disposition() == "attachment"]
    assert [d for _, d in got] == [PDF, b"From: a\r\n\r\nx", b"a\nb"] and got[1][0] == "fwd.eml"


def test_forward_brings_the_earlier_emails_when_the_email_has_none(env):
    """R151: the newest email has no history of its own, so the conversation before it follows, quoted."""
    p = _prep(env, _pid(env))
    assert "Can you give us a date" in p["body"] and "> The support account was disabled" in p["body"]
    assert "Next step on our side" in p["body"]
    p = _prep(env, _attach(env))                                                 # it has its own history: nothing added
    assert "support account was disabled" not in p["body"]
