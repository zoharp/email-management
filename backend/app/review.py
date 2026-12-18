"""Review: which conversations need a decision (BUILD_SPEC core workflow 2-5) and one recommended action per thread.
Pure DB reads + one review_run row. Never writes to Gmail."""
import datetime as dt
import json
import re
from zoneinfo import ZoneInfo

from .analysis import CONCERN, REQUEST
from . import analysis, assistant, charges, handling, recipients, reminders, sales, summaries
from .classify import machine_mail
from .playbook import Rules

THANKS = re.compile(r"^\W*(thanks|thank you|our pleasure|great|perfect|got it|ok|noted)\b", re.I)
DUE = re.compile(r"amount due|balance due|due date|payment due|past due|overdue|is due", re.I)
# The charge did not go through: something to fix, never a receipt
FAILED = re.compile(r"(payment|charge|transaction|card|renewal)\W+(\w+\W+){0,4}?(failed|declined|unsuccessful|rejected|not processed)"
                    r"|(failed|declined|unsuccessful) (payment|charge|transaction)"
                    r"|(could ?n[o']t|could not|cannot|can't|unable to|were ?n[o']t able to|failed to)\W+(\w+\W+){0,2}?"
                    r"(charge|process|collect|renew|bill)\b"
                    r"|update your (payment|billing|card)", re.I)
# "Balance due: $0.00" on a paid receipt is not a bill
ZERO_DUE = re.compile(r"(amount|balance|payment) due\W{0,4}(?:US)?[$€£₪]?\s?0(?:\.00)?(?![\d.,]*[1-9])", re.I)


def still_to_pay(*texts) -> bool:
    """A bill still due or a payment that failed, anywhere in the email (not only next to the amount)."""
    t = ZERO_DUE.sub(" ", "\n".join(x or "" for x in texts)).replace("’", "'")
    return bool(DUE.search(t) or FAILED.search(t))


REAL_KINDS = {"customer", "prospect", "lead", "partner"}


def replied_any(msgs) -> bool:
    return any(m["direction"] == "out" for m in msgs)


NOT_A_REPLY = re.compile(r"^\s*(fwd?\s*:|automatic reply\b|auto[- ]?reply\b|out of office\b)", re.I)


def my_reply(con, newest, later, handled_label, is_internal):
    """My newest email after `newest` that answers it, wherever it was sent from (Gmail app, phone, this app); else None.
    An answer goes to the sender (Reply-To, or another address of theirs) or to an outside person who was on the email. A forward or an
    email to somebody else is not one, and neither is a reply with newer mail still waiting in the Inbox."""
    addrs = lambda m: {e.lower() for e in json.loads(m["to_emails"] or "[]") + json.loads(m["cc_emails"] or "[]")}  # noqa: E731
    them = {e.lower() for e in (newest["from_email"], newest["reply_to"]) if e}
    if newest["person_id"]:
        them |= {r[0].lower() for r in con.execute("SELECT email FROM person_emails WHERE person_id=?", (newest["person_id"],))}
    sent = [m for m in later if m["direction"] == "out"]
    mine = {m["from_email"].lower() for m in sent if m["from_email"]}
    them = (them | {e for e in addrs(newest) if not is_internal(e)}) - mine
    for m in reversed(sent):
        if not NOT_A_REPLY.match(m["subject"] or "") and addrs(m) & them:
            waiting = [x for x in later if x["direction"] == "in" and x["internal_ms"] > m["internal_ms"]
                       and "INBOX" in (x["labels"] or "").split(",")]
            return None if waiting else m
    return None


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
    """Inbox messages in the window without the Handled label, grouped by thread. Returns {thread_id: [gmail ids newest first]}.
    Mail already in Trash / Spam or moved to Handled (in the app or in Gmail) is left out (R148). Inbox wins (R216): an
    email moved back to the Inbox in Gmail keeps the 0. Handled label there, and is shown again."""
    rows = con.execute(
        "SELECT m.thread_id, m.gmail_message_id FROM messages m "
        "WHERE m.mailbox_id=? AND m.internal_ms>=? AND m.internal_ms<? AND m.direction='in' "
        "AND EXISTS (SELECT 1 FROM message_labels l WHERE l.message_id=m.id AND l.label_id='INBOX') "
        "AND NOT EXISTS (SELECT 1 FROM message_labels l WHERE l.message_id=m.id AND l.label_id IN ('TRASH','SPAM')) "
        "ORDER BY m.internal_ms DESC", (mailbox_id, start_ms, end_ms)).fetchall()
    out = {}
    for tid, gid in rows:
        out.setdefault(tid, []).append(gid)
    return out


def _has_draft(con, thread_id, newest) -> bool:
    """A reply draft exists for the newest message: one the app saved (draft_links), or a Gmail draft synced after it."""
    return bool(con.execute(
        "SELECT 1 FROM draft_links WHERE thread_id=? AND reply_parent_id=? "
        "UNION SELECT 1 FROM messages WHERE thread_id=? AND direction='draft' AND internal_ms>?",
        (thread_id, newest["gmail_message_id"], thread_id, newest["internal_ms"])).fetchone())


def recommend(con, user_id, mailbox_id, thread_id, eligible_ids, rules: Rules, internal_domains, mine=frozenset()):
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
    # In To = written to me; only in Cc (or a group / Bcc) = one priority lower, unless VIP (R173, D88)
    my_role = recipients.role(newest["to_emails"], newest["cc_emails"], mine) if mine else None
    side = my_role in ("cc", "other") and not vip
    lower = lambda p: {"P1": "P2", "P2": "P3"}.get(p, p) if side else p  # noqa: E731
    asked = {"cc": "A question in an email where you are only in Cc.",
             "other": "A question in an email sent to a group or list, not to you by name."}.get(my_role, "Direct question to you.")

    handled_label = _mailbox(con, mailbox_id)["handled_label_id"]
    answer = my_reply(con, newest, later, handled_label, is_internal)

    def out(action, reason, priority="P3", nxt=None, owner=None):
        return {"disposition": action, "reason": reason, "priority": priority, "next_action": nxt, "owner": owner}

    # A newsletter is full of question words ("how was it?", "need a sponsor"), so who sent it is checked before the words
    machine = None if vip or kind in REAL_KINDS or replied_any(msgs) else machine_mail(
        newest["from_email"], newest["reply_to"], text, newest["is_bulk"])
    if machine == "newsletter" and still_to_pay(t["subject"], text):
        machine = "auto"

    # Today's rules win over the junk mark saved at scan time: a keep / important rule clears it (D42)
    rule = rules.treatment(newest)
    replied = replied_any(msgs)
    excluded = None if rule in ("keep", "important") else t["excluded"]
    if rule in ("handled", "trash"):
        r = out(rule, "Your Playbook sender rule says " + ("move to Handled." if rule == "handled" else "Trash."))
    elif rule == "junk" and not replied:
        r = out("trash", "Your Playbook sender rule says junk.")
    elif answer:       # before the junk marks and drafts: the app's own draft link stays after you send it from Gmail (D75)
        asked = REQUEST.search(answer["body_text"] or "")
        r = out("handled", "Already replied: you answered this email."
                + (" You asked something back, so it shows in Insights → Waiting on them after 3 days without an answer."
                   if asked and kind != "internal" else ""))
    elif excluded in ("promo", "bulk", "rule_junk"):
        r = out("trash", "Newsletter or promotion. Nobody on our side ever replied.")
    elif excluded in ("auto", "repeat_older"):
        r = out("handled", "Automatic notification. Nothing to answer.")
    elif _has_draft(con, thread_id, newest):
        r = out("handled", "Your reply draft is in Gmail. Send it from Gmail, then this can go to Handled.")
    elif later and any(m["direction"] == "out" for m in later):
        mine = [m for m in later if m["direction"] == "out"][-1]
        if REQUEST.search(mine["body_text"] or ""):
            r = out("keep", "You wrote to someone else about this and asked something. Waiting on them.", "P3", "Revisit if no answer in 3 days.")
        else:
            r = out("handled", "You forwarded it or wrote to someone else after this message.")
    elif later and any(is_internal(m["from_email"]) for m in later):
        who = next(m["from_name"] for m in later if is_internal(m["from_email"]))
        r = out("handled", f"{who} already answered after this message.", owner=who)
    elif older and len(set(m["from_email"] for m in msgs if m["gmail_message_id"] in eligible_ids)) == 1:
        r = out("latest", f"{len(eligible_ids)} messages from the same sender. Keep the newest, move {len(older)} older to Handled.",
                "P2" if REQUEST.search(text) else "P3", "Answer the newest message." if REQUEST.search(text) else None)
    elif THANKS.match(text) and not REQUEST.search(text) and len(text.split()) < 15:
        r = out("handled", "Short thank-you. Nothing to answer.")
    elif machine and machine == "newsletter" and not rule:
        r = out("trash", "Newsletter: no-reply sender with an unsubscribe link. Nobody on our side ever replied.")
    elif machine:
        r = out("keep", "Sent by a machine or a mailing list, so nothing to answer. Your call.", "P3")
    elif REQUEST.search(text):
        p = "P1" if vip or (kind in REAL_KINDS and concern) or kind == "customer" else "P2"
        r = out("reply", ("VIP. " if vip else "") + asked + " No reply in this thread yet.", lower(p),
                "Reply to " + (newest["from_name"] or newest["from_email"]) + ".", "Zohar")
    elif kind in REAL_KINDS or vip:
        r = out("follow", "From a " + (kind if not vip else "VIP") + " with no clear question. Check if a next step is needed."
                + (" You are only in Cc." if my_role == "cc" and not vip else ""), lower("P2"))
    else:
        r = out("keep", "No rule matched. Your call.", "P3")
    # Only the last three branches read the content; a receipt may turn them into Handled (run_review)
    r["newsletter"] = machine == "newsletter" and r["disposition"] == "trash" and not rule and not excluded
    r["open_call"] = not rule and not later and not older and (r["disposition"] in ("reply", "follow", "keep") or r["newsletter"])

    if older and r["disposition"] in ("reply", "follow", "keep"):
        r["reason"] += f" {len(older)} older Inbox message(s) in this thread can go to Handled."
    if latest["gmail_message_id"] != newest["gmail_message_id"]:
        r["latest_activity"] = {"from": latest["from_name"], "direction": latest["direction"], "ms": latest["internal_ms"]}
    labels = set((newest["labels"] or "").split(","))
    # Everything older still in the Inbox, also from before the window: what "Keep latest" would move (actions._targets)
    in_inbox = [m for m in msgs if m["direction"] == "in" and "INBOX" in (m["labels"] or "").split(",")]
    # Files of every email in the conversation, newest first (R196). None = saved before lists were kept: the card asks
    # Gmail once when it is shown (Attachments.jsx).
    files = [{"message_id": m["gmail_message_id"], "from": m["from_name"] or m["from_email"], "ms": m["internal_ms"],
              "files": None if m.get("attachments") is None else json.loads(m["attachments"])}
             for m in reversed(msgs)]
    files = [f for f in files if f["files"] is None or f["files"]]
    starred = [m for m in msgs if "STARRED" in (m["labels"] or "").split(",")]
    star = analysis.star_types((starred[-1]["labels"] or "").split(","))[0] if starred else None
    return {**r, "thread_id": thread_id, "gmail_thread_id": t["gmail_thread_id"], "subject": t["subject"],
            "org": t["org"], "org_id": t["org_id"], "kind": kind, "vip": vip, "my_role": my_role,
            "rcpt": recipients.listing(con, newest["to_emails"], newest["cc_emails"], mine),
            "from": newest["from_name"], "from_email": newest["from_email"], "date_ms": newest["internal_ms"],
            "unread": "UNREAD" in labels, "replied_ms": answer["internal_ms"] if answer else None, "star": star, "messages": len(msgs), "older_inbox": max(0, len(in_inbox) - 1), "summary": (newest["snippet"] or text)[:280],
            "body": text, **summaries.plain(t["subject"], text, t["excluded"]), "eligible_message_id": eligible_ids[0], "older_eligible_ids": older, "attachments": files, "revision": t["revision"], "latest_message_id": t["latest_message_id"]}


PRIO = {"P1": 0, "P2": 1, "P3": 2}
ROLE_RANK = {"cc": 1, "other": 2}       # same priority: To first, then Cc, then group / Bcc


CHOICES = ("reply", "follow", "keep", "latest", "handled", "trash")


def save_choice(con, user_id, mailbox_id, gmail_thread_id, message_id, action):
    """The action picked on a card. App state only; it runs only through Review actions and the user's approval."""
    if action not in CHOICES:
        raise ValueError("Unknown action")
    t = con.execute("SELECT m.thread_id FROM messages m JOIN threads t ON t.id=m.thread_id "
                    "WHERE t.mailbox_id=? AND t.gmail_thread_id=? AND m.gmail_message_id=?",
                    (mailbox_id, gmail_thread_id, message_id)).fetchone()
    if not t:
        raise ValueError("Unknown conversation")
    con.execute("INSERT OR REPLACE INTO review_choices(user_id,thread_id,message_id,action) VALUES (?,?,?,?)",
                (user_id, t[0], message_id, action))


def run_review(con, user_id, mailbox_id, start_ms, end_ms, scope="today", internal_domains=(), today=None, my_emails=()):
    rules = Rules(con, user_id)
    addrs = recipients.my_addresses(con, mailbox_id, my_emails)     # mine = my handling, below
    mb = _mailbox(con, mailbox_id)
    groups = eligible(con, mailbox_id, start_ms, end_ms)
    run = con.execute("INSERT INTO review_runs(mailbox_id,scope,timezone,window_start_ms,window_end_ms,coverage,status) "
                      "VALUES (?,?,?,?,?,?, 'done')", (mailbox_id, scope, mb["timezone"], start_ms, end_ms,
                                                      "complete" if mb["sync_status"] == "ok" else "incomplete")).lastrowid
    recs = []
    types = handling.work_types(con, user_id)
    gids = dict(con.execute(f"SELECT id, gmail_thread_id FROM threads WHERE id IN ({','.join('?' * len(groups))})",
                            list(groups)).fetchall()) if groups else {}
    mine = handling.for_threads(con, user_id, gids.values())
    # The task already made from each conversation (open ones first), so the card shows "Task ✓" after a refresh
    tasks = {}
    if groups:
        for k in con.execute(f"SELECT id, thread_id, status, title FROM tasks WHERE user_id=? AND thread_id IN ({','.join('?' * len(groups))}) "
                             "ORDER BY CASE status WHEN 'Open' THEN 0 WHEN 'Waiting' THEN 1 ELSE 2 END, id DESC", [user_id, *groups]):
            tasks.setdefault(k["thread_id"], {"id": k["id"], "status": k["status"], "title": k["title"]})
    dates = reminders.for_threads(con, user_id, groups, today or dt.date.today())
    money = charges.for_threads(con, user_id, groups)
    selling = sales.for_threads(con, user_id, gids.values())         # Sales? on the card (R165)
    helper = assistant.review_suggestions(con, user_id, list(groups))   # the assistant's suggested Gmail steps (017)
    picks = {r["thread_id"]: r for r in con.execute("SELECT * FROM review_choices WHERE user_id=?", (user_id,))}
    for tid, ids in groups.items():
        r = recommend(con, user_id, mailbox_id, tid, ids, rules, set(internal_domains), addrs)
        h = mine.get(r["gmail_thread_id"])
        handling.apply_to(r, h, None if h else handling.match(types, r["from_email"], r["subject"], r["body"]))
        assistant.apply_to_review(r, helper.get(tid), bool(h))
        r["task"] = tasks.get(tid)
        pick = picks.get(tid)       # a newer email = a new decision
        r["choice"] = pick["action"] if pick and pick["message_id"] == r["eligible_message_id"] \
            and not (pick["action"] == "reply" and r["replied_ms"]) else None      # answered since: nothing left to draft
        r["reminder"] = dates.get(tid)
        r["charge"] = money.get(tid)
        r["sales"] = selling.get(r["gmail_thread_id"])
        # A delivery / trip is something to wait for, not to answer (an order confirmation is not a question)
        if (r["disposition"] == "reply" or (r["newsletter"] and r["disposition"] == "trash" and not r.get("assistant"))) and r["reminder"] and r["reminder"]["kind"] in ("delivery", "travel"):
            r["disposition"] = "keep"
            r["reason"] = f"{reminders.LABEL[r['reminder']['kind']]} on {r['reminder']['start_date']} is in Tasks → Coming up. Nothing to answer."
            r["next_action"] = None
        # A receipt (💳 charge / refund found) is nothing to answer: suggest Handled. The user still clicks.
        # Not when a sender rule, VIP, customer / prospect, a task or your handling says otherwise; a bill due stays.
        # A suggestion from My assistant and a delivery / trip keep their own answer (D59).
        c = r.pop("open_call") and r["charge"]
        away = r["reminder"] and r["reminder"]["kind"] in ("delivery", "travel")
        if c and not (r["vip"] or r["kind"] in REAL_KINDS or r["task"] or h or away or r.get("assistant")
                      or still_to_pay(c["note"], r["subject"], r["body"])):
            r.update(disposition="handled", priority="P3", next_action=None, owner=None,
                     reason=("Refund" if c["kind"] == "refund" else "Receipt") + " for " + charges.money(c)
                     + ". Nothing to answer. A keep rule in Playbook → Sender rules keeps this sender in the Inbox.")
        # You made a task or gave it meaning (priority / kind of work / owner / topic): never suggest Trash
        if r["disposition"] == "trash" and (r["task"] or h):
            r["disposition"] = "keep"
            r["reason"] = "You made a task or set its handling, so it stays in the Inbox. " + r["reason"]
        rid = con.execute(
            "INSERT INTO recommendations(run_id,thread_id,eligible_message_id,older_eligible_ids,thread_revision,disposition,"
            "reason,priority,next_action,owner,rules_version) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (run, tid, r["eligible_message_id"], json.dumps(r["older_eligible_ids"]), r["revision"], r["disposition"],
             r["reason"], r["priority"], r["next_action"], r["owner"], "builtin-1")).lastrowid
        recs.append({**r, "recommendation_id": rid})
    tids = [r["thread_id"] for r in recs]
    have = summaries.cached(con, tids)
    for r in recs:
        c = have.get(r["thread_id"])
        if c and c["latest_message_id"] == r["latest_message_id"]:
            r.update(topic=c["topic"], gist=c["gist"], engine=c["engine"])
    recs.sort(key=lambda r: (PRIO[r["priority"]], ROLE_RANK.get(r["my_role"], 0), -r["date_ms"]))
    counts = {}
    for r in recs:
        counts[r["disposition"]] = counts.get(r["disposition"], 0) + 1
    return {"run_id": run, "coverage": "complete" if mb["sync_status"] == "ok" else "incomplete", "counts": counts, "items": recs,
            "ai_summaries": summaries.ai_ready()}
