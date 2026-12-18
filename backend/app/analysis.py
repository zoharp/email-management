"""Insights over kept (non-junk) mail: long / fragmented threads, people behaviour, my behaviour, overlooked issues.
Deterministic first pass; an LLM pass can later rewrite the tips and summaries (D9)."""
import datetime as dt
import json
import re
import statistics
from collections import Counter, defaultdict
from zoneinfo import ZoneInfo

from .classify import subject_template

REQUEST = re.compile(r"\?|\b(can|could|would) you\b|\bplease\b|\blet me know\b|\bneed(ed)?\b|\bwhen\b|\bany update\b|"
                     r"\bplease advise\b|\bsend\b|\bconfirm\b", re.I)
CONCERN = re.compile(r"\b(urgent|asap|concern(ed)?|disappoint\w*|escalat\w*|cancel\w*|frustrat\w*|not working|"
                     r"problem|issue|audit|deadline|board)\b", re.I)
SYSTEM_LABELS = {"INBOX": "Inbox", "STARRED": "Starred", "IMPORTANT": "Important", "UNREAD": "Unread", "TRASH": "Trash",
                 "SPAM": "Spam"}
# Gmail star types arrive as one extra label id next to STARRED. Checked against the user's Gmail (2026-11-29): the
# non-star icons are <COLOUR>_CIRCLE (RED = !, PURPLE = ?), and Gmail draws its default star, YELLOW_STAR, in blue.
# BLUE / GREEN / ORANGE / YELLOW_CIRCLE are inferred: Gmail has one non-star icon per colour.
STAR_TYPES = {"YELLOW_STAR": "Blue star", "ORANGE_STAR": "Orange star", "RED_STAR": "Red star",
              "PURPLE_STAR": "Purple star", "BLUE_STAR": "Blue star", "GREEN_STAR": "Green star",
              "RED_CIRCLE": "Red bang", "YELLOW_CIRCLE": "Yellow bang", "ORANGE_CIRCLE": "Orange guillemet",
              "GREEN_CIRCLE": "Green check", "BLUE_CIRCLE": "Blue info", "PURPLE_CIRCLE": "Purple question"}
HIDDEN_LABEL = re.compile(r"^(CATEGORY_|SENT$|DRAFT$|CHAT$|[A-Z]+_(STAR|CIRCLE|BANG|GUILLEMET|INFO|CHECK|QUESTION)$)")
QUOTED = re.compile(r"\n\s*(On .{0,200}wrote:|From: .*|-----Original Message-----|_{5,}\s*\n\s*From:).*", re.S)
NEWSLETTER = re.compile(r"\bunsubscribe\b|\bview (this email )?in (your )?browser\b", re.I)
KIND_WEIGHT = {"customer": 3, "prospect": 3, "lead": 2.5, "partner": 2, "former": 1.5, "vendor": 1, "unknown": 1}
LONG_MSGS, LONG_TURNS = 15, 10


def _h(ms):
    return ms / 3_600_000


def _median(xs):
    return round(statistics.median(xs), 1) if xs else None


def label_names(con, mailbox_id) -> dict:
    return {r[0]: r[1] for r in con.execute("SELECT label_id, name FROM labels WHERE mailbox_id=?", (mailbox_id,))}


def star_types(ids) -> list[str]:
    """The star types on these label ids ("Blue star", "Red bang"...); ["Starred"] for a plain star; [] if none."""
    ids = set(ids or ())
    found = [n for i, n in STAR_TYPES.items() if i in ids]
    return found or (["Starred"] if "STARRED" in ids else [])


def star_map(con, mailbox_id) -> dict:
    """Every starred conversation: {gmail_thread_id: star type of its newest starred message} (as review.py)."""
    out = {}
    for gid, ids in con.execute(
            "SELECT t.gmail_thread_id, (SELECT group_concat(label_id) FROM message_labels l WHERE l.message_id=m.id) "
            "FROM message_labels s JOIN messages m ON m.id=s.message_id JOIN threads t ON t.id=m.thread_id "
            "WHERE s.label_id='STARRED' AND t.mailbox_id=? AND m.direction!='draft' ORDER BY m.internal_ms", (mailbox_id,)):
        out[gid] = star_types(ids.split(","))[0]
    # The type picked in the app, when Gmail did not take it (D80): only while Gmail shows a plain star
    for gid, t in con.execute("SELECT gmail_thread_id, star_type FROM star_choices WHERE mailbox_id=?", (mailbox_id,)):
        if out.get(gid) == "Starred" and t in STAR_TYPES:
            out[gid] = STAR_TYPES[t]
    return out


def display_labels(ids, names: dict) -> list[str]:
    """Gmail label ids -> names worth showing (Inbox, the star type, user labels); categories and Sent are hidden."""
    ids = [i for i in ids if i]
    out = [n for n in star_types(ids) if n != "Starred"]
    for i in ids:
        if i == "STARRED" and out:
            continue
        if not i or HIDDEN_LABEL.match(i):
            continue
        n = SYSTEM_LABELS.get(i) or names.get(i) or i
        if n not in out:
            out.append(n)
    order = {"Inbox": 0, "Unread": 1, "Starred": 2, **{n: 2 for n in STAR_TYPES.values()}, "Important": 3}
    return sorted(out, key=lambda n: (order.get(n, 9), n.lower()))


def clean_ask(text: str, n=220) -> str:
    """The readable start of a message: no quoted history, no signature rules (____), no blank runs."""
    text = QUOTED.sub("", "\n" + (text or ""))
    lines = [l.strip() for l in text.splitlines()]
    lines = [l for l in lines if re.search(r"[A-Za-z0-9\u0590-\u05FF]", l) and not re.fullmatch(r"[\W_]+", l)]
    return re.sub(r"\s+", " ", " ".join(lines)).strip()[:n]


def _load(con, mailbox_id, since_ms, until_ms):
    rows = con.execute(
        "SELECT t.id tid, t.gmail_thread_id gtid, t.subject, t.org_id, t.message_count, o.kind, o.name org, "
        "m.gmail_message_id gmid, m.internal_ms, m.direction, m.from_email, m.from_name, m.person_id, m.to_emails, "
        "m.cc_emails, m.words, m.body_text, m.snippet, "
        "(SELECT group_concat(label_id) FROM message_labels ml WHERE ml.message_id=m.id) labels "
        "FROM threads t JOIN messages m ON m.thread_id=t.id LEFT JOIN organizations o ON o.id=t.org_id "
        "WHERE t.mailbox_id=? AND t.excluded IS NULL AND t.latest_ms>=? AND t.latest_ms<? "
        "AND m.direction!='draft' ORDER BY t.id, m.internal_ms", (mailbox_id, since_ms, until_ms)).fetchall()
    threads = defaultdict(list)
    for r in rows:
        threads[r["tid"]].append(dict(r))
    return threads


def analyze(con, mailbox_id, since: dt.date, until: dt.date, now_ms: int, tz="America/New_York", internal_domains=()):
    Z = ZoneInfo(tz)
    since_ms = int(dt.datetime(since.year, since.month, since.day, tzinfo=Z).timestamp() * 1000)
    until_ms = int(dt.datetime(until.year, until.month, until.day, tzinfo=Z).timestamp() * 1000)
    threads = _load(con, mailbox_id, since_ms, until_ms)
    names = label_names(con, mailbox_id)
    handled_id = (con.execute("SELECT handled_label_id FROM mailboxes WHERE id=?", (mailbox_id,)).fetchone() or [None])[0]
    internal = {d.lower() for d in internal_domains}
    is_internal = lambda e: (e or "").rsplit("@", 1)[-1] in internal  # noqa: E731
    people = {r["id"]: dict(r) for r in con.execute(
        "SELECT p.id, p.name, p.key email, p.importance, o.name org, o.kind FROM people p LEFT JOIN organizations o ON o.id=p.org_id")}
    email_to_pid = {r[0]: r[1] for r in con.execute("SELECT email, person_id FROM person_emails")}

    P = defaultdict(lambda: {"in": 0, "out_to": 0, "their_resp": [], "my_resp": [], "asked": 0, "answered": 0,
                             "nudges": [], "started": 0, "threads": set(), "hours": Counter(), "words": [], "last_ms": 0})
    me = {"resp": [], "resp_by_kind": defaultdict(list), "sent": 0, "after_hours": 0, "weekend": 0, "words": [],
          "long": 0, "chasing": []}
    long_threads, overlooked, waiting, overlooked_handled, waiting_handled = [], [], [], [], []
    frag = defaultdict(list)
    is_vip = lambda pid: people.get(pid, {}).get("importance") == "vip"  # noqa: E731

    for tid, msgs in threads.items():
        kind = msgs[0]["kind"] or "unknown"
        first = msgs[0]
        tlabels = set()
        for m in msgs:
            tlabels.update((m["labels"] or "").split(","))
        tlabels.discard("")
        if tlabels & {"TRASH", "SPAM"}:
            continue
        # Gmail labels the messages present when you move a thread; mail that arrives later is not handled.
        # Inbox wins (R216): moved back to the Inbox in Gmail = not handled, even with the label still on
        last = (msgs[-1]["labels"] or "").split(",")
        handled = bool(handled_id and handled_id in last and "INBOX" not in last)
        shown = display_labels(sorted(tlabels), names)
        if first["direction"] == "in" and first["person_id"]:
            P[first["person_id"]]["started"] += 1
        turns = sum(1 for a, b in zip(msgs, msgs[1:]) if a["direction"] != b["direction"])
        if len(msgs) >= LONG_MSGS or turns >= LONG_TURNS:
            long_threads.append({"thread": first["gtid"], "subject": first["subject"], "org": first["org"],
                                 "messages": len(msgs), "turns": turns,
                                 "days": round(_h(msgs[-1]["internal_ms"] - first["internal_ms"]) / 24, 1), "labels": shown,
                                 "last_ms": msgs[-1]["internal_ms"],
                                 "vip": any(is_vip(m["person_id"]) for m in msgs if m["direction"] == "in"),
                                 "hint": "Long back-and-forth. A short call or one summary email may close it faster."})
        if first["org_id"]:
            frag[(first["org_id"], subject_template(first["subject"]))].append(first)

        run_out = 0
        for i, m in enumerate(msgs):
            local = dt.datetime.fromtimestamp(m["internal_ms"] / 1000, Z)
            if m["direction"] == "out":
                me["sent"] += 1
                me["words"].append(m["words"])
                me["long"] += m["words"] > 250
                me["after_hours"] += local.hour < 7 or local.hour >= 21
                me["weekend"] += local.weekday() >= 5
                run_out += 1
                recips = [email_to_pid.get(e) for e in json.loads(m["to_emails"] or "[]")]
                for pid in filter(None, recips):
                    P[pid]["out_to"] += 1
                    P[pid]["asked"] += 1
                    P[pid]["threads"].add(tid)
                    nxt = next((x for x in msgs[i + 1:] if x["direction"] == "in" and x["person_id"] == pid), None)
                    if nxt:
                        P[pid]["answered"] += 1
                        P[pid]["their_resp"].append(_h(nxt["internal_ms"] - m["internal_ms"]))
                # my response to the previous inbound
                prev_in = next((x for x in reversed(msgs[:i]) if x["direction"] == "in"), None)
                prev_out = next((x for x in reversed(msgs[:i]) if x["direction"] == "out"), None)
                if prev_in and (not prev_out or prev_out["internal_ms"] < prev_in["internal_ms"]):
                    hrs = _h(m["internal_ms"] - prev_in["internal_ms"])
                    me["resp"].append(hrs)
                    me["resp_by_kind"][kind].append(hrs)
                    if prev_in["person_id"]:
                        P[prev_in["person_id"]]["my_resp"].append(hrs)
            else:
                pid = m["person_id"]
                if pid:
                    p = P[pid]
                    p["in"] += 1
                    p["threads"].add(tid)
                    p["hours"][local.hour] += 1
                    p["words"].append(m["words"])
                    p["last_ms"] = max(p["last_ms"], m["internal_ms"])
                    if run_out:
                        p["nudges"].append(run_out - 1)
                if run_out >= 3:
                    me["chasing"].append({"thread": first["gtid"], "subject": first["subject"], "follow_ups": run_out - 1})
                run_out = 0
        if run_out >= 3:
            me["chasing"].append({"thread": first["gtid"], "subject": first["subject"], "follow_ups": run_out - 1,
                                  "still_waiting": True})

        # ---------- waiting on them: my last email asked something and nobody answered ----------
        last = msgs[-1]
        if last["direction"] == "out" and kind not in ("internal",):
            age_d = (now_ms - last["internal_ms"]) / 86_400_000
            text = (last["body_text"] or last["snippet"] or "")
            if REQUEST.search(text) and age_d >= 3:
                to = json.loads(last["to_emails"] or "[]")
                (waiting_handled if handled else waiting).append({
                    "thread": first["gtid"], "subject": first["subject"], "org": first["org"],
                    "to": ", ".join(people[email_to_pid[e]]["name"] for e in to if e in email_to_pid) or ", ".join(to),
                    "to_email": to[0] if to else None, "vip": any(is_vip(email_to_pid.get(e)) for e in to), "waiting_days": round(age_d),
                    "my_emails_in_a_row": run_out if run_out else 1, "ask": clean_ask(text), "labels": shown,
                    "handled": handled, "last_ms": last["internal_ms"]})

        # ---------- overlooked: last real message is an external request nobody on our side answered ----------
        last = msgs[-1]
        if last["direction"] == "in" and not is_internal(last["from_email"]) and kind not in ("internal", "newsletter"):
            tail = []
            for x in reversed(msgs):
                if x["direction"] == "out" or is_internal(x["from_email"]):
                    break
                tail.append(x)
            text = " ".join((x["body_text"] or x["snippet"] or "") for x in tail) + " " + (first["subject"] or "")
            age_d = (now_ms - last["internal_ms"]) / 86_400_000
            wrote = any(x["direction"] == "out" for x in msgs)
            if REQUEST.search(text) and age_d >= 2 and not (not wrote and NEWSLETTER.search(text)):
                labels = tlabels
                concern = sorted({m.group(0).lower() for m in CONCERN.finditer(text)})
                vip = people.get(last["person_id"], {}).get("importance") == "vip"
                score = (2 if vip else 1) * KIND_WEIGHT.get(kind, 1) * (1 + 0.5 * len(concern)) * (1 + 0.5 * (len(tail) - 1)) * min(age_d, 60) ** 0.5
                (overlooked_handled if handled else overlooked).append({
                    "thread": first["gtid"], "subject": first["subject"], "org": first["org"], "kind": kind,
                    "from": last["from_name"], "from_email": last["from_email"], "vip": vip, "waiting_days": round(age_d),
                    "pings": len(tail), "signals": concern, "in_inbox": "INBOX" in labels, "handled": handled,
                    "labels": shown, "last_ms": last["internal_ms"],
                    "state": ("Moved to Handled, no reply" if handled else
                              "In Inbox, no reply" if "INBOX" in labels else "Archived, no reply"),
                    "ask": clean_ask(tail[-1]["body_text"] or tail[-1]["snippet"] or ""), "score": round(score, 1)})

    fragmented = []
    for (org_id, tmpl), firsts in frag.items():
        firsts.sort(key=lambda x: x["internal_ms"])
        if len(firsts) >= 3 and _h(firsts[-1]["internal_ms"] - firsts[0]["internal_ms"]) / 24 <= 60:
            fragmented.append({"org": firsts[0]["org"], "subject": firsts[0]["subject"], "threads": len(firsts),
                               "ids": [x["gtid"] for x in firsts],
                               "hint": "Same topic split across several threads. Reply in one thread and link the rest."})

    people_out = []
    for pid, p in P.items():
        if p["in"] + p["out_to"] < 3 or pid not in people:
            continue
        info = people[pid]
        their = _median(p["their_resp"])
        mine = _median(p["my_resp"])
        nudge = round(statistics.mean(p["nudges"]), 1) if p["nudges"] else 0
        best = [h for h, _ in p["hours"].most_common(2)]
        tips = []
        if their is not None and their <= 4:
            tips.append("Answers within hours. Email is enough.")
        elif their is not None and their >= 48:
            tips.append(f"Slow to answer (median {round(their / 24, 1)} days). Ask early, give a clear date.")
        if nudge >= 1:
            tips.append(f"Usually needs {nudge:g} follow-up(s). Set a follow-up task when you write.")
        if p["asked"] and p["answered"] / p["asked"] < 0.5:
            tips.append("Answers under half of your emails. Try a call or a different contact.")
        if best:
            tips.append(f"Most active around {', '.join(f'{h:02d}:00' for h in sorted(best))} ET.")
        if mine is not None and mine >= 48:
            tips.append(f"You take {round(mine / 24, 1)} days to answer them.")
        people_out.append({"id": pid, "name": info["name"], "email": info["email"], "org": info["org"], "kind": info["kind"],
                           "from_them": p["in"], "to_them": p["out_to"], "threads": len(p["threads"]),
                           "their_median_reply_h": their, "my_median_reply_h": mine,
                           "answer_rate": round(p["answered"] / p["asked"], 2) if p["asked"] else None,
                           "avg_follow_ups": nudge, "they_start_pct": round(100 * p["started"] / max(1, len(p["threads"]))),
                           "last_ms": p["last_ms"], "tips": tips})
    people_out.sort(key=lambda x: -(x["from_them"] + x["to_them"]))

    sent = max(1, me["sent"])
    resp = me["resp"]
    my_tips = []
    if resp and _median(resp) > 24:
        my_tips.append(f"Median reply time is {round(_median(resp) / 24, 1)} days. Aim for same-day on customer mail.")
    if me["after_hours"] / sent > 0.15:
        my_tips.append(f"{round(100 * me['after_hours'] / sent)}% of your emails go out before 7:00 or after 21:00. "
                       "Schedule send for the recipient's morning.")
    if me["weekend"] / sent > 0.1:
        my_tips.append(f"{round(100 * me['weekend'] / sent)}% are sent on weekends.")
    if me["long"] / sent > 0.1:
        my_tips.append(f"{me['long']} emails over 250 words. Lead with the ask in the first two lines.")
    if me["chasing"]:
        my_tips.append(f"{len(me['chasing'])} threads where you sent 3+ emails in a row. Switch to a call after the second.")
    if overlooked:
        my_tips.append(f"{len(overlooked)} requests from outside are still unanswered. See Overlooked.")
    mine_out = {
        "sent": me["sent"], "median_reply_h": _median(resp),
        "same_day_pct": round(100 * sum(1 for r in resp if r <= 24) / len(resp)) if resp else None,
        "median_reply_h_by_kind": {k: _median(v) for k, v in me["resp_by_kind"].items()},
        "after_hours_pct": round(100 * me["after_hours"] / sent), "weekend_pct": round(100 * me["weekend"] / sent),
        "avg_words": round(statistics.mean(me["words"])) if me["words"] else 0, "long_emails": me["long"],
        "chasing": me["chasing"][:20], "tips": my_tips}

    overlooked.sort(key=lambda x: -x["score"])
    overlooked_handled.sort(key=lambda x: -x["last_ms"])
    long_threads.sort(key=lambda x: -x["messages"])
    return {"window": [since.isoformat(), until.isoformat()], "threads_analyzed": len(threads),
            "overlooked": overlooked, "waiting_on_them": sorted(waiting, key=lambda x: -x["waiting_days"]),
            "overlooked_handled": overlooked_handled, "waiting_handled": sorted(waiting_handled, key=lambda x: -x["last_ms"]),
            "long_threads": long_threads, "fragmented": fragmented,
            "people": people_out, "me": mine_out}
