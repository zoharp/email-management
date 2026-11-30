"""People dashboard: charts, scorecards and reports, cached at two levels.

1. Counts per conversation (stat_rows / stat_hours). `refresh_counts` recounts only conversations that are new,
   changed (Gmail revision), turned junk / not junk, or were removed — the rest stay as they are.
2. The finished dashboard per period (stat_cache). Served from cache until the user presses Refresh; then it is
   rebuilt only if mail was recounted or people / companies were edited since (signature check).

Kept (non-junk) conversations only. Mail I send counts for every person on To / Cc. Words = words in the message.
"""
import csv
import datetime as dt
import io
import json
import math
from collections import defaultdict
from zoneinfo import ZoneInfo

from .crm import bump, effective_category, is_internal, rev
from .db import Tx

PERIODS = {"3m": "Last 3 months", "12m": "Last 12 months", "ytd": "This year", "all": "All time"}
CHUNK = 400


# ---------------- level 1: counts per conversation ----------------
def pending(con, mailbox_id) -> int:
    """Conversations whose counts are out of date (cheap: one indexed join)."""
    changed = con.execute(
        "SELECT COUNT(*) FROM threads t LEFT JOIN stat_threads s ON s.thread_id=t.id WHERE t.mailbox_id=? AND "
        "(s.thread_id IS NULL OR s.revision IS NOT t.revision OR s.kept != (t.excluded IS NULL))", (mailbox_id,)).fetchone()[0]
    gone = con.execute("SELECT COUNT(*) FROM stat_threads s LEFT JOIN threads t ON t.id=s.thread_id "
                       "WHERE s.mailbox_id=? AND t.id IS NULL", (mailbox_id,)).fetchone()[0]
    return changed + gone


def refresh_counts(con, mailbox_id, user_id, tz) -> dict:
    Z = ZoneInfo(tz)
    changed = con.execute(
        "SELECT t.id, t.revision, t.excluded IS NULL kept FROM threads t LEFT JOIN stat_threads s ON s.thread_id=t.id "
        "WHERE t.mailbox_id=? AND (s.thread_id IS NULL OR s.revision IS NOT t.revision OR s.kept != (t.excluded IS NULL))",
        (mailbox_id,)).fetchall()
    gone = [r[0] for r in con.execute("SELECT s.thread_id FROM stat_threads s LEFT JOIN threads t ON t.id=s.thread_id "
                                      "WHERE s.mailbox_id=? AND t.id IS NULL", (mailbox_id,))]
    first = not con.execute("SELECT 1 FROM stat_threads WHERE mailbox_id=? LIMIT 1", (mailbox_id,)).fetchone()
    if not changed and not gone:
        return {"recounted": 0, "removed": 0, "first": False}
    email_pid = {r[0]: r[1] for r in con.execute(
        "SELECT pe.email, pe.person_id FROM person_emails pe JOIN people p ON p.id=pe.person_id WHERE p.user_id=?", (user_id,))}
    with Tx(con):
        for tid in gone + [r[0] for r in changed]:
            con.execute("DELETE FROM stat_rows WHERE thread_id=?", (tid,))
            con.execute("DELETE FROM stat_hours WHERE thread_id=?", (tid,))
        for tid in gone:
            con.execute("DELETE FROM stat_threads WHERE thread_id=?", (tid,))
        kept = [r[0] for r in changed if r[2]]
        for i in range(0, len(kept), CHUNK):
            ids = kept[i:i + CHUNK]
            rows, hours = defaultdict(lambda: [0, 0, 0, 0, None, None]), defaultdict(lambda: [0, 0, 0, 0])
            for m in con.execute(f"SELECT thread_id, internal_ms, direction, person_id, to_emails, cc_emails, words FROM messages "
                                 f"WHERE thread_id IN ({','.join('?' * len(ids))}) AND direction!='draft'", ids):
                local = dt.datetime.fromtimestamp(m["internal_ms"] / 1000, Z)
                month, out, w = local.strftime("%Y-%m"), m["direction"] == "out", m["words"] or 0
                h = hours[(m["thread_id"], month, local.weekday(), local.hour)]
                h[1 if out else 0] += 1
                h[3 if out else 2] += w
                if out:
                    pids = {email_pid.get(e) for e in json.loads(m["to_emails"] or "[]") + json.loads(m["cc_emails"] or "[]")}
                else:
                    pids = {m["person_id"]}
                for pid in pids - {None}:
                    r = rows[(m["thread_id"], pid, month)]
                    r[1 if out else 0] += 1
                    r[3 if out else 2] += w
                    r[4] = m["internal_ms"] if r[4] is None else min(r[4], m["internal_ms"])
                    r[5] = m["internal_ms"] if r[5] is None else max(r[5], m["internal_ms"])
            con.executemany("INSERT INTO stat_rows VALUES (?,?,?,?,?,?,?,?,?,?)",
                            [(mailbox_id, t, p, mo, *v) for (t, p, mo), v in rows.items()])
            con.executemany("INSERT INTO stat_hours VALUES (?,?,?,?,?,?,?,?,?)",
                            [(mailbox_id, t, mo, d, hr, *v) for (t, mo, d, hr), v in hours.items()])
        con.executemany("INSERT INTO stat_threads VALUES (?,?,?,?) ON CONFLICT(thread_id) DO UPDATE SET "
                        "revision=excluded.revision, kept=excluded.kept", [(r[0], mailbox_id, r[1], r[2]) for r in changed])
        bump(con, user_id, "stats_rev")
    return {"recounted": len(changed), "removed": len(gone), "first": first}


# ---------------- level 2: the dashboard ----------------
def month_range(period: str, today: dt.date):
    cur = today.strftime("%Y-%m")
    if period == "all":
        return "0000-00", cur
    if period == "ytd":
        return f"{today.year}-01", cur
    if period.isdigit() and len(period) == 4:                     # a calendar year, e.g. 2025
        return f"{period}-01", f"{period}-12"
    n = {"3m": 3, "12m": 12}.get(period)
    if not n:
        raise ValueError("period must be 3m, 12m, ytd, all or a year")
    y, m = today.year, today.month - (n - 1)
    while m < 1:
        m, y = m + 12, y - 1
    return f"{y}-{m:02d}", cur


def _months_back(today, n):
    y, m = today.year, today.month - n
    while m < 1:
        m, y = m + 12, y - 1
    return f"{y}-{m:02d}"


def score(days_since, msgs, mi, mo) -> int:
    """Relationship score 0-100: recency 40 (fades over 90 days) + volume 30 (log, 50+ messages = full) +
    two-way balance 30 (both sides write about as much)."""
    rec = 40 * max(0.0, 1 - days_since / 90) if days_since is not None else 0
    vol = 30 * min(1.0, math.log1p(msgs) / math.log1p(50))
    bal = 30 * (1 - abs(mo - mi) / (mo + mi)) if mo + mi else 0
    return round(rec + vol + bal)


def health(s):
    return "strong" if s >= 70 else "steady" if s >= 40 else "weak"


def build(con, mailbox_id, user_id, period, today: dt.date, now_ms: int, internal_domains) -> dict:
    lo, hi = month_range(period, today)
    P = {r["id"]: dict(r) for r in con.execute(
        "SELECT p.id, p.name, p.key email, p.importance, p.category, p.role, p.org_id, o.name org, o.kind "
        "FROM people p LEFT JOIN organizations o ON o.id=p.org_id WHERE p.user_id=?", (user_id,))}
    for p in P.values():
        p["internal"] = is_internal(p["email"], p["kind"], internal_domains)
        p["cat"] = effective_category(p["category"], p["kind"], p["internal"])
        p["vip"] = p["importance"] == "vip"

    per = {r[0]: {"mi": r[1], "mo": r[2], "wi": r[3], "wo": r[4], "threads": r[5], "first_ms": r[6], "last_ms": r[7]}
           for r in con.execute("SELECT person_id, SUM(msgs_in), SUM(msgs_out), SUM(words_in), SUM(words_out), "
                                "COUNT(DISTINCT thread_id), MIN(first_ms), MAX(last_ms) FROM stat_rows "
                                "WHERE mailbox_id=? AND month BETWEEN ? AND ? GROUP BY person_id", (mailbox_id, lo, hi)) if r[0] in P}
    ever = {r[0]: (r[1], r[2], r[3]) for r in con.execute(
        "SELECT person_id, MAX(last_ms), MIN(first_ms), SUM(msgs_in+msgs_out) FROM stat_rows WHERE mailbox_id=? GROUP BY person_id",
        (mailbox_id,))}
    # trend: last 3 months vs the 3 before (always relative to today, whatever the period)
    m3, m6 = _months_back(today, 2), _months_back(today, 5)
    trend = defaultdict(lambda: [0, 0])
    for pid, month, n in con.execute("SELECT person_id, month, SUM(msgs_in+msgs_out) FROM stat_rows WHERE mailbox_id=? AND month>=? "
                                     "GROUP BY person_id, month", (mailbox_id, m6)):
        trend[pid][0 if month >= m3 else 1] += n

    cards = []
    for pid, s in per.items():
        p, msgs = P[pid], s["mi"] + s["mo"]
        last = ever.get(pid, (s["last_ms"],))[0]
        days = round((now_ms - last) / 86_400_000) if last else None
        sc = score(days, msgs, s["mi"], s["mo"])
        recent, before = trend[pid]
        cards.append({"id": pid, "name": p["name"], "email": p["email"], "org": p["org"], "org_id": p["org_id"], "kind": p["kind"],
                      "category": p["cat"], "vip": p["vip"], "internal": p["internal"], "role": p["role"],
                      "msgs": msgs, "msgs_in": s["mi"], "msgs_out": s["mo"], "words_in": s["wi"], "words_out": s["wo"],
                      "avg_in": round(s["wi"] / s["mi"]) if s["mi"] else 0, "avg_out": round(s["wo"] / s["mo"]) if s["mo"] else 0,
                      "threads": s["threads"], "first_ms": ever.get(pid, (0, s["first_ms"]))[1], "last_ms": last, "days_since": days,
                      "recent_3m": recent, "prev_3m": before, "score": sc, "health": health(sc)})
    cards.sort(key=lambda c: (-c["msgs"], c["name"].lower()))

    # each message once: totals, average length, monthly, weekday x hour
    tot = con.execute("SELECT COALESCE(SUM(msgs_in),0), COALESCE(SUM(msgs_out),0), COALESCE(SUM(words_in),0), COALESCE(SUM(words_out),0), "
                      "COUNT(DISTINCT thread_id) FROM stat_hours WHERE mailbox_id=? AND month BETWEEN ? AND ?", (mailbox_id, lo, hi)).fetchone()
    mi, mo, wi, wo, nthreads = tot
    monthly = [{"month": r[0], "in": r[1], "out": r[2], "words_in": r[3], "words_out": r[4]} for r in con.execute(
        "SELECT month, SUM(msgs_in), SUM(msgs_out), SUM(words_in), SUM(words_out) FROM stat_hours WHERE mailbox_id=? AND month BETWEEN ? AND ? "
        "GROUP BY month ORDER BY month", (mailbox_id, lo, hi))]
    heat = [[0] * 24 for _ in range(7)]
    for d, h, n in con.execute("SELECT dow, hour, SUM(msgs_in+msgs_out) FROM stat_hours WHERE mailbox_id=? AND month BETWEEN ? AND ? "
                               "GROUP BY dow, hour", (mailbox_id, lo, hi)):
        heat[d][h] = n

    def group(key_fn, order=None):
        g = defaultdict(lambda: {"people": 0, "msgs": 0, "msgs_in": 0, "msgs_out": 0, "words": 0})
        for c in cards:
            x = g[key_fn(c)]
            x["people"] += 1
            x["msgs"] += c["msgs"]
            x["msgs_in"] += c["msgs_in"]
            x["msgs_out"] += c["msgs_out"]
            x["words"] += c["words_in"] + c["words_out"]
        out = [{"key": k, **v, "avg_words": round(v["words"] / v["msgs"]) if v["msgs"] else 0} for k, v in g.items()]
        out.sort(key=(lambda x: order.index(x["key"]) if x["key"] in order else 99) if order else (lambda x: -x["msgs"]))
        return out

    orgs = defaultdict(lambda: {"msgs": 0, "msgs_in": 0, "msgs_out": 0, "words": 0, "people": 0, "vips": 0, "last_ms": 0, "score": 0})
    for c in cards:
        if c["internal"]:
            continue
        o = orgs[(c["org_id"], c["org"] or "No company (personal addresses)", c["kind"])]
        o["msgs"] += c["msgs"]
        o["msgs_in"] += c["msgs_in"]
        o["msgs_out"] += c["msgs_out"]
        o["words"] += c["words_in"] + c["words_out"]
        o["people"] += 1
        o["vips"] += c["vip"]
        o["last_ms"] = max(o["last_ms"], c["last_ms"] or 0)
        o["score"] = max(o["score"], c["score"])
    org_cards = sorted(({"id": k[0], "name": k[1], "kind": k[2] or "", **v, "health": health(v["score"])} for k, v in orgs.items()),
                       key=lambda o: -o["msgs"])

    ext = [c for c in cards if not c["internal"]]
    reports = {
        # VIPs and regular contacts who went quiet: no mail for 30+ days, 5+ messages before
        "going_cold": sorted([c for c in cards if (c["vip"] or c["msgs"] >= 10) and (c["days_since"] or 0) >= 30
                              and (ever.get(c["id"], (0, 0, 0))[2] or 0) >= 5], key=lambda c: (not c["vip"], -c["msgs"]))[:15],
        # they write, I hardly answer
        "one_sided": sorted([c for c in ext if c["msgs_in"] >= 5 and c["msgs_out"] <= c["msgs_in"] * 0.2],
                            key=lambda c: -c["msgs_in"])[:15],
        # busiest external people not marked VIP
        "suggest_vip": [c for c in ext if not c["vip"] and c["msgs"] >= 10][:10],
        # 3 months up 50%+ on the 3 before
        "rising": sorted([c for c in cards if c["recent_3m"] >= 6 and c["recent_3m"] >= 1.5 * max(1, c["prev_3m"])],
                         key=lambda c: -(c["recent_3m"] - c["prev_3m"]))[:10],
        # companies with lots of mail and no type yet
        "unsorted_orgs": [o for o in org_cards if o["id"] and o["kind"] in ("unknown", "") and o["msgs"] >= 5][:10],
    }
    internal_msgs = sum(c["msgs"] for c in cards if c["internal"])
    all_person_msgs = sum(c["msgs"] for c in cards) or 1
    return {
        "period": period, "period_label": PERIODS.get(period, period), "range": {"from": lo, "to": hi},
        "kpis": {"people": len(cards), "external_people": len(ext), "vips": sum(c["vip"] for c in cards),
                 "orgs": sum(1 for o in org_cards if o["id"]), "messages": mi + mo, "msgs_in": mi, "msgs_out": mo,
                 "words": wi + wo, "words_in": wi, "words_out": wo, "threads": nthreads,
                 "avg_words": round((wi + wo) / (mi + mo)) if mi + mo else 0,
                 "avg_in": round(wi / mi) if mi else 0, "avg_out": round(wo / mo) if mo else 0,
                 "internal_pct": round(100 * internal_msgs / all_person_msgs),
                 "strong": sum(c["health"] == "strong" for c in ext), "weak": sum(c["health"] == "weak" for c in ext)},
        "monthly": monthly, "heat": heat,
        "by_org": org_cards[:12], "top_people": [c for c in cards if not c["internal"]][:12],
        "groups": {"vip": group(lambda c: "VIP" if c["vip"] else "Not VIP", ["VIP", "Not VIP"]),
                   "scope": group(lambda c: "Internal" if c["internal"] else "External", ["Internal", "External"]),
                   "category": group(lambda c: c["category"])},
        "scorecards": cards[:400], "org_scorecards": org_cards[:150], "reports": reports,
    }


def get(con, mailbox_id, user_id, period, today, now_ms, tz, internal_domains, refresh=False) -> dict:
    """Cached dashboard. refresh=False: serve the cache as is (and say if it is out of date).
    refresh=True: recount only what changed, rebuild only if something did."""
    key = f"people:{period}"
    month_range(period, today)                        # validates the period
    row = con.execute("SELECT * FROM stat_cache WHERE user_id=? AND key=?", (user_id, key)).fetchone()
    if row and not refresh:
        out = json.loads(row["payload"])
        sig_stats, sig_crm, sig_day = row["sig"].split("|")
        out["cache"] = {"from_cache": True, "computed_at": row["computed_at"], "pending": pending(con, mailbox_id),
                        "edits_since": int(sig_crm) != rev(con, user_id), "day_changed": sig_day != today.isoformat(),
                        "result": "cached"}
        out["cache"]["stale"] = bool(out["cache"]["pending"] or out["cache"]["edits_since"] or out["cache"]["day_changed"])
        return out
    counts = refresh_counts(con, mailbox_id, user_id, tz)
    sig = f"{rev(con, user_id, 'stats_rev')}|{rev(con, user_id)}|{today.isoformat()}"
    if row and row["sig"] == sig:
        out = json.loads(row["payload"])
        out["cache"] = {"from_cache": True, "computed_at": row["computed_at"], "pending": 0, "edits_since": False,
                        "day_changed": False, "stale": False, "result": "up_to_date", **counts}
        return out
    out = build(con, mailbox_id, user_id, period, today, now_ms, internal_domains)
    now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    con.execute("INSERT INTO stat_cache(user_id,key,sig,computed_at,payload) VALUES (?,?,?,?,?) ON CONFLICT(user_id,key) DO UPDATE "
                "SET sig=excluded.sig, computed_at=excluded.computed_at, payload=excluded.payload", (user_id, key, sig, now, json.dumps(out)))
    out["cache"] = {"from_cache": False, "computed_at": now, "pending": 0, "edits_since": False, "day_changed": False, "stale": False,
                    "result": "recounted" if counts["recounted"] or counts["removed"] else "rebuilt", **counts}
    return out


def person_stats(con, mailbox_id, pid, tz) -> dict:
    """One person, all time: monthly mail both ways, totals and their conversations (newest first)."""
    monthly = [{"month": r[0], "in": r[1], "out": r[2], "words_in": r[3], "words_out": r[4]} for r in con.execute(
        "SELECT month, SUM(msgs_in), SUM(msgs_out), SUM(words_in), SUM(words_out) FROM stat_rows WHERE mailbox_id=? AND person_id=? "
        "GROUP BY month ORDER BY month", (mailbox_id, pid))]
    mi, mo = sum(m["in"] for m in monthly), sum(m["out"] for m in monthly)
    wi, wo = sum(m["words_in"] for m in monthly), sum(m["words_out"] for m in monthly)
    ths = [dict(r) for r in con.execute(
        "SELECT t.gmail_thread_id, t.subject, t.latest_ms, t.message_count FROM threads t WHERE t.id IN "
        "(SELECT DISTINCT thread_id FROM stat_rows WHERE person_id=? AND mailbox_id=?) ORDER BY t.latest_ms DESC LIMIT 40", (pid, mailbox_id))]
    span = con.execute("SELECT MIN(first_ms), MAX(last_ms), COUNT(DISTINCT thread_id) FROM stat_rows WHERE person_id=? AND mailbox_id=?",
                       (pid, mailbox_id)).fetchone()
    return {"monthly": monthly, "msgs_in": mi, "msgs_out": mo, "words_in": wi, "words_out": wo,
            "avg_in": round(wi / mi) if mi else 0, "avg_out": round(wo / mo) if mo else 0,
            "first_ms": span[0], "last_ms": span[1], "threads": span[2], "conversations": ths}


def to_csv(payload: dict) -> str:
    cols = ["name", "email", "org", "category", "vip", "internal", "role", "score", "health", "msgs", "msgs_in", "msgs_out",
            "words_in", "words_out", "avg_in", "avg_out", "threads", "days_since", "recent_3m", "prev_3m"]
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(cols)
    for c in payload["scorecards"]:
        w.writerow([_cell(c.get(k)) for k in cols])
    return buf.getvalue()


def _cell(v):
    """Names come from email headers: never let a spreadsheet run them as a formula."""
    if isinstance(v, str) and v[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + v
    return v
