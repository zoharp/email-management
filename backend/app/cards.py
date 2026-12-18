"""Person and company cards (020, D52): About (`notes`) + How to work with them (`instructions`), plus the facts the
app already keeps (role, relationship, company, type, VIP).

When Claude writes a reply, the cards of the people on the reply (the person you answer first, then the rest of To /
Cc) and of their companies go into the prompt inside <cards>. Cards are written by the user, so they are trusted like
the tone page. Web profiles are not included: they are data from the web, not the user's words.
"""
import json
import re
from html import escape

from . import keyfacts
from .classify import domain

MAX_CARDS = 8
FIELD_CHARS = 1500
SHORT_CHARS = 500                        # per field where many conversations share one prompt
_TAGS = re.compile(r"<(?=\s*/?\s*(?:cards|card|person|company|emails?|message|conversations?|instructions?|tone|taught|how_i_write)\b)", re.I)


def safe(text) -> str:
    """Email text for a prompt: it can't open or close our tags, so it can't pose as a card or an instruction."""
    return _TAGS.sub("&lt;", text or "")


def _arr(x):
    try:
        return x if isinstance(x, list) else json.loads(x or "[]")
    except ValueError:
        return []


def _person_by_email(con, user_id, email):
    return con.execute(
        "SELECT p.id, p.name, p.key email, p.role, p.relationship, p.importance, p.notes, p.instructions, p.org_id "
        "FROM person_emails pe JOIN people p ON p.id=pe.person_id WHERE pe.email=? AND p.user_id=?",
        (email.lower(), user_id)).fetchone()


def _org(con, user_id, oid=None, email=None):
    if oid is None and email:
        r = con.execute("SELECT o.id FROM org_domains od JOIN organizations o ON o.id=od.org_id WHERE od.domain=? AND o.user_id=?",
                        (domain(email), user_id)).fetchone()
        oid = r[0] if r else None
    if oid is None:
        return None
    return con.execute("SELECT o.id, o.name, o.kind, o.since, o.owner, o.notes, o.instructions, t.label type_label "
                       "FROM organizations o LEFT JOIN org_types t ON t.id=o.type_id WHERE o.id=? AND o.user_id=?",
                       (oid, user_id)).fetchone()


def recipients(rows, my_emails=(), reply_all=False, extra=(), to=None):
    """Who the reply goes to, the person answered first: sender of the latest incoming message, then (reply all) its
    To / Cc, then addresses the user added. `to`: the To line the user changed, instead of the sender (R124)."""
    mine = {e.lower() for e in my_emails}
    last_in = next((r for r in reversed(rows) if r["direction"] == "in"), None)
    out = []
    if last_in:
        out += [last_in["from_email"]] if to is None else to
        if reply_all:
            out += _arr(last_in.get("to_emails")) + _arr(last_in.get("cc_emails"))
    out += list(extra or [])
    seen, res = set(), []
    for e in out:
        e = (e or "").strip().lower()
        if e and e not in seen and e not in mine:
            seen.add(e)
            res.append(e)
    return res


def for_emails(con, user_id, emails) -> dict:
    """{"people": [...], "orgs": [...]} for these addresses, in order, companies once."""
    people, orgs, org_ids = [], [], []
    for e in emails[:MAX_CARDS]:
        p = _person_by_email(con, user_id, e)
        o = _org(con, user_id, p["org_id"] if p and p["org_id"] else None, None if p and p["org_id"] else e)
        if p:
            people.append({**dict(p), "org": o["name"] if o else None, "main": e == emails[0],
                           "key_facts": keyfacts.lines(con, user_id, person=p["id"])})
        if o and o["id"] not in org_ids:
            org_ids.append(o["id"])
            orgs.append({**dict(o), "key_facts": keyfacts.lines(con, user_id, org=o["id"])})
    return {"people": people, "orgs": orgs}


def _has_card(x):
    return bool((x.get("notes") or "").strip() or (x.get("instructions") or "").strip() or x.get("key_facts"))


def _facts(x):
    """Key facts & links (R195): one line each."""
    return ["Key facts:\n" + "\n".join("- " + f[:SHORT_CHARS] for f in x["key_facts"])] if x.get("key_facts") else []


def block(cards: dict) -> str:
    """The <cards> prompt block. Empty string when there is nothing the user wrote and nothing known."""
    parts = []
    for p in cards["people"]:
        facts = [f for f in (p.get("role"), p.get("relationship"), p.get("org") and f"at {p['org']}",
                             "VIP" if p.get("importance") == "vip" else None) if f]
        if not facts and not _has_card(p):
            continue
        first = ' replying_to="yes"' if p.get("main") else ""
        lines = [f'<person name="{escape(p.get("name") or "")}" email="{escape(p["email"])}"{first}>']
        if facts:
            lines.append("Known: " + escape(", ".join(facts)))
        if (p.get("notes") or "").strip():
            lines.append("About: " + p["notes"].strip()[:FIELD_CHARS])
        if (p.get("instructions") or "").strip():
            lines.append("How to work with them: " + p["instructions"].strip()[:FIELD_CHARS])
        lines += _facts(p)
        parts.append("\n".join(lines) + "\n</person>")
    for o in cards["orgs"]:
        if not _has_card(o):
            continue
        lines = [f'<company name="{escape(o["name"])}" type="{escape(o.get("type_label") or o.get("kind") or "")}">']
        if (o.get("notes") or "").strip():
            lines.append("About: " + o["notes"].strip()[:FIELD_CHARS])
        if (o.get("instructions") or "").strip():
            lines.append("How to work with them: " + o["instructions"].strip()[:FIELD_CHARS])
        lines += _facts(o)
        parts.append("\n".join(lines) + "\n</company>")
    return ("<cards>\n" + "\n".join(parts) + "\n</cards>\n\n") if parts else ""


def block_for(con, user_id, convos: dict) -> str:
    """One <cards> block for many conversations: {conversation id: [rows]}. Only cards the user wrote, each once, with
    the ids it applies to: the people who wrote in that conversation and their companies."""
    found = {}
    for cid, rows in convos.items():
        senders = list(dict.fromkeys((r["from_email"] or "").lower() for r in reversed(rows)
                                     if r["direction"] == "in" and r["from_email"]))
        c = for_emails(con, user_id, senders)
        for tag, items in (("person", c["people"]), ("company", c["orgs"])):
            for x in items:
                if _has_card(x):
                    ids = found.setdefault((tag, x["id"]), (x, []))[1]
                    if cid not in ids:
                        ids.append(cid)
    parts = []
    for (tag, _), (x, ids) in found.items():
        lines = [f'<{tag} name="{escape(x["name"] or "")}" applies_to="{" ".join(map(str, ids))}">']
        for f, label in (("notes", "About"), ("instructions", "How to work with them")):
            if (x.get(f) or "").strip():
                lines.append(f"{label}: {x[f].strip()[:SHORT_CHARS]}")
        lines += _facts(x)
        parts.append("\n".join(lines) + f"\n</{tag}>")
    return ("<cards>\n" + "\n".join(parts) + "\n</cards>\n\n") if parts else ""


def for_thread(con, user_id, rows, my_emails=()) -> list:
    """Cards of everyone on the conversation except me, the latest sender first (for the conversation screen)."""
    mine = {e.lower() for e in my_emails}
    order = []
    for r in reversed(rows):
        for e in [r["from_email"]] + _arr(r.get("to_emails")) + _arr(r.get("cc_emails")):
            e = (e or "").lower()
            if e and e not in mine and e not in order:
                order.append(e)
    out, seen = [], set()
    for e in order:
        p = _person_by_email(con, user_id, e)
        if p and p["id"] not in seen:
            seen.add(p["id"])
            out.append(dict(p))
    return out[:12]
