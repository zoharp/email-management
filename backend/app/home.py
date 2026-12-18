"""Home: critical tasks, this week's reminders and the important emails still to handle, each in Today or This week.

Reads the DB only (no Gmail, no Claude). The week is Sunday to Saturday. Every item carries a bucket: 'today' (shown in
both views) or 'week'. The user moves an email between them with a plan (home_plans 023) and a task with its due date.
"""
import datetime as dt
import statistics
from zoneinfo import ZoneInfo

from . import assistant, charges, handling, recipients, reminders, review, summaries
from .playbook import Rules

LOOK_BACK = 14            # days of Inbox mail Home considers by itself; older conversations appear when planned
NEEDS = ("reply", "follow", "latest")
PLANS = ("today", "week", "remove", "auto")


def week_end(today: dt.date) -> dt.date:
    return today + dt.timedelta(days=(5 - today.weekday()) % 7)


def bucket(date: str | None, today: dt.date) -> str | None:
    """'today' (or overdue), 'week', or None when later / no date."""
    if not date:
        return None
    return "today" if date <= today.isoformat() else "week" if date <= week_end(today).isoformat() else None


def _tasks(con, user_id, today):
    out, later = [], 0
    for r in con.execute(
            "SELECT k.*, o.name org, t.gmail_thread_id, t.subject thread_subject FROM tasks k LEFT JOIN organizations o "
            "ON o.id=k.org_id LEFT JOIN threads t ON t.id=k.thread_id WHERE k.user_id=? AND k.status IN ('Open','Waiting') "
            "ORDER BY k.priority, k.due_date IS NULL, k.due_date, k.id", (user_id,)):
        b = bucket(r["due_date"], today)
        if r["priority"] == "P1" and not r["due_date"]:
            b = "today"
        if b:
            out.append({**dict(r), "bucket": b})
        elif r["priority"] == "P1":
            later += 1
    return out, later


def _planned_done(con, thread_id, plan, handled_label):
    """Nothing left to do: I replied after planning it, or its newest email is in Handled / Trash / Spam."""
    last = con.execute("SELECT id, internal_ms, direction FROM messages WHERE thread_id=? AND direction!='draft' "
                       "ORDER BY internal_ms DESC LIMIT 1", (thread_id,)).fetchone()
    if not last or (last["direction"] == "out" and last["internal_ms"] > plan["planned_ms"]):
        return True
    labels = {r[0] for r in con.execute("SELECT label_id FROM message_labels WHERE message_id=?", (last["id"],))}
    return bool(labels & {handled_label, "TRASH", "SPAM"})


def _emails(con, user_id, mailbox_id, today, tz, internal_domains, skip_threads, me=None):
    start = review.day_window(today - dt.timedelta(days=LOOK_BACK - 1), tz)[0]
    day_start, end = review.day_window(today, tz)
    handled_label = con.execute("SELECT handled_label_id FROM mailboxes WHERE id=?", (mailbox_id,)).fetchone()[0]
    groups = review.eligible(con, mailbox_id, start, end)
    plans = {}
    for p in con.execute("SELECT p.*, t.id tid, t.latest_message_id now_latest FROM home_plans p JOIN threads t ON "
                         "t.gmail_thread_id=p.gmail_thread_id AND t.mailbox_id=? WHERE p.user_id=?", (mailbox_id, user_id)):
        plans[p["tid"]] = p
        if p["do_date"] and p["tid"] not in groups:
            m = con.execute("SELECT gmail_message_id FROM messages WHERE thread_id=? AND direction!='draft' "
                            "ORDER BY direction='in' DESC, internal_ms DESC LIMIT 1", (p["tid"],)).fetchone()
            if m:
                groups[p["tid"]] = [m[0]]
    groups = {t: ids for t, ids in groups.items() if t not in skip_threads}
    rules = Rules(con, user_id)
    types = handling.work_types(con, user_id)
    gids = {t: con.execute("SELECT gmail_thread_id FROM threads WHERE id=?", (t,)).fetchone()[0] for t in groups}
    mine = handling.for_threads(con, user_id, gids.values())
    dates = reminders.for_threads(con, user_id, groups, today)
    money = charges.for_threads(con, user_id, groups)
    helper = assistant.review_suggestions(con, user_id, list(groups))
    said = summaries.cached(con, list(groups))
    addrs = recipients.my_addresses(con, mailbox_id, [me] if me else ())     # only in Cc = one level lower (R173)
    out = []
    for tid, ids in groups.items():
        plan = plans.get(tid)
        planned = bool(plan and plan["do_date"])
        if plan and not planned and plan["latest_message"] == plan["now_latest"]:
            continue                                            # taken off Home, nothing new since
        if planned and _planned_done(con, tid, plan, handled_label):
            continue
        r = review.recommend(con, user_id, mailbox_id, tid, ids, rules, set(internal_domains), addrs)
        h = mine.get(gids[tid])
        handling.apply_to(r, h, None if h else handling.match(types, r["from_email"], r["subject"], r["body"]))
        assistant.apply_to_review(r, helper.get(tid), bool(h))
        if planned:
            b = bucket(plan["do_date"], today)
            if not b:
                continue
        else:
            if r["disposition"] in ("handled", "trash"):
                continue
            p1_by_me = bool(h and h["priority"] == "P1")
            if not p1_by_me:
                rem = dates.get(tid)
                # As in Review: a delivery / trip or a receipt is nothing to answer
                if rem and rem["kind"] in ("delivery", "travel"):
                    continue
                c = money.get(tid)
                if c and not (r["vip"] or r["kind"] in review.REAL_KINDS or review.still_to_pay(c["note"], r["subject"], r["body"])):
                    continue
                if r["disposition"] not in NEEDS or not (r["priority"] == "P1" or r["vip"] or r["star"]):
                    continue
            b = "today" if r["priority"] == "P1" or r["date_ms"] >= day_start else "week"
        s = said.get(tid)
        if s and s["latest_message_id"] == r["latest_message_id"]:
            r.update(topic=s["topic"], gist=s["gist"])
        out.append({k: r.get(k) for k in ("gmail_thread_id", "subject", "topic", "gist", "org", "org_id", "from", "from_email",
                                          "date_ms", "priority", "vip", "star", "owner", "my_role")}
                   | {"bucket": b, "planned": planned, "do_date": plan["do_date"] if planned else None})
    out.sort(key=lambda e: (e["bucket"] != "today", review.PRIO[e["priority"]], not e["vip"], -e["date_ms"]))
    return out


def build(con, user_id, mailbox_id, today: dt.date, tz, internal_domains=(), me=None) -> dict:
    tasks, later = _tasks(con, user_id, today)
    shown = {k["id"] for k in tasks}
    end = week_end(today).isoformat()
    rem = [{**r, "bucket": "today" if r["start_date"] <= today.isoformat() else "week"}
           for r in reminders.listing(con, user_id, today, days_back=0, me=me)
           if r["status"] == "open" and r["start_date"] <= end and r["task_id"] not in shown]
    emails = _emails(con, user_id, mailbox_id, today, tz, internal_domains, {k["thread_id"] for k in tasks if k["thread_id"]}, me)
    return {"today": today.isoformat(), "week_end": end, "tasks": tasks, "later_critical": later, "reminders": rem, "emails": emails}


def get_plan(con, user_id, gid, today) -> str | None:
    p = con.execute("SELECT do_date FROM home_plans WHERE user_id=? AND gmail_thread_id=?", (user_id, gid)).fetchone()
    return bucket(p[0], today) if p else None


def set_plan(con, user_id, mailbox_id, gid, when, today: dt.date, now_ms: int) -> dict:
    """today / week = show on Home then; remove = off Home until a newer email; auto = back to the app's own choice."""
    if when not in PLANS:
        raise ValueError("Choose today, week, remove or auto.")
    t = con.execute("SELECT latest_message_id FROM threads WHERE mailbox_id=? AND gmail_thread_id=?", (mailbox_id, gid)).fetchone()
    if not t:
        raise ValueError("No such conversation")
    if when == "auto":
        con.execute("DELETE FROM home_plans WHERE user_id=? AND gmail_thread_id=?", (user_id, gid))
    else:
        day = {"today": today.isoformat(), "week": week_end(today).isoformat(), "remove": None}[when]
        con.execute("INSERT INTO home_plans(user_id,gmail_thread_id,do_date,latest_message,planned_ms) VALUES (?,?,?,?,?) "
                    "ON CONFLICT(user_id,gmail_thread_id) DO UPDATE SET do_date=excluded.do_date, "
                    "latest_message=excluded.latest_message, planned_ms=excluded.planned_ms", (user_id, gid, day, t[0], now_ms))
    return {"gmail_thread_id": gid, "plan": get_plan(con, user_id, gid, today)}


# ---------------- charts and scorecards ----------------
MAIL_DAYS, AHEAD_DAYS, REPLY_DAYS = 14, 7, 7


def _median(xs):
    return round(statistics.median(xs), 1) if xs else None


def stats(con, user_id, mailbox_id, today: dt.date, tz, me=None) -> dict:
    """Mail per day (kept mail, 14 days), my reply time (7 days and the 7 before), open tasks by priority, the next 7 days."""
    days = [today - dt.timedelta(days=MAIL_DAYS - 1 - i) for i in range(MAIL_DAYS)]
    start, end = review.day_window(days[0], tz)[0], review.day_window(today, tz)[1]
    zone = ZoneInfo(tz)
    local = lambda ms: dt.datetime.fromtimestamp(ms / 1000, zone).date()  # noqa: E731
    mail = {d.isoformat(): {"day": d.isoformat(), "in": 0, "out": 0} for d in days}
    recent, before = [], []
    cut = today - dt.timedelta(days=REPLY_DAYS - 1)
    prev = {}                                    # thread -> (direction, ms) of its previous email
    for r in con.execute(
            "SELECT m.thread_id, m.internal_ms, m.direction FROM messages m JOIN threads t ON t.id=m.thread_id "
            "WHERE t.mailbox_id=? AND t.excluded IS NULL AND t.latest_ms>=? AND m.internal_ms<? AND m.direction!='draft' "
            "ORDER BY m.thread_id, m.internal_ms", (mailbox_id, start, end)):
        tid, ms, way = r
        if ms >= start:
            d = local(ms)
            mail[d.isoformat()][way] += 1
            p = prev.get(tid)
            if way == "out" and p and p[0] == "in":
                (recent if d >= cut else before).append((ms - p[1]) / 3_600_000)
        prev[tid] = (way, ms)
    prio = {p: 0 for p in ("P1", "P2", "P3")}
    overdue = 0
    ahead = {(today + dt.timedelta(days=i)).isoformat(): {"tasks": 0, "reminders": 0} for i in range(AHEAD_DAYS)}
    for p, due in con.execute("SELECT priority, due_date FROM tasks WHERE user_id=? AND status IN ('Open','Waiting')", (user_id,)):
        prio[p] += 1
        if due and due < today.isoformat():
            overdue += 1
        elif due in ahead:
            ahead[due]["tasks"] += 1
    for r in reminders.listing(con, user_id, today, days_back=0, me=me):
        if r["status"] == "open" and not r["task_id"]:      # a reminder made into a task counts as the task
            d = max(r["start_date"], today.isoformat())     # a window still running is under today
            if d in ahead:
                ahead[d]["reminders"] += 1
    since = review.day_window(today - dt.timedelta(days=6), tz)[0]
    done = con.execute("SELECT COUNT(*) FROM tasks WHERE user_id=? AND status='Done' AND updated_at>=?",
                       (user_id, dt.datetime.fromtimestamp(since / 1000, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))).fetchone()[0]
    inbox = len(review.eligible(con, mailbox_id, start, end))
    return {"mail": list(mail.values()), "ahead": [{"day": d, **v} for d, v in ahead.items()], "open_tasks": prio, "overdue": overdue,
            "done_week": done, "inbox": inbox, "reply_h": _median(recent), "reply_prev_h": _median(before)}


# ---------------- momentum: is the backlog growing or closing? ----------------
MOMENTUM_DAYS = 180


def momentum(con, user_id, mailbox_id, today: dt.date, tz, days: int = MOMENTUM_DAYS) -> dict:
    """Per day for the last `days`: new, closed and open-at-day-end items. An item is an open task, or a conversation
    waiting for me (a person's email after my last reply). A conversation with a task counts once, as the task.
    Approximate: a task closes on its last update when Done/Canceled; a conversation closes at my next email, at the app's
    Handled/Trash action, or (archived in Gmail, no date known) on the day it arrived. A person's email after an app
    Handled/Trash opens a new item."""
    zone = ZoneInfo(tz)
    day0 = today - dt.timedelta(days=days - 1)
    local = lambda ms: dt.datetime.fromtimestamp(ms / 1000, zone).date()  # noqa: E731
    iso = lambda s: dt.datetime.strptime(s[:19].replace(" ", "T"), "%Y-%m-%dT%H:%M:%S").replace(tzinfo=dt.timezone.utc).astimezone(zone).date()  # noqa: E731
    items = []                                    # (opened date, closed date or None)
    with_task = set()
    for tid, st, c, u in con.execute("SELECT thread_id, status, created_at, updated_at FROM tasks WHERE user_id=?", (user_id,)):
        if tid:
            with_task.add(tid)
        items.append((iso(c), iso(u) if st in ("Done", "Canceled") else None))
    acted = {}                                                 # thread -> sorted [(ms, date)] of app actions that close it
    for tid, fin in con.execute(
            "SELECT i.thread_id, i.finished_at FROM action_items i JOIN action_batches b ON b.id=i.batch_id "
            "WHERE b.mailbox_id=? AND i.result='done' AND i.action IN ('handled','latest','trash','trash_thread','reply') "
            "AND i.finished_at IS NOT NULL", (mailbox_id,)):
        t = dt.datetime.strptime(fin[:19].replace(" ", "T"), "%Y-%m-%dT%H:%M:%S").replace(tzinfo=dt.timezone.utc)
        acted.setdefault(tid, []).append((int(t.timestamp() * 1000), iso(fin)))
    for v in acted.values():
        v.sort()
    handled = con.execute("SELECT handled_label_id FROM mailboxes WHERE id=?", (mailbox_id,)).fetchone()[0]
    rows = con.execute(
        "SELECT m.id, m.thread_id, m.internal_ms, m.direction, m.is_bulk FROM messages m JOIN threads t ON t.id=m.thread_id "
        "WHERE t.mailbox_id=? AND t.excluded IS NULL AND m.direction!='draft' ORDER BY m.thread_id, m.internal_ms", (mailbox_id,)).fetchall()

    def first_act(tid, after_ms, before_ms=None):
        return next((d for a, d in acted.get(tid, ()) if a >= after_ms and (before_ms is None or a < before_ms)), None)

    def close(tid, opened, opened_ms, last_in):
        d = first_act(tid, opened_ms)
        if d:
            return d
        labels = {r[0] for r in con.execute("SELECT label_id FROM message_labels WHERE message_id=?", (last_in,))}
        if "INBOX" in labels and not labels & {handled, "TRASH", "SPAM"}:
            return None                                       # still waiting in the Inbox
        return opened                                          # archived / handled in Gmail: date unknown

    cur = None                                                 # [thread, opened date, last incoming message id, opened ms]
    for mid, tid, ms, way, bulk in rows + [(None, None, 0, "out", 0)]:
        if cur and cur[0] != tid:
            if cur[1] is not None:
                items.append((cur[1], close(cur[0], cur[1], cur[3], cur[2])))
            cur = None
        if tid is None or tid in with_task:
            continue
        if cur is None:
            cur = [tid, None, None, None]
        if way == "in" and not bulk:
            if cur[1] is not None:
                d = first_act(tid, cur[3], ms)                 # Handled / Trash in the app before this email:
                if d:                                          # that item closed, this email opens a new one
                    items.append((cur[1], d))
                    cur[1] = None
            if cur[1] is None:
                cur[1], cur[3] = local(ms), ms
            cur[2] = mid
        elif way == "out" and cur[1] is not None:
            items.append((cur[1], local(ms)))                  # I replied
            cur[1] = cur[2] = cur[3] = None
    n = days
    new, closed, delta = [0] * n, [0] * n, [0] * (n + 1)
    at = lambda d: (d - day0).days  # noqa: E731
    for o, c in items:
        if c is not None and c < o:
            c = o
        if o >= day0 and at(o) < n:
            new[at(o)] += 1
        if c is not None and c >= day0 and at(c) < n:
            closed[at(c)] += 1
        if c is not None and c <= o:
            continue                                           # opened and closed the same day: never open at a day end
        a = max(0, at(o))
        b = n if c is None else min(n, at(c))
        if a < n and b > a:
            delta[a] += 1
            delta[b] -= 1
    open_, run = [], 0
    for i in range(n):
        run += delta[i]
        open_.append(run)
    return {"start": day0.isoformat(), "days": [{"day": (day0 + dt.timedelta(days=i)).isoformat(), "new": new[i],
                                                  "closed": closed[i], "open": open_[i]} for i in range(n)]}
