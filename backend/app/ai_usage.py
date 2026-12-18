"""Claude usage and cost (D49). Every Claude call the app makes records one row via `record()`.

- Cost is worked out when the call returns and kept on the row (prices change; old rows don't).
- `record()` never raises: bookkeeping must not break a summary, brief or draft.
- `summary()` feeds the side-menu tile and the Usage screen (charts + call list).
- Credit: the user may type the credit they put on their Anthropic account; "left" = credit − spend since then.
  The Anthropic API does not tell an app its balance, so this is the app's own count.
Only token counts, the model, the feature and a short label are stored — never email text.
"""
from __future__ import annotations

import datetime as dt
import logging

log = logging.getLogger(__name__)

# USD per 1M tokens (Anthropic first-party prices, 2026-11). Cache write (5 min) = 1.25 × input.
PRICES = {
    "claude-opus-5-5":   {"input": 4.00, "output": 20.00, "cache_read": 0.20},
    "claude-opus-5":     {"input": 5.00, "output": 25.00, "cache_read": 0.50},
    "claude-opus-4-8":   {"input": 5.00, "output": 25.00, "cache_read": 0.50},
    "claude-sonnet-5-5": {"input": 2.00, "output": 10.00, "cache_read": 0.10},
    "claude-sonnet-5":   {"input": 2.00, "output": 10.00, "cache_read": 0.20},
    "claude-haiku-5-5":  {"input": 0.10, "output": 0.50,  "cache_read": 0.01},
    "claude-fable-5-2":  {"input": 8.00, "output": 40.00, "cache_read": 0.20},
}
CACHE_WRITE_MULT = 1.25
WEB_SEARCH_USD = 10.00 / 1000          # $10 per 1,000 searches


def price_for(model: str) -> dict:
    """Exact id first, then by family; unknown models are priced at the most expensive family seen (never under-count)."""
    if model in PRICES:
        return PRICES[model]
    m = (model or "").lower()
    for fam, key in (("fable", "claude-fable-5-2"), ("mythos", "claude-fable-5-2"), ("opus", "claude-opus-5"),
                     ("sonnet", "claude-sonnet-5"), ("haiku", "claude-haiku-5-5")):
        if fam in m:
            return PRICES[key]
    return PRICES["claude-fable-5-2"]

# Plain names for the Usage screen. A source missing here still records; it shows its key.
SOURCES = {
    "summaries": "Review card summaries",
    "brief": "Conversation briefs",
    "customer_brief": "Customer summaries",
    "person_brief": "Person summaries",
    "deal_brief": "Prospect deal summaries",
    "topic_brief": "Topic briefs",
    "wizard": "AI wizard",
    "topic_facts": "Key facts from an analysis",
    "source_describe": "Data source descriptions",
    "draft": "Reply drafts",
    "coach": "Writing guide suggestions",
    "knowledge": "Knowledge pages",
    "reply_style": "How I reply (learn my style)",
    "orgsort": "Sort companies",
    "profile": "People profiles (web)",
    "assistant": "My assistant",
    "search": "Search questions",
}


def extract(resp) -> dict:
    """Token counters off a Messages response, defensively (test stubs have no usage)."""
    u = getattr(resp, "usage", None)

    def g(obj, name):
        try:
            return int(getattr(obj, name, 0) or 0) if obj is not None else 0
        except (TypeError, ValueError):
            return 0

    stu = getattr(u, "server_tool_use", None) if u is not None else None
    return {"input_tokens": g(u, "input_tokens"), "output_tokens": g(u, "output_tokens"),
            "cache_read": g(u, "cache_read_input_tokens"), "cache_write": g(u, "cache_creation_input_tokens"),
            "web_searches": g(stu, "web_search_requests")}


def cost_usd(model: str, u: dict) -> float:
    p = price_for(model)
    return (u.get("input_tokens", 0) * p["input"] + u.get("output_tokens", 0) * p["output"]
            + u.get("cache_read", 0) * p["cache_read"] + u.get("cache_write", 0) * p["input"] * CACHE_WRITE_MULT) / 1e6 \
        + u.get("web_searches", 0) * WEB_SEARCH_USD


def record(con, user_id, source: str, resp, detail: str = "") -> None:
    """One row per Claude call. Never raises."""
    try:
        u = extract(resp)
        if not any(u.values()):
            return                                    # no real call (stub, or the request never returned)
        model = getattr(resp, "model", "")
        model = model if isinstance(model, str) else ""
        con.execute("INSERT INTO ai_usage(user_id,source,detail,model,input_tokens,output_tokens,cache_read,cache_write,"
                    "web_searches,cost_usd) VALUES (?,?,?,?,?,?,?,?,?,?)",
                    (user_id, source, (detail or "")[:120], model or "unknown", u["input_tokens"], u["output_tokens"],
                     u["cache_read"], u["cache_write"], u["web_searches"], round(cost_usd(model, u), 6)))
    except Exception:  # noqa: BLE001
        log.warning("ai_usage: could not record a %s call", source, exc_info=True)


# ---------------- credit ----------------
def credit(con, user_id) -> dict | None:
    rows = {r["key"]: r["value"] for r in con.execute(
        "SELECT key, value FROM settings WHERE user_id=? AND key LIKE 'ai_credit_%'", (user_id,))}
    if "ai_credit_usd" not in rows:
        return None
    amount = float(rows["ai_credit_usd"])
    since = rows.get("ai_credit_since") or "1970-01-01T00:00:00Z"
    after = int(rows.get("ai_credit_after_id") or 0)          # calls after the credit was typed (not the clock: same second)
    spent = con.execute("SELECT COALESCE(SUM(cost_usd),0) FROM ai_usage WHERE user_id IS ? AND id > ?",
                        (user_id, after)).fetchone()[0]
    return {"amount": amount, "since": since, "spent": round(spent, 4), "left": round(amount - spent, 4)}


def set_credit(con, user_id, amount) -> dict | None:
    """amount None = clear. Setting a credit starts its count now (top up = type the new balance)."""
    if amount is None:
        con.execute("DELETE FROM settings WHERE user_id=? AND key LIKE 'ai_credit_%'", (user_id,))
        return None
    amount = float(amount)
    if amount < 0:
        raise ValueError("The credit cannot be negative.")
    now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    last = con.execute("SELECT COALESCE(MAX(id),0) FROM ai_usage").fetchone()[0]
    for k, v in (("ai_credit_usd", str(amount)), ("ai_credit_since", now), ("ai_credit_after_id", str(last))):
        con.execute("INSERT INTO settings(user_id,key,value) VALUES (?,?,?) "
                    "ON CONFLICT(user_id,key) DO UPDATE SET value=excluded.value", (user_id, k, v))
    return credit(con, user_id)


# ---------------- daily limit for automatic calls (D85) ----------------
# Calls the app makes by itself (card summaries, briefs on open, My assistant) stop for the day once today's spend
# reaches the limit. What the user clicks (Summarize, Write the draft, Ask Claude, topic briefs) still runs.
DAILY_LIMIT = 1.00


def daily_limit(con, user_id) -> float:
    r = con.execute("SELECT value FROM settings WHERE user_id IS ? AND key='ai_daily_limit_usd'", (user_id,)).fetchone()
    try:
        return max(0.0, float(r[0])) if r else DAILY_LIMIT
    except ValueError:
        return DAILY_LIMIT


def set_daily_limit(con, user_id, amount) -> float:
    """amount None = back to the default."""
    if amount is None:
        con.execute("DELETE FROM settings WHERE user_id=? AND key='ai_daily_limit_usd'", (user_id,))
        return DAILY_LIMIT
    amount = float(amount)
    if amount < 0:
        raise ValueError("The limit cannot be negative.")
    con.execute("INSERT INTO settings(user_id,key,value) VALUES (?,'ai_daily_limit_usd',?) "
                "ON CONFLICT(user_id,key) DO UPDATE SET value=excluded.value", (user_id, str(amount)))
    return amount


def spent_today(con, user_id, today: dt.date | None = None) -> float:
    day = (today or dt.date.today()).isoformat()
    return con.execute(f"SELECT COALESCE(SUM(cost_usd),0) FROM ai_usage WHERE user_id IS ? AND {DAY} >= ?", (user_id, day)).fetchone()[0]


def auto_ok(con, user_id, today: dt.date | None = None) -> bool:
    """May the app call Claude by itself now? False once today's spend (every feature) reaches the daily limit."""
    return spent_today(con, user_id, today) < daily_limit(con, user_id)


# ---------------- read-outs ----------------
# Calls are stored in UTC; screens count days on this computer's clock, like main.today() (D60).
DAY = "date(at,'localtime')"


def _sum(con, where, args):
    r = con.execute(f"SELECT COUNT(*) calls, COALESCE(SUM(cost_usd),0) cost, COALESCE(SUM(input_tokens+cache_read+cache_write),0) tin, "
                    f"COALESCE(SUM(output_tokens),0) tout FROM ai_usage WHERE {where}", args).fetchone()
    return {"calls": r["calls"], "cost": round(r["cost"], 4), "tokens_in": r["tin"], "tokens_out": r["tout"]}


def tile(con, user_id, today: dt.date) -> dict:
    """The side-menu tile: all-time total, this month, today, credit left."""
    u = "user_id IS ?"
    return {"total": _sum(con, u, (user_id,)), "month": _sum(con, f"{u} AND {DAY} >= ?", (user_id, today.replace(day=1).isoformat())),
            "today": _sum(con, f"{u} AND {DAY} >= ?", (user_id, today.isoformat())), "credit": credit(con, user_id),
            "daily_limit": daily_limit(con, user_id)}


def summary(con, user_id, today: dt.date, days: int | None = 30, source: str | None = None) -> dict:
    """The Usage screen. days None = everything. Days are local days (D60)."""
    since = (today - dt.timedelta(days=days - 1)).isoformat() if days else "1970-01-01"
    where, args = f"user_id IS ? AND {DAY} >= ?", [user_id, since]
    groups = []
    for col in ("source", "model"):
        rows = con.execute(f"SELECT {col} k, COUNT(*) calls, SUM(cost_usd) cost, SUM(input_tokens) tin, SUM(output_tokens) tout, "
                           f"SUM(cache_read) cr, SUM(cache_write) cw, SUM(web_searches) ws FROM ai_usage WHERE {where} "
                           f"GROUP BY {col} ORDER BY cost DESC", args).fetchall()
        groups.append([{"key": r["k"], "label": SOURCES.get(r["k"], r["k"]) if col == "source" else r["k"], "calls": r["calls"],
                        "cost": round(r["cost"], 4), "avg": round(r["cost"] / r["calls"], 4) if r["calls"] else 0,
                        "input_tokens": r["tin"], "output_tokens": r["tout"], "cache_read": r["cr"], "cache_write": r["cw"],
                        "web_searches": r["ws"]} for r in rows])
    by_source, by_model = groups
    # per day, split by feature (stacked bars)
    first = con.execute(f"SELECT MIN({DAY}) FROM ai_usage WHERE {where}", args).fetchone()[0]
    start = dt.date.fromisoformat(since) if days else (dt.date.fromisoformat(first) if first else today)
    cells = {}
    for r in con.execute(f"SELECT {DAY} d, source, SUM(cost_usd) c, COUNT(*) n FROM ai_usage WHERE {where} "
                         f"GROUP BY d, source", args):
        cells.setdefault(r["d"], {})[r["source"]] = (round(r["c"], 4), r["n"])
    by_day, d = [], start
    while d <= today:
        k = d.isoformat(); c = cells.get(k, {})
        by_day.append({"day": k, "cost": round(sum(v[0] for v in c.values()), 4), "calls": sum(v[1] for v in c.values()),
                       "by_source": {s: v[0] for s, v in c.items()}})
        d += dt.timedelta(days=1)
    # where the money goes inside a call: input / output / cache / web search
    parts = {"Input": 0.0, "Output": 0.0, "Cache": 0.0, "Web search": 0.0}
    for r in con.execute(f"SELECT model, SUM(input_tokens) i, SUM(output_tokens) o, SUM(cache_read) cr, SUM(cache_write) cw, "
                         f"SUM(web_searches) ws FROM ai_usage WHERE {where} GROUP BY model", args):
        p = price_for(r["model"])
        parts["Input"] += r["i"] * p["input"] / 1e6
        parts["Output"] += r["o"] * p["output"] / 1e6
        parts["Cache"] += (r["cr"] * p["cache_read"] + r["cw"] * p["input"] * CACHE_WRITE_MULT) / 1e6
        parts["Web search"] += r["ws"] * WEB_SEARCH_USD
    cw, ca = where + (" AND source=?" if source else ""), args + ([source] if source else [])
    calls = [dict(r, label=SOURCES.get(r["source"], r["source"])) for r in con.execute(
        f"SELECT id, at, source, detail, model, input_tokens, output_tokens, cache_read, cache_write, web_searches, cost_usd "
        f"FROM ai_usage WHERE {cw} ORDER BY at DESC, id DESC LIMIT 500", ca)]
    return {"days": days, "since": since, "period": _sum(con, where, args), **tile(con, user_id, today),
            "by_source": by_source, "by_model": by_model, "by_day": by_day,
            "parts": [{"key": k, "cost": round(v, 4)} for k, v in parts.items()], "calls": calls,
            "sources": SOURCES, "prices": PRICES}
