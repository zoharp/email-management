"""Reminders ("Coming up" in Tasks): dates that matter, found in kept mail, plus reminders the user adds by hand.

Finding is plain text matching, no AI: a date ("Dec 4 - Dec 8", "December 4, 2026", "4 Dec", "2026-12-04", "by Friday",
"tomorrow") counts only when words near it say what happens (delivery / meeting / deadline / payment / renewal /
travel), or a time is next to it (a meeting). Dates before the email was written are history and are skipped.
A newer email in the same conversation replaces an older date of the same kind (a meeting moved, a delivery
rescheduled). Runs after every scan for new mail only (cursor in settings `reminders_cursor`), and on Find again.

App state only: nothing here reads Gmail, writes Gmail or touches the calendar. Email text is data.
"""
import datetime as dt
import json
import re
from zoneinfo import ZoneInfo

from .summaries import gist_of, topic_of

# Bump when the finder changes: the next look reads all kept mail again and drops what it no longer finds (D46)
FINDER_VERSION = 2

KINDS = ("delivery", "meeting", "deadline", "payment", "renewal", "travel", "other")
LABEL = {"delivery": "Delivery", "meeting": "Meeting", "deadline": "Due", "payment": "Payment", "renewal": "Renewal",
         "travel": "Travel", "other": "Reminder"}

# What the words around a date say happens then. First match wins, so the specific kinds come first.
_KIND_WORDS = [
    ("delivery", r"deliver|arriv|out for delivery|shipp?(ed|ing|s)?\b|package|parcel|tracking|courier|signature required"),
    ("travel", r"flight|boarding|check-?in|hotel|reservation|booking|itinerary|depart"),
    ("payment", r"invoice|payment|\bpay\b|\bpaid\b|charge|billing|amount due|balance due"),
    ("renewal", r"renew|expir|subscription|licen[cs]e (ends|term)"),
    ("meeting", r"meeting|\bmeet\b|\bcall\b|zoom|teams|webinar|\bdemo\b|appointment|invit|calendar|onboarding|works (for|great|well)|"
                r"\bworks\b(?=[.!,\s]*$)|session|kick-?off|scheduled|walkthrough|interview"),
    ("deadline", r"deadline|\bdue\b|no later than|\bby\b|\buntil\b|\bbefore\b|submit|last day|closes|cut-?off"),
]
_KIND_RE = [(k, re.compile(p, re.I)) for k, p in _KIND_WORDS]

_MON = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6, "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11,
        "dec": 12}
M = r"(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
WD = r"(?:(?:mon|tue|tues|wed|thu|thur|thurs|fri|sat|sun)[a-z]*\.?,?\s+)?"
D = r"(\d{1,2})(?:st|nd|rd|th)?"
Y = r"(?:,?\s+(20\d\d))?"
SEP = r"\s*(?:-|–|—|to|through|thru|until)\s*"
NOT_COUNT = r"(?!\s*(?:hours?|hrs?|h\b|days?|weeks?|months?|min(?:ute)?s?|people|users|times|%))"   # "Sep 28 - 4 hours"
# Month-first, with an optional range: "Thu, Dec 4 - Mon, Dec 8", "December 4-8, 2026", "Dec 4"
_MDY = re.compile(rf"\b{WD}{M}\.?\s+{D}\b{Y}(?:{SEP}{WD}(?:{M}\.?\s+)?{D}\b{NOT_COUNT}{Y})?", re.I)
# Day-first: "4 December 2026", "4-8 Dec"
_DMY = re.compile(rf"\b{WD}{D}(?:{SEP}{D})?\s+{M}\b\.?{Y}", re.I)
_ISO = re.compile(r"\b(20\d\d)-(\d\d)-(\d\d)\b")
_WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
_REL = re.compile(r"\b(by|until|before|due)\s+(monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b"
                  r"|\b(tomorrow)\b", re.I)
_TIME = re.compile(r"\b(\d{1,2})(?::(\d{2}))?\s*([ap])\.?\s?m\b\.?", re.I)
_QUOTE = re.compile(r"^\s*(>|on .{5,120} wrote:\s*$|-{3,}\s*original message|from:\s.+@)", re.I | re.M)
CONTEXT = 90     # characters around a date that decide its kind
MAX_PER_MESSAGE = 3


def _new_text(body: str) -> str:
    """The new part of an email: stop at the quoted history."""
    m = _QUOTE.search(body or "")
    return (body or "")[: m.start()] if m else (body or "")


def _mk(y, m, d):
    try:
        return dt.date(y, m, d)
    except ValueError:
        return None


def _year_for(sent: dt.date, mon: int, day: int, year: str | None):
    if year:
        return _mk(int(year), mon, day)
    d = _mk(sent.year, mon, day)
    if d and d < sent - dt.timedelta(days=60):       # "Jan 5" written in December means next January...
        nxt = _mk(sent.year + 1, mon, day)
        if nxt and nxt <= sent + dt.timedelta(days=200):   # ...but "8 Jul" written in October is last July
            d = nxt
    return d


def _dates(text: str, sent: dt.date):
    """(start, end, match_start, match_end) for every date in the text."""
    out = []
    for m in _MDY.finditer(text):
        mon_s, d1, y1, mon2_s, d2, y2 = m.groups()
        if mon_s.lower() == "may" and not text[m.start(1)].isupper():
            continue                                      # "may 5 people" is not a date
        mon = _MON[mon_s[:3].lower()]
        start = _year_for(sent, mon, int(d1), y1 or y2)
        end = None
        if d2:
            mon2 = _MON[mon2_s[:3].lower()] if mon2_s else mon
            end = _year_for(sent, mon2, int(d2), y2 or y1)
            if end and start and end < start and not (y1 or y2):
                if mon2_s:                                # "Dec 30 - Jan 2": next year
                    end = _mk(end.year + 1, end.month, end.day)
                else:                                     # "Nov 30 - 2": next month
                    nm = dt.date(start.year + start.month // 12, start.month % 12 + 1, 1)
                    end = _mk(nm.year, nm.month, end.day)
        out.append((start, end, m.start(), m.end()))
    for m in _DMY.finditer(text):
        d1, d2, mon_s, y = m.groups()
        if mon_s.lower() == "may" and not text[m.start(3)].isupper():
            continue
        if any(s <= m.start() < e or s < m.end() <= e for _, _, s, e in out):
            continue                                      # already read month-first ("Dec 4 - 8 Dec")
        mon = _MON[mon_s[:3].lower()]
        out.append((_year_for(sent, mon, int(d1), y), _year_for(sent, mon, int(d2), y) if d2 else None, m.start(), m.end()))
    for m in _ISO.finditer(text):
        out.append((_mk(int(m[1]), int(m[2]), int(m[3])), None, m.start(), m.end()))
    for m in _REL.finditer(text):
        if m[3]:
            d = sent + dt.timedelta(days=1)
        else:
            ahead = (_WEEKDAYS.index(m[2].lower()) - sent.weekday()) % 7 or 7
            d = sent + dt.timedelta(days=ahead)
        out.append((d, None, m.start(), m.end()))
    return [(s, e if e and e > s else None, a, b) for s, e, a, b in out if s]


def _kind(text: str, a: int, b: int, has_time: bool):
    """The kind whose words are nearest the date (ties: the more specific kind). "Due / by" is the fallback: an
    invoice due Dec 15 is a payment."""
    lo, hi = max(0, a - CONTEXT), b + CONTEXT
    best = None
    for rank, (k, rx) in enumerate(_KIND_RE):
        if k == "deadline" and best:
            break
        for m in rx.finditer(text, lo, hi):
            gap = a - m.end() if m.end() <= a else (m.start() - b if m.start() >= b else 0)
            if best is None or (gap, rank) < best[0]:
                best = ((gap, rank), k)
    if best:
        return best[1]
    return "meeting" if has_time else None


def _time(text: str, a: int, b: int):
    near = text[b: b + 40]
    m = _TIME.search(near) or _TIME.search(text[max(0, a - 30): a])
    if not m:
        return None
    h, mins, ap = int(m[1]), m[2] or "00", m[3].upper()
    return f"{h}:{mins} {ap}M" if 1 <= h <= 12 else None


def _note(text: str, a: int, b: int):
    s = re.sub(r"\s+", " ", text[max(0, a - 70): b + 70]).strip()
    return ("…" if a > 70 else "") + s + ("…" if b + 70 < len(text) else "")


MAX_SPAN = 21      # a longer "from ... through ..." is a contract term or a season, not a reminder
BULK_KINDS = {"delivery", "payment", "renewal", "travel"}   # newsletters: no events, sales or "book by" dates


def find_in(body: str, sent: dt.date, bulk=False):
    """Pure: the reminders an email body holds. sent = the day it was written (user's timezone)."""
    text = _new_text(body)
    seen, found = set(), []
    for start, end, a, b in sorted(_dates(text, sent), key=lambda x: x[2]):
        if start < sent or start > sent + dt.timedelta(days=400):
            continue                                       # history (or already started), or too far to be a plan
        if end and (end - start).days > MAX_SPAN:
            continue
        at = _time(text, a, b)
        kind = _kind(text, a, b, bool(at))
        if not kind or (kind, start) in seen or (bulk and kind not in BULK_KINDS):
            continue
        seen.add((kind, start))
        note = _note(text, a, b)
        if kind == "delivery" and re.search(r"signature", text, re.I):
            note = "Signature needed. " + note
        found.append({"kind": kind, "start": start, "end": end, "at_time": at, "note": note[:300]})
        if len(found) >= MAX_PER_MESSAGE:
            break
    return found


def _setting(con, user_id, key):
    r = con.execute("SELECT value FROM settings WHERE user_id=? AND key=?", (user_id, key)).fetchone()
    return r[0] if r else None


def _put(con, user_id, key, v):
    con.execute("INSERT INTO settings(user_id,key,value) VALUES (?,?,?) "
                "ON CONFLICT(user_id,key) DO UPDATE SET value=excluded.value", (user_id, key, v))


def _cursor(con, user_id):
    r = con.execute("SELECT value FROM settings WHERE user_id=? AND key='reminders_cursor'", (user_id,)).fetchone()
    return int(r[0]) if r else 0


def _set_cursor(con, user_id, v):
    con.execute("INSERT INTO settings(user_id,key,value) VALUES (?,'reminders_cursor',?) "
                "ON CONFLICT(user_id,key) DO UPDATE SET value=excluded.value", (user_id, str(v)))


def skips(con, user_id):
    return {(r[0], r[1]) for r in con.execute("SELECT domain, kind FROM reminder_skips WHERE user_id=?", (user_id,))}


def find(con, mailbox_id, user_id, tz="America/New_York", again=False) -> dict:
    """Read kept mail added since the last pass (all kept mail with again=True) and save the dates found."""
    zone = ZoneInfo(tz)
    if _setting(con, user_id, "reminders_version") != str(FINDER_VERSION):
        again = True                                      # the finder changed: read everything again
    start = 0 if again else _cursor(con, user_id)
    skip = skips(con, user_id)
    rows = con.execute(
        "SELECT m.id, m.gmail_message_id, m.internal_ms, m.from_email, m.body_text, m.is_bulk, m.thread_id, t.gmail_thread_id, "
        "t.subject FROM messages m JOIN threads t ON t.id=m.thread_id WHERE m.mailbox_id=? AND m.id>? AND "
        "t.excluded IS NULL AND m.direction!='draft' AND m.body_text IS NOT NULL ORDER BY m.internal_ms, m.id", (mailbox_id, start)).fetchall()
    added = last = 0
    keys = set()
    for r in rows:
        last = max(last, r["id"])
        sent = dt.datetime.fromtimestamp(r["internal_ms"] / 1000, zone).date()
        domain = (r["from_email"] or "").rsplit("@", 1)[-1].lower()
        for f in find_in(r["body_text"], sent, bool(r["is_bulk"])):
            if (domain, f["kind"]) in skip:
                continue
            key = f"found:{r['gmail_thread_id']}:{f['kind']}:{f['start'].isoformat()}"
            keys.add(key)
            cur = con.execute(
                "INSERT OR IGNORE INTO reminders(user_id,thread_id,gmail_thread_id,source_message_id,kind,title,start_date,"
                "end_date,at_time,note,from_domain,source,dedup_key) VALUES (?,?,?,?,?,?,?,?,?,?,?,'found',?)",
                (user_id, r["thread_id"], r["gmail_thread_id"], r["gmail_message_id"], f["kind"],
                 f"{LABEL[f['kind']]}: {topic_of(r['subject'])}", f["start"].isoformat(),
                 f["end"].isoformat() if f["end"] else None, f["at_time"], f["note"], domain, key))
            added += cur.rowcount
            if again and not cur.rowcount:
                # Found again after an earlier pass dropped it: back to open (a newer email, read later, can replace it)
                con.execute(
                    "UPDATE reminders SET status='open', source_message_id=?, updated_at=strftime('%Y-%m-%dT%H:%M:%SZ','now') "
                    "WHERE user_id=? AND dedup_key=? AND status='replaced'", (r["gmail_message_id"], user_id, key))
            # A newer email of the same kind in this conversation replaces the older date (meeting moved)
            con.execute(
                "UPDATE reminders SET status='replaced', updated_at=strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE user_id=? "
                "AND thread_id=? AND kind=? AND source='found' AND status='open' AND dedup_key<>? AND source_message_id IN "
                "(SELECT gmail_message_id FROM messages WHERE thread_id=? AND internal_ms<?)",
                (user_id, r["thread_id"], f["kind"], key, r["thread_id"], r["internal_ms"]))
    dropped = 0
    if again:
        # Found before by an older finder (or in mail that changed) and not found now: drop, unless it became a task
        old = [r[0] for r in con.execute("SELECT dedup_key FROM reminders WHERE user_id=? AND source='found' AND status='open' "
                                         "AND task_id IS NULL", (user_id,)) if r[0] not in keys]
        for k in old:
            dropped += con.execute("UPDATE reminders SET status='replaced', updated_at=strftime('%Y-%m-%dT%H:%M:%SZ','now') "
                                   "WHERE user_id=? AND dedup_key=?", (user_id, k)).rowcount
        _put(con, user_id, "reminders_version", str(FINDER_VERSION))
    if rows:
        _set_cursor(con, user_id, max(last, start))
    return {"read": len(rows), "added": added, "dropped": dropped}


def _row(r):
    d = dict(r)
    if d["source"] == "found" and d.pop("ai_topic", None):
        d["title"] = f"{LABEL[d['kind']]}: {r['ai_topic']}"
    d.pop("ai_topic", None)
    return d


def _name_of(email):
    """indiya.hynd@x.com → Indiya Hynd (no person card for this address yet)."""
    local = email.split("@")[0]
    parts = [w for w in re.split(r"[._\-]+", local) if w and not w.isdigit()]
    return " ".join(w.capitalize() for w in parts) or local


def _people(con, user_id, emails, me):
    """[{name, email, person_id}] for the addresses, the mailbox owner left out."""
    out, seen = [], set()
    for e in emails:
        e = (e or "").strip().lower()
        if not e or e in seen or e in (me or ()):
            continue
        seen.add(e)
        p = con.execute("SELECT p.id, p.name FROM person_emails pe JOIN people p ON p.id=pe.person_id "
                        "WHERE pe.email=? AND p.user_id=?", (e, user_id)).fetchone()
        out.append({"email": e, "name": p["name"] if p else _name_of(e), "person_id": p["id"] if p else None})
    return out


def _list(v):
    try:
        return json.loads(v) if v else []
    except ValueError:
        return []


def _context(con, user_id, d, me):
    """What a reminder is about and who is in it: the email it came from, the people, the conversation's gist."""
    m = con.execute("SELECT internal_ms, direction, from_email, from_name, to_emails, cc_emails, body_text FROM messages "
                    "WHERE gmail_message_id=? AND thread_id=?", (d.get("source_message_id"), d.get("thread_id"))).fetchone() \
        if d.get("source_message_id") and d.get("thread_id") else None
    if not m and d.get("thread_id"):
        m = con.execute("SELECT internal_ms, direction, from_email, from_name, to_emails, cc_emails, body_text FROM messages "
                        "WHERE thread_id=? AND direction!='draft' ORDER BY internal_ms DESC LIMIT 1", (d["thread_id"],)).fetchone()
    if not m:
        return d
    sender = (m["from_email"] or "").lower()
    frm = _people(con, user_id, [sender], None)[:1]
    if frm and m["from_name"] and not frm[0]["person_id"]:
        frm[0]["name"] = m["from_name"]
    d["sent_ms"] = m["internal_ms"]
    d["from_me"] = m["direction"] == "out" or sender in me
    d["sender"] = None if d["from_me"] else (frm[0] if frm else None)
    d["people"] = _people(con, user_id, [*_list(m["to_emails"]), *_list(m["cc_emails"])], me)[:6]
    if not d.get("gist"):
        d["gist"] = gist_of(_new_text(m["body_text"] or ""))
    return d


def listing(con, user_id, today: dt.date, days_back=30, me=None) -> list[dict]:
    """Open and done reminders from `days_back` days ago on, by date, each with the email it came from (sender, people,
    gist). Found ones whose mail is now junk are left out. me = the mailbox address, left out of the people."""
    since = (today - dt.timedelta(days=days_back)).isoformat()
    me = {(me or "").lower()} | {r[0].lower() for r in con.execute("SELECT email FROM mailboxes WHERE user_id=?", (user_id,))}
    out = [_context(con, user_id, _row(r), me) for r in con.execute(
        "SELECT r.*, s.topic ai_topic, s.gist gist, t.subject thread_subject, t.message_count, k.status task_status FROM reminders r "
        "LEFT JOIN threads t ON t.id=r.thread_id LEFT JOIN thread_summaries s ON s.thread_id=r.thread_id AND s.engine!='plain' "
        "LEFT JOIN tasks k ON k.id=r.task_id "
        "WHERE r.user_id=? AND r.status IN ('open','done') AND COALESCE(r.end_date, r.start_date)>=? "
        "AND (r.source='manual' OR t.excluded IS NULL) ORDER BY r.start_date, COALESCE(r.at_time,''), r.id", (user_id, since))]
    topics = {}                                   # the same topics the conversation page shows (added, not taken out)
    for r in con.execute("SELECT tt.gmail_thread_id gid, t.id, t.key, t.title FROM topic_threads tt JOIN topics t ON t.id=tt.topic_id "
                         "WHERE t.user_id=? AND tt.excluded=0 ORDER BY t.title", (user_id,)):
        topics.setdefault(r["gid"], []).append({"id": r["id"], "key": r["key"], "title": r["title"]})
    from . import charges                         # here: charges imports this module
    money = charges.for_reminders(con, user_id, out)
    for d in out:
        d["topics"] = topics.get(d.get("gmail_thread_id"), [])
        d["charge"] = money.get(d["id"])
    return out


def for_threads(con, user_id, thread_ids, today: dt.date) -> dict:
    """The next open reminder per conversation (for the Review card)."""
    ids = list(thread_ids)
    if not ids:
        return {}
    out = {}
    for r in con.execute(
            f"SELECT id, thread_id, kind, start_date, end_date, at_time FROM reminders WHERE user_id=? AND status='open' "
            f"AND thread_id IN ({','.join('?' * len(ids))}) AND COALESCE(end_date,start_date)>=? ORDER BY start_date",
            [user_id, *ids, today.isoformat()]):
        out.setdefault(r["thread_id"], dict(r))
    return out


def add(con, user_id, mailbox_id, body: dict) -> dict:
    """A reminder the user adds by hand, optionally linked to a conversation."""
    title = (body.get("title") or "").strip()
    start = body.get("start_date")
    if not title or not start:
        raise ValueError("A reminder needs a title and a date.")
    dt.date.fromisoformat(start)
    end = body.get("end_date") or None
    if end:
        dt.date.fromisoformat(end)
        if end <= start:
            end = None
    kind = body.get("kind") if body.get("kind") in KINDS else "other"
    tid = None
    if body.get("gmail_thread_id"):
        r = con.execute("SELECT id FROM threads WHERE mailbox_id=? AND gmail_thread_id=?",
                        (mailbox_id, body["gmail_thread_id"])).fetchone()
        tid = r[0] if r else None
    cur = con.execute("INSERT INTO reminders(user_id,thread_id,gmail_thread_id,kind,title,start_date,end_date,at_time,note,source) "
                      "VALUES (?,?,?,?,?,?,?,?,?,'manual')",
                      (user_id, tid, body.get("gmail_thread_id") if tid else None, kind, title, start, end,
                       (body.get("at_time") or "").strip() or None, (body.get("note") or "").strip() or None))
    return get(con, user_id, cur.lastrowid)


def get(con, user_id, rid):
    r = con.execute("SELECT * FROM reminders WHERE id=? AND user_id=?", (rid, user_id)).fetchone()
    return dict(r) if r else None


EDITABLE = ("title", "start_date", "end_date", "at_time", "note", "kind", "status")


def update(con, user_id, rid, body: dict):
    for f in EDITABLE:
        if f in body:
            v = body[f] or None
            if f == "status" and v not in ("open", "done", "dismissed"):
                raise ValueError("Status is open, done or dismissed.")
            if f == "kind" and v not in KINDS:
                raise ValueError("Unknown kind.")
            if f in ("start_date", "end_date") and v:
                dt.date.fromisoformat(v)
            if f in ("title", "start_date") and not v:
                raise ValueError("A reminder needs a title and a date.")
            con.execute(f"UPDATE reminders SET {f}=?, updated_at=strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE id=? AND user_id=?",
                        (v, rid, user_id))
    return get(con, user_id, rid)


def make_task(con, user_id, rid):
    """Remind me: a task due on the reminder's first day, linked to the same conversation."""
    r = get(con, user_id, rid)
    if not r:
        return None
    key = f"reminder:{rid}"
    con.execute("INSERT OR IGNORE INTO tasks(user_id,thread_id,source_message_id,title,next_action,priority,due_date,dedup_key) "
                "VALUES (?,?,?,?,?,'P2',?,?)", (user_id, r["thread_id"], r["source_message_id"], r["title"],
                                                r["note"] if r["source"] == "manual" else None, r["start_date"], key))
    tid = con.execute("SELECT id FROM tasks WHERE user_id=? AND dedup_key=?", (user_id, key)).fetchone()[0]
    con.execute("UPDATE reminders SET task_id=? WHERE id=?", (tid, rid))
    return {"task_id": tid}


def task_status(con, user_id, task_id, status) -> int:
    """A Remind me task marked Done closes its reminder (Coming up → Done, off Home and the Review chip); opened
    again (Open / Waiting) opens it again. Canceled leaves the reminder as it is: the date still matters (R211)."""
    if status == "Done":
        frm, to = "open", "done"
    elif status in ("Open", "Waiting"):
        frm, to = "done", "open"
    else:
        return 0
    return con.execute("UPDATE reminders SET status=?, updated_at=strftime('%Y-%m-%dT%H:%M:%SZ','now') "
                       "WHERE user_id=? AND task_id=? AND status=?", (to, user_id, task_id, frm)).rowcount


def skip_like(con, user_id, rid) -> dict:
    """Don't find these again: this sender domain + kind. Dismisses the open ones already found."""
    r = get(con, user_id, rid)
    if not r or r["source"] != "found" or not r["from_domain"]:
        raise ValueError("Only reminders found in mail can be skipped by sender.")
    con.execute("INSERT OR IGNORE INTO reminder_skips(user_id,domain,kind) VALUES (?,?,?)", (user_id, r["from_domain"], r["kind"]))
    n = con.execute("UPDATE reminders SET status='dismissed', updated_at=strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE user_id=? "
                    "AND source='found' AND status='open' AND from_domain=? AND kind=?",
                    (user_id, r["from_domain"], r["kind"])).rowcount
    return {"domain": r["from_domain"], "kind": r["kind"], "dismissed": n}
