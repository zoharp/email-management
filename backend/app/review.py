"""Review: which conversations need a decision (BUILD_SPEC core workflow 2-5) and one recommended action per thread.
Pure DB reads + one review_run row. Never writes to Gmail."""
import datetime as dt
import json
import re
from zoneinfo import ZoneInfo

from .analysis import CONCERN, REQUEST
from .playbook import Rules

THANKS = re.compile(r"^\W*(thanks|thank you|our pleasure|great|perfect|got it|ok|noted)\b", re.I)
REAL_KINDS = {"customer", "prospect", "lead", "partner"}


def day_window(day: dt.date, tz: str) -> tuple[int, int]:
    """Local calendar day -> [start, end) epoch ms; DST-safe because each midnight is localized separately."""
    Z = ZoneInfo(tz)
    a = dt.datetime(day.year, day.month, day.day, tzinfo=Z)
    nxt = day + dt.timedelta(days=1)
    b = dt.datetime(nxt.year, nxt.month, nxt.day, tzinfo=Z)
    return int(a.timestamp() * 1000), int(b.timestamp() * 1000)


def _mailbox(con, mailbox_id):
    return dict(con.execute("SELECT * FROM mailboxes WHERE id=?", (mailbox_id,)).fetchone())


def eligible(con, mailbox_id, start_ms, end_ms):
    """Inbox messages in the window without the Handled label, grouped by thread. Returns {thread_id: [gmail ids newest first]}."""
    mb = _mailbox(con, mailbox_id)
    hl = mb["handled_label_id"] or "__none__"
    rows = con.execute(
        "SELECT m.thread_id, m.gmail_message_id FROM messages m "
        "WHERE m.mailbox_id=? AND m.internal_ms>=? AND m.internal_ms<? AND m.direction='in' "
        "AND EXISTS (SELECT 1 FROM message_labels l WHERE l.message_id=m.id AND l.label_id='INBOX') "
        "AND NOT EXISTS (SELECT 1 FROM message_labels l WHERE l.message_id=m.id AND l.label_id=?) "
        "ORDER BY m.internal_ms DESC", (mailbox_id, start_ms, end_ms, hl)).fetchall()
    out = {}
    for tid, gid in rows:
        out.setdefault(tid, []).append(gid)
    return out


def recommend(con, user_id, mailbox_id, thread_id, eligible_ids, rules: Rules, internal_domains):
    t = dict(con.execute("SELECT t.*, o.kind, o.name org FROM threads t LEFT JOIN organizations o ON o.id=t.org_id "
                         "WHERE t.id=?", (thread_id,)).fetchone())
    msgs = [dict(r) for r in con.execute(
        "SELECT m.*, (SELECT group_concat(label_id) FROM message_labels l WHERE l.message_id=m.id) labels, "
        "p.importance, p.name pname FROM messages m LEFT JOIN people p ON p.id=m.person_id "
        "WHERE m.thread_id=? AND m.direction!='draft' ORDER BY m.internal_ms", (thread_id,))]
    newest = next(m for m in msgs if m["gmail_message_id"] == eligible_ids[0])
    later = [m for m in msgs if m["internal_ms"] > newest["internal_ms"]]
    latest = msgs[-1]
    text = newest["body_text"] or newest["snippet"] or ""
    kind = t["kind"] or "unknown"
    vip = newest["importance"] == "vip"
    is_internal = lambda e: (e or "").rsplit("@", 1)[-1] in internal_domains  # noqa: E731
    concern = bool(CONCERN.search(text))
    older = eligible_ids[1:]

    def out(action, reason, priority="P3", nxt=None, owner=None):
        return {"disposition": action, "reason": reason, "priority": priority, "next_action": nxt, "owner": owner}

    rule = rules.treatment(newest)
    if rule in ("handled", "trash"):
        r = out(rule, "Your Playbook sender rule says " + ("move to Handled." if rule == "handled" else "Trash."))
    elif t["excluded"] in ("promo", "bulk", "rule_junk"):
        r = out("trash", "Newsletter or promotion. Nobody on our side ever replied.")
    elif t["excluded"] in ("auto", "repeat_older"):
        r = out("handled", "Automatic notification. Nothing to answer.")
    elif later and any(m["direction"] == "out" for m in later):
        mine = [m for m in later if m["direction"] == "out"][-1]
        if REQUEST.search(mine["body_text"] or ""):
            r = out("keep", "You already replied and asked something back. Waiting on them.", "P3", "Revisit if no answer in 3 days.")
        else:
            r = out("handled", "You already replied after this message.")
    elif later and any(is_internal(m["from_email"]) for m in later):
        who = next(m["from_name"] for m in later if is_internal(m["from_email"]))
        r = out("handled", f"{who} already answered after this message.", owner=who)
    elif older and len(set(m["from_email"] for m in msgs if m["gmail_message_id"] in eligible_ids)) == 1:
        r = out("latest", f"{len(eligible_ids)} messages from the same sender. Keep the newest, move {len(older)} older to Handled.",
                "P2" if REQUEST.search(text) else "P3", "Answer the newest message." if REQUEST.search(text) else None)
    elif THANKS.match(text) and not REQUEST.search(text) and len(text.split()) < 15:
        r = out("handled", "Short thank-you. Nothing to answer.")
    elif REQUEST.search(text):
        p = "P1" if vip or (kind in REAL_KINDS and concern) or kind == "customer" else "P2"
        r = out("reply", ("VIP. " if vip else "") + "Direct question to you. No reply in this thread yet.", p,
                "Reply to " + (newest["from_name"] or newest["from_email"]) + ".", "Zohar")
    elif kind in REAL_KINDS or vip:
        r = out("follow", "From a " + (kind if not vip else "VIP") + " with no clear question. Check if a next step is needed.", "P2")
    else:
        r = out("keep", "No rule matched. Your call.", "P3")

    if older and r["disposition"] in ("reply", "follow", "keep"):
        r["reason"] += f" {len(older)} older Inbox message(s) in this thread can go to Handled."
    if latest["gmail_message_id"] != newest["gmail_message_id"]:
        r["latest_activity"] = {"from": latest["from_name"], "direction": latest["direction"], "ms": latest["internal_ms"]}
    labels = set((newest["labels"] or "").split(","))
    return {**r, "thread_id": thread_id, "gmail_thread_id": t["gmail_thread_id"], "subject": t["subject"],
            "org": t["org"], "org_id": t["org_id"], "kind": kind, "vip": vip,
            "from": newest["from_name"], "from_email": newest["from_email"], "date_ms": newest["internal_ms"],
            "unread": "UNREAD" in labels, "messages": len(msgs), "summary": (newest["snippet"] or text)[:280],
            "body": text, "eligible_message_id": eligible_ids[0], "older_eligible_ids": older, "revision": t["revision"]}


PRIO = {"P1": 0, "P2": 1, "P3": 2}


def run_review(con, user_id, mailbox_id, start_ms, end_ms, scope="today", internal_domains=()):
    rules = Rules(con, user_id)
    mb = _mailbox(con, mailbox_id)
    groups = eligible(con, mailbox_id, start_ms, end_ms)
    run = con.execute("INSERT INTO review_runs(mailbox_id,scope,timezone,window_start_ms,window_end_ms,coverage,status) "
                      "VALUES (?,?,?,?,?,?, 'done')", (mailbox_id, scope, mb["timezone"], start_ms, end_ms,
                                                      "complete" if mb["sync_status"] == "ok" else "incomplete")).lastrowid
    recs = []
    for tid, ids in groups.items():
        r = recommend(con, user_id, mailbox_id, tid, ids, rules, set(internal_domains))
        rid = con.execute(
            "INSERT INTO recommendations(run_id,thread_id,eligible_message_id,older_eligible_ids,thread_revision,disposition,"
            "reason,priority,next_action,owner,rules_version) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (run, tid, r["eligible_message_id"], json.dumps(r["older_eligible_ids"]), r["revision"], r["disposition"],
             r["reason"], r["priority"], r["next_action"], r["owner"], "builtin-1")).lastrowid
        recs.append({**r, "recommendation_id": rid})
    recs.sort(key=lambda r: (PRIO[r["priority"]], -r["date_ms"]))
    counts = {}
    for r in recs:
        counts[r["disposition"]] = counts.get(r["disposition"], 0) + 1
    return {"run_id": run, "coverage": "complete" if mb["sync_status"] == "ok" else "incomplete", "counts": counts, "items": recs}
