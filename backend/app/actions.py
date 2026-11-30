"""Approval flow: preview (exact targets) -> approve with one-time token -> execute via Guard -> re-sync -> history."""
import calendar
import hashlib
import json
import re
import secrets
import time

from .db import Tx
from .gmail.base import WritesNotAllowed
from .gmail.guard import Guard
from .gmail.parse import parse_message
from .sync import _Resolver, revision, store_thread

GMAIL_ACTIONS = {"handled", "latest", "trash", "trash_thread", "reply"}
PREVIEW_TTL_S = 15 * 60
LABELS = {"handled": "Move to 0. Handled", "latest": "Keep latest / handle earlier", "trash": "Trash",
          "trash_thread": "Trash whole thread", "reply": "Create Gmail draft", "keep": "Keep in Inbox", "follow": "Follow up (task)"}


def _h(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


_EMAIL = re.compile(r"^[^\s@<>,;\"]+@[^\s@<>,;\"]+\.[^\s@<>,;\"]+$")


def _emails(xs) -> list[str]:
    """Recipients the user added to a reply. Plain addresses only; anything else is refused, not guessed."""
    out = []
    for x in xs or []:
        e = str(x).strip().lower()
        if not _EMAIL.match(e):
            raise ValueError(f"Not an email address: {str(x)[:80]}")
        if e not in out:
            out.append(e)
    if len(out) > 50:
        raise ValueError("Add up to 50 people to To and 50 to Cc.")
    return out


def _targets(action, msgs, handled_label, eligible_id, close=False):
    inbox = [m for m in msgs if "INBOX" in m["label_ids"] and handled_label not in m["label_ids"] and m["direction"] == "in"]
    inbox.sort(key=lambda m: -m["internal_ms"])
    if action == "handled":
        ids = [m["gmail_message_id"] for m in inbox]
        if close:      # Insights (D66): the newest email decides "handled", so it is labelled even when already archived
            new = max((m for m in msgs if not {"TRASH", "SPAM"} & set(m["label_ids"])), key=lambda m: m["internal_ms"], default=None)
            if new and new["direction"] == "in" and handled_label not in new["label_ids"] and new["gmail_message_id"] not in ids:
                ids.insert(0, new["gmail_message_id"])
        return ids
    if action == "latest":
        return [m["gmail_message_id"] for m in inbox[1:]]
    if action == "trash":
        return [eligible_id]
    if action == "trash_thread":
        return [m["gmail_message_id"] for m in msgs]
    if action == "reply":
        return [eligible_id]
    return []


def reply_payload(parent, me, body, reply_all=False, extra_to=None, extra_cc=None):
    """Recipients, subject and threading of a reply. Shared by drafts and Send, so both go to the same people."""
    to = [parent["reply_to"] or parent["from_email"]]
    cc = sorted(set(parent["to_emails"] + parent["cc_emails"]) - {me} - set(to)) if reply_all else []
    have = {e.lower() for e in to}                                              # added by hand (R68)
    to += [e for e in _emails(extra_to) if e not in have]
    have = {e.lower() for e in to}
    cc = [e for e in cc if e.lower() not in have]                               # To wins over Cc (R100)
    have |= {e.lower() for e in cc}
    cc += [e for e in _emails(extra_cc) if e not in have]
    subj = parent["subject"] if parent["subject"].lower().startswith("re:") else "Re: " + parent["subject"]
    return {"to": to, "cc": cc, "subject": subj, "body": body,
            "in_reply_to": parent["rfc_message_id"], "references": parent["rfc_message_id"]}


def describe(action, targets, payload):
    n = len(targets)
    if action == "handled":
        return f"Add “0. Handled”, remove INBOX (if there) on {n} message(s): {', '.join(targets)}"
    if action == "latest":
        return f"Add “0. Handled”, remove INBOX on {n} older message(s): {', '.join(targets)}. Newest stays in Inbox."
    if action in ("trash", "trash_thread"):
        return f"Move {n} message(s) to Trash (recoverable for 30 days): {', '.join(targets)}"
    if action == "reply":
        return f"Create an unsent Gmail draft in this thread. To: {', '.join(payload['to'])}" + \
               (f" · Cc: {', '.join(payload['cc'])}" if payload.get("cc") else "") + ". You send it from Gmail."
    if action == "follow":
        return f"Create task “{payload.get('title')}”. No Gmail change."
    return "Record your choice. No Gmail change."


def preview(con, adapter, mailbox_id, items, actor):
    """items: [{gmail_thread_id, action, eligible_message_id, draft_body?, reply_all?, extra_to?, extra_cc?, task?, close?}]"""
    for it in items:                       # validate before opening the batch
        _emails(it.get("extra_to")), _emails(it.get("extra_cc"))
    mb = dict(con.execute("SELECT * FROM mailboxes WHERE id=?", (mailbox_id,)).fetchone())
    me = mb["email"].lower()
    token = secrets.token_urlsafe(16)
    out = []
    with Tx(con):
        bid = con.execute("INSERT INTO action_batches(mailbox_id,idempotency_key,confirm_hash,actor) VALUES (?,?,?,?)",
                          (mailbox_id, secrets.token_hex(12), _h(token), actor)).lastrowid
        for it in items:
            raw = adapter.get_thread(it["gmail_thread_id"])           # current Gmail state, not the cache
            msgs = [parse_message(m) for m in raw["messages"]]
            for m in msgs:
                m["direction"] = "draft" if "DRAFT" in m["label_ids"] else ("out" if m["from_email"] == me else "in")
            real = [m for m in msgs if m["direction"] != "draft"]
            latest = max(real, key=lambda m: m["internal_ms"])
            action = it["action"]
            targets = _targets(action, real, mb["handled_label_id"], it["eligible_message_id"],
                               bool(it.get("close")))
            payload = {}
            if action == "reply":
                parent = next(m for m in real if m["gmail_message_id"] == it["eligible_message_id"])
                payload = reply_payload(parent, me, it.get("draft_body") or "", bool(it.get("reply_all")),
                                        it.get("extra_to"), it.get("extra_cc"))
            if action == "follow":
                payload = it.get("task") or {"title": "Follow up: " + real[0]["subject"]}
            tid = con.execute("SELECT id FROM threads WHERE mailbox_id=? AND gmail_thread_id=?",
                              (mailbox_id, it["gmail_thread_id"])).fetchone()[0]
            con.execute("INSERT INTO action_items(batch_id,thread_id,action,target_ids,expected_revision,expected_latest_id,"
                        "payload) VALUES (?,?,?,?,?,?,?)",
                        (bid, tid, action, json.dumps(targets), revision(msgs), latest["gmail_message_id"], json.dumps(payload)))
            out.append({"gmail_thread_id": it["gmail_thread_id"], "subject": real[0]["subject"], "action": action,
                        "action_label": LABELS[action], "targets": targets, "description": describe(action, targets, payload),
                        "writes_gmail": action in GMAIL_ACTIONS and bool(targets)})
    return {"batch_id": bid, "confirm_token": token, "expires_in_s": PREVIEW_TTL_S, "items": out}


def _apply_edits(con, b, bodies):
    """Draft text the user edited in the check box. Only the body of a reply in this batch, before its first run:
    recipients, thread and target stay as previewed."""
    if b["status"] != "previewed":
        raise ValueError("This batch already ran. Review again to change a draft.")
    with Tx(con):
        for gid, body in bodies.items():
            if not isinstance(body, str) or not body.strip():
                raise ValueError("A draft is empty.")
            it = con.execute("SELECT ai.id, ai.payload FROM action_items ai JOIN threads t ON t.id=ai.thread_id "
                             "WHERE ai.batch_id=? AND ai.action='reply' AND t.gmail_thread_id=?", (b["id"], gid)).fetchone()
            if not it:
                raise ValueError("That conversation has no reply draft in this batch.")
            con.execute("UPDATE action_items SET payload=? WHERE id=?",
                        (json.dumps({**json.loads(it["payload"]), "body": body}), it["id"]))


def execute(con, adapter, batch_id, confirm_token, live_writes_allowed, user_id, my_emails, bodies=None):
    b = con.execute("SELECT * FROM action_batches WHERE id=?", (batch_id,)).fetchone()
    if not b or b["confirm_hash"] != _h(confirm_token or ""):
        raise WritesNotAllowed("Unknown batch or wrong confirm token.")
    if b["status"] == "done":
        return summary(con, batch_id)
    created = calendar.timegm(time.strptime(b["created_at"], "%Y-%m-%dT%H:%M:%SZ"))
    if b["status"] == "previewed" and time.time() - created > PREVIEW_TTL_S:
        con.execute("UPDATE action_batches SET status='expired' WHERE id=?", (batch_id,))
        raise WritesNotAllowed("Preview expired. Review again.")
    if b["status"] == "expired":
        raise WritesNotAllowed("Preview expired. Review again.")
    guard = Guard(adapter, live_writes_allowed)
    kinds = {r[0] for r in con.execute("SELECT action FROM action_items WHERE batch_id=? AND result IN ('pending','failed')",
                                       (batch_id,))}
    if kinds & {"handled", "latest", "trash", "trash_thread"}:
        guard.check(True)        # fail fast, before touching anything, if live label/trash changes are off
    if "reply" in kinds:
        guard.check_draft(True)  # drafts: their own permission (D31)
    if bodies:
        _apply_edits(con, b, bodies)
    mb = dict(con.execute("SELECT * FROM mailboxes WHERE id=?", (b["mailbox_id"],)).fetchone())
    hl = mb["handled_label_id"]
    con.execute("UPDATE action_batches SET status='running', approved_at=COALESCE(approved_at,strftime('%Y-%m-%dT%H:%M:%SZ','now')) "
                "WHERE id=?", (batch_id,))
    res = _Resolver(con, user_id, my_emails)
    for it in con.execute("SELECT ai.*, t.gmail_thread_id FROM action_items ai JOIN threads t ON t.id=ai.thread_id "
                          "WHERE batch_id=? AND result IN ('pending','failed')", (batch_id,)).fetchall():
        it = dict(it)
        targets, payload = json.loads(it["target_ids"]), json.loads(it["payload"] or "{}")
        con.execute("UPDATE action_items SET attempts=attempts+1 WHERE id=?", (it["id"],))
        try:
            raw = adapter.get_thread(it["gmail_thread_id"])
            msgs = [parse_message(m) for m in raw["messages"]]
            if revision(msgs) != it["expected_revision"]:
                _finish(con, it["id"], "skipped_changed", "The conversation changed after the preview. Review it again.")
                continue
            before = {m["gmail_message_id"]: m["label_ids"] for m in msgs if m["gmail_message_id"] in targets}
            a = it["action"]
            if a in ("handled", "latest") and targets:
                guard.modify(True, targets, [hl], ["INBOX"])
            elif a in ("trash", "trash_thread"):
                for t in targets:
                    guard.trash(True, t)
            elif a == "reply":
                link = con.execute("SELECT gmail_draft_id FROM draft_links WHERE action_item_id=?", (it["id"],)).fetchone()
                kw = {k: payload[k] for k in ("to", "cc", "subject", "body", "in_reply_to", "references")}
                if link:
                    guard.update_draft(True, link[0], thread_id=it["gmail_thread_id"], **kw)
                else:
                    if it["attempts"] > 0 and adapter.list_draft_ids(it["gmail_thread_id"]):
                        known = {r[0] for r in con.execute("SELECT gmail_draft_id FROM draft_links WHERE thread_id=?", (it["thread_id"],))}
                        if set(adapter.list_draft_ids(it["gmail_thread_id"])) - known:
                            _finish(con, it["id"], "ambiguous", "A draft may already exist from the earlier attempt. Check Gmail drafts.")
                            continue
                    did = guard.create_draft(True, thread_id=it["gmail_thread_id"], **kw)
                    con.execute("INSERT INTO draft_links(mailbox_id,thread_id,reply_parent_id,gmail_draft_id,content_hash,action_item_id) "
                                "VALUES (?,?,?,?,?,?)", (b["mailbox_id"], it["thread_id"], targets[0], did,
                                                         hashlib.sha256(payload["body"].encode()).hexdigest()[:16], it["id"]))
            elif a == "follow":
                con.execute("INSERT OR IGNORE INTO tasks(user_id,thread_id,source_message_id,title,next_action,priority,owner,due_date,dedup_key) "
                            "VALUES (?,?,?,?,?,?,?,?,?)", (user_id, it["thread_id"], it["expected_latest_id"], payload.get("title"),
                                                           payload.get("next_action"), payload.get("priority", "P2"),
                                                           payload.get("owner"), payload.get("due_date"),
                                                           f"follow:{it['gmail_thread_id']}:{it['expected_latest_id']}"))
            raw2 = adapter.get_thread(it["gmail_thread_id"])
            after = {m["id"]: m.get("labelIds", []) for m in raw2["messages"] if m["id"] in targets}
            store_thread(con, b["mailbox_id"], res, raw2)           # re-sync the changed thread
            con.execute("UPDATE action_items SET previous_labels=?, resulting_labels=? WHERE id=?",
                        (json.dumps(before), json.dumps(after), it["id"]))
            _finish(con, it["id"], "done", None)
        except WritesNotAllowed:
            raise
        except Exception as e:   # noqa: BLE001 — record and continue with the other rows
            _finish(con, it["id"], "failed", str(e)[:300])
    results = [r[0] for r in con.execute("SELECT result FROM action_items WHERE batch_id=?", (batch_id,))]
    status = "done" if all(r == "done" for r in results) else ("failed" if all(r in ("failed",) for r in results) else "partial")
    con.execute("UPDATE action_batches SET status=?, finished_at=strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE id=?", (status, batch_id))
    return summary(con, batch_id)


def _finish(con, item_id, result, detail):
    con.execute("UPDATE action_items SET result=?, result_detail=?, finished_at=strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE id=?",
                (result, detail, item_id))


def summary(con, batch_id):
    b = dict(con.execute("SELECT * FROM action_batches WHERE id=?", (batch_id,)).fetchone())
    items = [dict(r) for r in con.execute(
        "SELECT ai.id, ai.action, ai.target_ids, ai.result, ai.result_detail, t.subject, t.gmail_thread_id FROM action_items ai "
        "JOIN threads t ON t.id=ai.thread_id WHERE batch_id=?", (batch_id,))]
    b.pop("confirm_hash", None)
    return {"batch": b, "items": items}
