"""Send a reply (D69). Two steps, always one email: `prepare` shows exactly what will go out and to whom; `approve`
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


def prepare(con, adapter, mailbox_id, gid, parent_id, body, reply_all=False, extra_to=None, extra_cc=None, actor=""):
    Guard(adapter, lambda: False).check_outgoing(True)
    if not isinstance(body, str) or not body.strip():
        raise ValueError("The email is empty.")
    me = con.execute("SELECT email FROM mailboxes WHERE id=?", (mailbox_id,)).fetchone()["email"].lower()
    t = con.execute("SELECT id FROM threads WHERE mailbox_id=? AND gmail_thread_id=?", (mailbox_id, gid)).fetchone()
    if not t:
        raise ValueError("Conversation not found.")
    msgs = [parse_message(m) for m in adapter.get_thread(gid)["messages"]]       # Gmail now, not the saved copy
    real = [m for m in msgs if "DRAFT" not in m["label_ids"]]
    parent = next((m for m in real if m["gmail_message_id"] == parent_id), None)
    if not parent:
        raise ValueError("The email you answer is no longer in this conversation. Reload the page.")
    if any(m["from_email"] != me and "SENT" not in m["label_ids"] and m["internal_ms"] > parent["internal_ms"] for m in real):
        raise ValueError("A newer email arrived in this conversation. Click Scan now, read it, then send.")
    p = reply_payload(parent, me, body, reply_all, extra_to, extra_cc)
    for e in [*p["to"], *p["cc"]]:
        _emails([e])                                # every recipient a plain address, also those from the email
    p["subject"] = " ".join(p["subject"].split())
    token = secrets.token_urlsafe(24)
    oid = con.execute("INSERT INTO outbox(mailbox_id,thread_id,parent_id,confirm_hash,expected_revision,payload,actor,created_ms) "
                      "VALUES (?,?,?,?,?,?,?,?)", (mailbox_id, t["id"], parent_id, _hash(token), revision(msgs),
                                                   json.dumps(p), actor, int(time.time() * 1000))).lastrowid
    return {"id": oid, "confirm_token": token, "expires_in_s": PREVIEW_TTL_S, "from": me, "to": p["to"], "cc": p["cc"],
            "subject": p["subject"], "body": p["body"], "sender": parent["from_email"],
            "goes_elsewhere": p["to"][0] != parent["from_email"],       # Reply-To is not the address that wrote
            "has_draft": len(real) != len(msgs)}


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
        now = revision([parse_message(m) for m in adapter.get_thread(gid)["messages"]])
    except Exception:  # noqa: BLE001 — nothing was sent
        _close(con, oid, "refused", "Not sent. Could not read the conversation from Gmail.")
        return _state(con, oid)
    if now != r["expected_revision"]:
        _close(con, oid, "changed", "Not sent. The conversation changed after the preview. Check it and click Send again.")
        return _state(con, oid)
    with Tx(con):                                   # saved before the call: a crash leaves 'sending', never a second email
        won = con.execute("UPDATE outbox SET status='sending', approved_at=strftime('%Y-%m-%dT%H:%M:%SZ','now') "
                          "WHERE id=? AND status='prepared'", (oid,)).rowcount
    if won != 1:
        raise WritesNotAllowed(ALREADY)
    try:
        mid = guard.deliver(True, thread_id=gid,
                            **{k: p[k] for k in ("to", "cc", "subject", "body", "in_reply_to", "references")})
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
        who = "To: " + ", ".join(p["to"]) + (" · Cc: " + ", ".join(p["cc"]) if p["cc"] else "")
        result = {"sent": "done", "sending": "unknown"}.get(r["status"], r["status"])
        out.append({"batch": f"o{r['id']}", "status": r["status"], "approved_at": r["approved_at"], "action": "send",
                    "target_ids": json.dumps([r["gmail_message_id"] or r["parent_id"]]), "result": result,
                    "result_detail": who + (" · " + r["detail"] if r["detail"] else ""),
                    "finished_at": r["finished_at"], "subject": r["subject"]})
    return out
