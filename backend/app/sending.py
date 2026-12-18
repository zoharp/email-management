"""Send a reply or a forward (D70, D74). Two steps, always one email: `prepare` shows exactly what will go out and to whom; `approve`
sends that stored text with the one-time token from the preview. Nothing in it can change after it was shown.

Needs Settings > Allow sending (gmail.send, its own token). Only main.py calls this module, only from the user's click:
Review batches, My assistant, rules, scans and the AI have no path here (tests/test_safety.py).
A token works once. There is no retry: after a timeout the email may be out, so the row stays 'unknown'."""
import hashlib
import json
import logging
import secrets
import threading
import time

from . import forwarding
from .actions import PREVIEW_TTL_S, _emails, reply_payload
from .db import Tx
from .gmail.base import NotSent, WritesNotAllowed
from .gmail.guard import Guard
from .gmail.parse import parse_message
from .sync import _Resolver, revision, store_thread

_LOCK = threading.Lock()
_USED: set[str] = set()      # confirm hashes spent in this process, whatever happens to the row
ALREADY = "This email was already approved. It is never sent twice."


def _hash(token) -> str:
    return hashlib.sha256((token or "").encode()).hexdigest()


def _state(con, oid):
    r = dict(con.execute("SELECT id, status, detail, payload FROM outbox WHERE id=?", (oid,)).fetchone())
    p = json.loads(r.pop("payload"))
    return {**r, "to": p["to"], "cc": p["cc"]}


def _close(con, oid, status, detail=None, msg_id=None):
    con.execute("UPDATE outbox SET status=?, detail=?, gmail_message_id=?, finished_at=strftime('%Y-%m-%dT%H:%M:%SZ','now') "
                "WHERE id=?", (status, detail, msg_id, oid))


def prepare(con, adapter, mailbox_id, gid, parent_id, body, reply_all=False, extra_to=None, extra_cc=None, actor="", to=None,
            forward=False, skip=None):
    Guard(adapter, lambda: False).check_outgoing(True)
    if not isinstance(body, str) or not (forward or body.strip()):      # a forward needs no note
        raise ValueError("The email is empty.")
    me = con.execute("SELECT email FROM mailboxes WHERE id=?", (mailbox_id,)).fetchone()["email"].lower()
    t = con.execute("SELECT id FROM threads WHERE mailbox_id=? AND gmail_thread_id=?", (mailbox_id, gid)).fetchone()
    if not t:
        raise ValueError("Conversation not found.")
    raw = adapter.get_thread(gid)["messages"]                                    # Gmail now, not the saved copy
    msgs = [parse_message(m) for m in raw]
    real = [m for m in msgs if "DRAFT" not in m["label_ids"]]
    parent = next((m for m in real if m["gmail_message_id"] == parent_id), None)
    if not parent:
        raise ValueError(f"The email you {'forward' if forward else 'answer'} is no longer in this conversation. Reload the page.")
    if not forward and any(m["from_email"] != me and "SENT" not in m["label_ids"] and m["internal_ms"] > parent["internal_ms"] for m in real):
        raise ValueError("A newer email arrived in this conversation. Click Scan now, read it, then send.")
    files = []
    if forward:
        p, files = forwarding.payload(next(m for m in raw if m["id"] == parent_id), parent, body, to, extra_cc, skip, real)
    else:
        p = reply_payload(parent, me, body, reply_all, extra_to, extra_cc, to, real)
    for e in [*p["to"], *p["cc"]]:
        _emails([e])                                # every recipient a plain address, also those from the email
    p["subject"] = " ".join(p["subject"].split())
    main, everyone = parent["reply_to"] or parent["from_email"], {*p["to"], *p["cc"]}
    token = secrets.token_urlsafe(24)
    oid = con.execute("INSERT INTO outbox(mailbox_id,thread_id,parent_id,confirm_hash,expected_revision,payload,actor,created_ms) "
                      "VALUES (?,?,?,?,?,?,?,?)", (mailbox_id, t["id"], parent_id, _hash(token), revision(msgs),
                                                   json.dumps(p), actor, int(time.time() * 1000))).lastrowid
    return {"id": oid, "confirm_token": token, "expires_in_s": PREVIEW_TTL_S, "from": me, "to": p["to"], "cc": p["cc"],
            "subject": p["subject"], "body": p["body"], "sender": parent["from_email"],
            "reply_to": main,
            "goes_elsewhere": not forward and main != parent["from_email"] and main in p["to"],     # Reply-To is not who wrote
            "sender_left_out": not forward and not {main, parent["from_email"]} & everyone,         # taken off To by the user (R124)
            "has_draft": len(real) != len(msgs), "forward": bool(forward), "files": files, "too_big": forwarding.too_big(p)}


def approve(con, adapter, oid, token, user_id, my_emails):
    r = con.execute("SELECT o.*, t.gmail_thread_id FROM outbox o JOIN threads t ON t.id=o.thread_id WHERE o.id=?",
                    (oid,)).fetchone()
    h = _hash(token)
    if not r or not secrets.compare_digest(r["confirm_hash"], h):
        raise WritesNotAllowed("Unknown email or wrong confirm token.")
    guard = Guard(adapter, lambda: False)
    guard.check_outgoing(True)
    with _LOCK:                                     # a double click, or two tabs: only one gets through
        if h in _USED or r["status"] != "prepared":
            raise WritesNotAllowed(ALREADY)
        if time.time() * 1000 - r["created_ms"] > PREVIEW_TTL_S * 1000:
            _close(con, oid, "expired")
            raise WritesNotAllowed("The preview expired. Click Send again to check the email.")
        _USED.add(h)
    gid, p = r["gmail_thread_id"], json.loads(r["payload"])
    try:
        raw = adapter.get_thread(gid)["messages"]
        now = revision([parse_message(m) for m in raw])
    except Exception:  # noqa: BLE001 — nothing was sent
        _close(con, oid, "refused", "Not sent. Could not read the conversation from Gmail.")
        return _state(con, oid)
    if now != r["expected_revision"]:
        _close(con, oid, "changed", "Not sent. The conversation changed after the preview. Check it and click Send again.")
        return _state(con, oid)
    extra = {}
    if p.get("files"):                              # read before anything goes out: all of them, or no email
        if forwarding.too_big(p):
            _close(con, oid, "refused", "Not sent. The attachments are too big for one email.")
            return _state(con, oid)
        try:
            extra = {"files": forwarding.load(adapter, next(m for m in raw if m["id"] == r["parent_id"]), p["files"])}
        except Exception:  # noqa: BLE001 — nothing was sent
            _close(con, oid, "refused", "Not sent. Could not read the attachments from Gmail. Click Send again.")
            return _state(con, oid)
    with Tx(con):                                   # saved before the call: a crash leaves 'sending', never a second email
        won = con.execute("UPDATE outbox SET status='sending', approved_at=strftime('%Y-%m-%dT%H:%M:%SZ','now') "
                          "WHERE id=? AND status='prepared'", (oid,)).rowcount
    if won != 1:
        raise WritesNotAllowed(ALREADY)
    try:
        mid = guard.deliver(True, thread_id=gid,
                            **{k: p[k] for k in ("to", "cc", "subject", "body", "in_reply_to", "references")}, **extra)
    except NotSent as e:
        _close(con, oid, "refused", f"Not sent. {e}"[:300])
        return _state(con, oid)
    except Exception:  # noqa: BLE001 — no clear answer: it may be out
        _close(con, oid, "unknown", "Gmail did not answer, so the email may or may not have been sent. "
                                    "Look in Gmail Sent before you send it again.")
        return _state(con, oid)
    _close(con, oid, "sent", None, mid)
    try:                                            # show it in the conversation; the email is already out
        store_thread(con, r["mailbox_id"], _Resolver(con, user_id, my_emails), adapter.get_thread(gid))
    except Exception:  # noqa: BLE001 — the next scan brings it
        logging.getLogger(__name__).warning("re-read after an approved email failed")
    return _state(con, oid)


def history(con, mailbox_id):
    """Approved emails, in the shape of /api/activity rows."""
    out = []
    for r in con.execute("SELECT o.*, t.subject FROM outbox o JOIN threads t ON t.id=o.thread_id "
                         "WHERE o.mailbox_id=? AND o.approved_at IS NOT NULL ORDER BY o.id DESC LIMIT 300", (mailbox_id,)):
        p = json.loads(r["payload"])
        who = ("Forwarded to: " if p.get("kind") == "forward" else "To: ") + ", ".join(p["to"]) + (" · Cc: " + ", ".join(p["cc"]) if p["cc"] else "")
        result = {"sent": "done", "sending": "unknown"}.get(r["status"], r["status"])
        out.append({"batch": f"o{r['id']}", "status": r["status"], "approved_at": r["approved_at"], "action": "send",
                    "target_ids": json.dumps([r["gmail_message_id"] or r["parent_id"]]), "result": result,
                    "result_detail": who + (" · " + r["detail"] if r["detail"] else ""),
                    "finished_at": r["finished_at"], "subject": r["subject"]})
    return out
