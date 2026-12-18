"""Sales finder (R165, D84): conversations about selling to a new customer go to the Sales topic.

Plain text matching, no AI, free. Each kept conversation with someone outside gets points:
  * their company is a prospect / lead (+3), a former customer (+1)
  * you sent pricing, a quote, a proposal or license terms (+3), with an amount in it (+1)
  * you offered a demo, a trial, a pilot or an evaluation (+2)
  * they asked for a demo, pricing, a quote or a trial (+3)
  * the Review card summary talks about pricing, a proposal, a demo, a deal (+2)
An existing customer's quote or renewal is at most suggested (the Sales topic is for new customers).
A conversation that never names Orcanos / QMS / ALM counts only for a prospect / lead. Suppliers, newsletters and colleagues are never sales (a supplier's quote to you is a purchase), and neither is mail
only they wrote that does not ask for anything (someone selling *to* you).
  score >= ADD     -> linked to the Sales topic (the topic label shows on every list)
  score >= SUGGEST -> *Sales?* on the Review card: Add to Sales / Not sales
The user's word wins: Not sales, or taking it out of the Sales topic, is never undone by the finder.
Runs after every scan and when Review opens, over conversations with new mail since the last run (cursor `sales_cursor`);
the first run reads the whole mailbox. Raise RULES when the words change: everything is read again once.
App state only: never reads or writes Gmail. Email text is data.
"""
import json
import re

from . import topics
from .charges import _AMT
from .classify import domain
from .reminders import _new_text

RULES = "2"
ADD, SUGGEST = 5, 3
TOPIC = "Sales"
ICON = "💼"
NOT_SALES = {"vendor", "newsletter", "internal"}

# In mail you sent: prices and terms
PRICE = re.compile(
    r"\b(quote|quotation|pricing|price (list|proposal|offer)|proposal|our (price|offer)|license (fee|cost|price)s?|"
    r"subscription (fee|price|cost)|per (user|seat|license)|/\s?(yr|year|user)\b|annual (fee|license|subscription)|"
    r"discount|order form|purchase order|\bPO\b|statement of work|\bSOW\b)", re.I)
# In mail you sent: getting them to try it
DEMO = re.compile(
    r"\b(demo|demonstration|free trial|trial (account|period|license)|pilot|proof of concept|\bPOC\b|evaluation|evaluate|"
    r"walk ?through|how orcanos can help|onboarding plan)", re.I)
# In their mail: asking to buy / see it
ASK = re.compile(
    r"\b(request(ing|ed)?|schedule|book|set up|arrange|interested in|looking for|would like|we'd like|can you (send|share|provide)|"
    r"please (send|share|provide)|could you (send|share|provide))\W+(\w+\W+){0,5}?"
    r"(demo|demonstration|pricing|price|prices|quote|quotation|proposal|trial|cost)\b"
    r"|\bhow much (does|do|is|would)\b|\b(pricing|quote|quotation) (request|for)\b|\brequest (a|for a) (demo|quote)\b", re.I)
# What we sell: a conversation that never names it is you buying (a pool quote), not selling
PRODUCT = re.compile(r"\borcanos\b|\be?qms\b|\balm\b|\bcompliance software\b", re.I)
_ADDR = re.compile(r"\S+[.@]\S+")      # www.orcanos.com / zoharp@orcanos.com in a signature names nothing
SUMMARY = re.compile(r"\b(pricing|price|proposal|quote|quotation|demo|trial|pilot|deal|prospect|evaluation|evaluating|"
                     r"license|subscription|purchase order|sales)\b", re.I)


def _setting(con, user_id, key, default=None):
    r = con.execute("SELECT value FROM settings WHERE user_id=? AND key=?", (user_id, key)).fetchone()
    return r[0] if r else default


def _set(con, user_id, key, value):
    con.execute("INSERT INTO settings(user_id,key,value) VALUES (?,?,?) ON CONFLICT(user_id,key) DO UPDATE SET value=excluded.value",
                (user_id, key, str(value)))


def topic_id(con, user_id, make=True):
    """The Sales topic (found by name, D65); made empty with a 💼 icon the first time it is needed."""
    key = topics.find_key(con, user_id, TOPIC)
    if not key:
        if not make:
            return None
        topics.learn(con, user_id, None, TOPIC, "", use_ai=False)
        key = topics.find_key(con, user_id, TOPIC)
        con.execute("UPDATE topics SET icon=? WHERE user_id=? AND key=? AND icon IS NULL", (ICON, user_id, key))
    return con.execute("SELECT id FROM topics WHERE user_id=? AND key=?", (user_id, key)).fetchone()[0]


def score(kind, msgs, summary, internal_domains) -> tuple[int, list[str]]:
    """Points + plain reasons for one conversation. msgs: oldest first, dicts with direction, from_email, body_text,
    snippet, subject, is_bulk. summary: the Review card topic + gist, or ''."""
    if kind in NOT_SALES:
        return 0, []
    ours = lambda m: m["direction"] == "out" or domain((m["from_email"] or "").lower()) in internal_domains  # noqa: E731
    theirs = [m for m in msgs if not ours(m)]
    mine = [m for m in msgs if m["direction"] == "out"]
    if not theirs:
        return 0, []
    text = lambda m: (m["subject"] or "") + "\n" + _new_text(m["body_text"] or m["snippet"] or "")  # noqa: E731
    pts, why = 0, []
    if kind in ("prospect", "lead"):
        pts += 3
        why.append(f"Their company is a {kind}.")
    elif kind == "former":
        pts += 1
        why.append("A former customer.")
    sent = [text(m) for m in mine]
    priced = [t for t in sent if PRICE.search(t)]
    if priced:
        pts += 3
        w = PRICE.search(priced[-1])[0]
        if any(_AMT.search(t) for t in priced):
            pts += 1
            why.append(f"You sent pricing (“{w}”, with an amount).")
        else:
            why.append(f"You sent pricing (“{w}”).")
    demo = next((DEMO.search(t) for t in reversed(sent) if DEMO.search(t)), None)
    if demo:
        pts += 2
        why.append(f"You offered a demo, trial or evaluation (“{demo[0]}”).")
    ask = next((ASK.search(text(m)) for m in reversed(theirs) if not m["is_bulk"] and ASK.search(text(m))), None)
    if ask:
        pts += 3
        why.append(f"They asked: “{ask[0][:60]}”.")
    if not mine and not ask:
        return 0, []                   # only they wrote, asking for nothing: someone selling to you, not a sale
    if kind not in ("prospect", "lead") and not any(PRODUCT.search(_ADDR.sub(" ", text(m))) for m in msgs):
        return 0, []                   # never names Orcanos / QMS / ALM: you buying something, not selling
    s = SUMMARY.search(summary or "")
    if s and pts:                      # the summary backs other evidence; alone it is not enough
        pts += 2
        why.append(f"The summary mentions “{s[0].lower()}”.")
    if kind == "customer" and pts >= ADD:      # a quote / renewal for a customer you have: asked, never added alone
        pts = ADD - 1
        why.append("Already a customer, so it is only suggested.")
    return pts, why


def find(con, mailbox_id, user_id, internal_domains, again=False) -> dict:
    """Score conversations with new mail since the last run; link strong ones to Sales, suggest the middle ones."""
    internal = {d.lower() for d in internal_domains or ()}
    first = _setting(con, user_id, "sales_rules") != RULES or again
    since = 0 if first else int(_setting(con, user_id, "sales_cursor", "0") or 0)
    threads = con.execute(
        "SELECT t.id, t.gmail_thread_id gid, t.latest_ms, o.kind, s.topic || ' ' || s.gist summary FROM threads t "
        "LEFT JOIN organizations o ON o.id=t.org_id LEFT JOIN thread_summaries s ON s.thread_id=t.id "
        "WHERE t.mailbox_id=? AND t.excluded IS NULL AND t.latest_ms>? ORDER BY t.latest_ms", (mailbox_id, since)).fetchall()
    if not threads:
        return {"read": 0, "added": 0, "suggested": 0}
    tid = topic_id(con, user_id)
    linked = {r[0]: r[1] for r in con.execute("SELECT gmail_thread_id, excluded FROM topic_threads WHERE topic_id=?", (tid,))}
    marks = {r[0]: r for r in con.execute("SELECT gmail_thread_id, status, by_user FROM sales_marks WHERE user_id=?", (user_id,))}
    added = suggested = 0
    top = since
    for t in threads:
        top = max(top, t["latest_ms"] or 0)
        gid = t["gid"]
        m = marks.get(gid)
        if (m and m["by_user"]) or linked.get(gid) == 1:      # the user decided (Not sales / taken out of the topic)
            continue
        msgs = con.execute("SELECT direction, from_email, subject, body_text, snippet, is_bulk FROM messages "
                           "WHERE thread_id=? AND direction!='draft' ORDER BY internal_ms", (t["id"],)).fetchall()
        pts, why = score(t["kind"] or "unknown", msgs, t["summary"], internal)
        if gid in linked:                                     # already in Sales (by hand or earlier): keep the reasons
            status = "added"
        elif pts >= ADD:
            status = "added"
            con.execute("INSERT INTO topic_threads(topic_id,gmail_thread_id,excluded) VALUES (?,?,0) "
                        "ON CONFLICT(topic_id,gmail_thread_id) DO NOTHING", (tid, gid))
            added += 1
        elif pts >= SUGGEST:
            status = "suggested"
            suggested += 1 if not m or m["status"] != "suggested" else 0
        else:
            if m and m["status"] == "suggested":
                con.execute("DELETE FROM sales_marks WHERE user_id=? AND gmail_thread_id=?", (user_id, gid))
            continue
        con.execute("INSERT INTO sales_marks(user_id,gmail_thread_id,status,score,reasons) VALUES (?,?,?,?,?) "
                    "ON CONFLICT(user_id,gmail_thread_id) DO UPDATE SET status=excluded.status, score=excluded.score, "
                    "reasons=excluded.reasons, updated_at=strftime('%Y-%m-%dT%H:%M:%SZ','now')",
                    (user_id, gid, status, pts, json.dumps(why)))
    _set(con, user_id, "sales_cursor", top)
    _set(con, user_id, "sales_rules", RULES)
    return {"read": len(threads), "added": added, "suggested": suggested}


def for_threads(con, user_id, gids) -> dict:
    """{gmail_thread_id: {status, score, reasons}} for the Review cards (suggested ones only; added ones show the topic label)."""
    gids = list(gids)
    if not gids:
        return {}
    return {r["gmail_thread_id"]: {"status": r["status"], "score": r["score"], "reasons": json.loads(r["reasons"])}
            for r in con.execute(f"SELECT * FROM sales_marks WHERE user_id=? AND status='suggested' "
                                 f"AND gmail_thread_id IN ({','.join('?' * len(gids))})", [user_id, *gids])}


def decide(con, user_id, mailbox_id, gid, add: bool) -> dict:
    """The user's Add to Sales / Not sales. Add links the conversation to the Sales topic; Not sales takes it out
    (if it was in) and the finder never suggests it again."""
    if not con.execute("SELECT 1 FROM threads WHERE mailbox_id=? AND gmail_thread_id=?", (mailbox_id, gid)).fetchone():
        raise ValueError("No such conversation")
    tid = topic_id(con, user_id)
    if add:
        con.execute("INSERT INTO topic_threads(topic_id,gmail_thread_id,excluded) VALUES (?,?,0) "
                    "ON CONFLICT(topic_id,gmail_thread_id) DO UPDATE SET excluded=0", (tid, gid))
    else:
        con.execute("UPDATE topic_threads SET excluded=1 WHERE topic_id=? AND gmail_thread_id=?", (tid, gid))
    con.execute("INSERT INTO sales_marks(user_id,gmail_thread_id,status,by_user) VALUES (?,?,?,1) "
                "ON CONFLICT(user_id,gmail_thread_id) DO UPDATE SET status=excluded.status, by_user=1, "
                "updated_at=strftime('%Y-%m-%dT%H:%M:%SZ','now')", (user_id, gid, "added" if add else "no"))
    key = con.execute("SELECT key FROM topics WHERE id=?", (tid,)).fetchone()[0]
    return {"ok": True, "status": "added" if add else "no", "topic_key": key}
