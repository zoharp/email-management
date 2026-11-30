"""Automatic VIP: the user's VIP rules mark people VIP, and the app suggests rules of its own.

Rules (vip_rules, 013), checked in this order, first match wins and is the reason shown:
- org          everyone at one company ("everyone at GE")
- domain       everyone with an address at a domain (sub-domains too)
- role         anyone whose role has one of the words (CEO, VP, founder…)
- org_kind     everyone at companies of a type ("if GE is a customer, its contacts are VIP")
- writes_often outside people you wrote to N+ times
People the user marked by hand (people.vip_set='user') keep their mark; "Let the rules decide" clears it.
A rule only changes the VIP mark in the app; VIP mail is never junk, gets P1 in Review and ranks first in Insights.
Nothing here changes Gmail. Plain matching, no AI.
"""
import json
import re
from collections import Counter

from .classify import FREEMAIL, domain
from .db import Tx

TYPES = ("org", "domain", "role", "org_kind", "writes_often")
KIND_LABEL = {"customer": "customer", "prospect": "prospect", "lead": "lead", "vendor": "supplier", "partner": "partner",
              "former": "former customer", "newsletter": "newsletter", "unknown": "unsorted", "internal": "internal"}
KINDS = tuple(KIND_LABEL)
ROLE_WORDS = ("ceo", "cto", "cfo", "coo", "cio", "cqo", "president", "founder", "co-founder", "owner", "vp",
              "vice president", "director", "head of", "chief")
SEEDED_KEY = "vip_rules_seeded"


class RuleError(ValueError):
    pass


# ---------------- rules ----------------
def seed(con, user_id):
    """Once per user: the user's own instruction (2026-11-29) "if GE is a customer, the GE contacts are VIP"."""
    if con.execute("SELECT 1 FROM settings WHERE user_id=? AND key=?", (user_id, SEEDED_KEY)).fetchone():
        return
    con.execute("INSERT OR IGNORE INTO vip_rules(user_id,match_type,value,note) VALUES (?, 'org_kind', 'customer', "
                "'Customers get more attention')", (user_id,))
    con.execute("INSERT INTO settings(user_id,key,value) VALUES (?,?,'1')", (user_id, SEEDED_KEY))


def clean(con, user_id, match_type, value) -> str:
    """Check and normalize a rule value. Raises RuleError with a plain message."""
    v = str(value if value is not None else "").strip()
    if match_type not in TYPES:
        raise RuleError("match_type must be one of " + ", ".join(TYPES))
    if match_type == "org_kind":
        v = v.lower()
        if v not in KINDS or v in ("internal", "unknown"):
            raise RuleError("Pick a company type: customer, prospect, lead, supplier, partner, former")
    elif match_type == "org":
        if not v.isdigit() or not con.execute("SELECT 1 FROM organizations WHERE id=? AND user_id=?", (int(v), user_id)).fetchone():
            raise RuleError("No such company")
    elif match_type == "domain":
        v = v.lower().lstrip("@").strip()
        if not re.fullmatch(r"[a-z0-9-]+(\.[a-z0-9-]+)+", v):
            raise RuleError("A domain looks like ge.com")
        if v in FREEMAIL:
            raise RuleError(f"{v} is shared by many people: add the people one by one instead")
    elif match_type == "role":
        words = [w.strip().lower() for w in v.split(",") if w.strip()]
        if not words:
            raise RuleError("Give one or more role words, like CEO, VP")
        v = ", ".join(dict.fromkeys(words))
    elif match_type == "writes_often":
        if not v.isdigit() or not 2 <= int(v) <= 500:
            raise RuleError("Give a number of emails between 2 and 500")
    return v


def add_rule(con, user_id, match_type, value, note=None, source="user"):
    v = clean(con, user_id, match_type, value)
    con.execute("INSERT INTO vip_rules(user_id,match_type,value,note,source) VALUES (?,?,?,?,?) "
                "ON CONFLICT(user_id,match_type,value) DO UPDATE SET enabled=1, dismissed=0, "
                "note=COALESCE(excluded.note, vip_rules.note)", (user_id, match_type, v, note, source))
    return con.execute("SELECT id FROM vip_rules WHERE user_id=? AND match_type=? AND value=?", (user_id, match_type, v)).fetchone()[0]


def update_rule(con, user_id, rid, body):
    r = con.execute("SELECT * FROM vip_rules WHERE id=? AND user_id=?", (rid, user_id)).fetchone()
    if not r:
        raise RuleError("No such rule")
    if "value" in body:
        con.execute("UPDATE vip_rules SET value=? WHERE id=?", (clean(con, user_id, r["match_type"], body["value"]), rid))
    if "enabled" in body:
        con.execute("UPDATE vip_rules SET enabled=? WHERE id=?", (1 if body["enabled"] else 0, rid))
    if "note" in body:
        con.execute("UPDATE vip_rules SET note=? WHERE id=?", ((body["note"] or "").strip() or None, rid))


def delete_rule(con, user_id, rid):
    con.execute("DELETE FROM vip_rules WHERE id=? AND user_id=? AND dismissed=0", (rid, user_id))


def dismiss(con, user_id, match_type, value):
    """The user said no to an app suggestion: keep it as a dismissed row so it is not suggested again."""
    v = clean(con, user_id, match_type, value)
    con.execute("INSERT INTO vip_rules(user_id,match_type,value,source,enabled,dismissed) VALUES (?,?,?,'app',0,1) "
                "ON CONFLICT(user_id,match_type,value) DO UPDATE SET dismissed=1, enabled=0", (user_id, match_type, v))


# ---------------- matching ----------------
def _people(con, user_id):
    rows = [dict(r) for r in con.execute(
        "SELECT p.id, p.name, p.key email, p.role, p.org_id, p.importance, p.vip_set, p.vip_reason, o.name org, o.kind "
        "FROM people p LEFT JOIN organizations o ON o.id=p.org_id WHERE p.user_id=?", (user_id,))]
    emails = {}
    for pid, e in con.execute("SELECT pe.person_id, pe.email FROM person_emails pe JOIN people p ON p.id=pe.person_id "
                              "WHERE p.user_id=?", (user_id,)):
        emails.setdefault(pid, set()).add(e.lower())
    for p in rows:
        p["emails"] = emails.get(p["id"], set()) | ({p["email"].lower()} if p["email"] and "@" in p["email"] else set())
    return rows


def sent_counts(con, user_id) -> Counter:
    """How many emails you sent To each address (scanned mail)."""
    c = Counter()
    for (to,) in con.execute("SELECT m.to_emails FROM messages m JOIN mailboxes b ON b.id=m.mailbox_id "
                             "WHERE b.user_id=? AND m.direction='out'", (user_id,)):
        try:
            for e in set(json.loads(to or "[]")):
                c[str(e).lower()] += 1
        except (ValueError, TypeError):
            continue
    return c


class Matcher:
    def __init__(self, con, user_id, rules, internal_domains=()):
        self.con, self.internal = con, set(internal_domains or ())
        order = {t: i for i, t in enumerate(TYPES)}
        self.rules = sorted(rules, key=lambda r: (order[r["match_type"]], r["id"] or 0))
        self.orgs = {r[0]: r[1] for r in con.execute("SELECT id, name FROM organizations WHERE user_id=?", (user_id,))}
        self._sent = sent_counts(con, user_id) if any(r["match_type"] == "writes_often" for r in self.rules) else None

    def internal_person(self, p):
        return p["kind"] == "internal" or any(domain(e) in self.internal for e in p["emails"])

    def reason(self, p):
        """The first rule that makes this person VIP, as a plain sentence; None if no rule does."""
        for r in self.rules:
            t, v = r["match_type"], r["value"]
            if t == "org" and p["org_id"] == int(v):
                return f"Everyone at {self.orgs.get(int(v), 'this company')}"
            if t == "domain" and any(domain(e) == v or domain(e).endswith("." + v) for e in p["emails"]):
                return f"Everyone at @{v}"
            if t == "role" and p["role"]:
                role = p["role"].lower()
                hit = next((w for w in v.split(", ") if re.search(r"(?<![\w])" + re.escape(w) + r"(?![\w])", role)), None)
                if hit:
                    return f"Role says {hit.upper() if len(hit) <= 3 else hit}"
            if t == "org_kind" and p["kind"] == v and not self.internal_person(p):
                return f"{KIND_LABEL[v].capitalize()} company ({p['org']})"
            if t == "writes_often" and self._sent is not None and not self.internal_person(p):
                n = max((self._sent.get(e, 0) for e in p["emails"]), default=0)
                if n >= int(v):
                    return f"You wrote to them {n} times"
        return None


def active_rules(con, user_id):
    return [dict(r) for r in con.execute(
        "SELECT * FROM vip_rules WHERE user_id=? AND enabled=1 AND dismissed=0", (user_id,))]


def apply(con, user_id, internal_domains=()) -> dict:
    """Set VIP on everyone the rules match and take it off people no rule matches any more. Hand marks stay.
    Returns {added, removed} (counts of people whose VIP mark changed)."""
    m = Matcher(con, user_id, active_rules(con, user_id), internal_domains)
    added = removed = 0
    changes = []
    for p in _people(con, user_id):
        if p["vip_set"] in ("user", "assistant"):   # set by hand, or by your assistant (undo there)
            continue
        why = m.reason(p)
        want = "vip" if why else "normal"
        if p["importance"] != want or (p["vip_reason"] or None) != why:
            changes.append((want, why, p["id"]))
            added += want == "vip" and p["importance"] != "vip"
            removed += want == "normal" and p["importance"] == "vip"
    if changes:
        with Tx(con):
            con.executemany("UPDATE people SET importance=?, vip_reason=? WHERE id=?", changes)
    return {"added": added, "removed": removed}


def preview(con, user_id, match_type, value, internal_domains=(), sample=5):
    """Who one rule would make VIP: {count, names, new} — new = not VIP today."""
    m = Matcher(con, user_id, [{"id": 0, "match_type": match_type, "value": value}], internal_domains)
    hits = [p for p in _people(con, user_id) if m.reason(p)]
    hits.sort(key=lambda p: p["importance"] == "vip")
    return {"count": len(hits), "new": sum(p["importance"] != "vip" for p in hits),
            "names": [p["name"] for p in hits[:sample]]}


def label(con, user_id, match_type, value):
    if match_type == "org":
        r = con.execute("SELECT name FROM organizations WHERE id=? AND user_id=?", (int(value), user_id)).fetchone()
        return f"Everyone at {r[0] if r else '(deleted company)'}"
    if match_type == "domain":
        return f"Everyone with an @{value} address"
    if match_type == "role":
        return f"Anyone whose role says {value}"
    if match_type == "org_kind":
        return f"Everyone at {KIND_LABEL.get(value, value)} companies"
    return f"Outside people I wrote to {value}+ times"


def state(con, user_id, internal_domains=()):
    """Everything the Playbook → Important people tab shows."""
    rules = []
    for r in con.execute("SELECT * FROM vip_rules WHERE user_id=? AND dismissed=0 ORDER BY id", (user_id,)):
        d = dict(r)
        d["label"] = label(con, user_id, d["match_type"], d["value"])
        d.update(preview(con, user_id, d["match_type"], d["value"], internal_domains, sample=3))
        rules.append(d)
    vips = [dict(r) for r in con.execute(
        "SELECT p.id, p.name, p.key email, p.vip_set, p.vip_reason, o.name org FROM people p LEFT JOIN organizations o "
        "ON o.id=p.org_id WHERE p.user_id=? AND p.importance='vip' ORDER BY p.vip_set IS NULL, lower(p.name)", (user_id,))]
    kept_out = [dict(r) for r in con.execute(
        "SELECT p.id, p.name, p.key email, p.importance, o.name org FROM people p LEFT JOIN organizations o ON o.id=p.org_id "
        "WHERE p.user_id=? AND p.vip_set='user' AND p.importance!='vip' ORDER BY lower(p.name)", (user_id,))]
    m = Matcher(con, user_id, active_rules(con, user_id), internal_domains)
    everyone = {p["id"]: p for p in _people(con, user_id)} if kept_out else {}
    kept_out = [dict(k, would=m.reason(everyone[k["id"]])) for k in kept_out]
    kept_out = [k for k in kept_out if k["would"]]           # only hand marks that go against a rule are worth showing
    return {"rules": rules, "suggestions": suggestions(con, user_id, internal_domains), "vips": vips,
            "kept_out": kept_out, "types": [[k, KIND_LABEL[k]] for k in KINDS if k not in ("internal", "unknown")]}


# ---------------- the app's own suggestions ----------------
def suggestions(con, user_id, internal_domains=(), limit=6):
    """Rules the app proposes: company types that exist, the companies you talk with most, people you write to often.
    Each one says why and who it would add. Rules that exist or were dismissed are not proposed."""
    have = {(r[0], r[1]) for r in con.execute("SELECT match_type, value FROM vip_rules WHERE user_id=?", (user_id,))}
    internal = set(internal_domains or ())
    out = []

    def offer(t, v, why):
        if (t, v) in have or len(out) >= limit:
            return
        pv = preview(con, user_id, t, v, internal_domains, sample=3)
        if pv["new"]:
            out.append({"match_type": t, "value": v, "label": label(con, user_id, t, v), "why": why, **pv})

    kinds = dict(con.execute("SELECT kind, COUNT(*) FROM organizations WHERE user_id=? GROUP BY kind", (user_id,)).fetchall())
    for k in ("customer", "partner"):
        if kinds.get(k):
            offer("org_kind", k, f"You have {kinds[k]} {KIND_LABEL[k]} {'company' if kinds[k] == 1 else 'companies'}")
    # companies with real two-way mail: you wrote 3+ times and they wrote 3+ times (not bulk)
    rows = con.execute(
        "SELECT o.id, o.name, o.kind, SUM(m.direction='out') mine, SUM(m.direction='in' AND m.is_bulk=0) theirs "
        "FROM organizations o JOIN threads t ON t.org_id=o.id AND t.excluded IS NULL JOIN messages m ON m.thread_id=t.id "
        "WHERE o.user_id=? AND o.kind NOT IN ('internal','newsletter','vendor') GROUP BY o.id "
        "HAVING mine>=3 AND theirs>=3 ORDER BY mine+theirs DESC LIMIT 12", (user_id,)).fetchall()
    for r in rows:
        if r["name"] in FREEMAIL or r["name"] in internal or (r["kind"] in ("customer", "partner") and ("org_kind", r["kind"]) in have):
            continue
        offer("org", str(r["id"]), f"You talk with them a lot: you wrote {r['mine']}, they wrote {r['theirs']}")
    offer("writes_often", "10", "People you write to often usually matter")
    return out


# ---------------- instructions in your own words ----------------
_KIND_WORDS = [("former", r"former customers?|ex-?customers?"), ("customer", r"customers?|clients?"),
               ("prospect", r"prospects?"), ("lead", r"leads?"), ("partner", r"partners?|resellers?|distributors?"),
               ("vendor", r"suppliers?|vendors?")]
_STOP = {"everyone", "anyone", "all", "the", "and", "or", "at", "from", "of", "my", "our", "is", "are", "a", "an", "vip",
         "vips", "contacts", "people", "person", "company", "companies", "if", "their", "they", "them", "who", "with",
         "email", "emails", "mail", "i", "me", "to", "for", "in", "on", "be", "should", "make", "mark", "pay", "more",
         "attention", "need", "important", "also", "plus", "any", "every", "write", "often", "times", "reply"}


def understand(con, user_id, text, internal_domains=()):
    """Turn a plain sentence into proposed rules (shown to the user, who adds the ones they want). No AI.
    "Everyone at GE and all customers, plus any CEO" -> company GE, customer companies, role CEO."""
    t = (text or "").strip()
    found = []

    def add(mt, v, heard):
        try:
            v = clean(con, user_id, mt, v)
        except RuleError:
            return
        if not any(f["match_type"] == mt and f["value"] == v for f in found):
            found.append({"match_type": mt, "value": v, "heard": heard, "label": label(con, user_id, mt, v),
                          **preview(con, user_id, mt, v, internal_domains, sample=3)})

    low = t.lower()
    rest = low
    for k, rx in _KIND_WORDS:
        mm = re.search(r"(?<![\w-])(" + rx + r")(?![\w])", rest)
        if mm:
            add("org_kind", k, mm.group(0))
            rest = rest[:mm.start()] + " " + rest[mm.end():]       # "former customers" is not also "customers"
    for mm in re.finditer(r"@?([a-z0-9-]+(?:\.[a-z0-9-]+)+)", low):
        if "." in mm.group(1) and not re.fullmatch(r"[\d.]+", mm.group(1)):
            add("domain", mm.group(1), mm.group(0))
    roles = [w for w in ROLE_WORDS if re.search(r"(?<![\w-])" + re.escape(w) + r"s?(?![\w])", low)]
    if roles:
        add("role", ", ".join(roles), ", ".join(roles))
    mm = re.search(r"(?:write|wrote|email|reply|replied)\w*\s+(?:to\s+)?(?:them\s+)?(?:often|a lot|most)|(\d+)\s*\+?\s*(?:times|emails)", low)
    if mm:
        n = re.search(r"(\d+)\s*\+?\s*(?:times|emails)", low)
        add("writes_often", n.group(1) if n else "10", mm.group(0))
    # company names: words that are not common words, matched to your companies (name or first part of the domain)
    orgs = con.execute("SELECT id, name FROM organizations WHERE user_id=? AND kind!='internal'", (user_id,)).fetchall()
    words = [w for w in re.findall(r"[A-Za-z][A-Za-z0-9&'-]+", re.sub(r"\S+\.\S+", " ", t)) if w.lower() not in _STOP]
    for w in words:
        if w.lower() in [x for _, rx in _KIND_WORDS for x in re.findall(r"[a-z]+", rx)] or w.lower() in ROLE_WORDS:
            continue
        wl = w.lower()
        hits = []
        for oid, name in orgs:
            first = name.lower().split(".")[0].split()[0] if name else ""
            if name.lower() == wl or first == wl or (len(wl) >= 2 and first.startswith(wl) and (w.isupper() or len(wl) >= 4)):
                hits.append((first != wl, oid, name))
        for _, oid, name in sorted(hits)[:3]:
            add("org", str(oid), w)
    return found
