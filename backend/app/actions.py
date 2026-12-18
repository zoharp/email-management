"""Approval flow: preview (exact targets) -> approve with one-time token -> execute via Guard -> re-sync -> history."""
import calendar
import hashlib
import json
import re
import secrets
import time

from .analysis import STAR_TYPES
from . import tasklink
from .db import Tx
from .gmail.base import WritesNotAllowed
from .gmail.guard import Guard
from .gmail.parse import history_block, older_than, parse_message
from .sync import _Resolver, revision, store_thread

GMAIL_ACTIONS = {"handled", "latest", "trash", "trash_thread", "reply", "star", "unstar"}
LABEL_ACTIONS = {"handled", "latest", "trash", "trash_thread", "star", "unstar"}   # ALLOW switch
PREVIEW_TTL_S = 15 * 60
LABELS = {"handled": "Move to 0. Handled", "latest": "Keep latest / handle earlier", "trash": "Trash",
          "trash_thread": "Trash whole thread", "reply": "Create Gmail draft", "keep": "Keep in Inbox", "follow": "Follow up (task)",
          "star": "Star", "unstar": "Remove star"}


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


def _to_line(to) -> list[str]:
    """The To line the user typed. An empty one is refused: it never falls back to the sender they removed."""
    if not isinstance(to, list) or not to:
        raise ValueError("Add someone to To.")
    return _emails(to)


def _targets(action, msgs, handled_label, eligible_id, close=False, star_type=None):
    # Inbox wins (R216): back in the Inbox with the 0. Handled label still on it = in the Inbox
    inbox = [m for m in msgs if "INBOX" in m["label_ids"] and m["direction"] == "in"]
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
    if action == "star":     # as Gmail: the newest email of the conversation gets the star
        new = max((m for m in msgs if not {"TRASH", "SPAM"} & set(m["label_ids"])), key=lambda m: m["internal_ms"], default=None)
        if not new or ("STARRED" in new["label_ids"] and (not star_type or star_type in new["label_ids"])):
            return []
        return [new["gmail_message_id"]]
    if action == "unstar":   # as Gmail: every starred email of the conversation loses it
        return [m["gmail_message_id"] for m in msgs if "STARRED" in m["label_ids"]]
    return []


def reply_payload(parent, me, body, reply_all=False, extra_to=None, extra_cc=None, to=None, thread=()):
    """Recipients, subject, threading and body of a reply. Shared by drafts and Send, so both go to the same people.
    `to`: the whole To line as the user changed it (R124); None = whoever the email asks to answer.
    The body ends with the conversation quoted as Gmail does (R151): `thread` = the conversation's emails."""
    main = [parent["reply_to"] or parent["from_email"]]
    cc = sorted(set(parent["to_emails"] + parent["cc_emails"]) - {me} - set(main)) if reply_all else []
    to = list(main) if to is None else _to_line(to)
    have = {e.lower() for e in to}                                              # added by hand (R68)
    to += [e for e in _emails(extra_to) if e not in have]
    have = {e.lower() for e in to}
    cc = [e for e in cc if e.lower() not in have]                               # To wins over Cc (R100)
    have |= {e.lower() for e in cc}
    cc += [e for e in _emails(extra_cc) if e not in have]
    subj = parent["subject"] if parent["subject"].lower().startswith("re:") else "Re: " + parent["subject"]
    quote = history_block(parent, older_than(thread, parent))
    return {"to": to, "cc": cc, "subject": subj, "body": with_quote(body, quote), "quote": quote,
            "in_reply_to": parent["rfc_message_id"], "references": references(parent)}


def with_quote(text, quote):
    """The user's text, then the quoted conversation (R151)."""
    return ((text.rstrip() + "\n\n" if text.strip() else "") + quote) if quote else text


def references(parent):
    """The References chain of the email plus its own id, so every mail program keeps the conversation together."""
    old, mid = (parent.get("references") or "").split(), parent["rfc_message_id"]
    return " ".join([*old[-20:], mid] if mid and mid not in old else old[-21:]) or mid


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
    if action == "star":
        what = STAR_TYPES[payload["star_type"]] if payload.get("star_type") else "a star"
        return f"Add {what} (STARRED) to the newest email: {', '.join(targets)}" if n else "Already starred: nothing to change."
    if action == "unstar":
        return f"Remove the star (STARRED) from {n} email(s): {', '.join(targets)}" if n else "Not starred: nothing to change."
    if action == "follow":
        return f"Create task “{payload.get('title')}”. No Gmail change."
    return "Record your choice. No Gmail change."


def preview(con, adapter, mailbox_id, items, actor):
    """items: [{gmail_thread_id, action, eligible_message_id, draft_body?, reply_all?, to?, extra_to?, extra_cc?, task?, close?}]"""
    for it in items:                       # validate before opening the batch
        _emails(it.get("extra_to")), _emails(it.get("extra_cc"))
        if it.get("to") is not None:
            _to_line(it["to"])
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
            star_type = it.get("star_type") if action == "star" else None
            if star_type and star_type not in STAR_TYPES:
                raise ValueError("Unknown star type.")
            targets = _targets(action, real, mb["handled_label_id"], it["eligible_message_id"],
                               bool(it.get("close")), star_type)
            payload = {"star_type": star_type} if star_type else {}
            if action == "reply":
                parent = next(m for m in real if m["gmail_message_id"] == it["eligible_message_id"])
                payload = reply_payload(parent, me, it.get("draft_body") or "", bool(it.get("reply_all")),
                                        it.get("extra_to"), it.get("extra_cc"), it.get("to"), real)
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
            p = json.loads(it["payload"])                            # the quoted conversation stays under the edit
            con.execute("UPDATE action_items SET payload=? WHERE id=?",
                        (json.dumps({**p, "body": with_quote(body, p.get("quote"))}), it["id"]))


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
    if kinds & LABEL_ACTIONS:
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
            elif a in ("star", "unstar"):
                detail = _star(con, guard, b["mailbox_id"], it["gmail_thread_id"], a, targets, before, payload.get("star_type"))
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
            elif a == "follow" and (ot := tasklink.find_open(con, user_id, it["thread_id"])):
                tasklink.update(con, ot, thread_id=it["thread_id"], source_message_id=it["expected_latest_id"], title=payload.get("title"),
                                priority=payload.get("priority"), due_date=payload.get("due_date"), owner=payload.get("owner"))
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
            _finish(con, it["id"], "done", detail if a in ("star", "unstar") else None)
            # The picked action ran, so the card gets a suggestion again. "Keep" has nothing to finish: it stays picked.
            if a != "keep":
                con.execute("DELETE FROM review_choices WHERE user_id=? AND thread_id=? AND action=?", (user_id, it["thread_id"], a))
        except WritesNotAllowed:
            raise
        except Exception as e:   # noqa: BLE001 — record and continue with the other rows
            _finish(con, it["id"], "failed", str(e)[:300])
    results = [r[0] for r in con.execute("SELECT result FROM action_items WHERE batch_id=?", (batch_id,))]
    status = "done" if all(r == "done" for r in results) else ("failed" if all(r in ("failed",) for r in results) else "partial")
    con.execute("UPDATE action_batches SET status=?, finished_at=strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE id=?", (status, batch_id))
    return summary(con, batch_id)


def _star(con, guard, mailbox_id, gtid, action, targets, before, star_type):
    """Star / unstar (D79) with a star type (D80). Gmail gets STARRED plus the type label; if Gmail refuses the type label,
    it gets a plain star and the app keeps the type (`star_choices`). Returns a note for Activity, or None."""
    on = {l for ls in before.values() for l in ls if l in STAR_TYPES}          # types on the target emails now
    add = (["STARRED"] + ([star_type] if star_type else [])) if action == "star" else []
    remove = sorted(on - {star_type}) + (["STARRED"] if action == "unstar" else [])
    note = None
    if targets:
        try:
            guard.modify(True, targets, add, remove)
        except WritesNotAllowed:
            raise
        except Exception:                 # noqa: BLE001 — Gmail may not take star type labels: plain STARRED then
            if not (set(add) | set(remove)) & set(STAR_TYPES):
                raise
            guard.modify(True, targets, [l for l in add if l not in STAR_TYPES], [l for l in remove if l not in STAR_TYPES])
            note = "Gmail did not take the star type: plain star in Gmail, the type shows in this app." if star_type else None
    if action == "star" and note:
        con.execute("INSERT INTO star_choices(mailbox_id,gmail_thread_id,star_type) VALUES (?,?,?) ON CONFLICT(mailbox_id,"
                    "gmail_thread_id) DO UPDATE SET star_type=excluded.star_type, updated_at=strftime('%Y-%m-%dT%H:%M:%SZ','now')",
                    (mailbox_id, gtid, star_type))
    else:
        con.execute("DELETE FROM star_choices WHERE mailbox_id=? AND gmail_thread_id=?", (mailbox_id, gtid))
    return note


UNDOABLE = {"handled", "latest", "trash", "trash_thread", "reply", "follow", "star", "unstar"}   # "keep" changed nothing


def undo(con, adapter, item_ids, live_writes_allowed, user_id, my_emails):
    """Undo (D78): take back what approved actions changed, one item at a time, on the user's Undo click.
    Only labels the action itself changed (INBOX, 0. Handled, TRASH) are put back, and only where they still stand, so a
    change made since in Gmail is kept. A draft is deleted only while it is still a draft; a sent email cannot be undone.
    A task from Follow up is canceled. Returns [{id, gmail_thread_id, subject, ok, detail}]."""
    guard = Guard(adapter, live_writes_allowed)
    out = []
    for iid in dict.fromkeys(int(i) for i in item_ids):
        it = con.execute("SELECT ai.*, t.gmail_thread_id, t.subject, b.mailbox_id, b.approved_at FROM action_items ai "
                         "JOIN threads t ON t.id=ai.thread_id JOIN action_batches b ON b.id=ai.batch_id WHERE ai.id=?",
                         (iid,)).fetchone()
        if not it:
            raise ValueError("Unknown action.")
        it = dict(it)
        row = {"id": iid, "gmail_thread_id": it["gmail_thread_id"], "subject": it["subject"], "action": it["action"]}
        if it["undone_at"]:
            out.append({**row, "ok": True, "detail": "Already undone."})
            continue
        if not it["approved_at"] or it["result"] != "done" or it["action"] not in UNDOABLE:
            out.append({**row, "ok": False, "detail": "Nothing to undo: this action did not change anything."})
            continue
        a = it["action"]
        if a in LABEL_ACTIONS:
            guard.check(True)            # same gates as the action: Allow Gmail changes + the ALLOW switch
        elif a == "reply":
            guard.check_draft(True)
        try:
            detail = _undo_one(con, adapter, guard, it, user_id, my_emails)
            con.execute("UPDATE action_items SET undone_at=strftime('%Y-%m-%dT%H:%M:%SZ','now'), undo_detail=? WHERE id=?",
                        (detail, iid))
            out.append({**row, "ok": True, "detail": detail})
        except WritesNotAllowed:
            raise
        except Exception as e:   # noqa: BLE001 — report per item, carry on with the others
            con.execute("UPDATE action_items SET undo_detail=? WHERE id=?", ("Undo failed: " + str(e)[:280], iid))
            out.append({**row, "ok": False, "detail": "Undo failed: " + str(e)[:280]})
    return out


def _undo_one(con, adapter, guard, it, user_id, my_emails):
    a, gtid = it["action"], it["gmail_thread_id"]
    if a == "follow":
        n = con.execute("UPDATE tasks SET status='Canceled', dedup_key=NULL, updated_at=strftime('%Y-%m-%dT%H:%M:%SZ','now') "
                        "WHERE user_id=? AND dedup_key=?", (user_id, f"follow:{gtid}:{it['expected_latest_id']}")).rowcount
        return "Task canceled." if n else "The task was already gone."
    if a == "reply":
        link = con.execute("SELECT id, gmail_draft_id FROM draft_links WHERE action_item_id=?", (it["id"],)).fetchone()
        if not link or link["gmail_draft_id"] not in adapter.list_draft_ids(gtid):
            raise RuntimeError("The draft is no longer in Gmail (sent or deleted there). Nothing was changed.")
        guard.delete_draft(True, link["gmail_draft_id"])
        con.execute("DELETE FROM draft_links WHERE id=?", (link["id"],))
        _resync(con, adapter, it, user_id, my_emails)
        return "Draft deleted."
    hl = con.execute("SELECT handled_label_id FROM mailboxes WHERE id=?", (it["mailbox_id"],)).fetchone()[0]
    touched = {"INBOX", hl, "TRASH", "STARRED", *STAR_TYPES}
    prev, after = json.loads(it["previous_labels"] or "{}"), json.loads(it["resulting_labels"] or "{}")
    now = {m["id"]: m.get("labelIds", []) for m in adapter.get_thread(gtid)["messages"]}
    moved = 0
    for mid in prev:                       # out of Trash first, then the labels
        if mid in now and "TRASH" in now[mid] and "TRASH" not in prev[mid] and "TRASH" in after.get(mid, []):
            guard.untrash(True, mid)
            moved += 1
    if moved:
        now = {m["id"]: m.get("labelIds", []) for m in adapter.get_thread(gtid)["messages"]}
    groups = {}
    for mid, before in prev.items():
        if mid not in now:
            continue
        aft = after.get(mid, [])
        add = sorted(l for l in touched - {"TRASH"} if l in before and l not in aft and l not in now[mid])
        rem = sorted(l for l in touched - {"TRASH"} if l in aft and l not in before and l in now[mid])
        if add or rem:
            groups.setdefault((tuple(add), tuple(rem)), []).append(mid)
    for (add, rem), ids in groups.items():
        guard.modify(True, ids, list(add), list(rem))
    _resync(con, adapter, it, user_id, my_emails)
    n = moved + sum(len(v) for v in groups.values())
    if not n:
        return "Already as before in Gmail: nothing to change."
    if a in ("star", "unstar"):
        if a == "star" and any("STARRED" in ls for ls in prev.values()):
            return "The earlier star type is back."
        return "Star removed." if a == "star" else "Star put back."
    return f"Put back {n} message(s)" + (" from Trash." if moved else " in the Inbox.")


def _resync(con, adapter, it, user_id, my_emails):
    store_thread(con, it["mailbox_id"], _Resolver(con, user_id, my_emails), adapter.get_thread(it["gmail_thread_id"]))


def _finish(con, item_id, result, detail):
    con.execute("UPDATE action_items SET result=?, result_detail=?, finished_at=strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE id=?",
                (result, detail, item_id))


def summary(con, batch_id):
    b = dict(con.execute("SELECT * FROM action_batches WHERE id=?", (batch_id,)).fetchone())
    items = [dict(r) for r in con.execute(
        "SELECT ai.id, ai.action, ai.target_ids, ai.result, ai.result_detail, ai.undone_at, t.subject, t.gmail_thread_id FROM action_items ai "
        "JOIN threads t ON t.id=ai.thread_id WHERE batch_id=?", (batch_id,))]
    b.pop("confirm_hash", None)
    return {"batch": b, "items": items}
