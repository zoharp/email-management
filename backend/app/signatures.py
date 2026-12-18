"""What a person's own email signature says: role, company, phones, other emails, website, address, LinkedIn (R180).

Plain text rules, no Claude. Reads the newest emails *they* wrote (direction 'in', up to `PER_PERSON`), cuts the quoted
history, finds the signature block (after a sign-off such as "Best regards", a "--" line, or their name near the end)
and picks the fields out of it. A field seen in several emails wins over one seen once; the role is the newest one
(people change jobs). Saved in `person_signatures` (038).

Fills `people.phone` / `people.role` when they are empty or came from a signature before (`*_src='sig'`); a value the
user typed (`'user'`) is never replaced. Runs after every scan for people with newer mail (cursor = newest email read)
and on opening a person. Internal people (own domains) are skipped. App state only, never Gmail.
"""
from __future__ import annotations

import json
import re
from collections import Counter

from .classify import domain
from .profiles import LI

PER_PERSON = 20
MAX_SIG_LINES = 14

_QUOTE = re.compile(r"^\s*(>|Begin forwarded message|On .{4,200}wrote:?\s*$|-{2,}\s*Original Message|_{8,}|From:\s|Sent:\s|"
                    r"\*?From:\*?\s|Le .{4,120}a écrit|Am .{4,120}schrieb|בתאריך .{4,200}|ב-.{4,120}כתב)", re.I)
_MOBILE_SENT = re.compile(r"^\s*(Sent from my|Get Outlook for|נשלח מה)", re.I)
_SIGNOFF = re.compile(r"^\s*(best( regards| wishes)?|kind(est)? regards|warm(est)? regards|regards|many thanks|thanks( again)?|"
                      r"thank you|cheers|sincerely( yours)?|yours( truly)?|all the best|br|b\.r\.?|rgds|talk soon|"
                      r"בברכה|תודה( רבה)?|בהצלחה|שלך)[\s,.!\-–]*$", re.I)
_DASHES = re.compile(r"^\s*--\s*$")
_PHONE = re.compile(r"(?<![\w/=.])(?:\+|00)?\(?\d[\d\s().\-–/]{6,22}\d(?:\s*(?:x|ext\.?)\s*\d{1,5})?(?![\w/])")
_PHONE_KIND = [("mobile", re.compile(r"\b(m|mob|mobile|cell|cellular|c|נייד)\b\.?\s*[:.]?", re.I)),
               ("fax", re.compile(r"\b(f|fax|פקס)\b\.?\s*[:.]?", re.I)),
               ("office", re.compile(r"\b(t|tel|telephone|o|office|direct|d|work|w|ph|p|phone|טל|טלפון|משרד)\b\.?\s*[:.]?", re.I))]
_CID = re.compile(r"^(image|img|cid|part)[\w.\-]*@", re.I)   # inline picture ids, not addresses
_EMAIL = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
_URL = re.compile(r"(?:https?://)?(?:www\.)[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)+(?:/[^\s<>\]\)]*)?|https?://[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)+(?:/[^\s<>\]\)]*)?", re.I)
_NOT_SITE = re.compile(r"linkedin|calendar|app\.google|facebook|twitter|x\.com|instagram|youtube|google\.|aka\.ms|outlook|microsoft\.com/|"
                       r"calendly|zoom\.us|teams\.|bit\.ly|mailchimp|hubspot|unsubscribe|\.(png|jpe?g|gif)$", re.I)
_TITLE = re.compile(r"\b(ceo|cto|coo|cfo|cio|cmo|cso|cpo|vp|svp|evp|avp|president|founder|co-?founder|owner|partner|director|manager|"
                    r"head|lead|leader|chief|officer|engineer|specialist|consultant|analyst|associate|coordinator|architect|"
                    r"developer|scientist|administrator|executive|advisor|adviser|counsel|attorney|lawyer|accountant|controller|"
                    r"representative|rep|assistant|principal|chairman|chair|board|member|auditor|inspector|technician|"
                    r"qa|qc|ra|regulatory|quality|compliance|sales|marketing|operations|procurement|purchasing|buyer|"
                    r"r&d|product|program|project|account|business development|bd|hr|finance|legal|it|"
                    r"מנכ\"?ל|סמנכ\"?ל|מנהל|מנהלת|ראש|מהנדס|מהנדסת|יועץ|יועצת|שותף|מייסד)\b", re.I)
_COMPANY = re.compile(r"\b(ltd|ltd\.|inc|inc\.|llc|gmbh|ag|corp|corporation|limited|plc|s\.a\.|b\.v\.|bv|srl|sas|co\.|"
                      r"technologies|medical|systems|solutions|pharma|labs|group|בע\"?מ)\b", re.I)
_ADDRESS = re.compile(r"\b(\d+[\w\-]*\s+[\w .'\-]{2,40}\b(st|street|ave|avenue|road|rd|blvd|boulevard|lane|ln|drive|dr|way|"
                      r"suite|ste|floor|fl|park|plaza|square|sq|pkwy|parkway|hwy)\b|p\.?o\.? box|רחוב|רח'|ת\.ד)", re.I)
_DISCLAIMER = re.compile(r"(confidential|intended (only )?for|privileged|disclaimer|if you (have )?received this|"
                         r"please consider the environment|virus|this e-?mail|this message)", re.I)


def _digits(s):
    return re.sub(r"\D", "", s)


def body_top(text: str) -> list[str]:
    """The person's own new text: lines up to the first quoted-history marker."""
    out = []
    for ln in (text or "").replace("\r", "").split("\n"):
        if _QUOTE.match(ln):
            break
        out.append(ln.rstrip())
    while out and not out[-1].strip():
        out.pop()
    return out


def _name_words(name):
    return [w.lower() for w in re.findall(r"[^\W\d_]{2,}", name or "")]


def block(text: str, name: str = "") -> list[str]:
    """The signature lines of one email, [] when no signature can be found with some certainty."""
    lines = [ln for ln in body_top(text) if not _MOBILE_SENT.match(ln)]
    while lines and not lines[-1].strip():
        lines.pop()
    tail_from = max(0, len(lines) - 25)
    start = None
    for i in range(len(lines) - 1, tail_from - 1, -1):
        if _DASHES.match(lines[i]) or _SIGNOFF.match(lines[i]):
            start = i + 1
            break
    if start is None:                    # no sign-off: a line that is their name, near the end
        words = _name_words(name)
        for i in range(len(lines) - 1, tail_from - 1, -1):
            ln = lines[i].strip().lower()
            if words and 0 < len(ln) <= 40 and words[0] in ln and sum(w in ln for w in words) >= min(2, len(words)):
                start = i
                break
    if start is None:
        return []
    sig = []
    for ln in lines[start:]:
        if _DISCLAIMER.search(ln) and len(ln) > 60:
            break
        if ln.strip():
            sig.append(ln.replace("*", "").strip(" \t|_"))
    return [s for s in sig if s][:MAX_SIG_LINES]


def _phones(line):
    out = []
    for m in _PHONE.finditer(line):
        raw = m.group(0).strip(" .-–/")
        d = _digits(raw.split("x")[0].split("ext")[0])
        if not 9 <= len(d) <= 15 or re.fullmatch(r"\d{5}-\d{4}", raw):
            continue                      # too short, or a US zip+4
        if re.fullmatch(r"(19|20)\d{2}[\-/.]\d{1,2}[\-/.]\d{1,2}|\d{1,2}[\-/.]\d{1,2}[\-/.](19|20)?\d{2}", raw):
            continue                      # a date, not a phone
        before = line[max(0, m.start() - 14):m.start()]
        kind = next((k for k, rx in _PHONE_KIND if rx.search(before)), "phone")
        out.append({"number": re.sub(r"\s+", " ", raw), "kind": kind})
    return out


def parse(lines: list[str], name: str = "", email: str = "") -> dict:
    """Fields out of signature lines."""
    words = _name_words(name)
    own = (email or "").lower()
    d = {"title": None, "company": None, "phones": [], "emails": [], "website": None, "address": None, "linkedin": None}
    for ln in lines:
        low = ln.lower()
        m = LI.search(ln)
        if m and not d["linkedin"]:
            d["linkedin"] = f"https://www.linkedin.com/in/{m.group(1).strip('/')}"
        for e in _EMAIL.findall(ln):
            if e.lower() != own and e.lower() not in d["emails"] and not _CID.match(e) and not re.match(r"[0-9a-f]{20,}@", e.lower()):
                d["emails"].append(e.lower())
        for u in _URL.findall(ln):
            if "@" in u or _NOT_SITE.search(u):
                continue
            host = re.sub(r"^https?://", "", u.rstrip(".,;\"'"), flags=re.I).split("/")[0].split("?")[0].lower()
            if len(u) > 80 or "?" in u or host.count(".") > 3:
                continue                  # tracking / mailing links, not their website
            site = "https://" + host
            dom = host.removeprefix("www.")
            if not d["website"] or (own and dom and own.endswith(dom)):
                d["website"] = site
        ph = [] if _EMAIL.search(ln) and not re.search(r"\d{3}", _EMAIL.sub("", ln)) else _phones(_EMAIL.sub("", _URL.sub("", ln)))
        d["phones"] += [p for p in ph if p["kind"] != "fax"]
        rest = _PHONE.sub("", _EMAIL.sub("", _URL.sub("", ln))).strip(" |,:-–·•")
        if not rest or ph and len(_digits(ln)) > 6 and len(rest) < 12:
            continue
        if not d["address"] and _ADDRESS.search(rest) and len(rest) <= 90 and "<" not in rest:
            d["address"] = rest
            continue
        if words and sum(w in low for w in words) >= min(2, len(words)) and len(rest) <= len(name) + 6:
            continue                      # their name line
        parts = [p.strip() for p in re.split(r"\s+[|,–\-·•I]\s+|\s*\|\s*|,\s+(?=[A-Z])", rest) if p.strip()]
        for p in parts:
            if len(p) > 70 or _DISCLAIMER.search(p):
                continue
            if not d["title"] and _TITLE.search(p) and not _COMPANY.search(p) and len(p.split()) <= 9:
                d["title"] = p
            elif not d["company"] and _COMPANY.search(p) and len(p.split()) <= 7:
                d["company"] = p.strip("©® ").strip()
    return d


def _merge(found: list[tuple[dict, list[str], int]]) -> dict:
    """Several emails' fields (newest first) → one: role newest, the rest by how often they were seen."""
    if not found:
        return {}
    pc, kinds, first = Counter(), {}, {}
    for f, _, _ in found:
        for p in f["phones"]:
            k = _digits(p["number"])[-9:]
            pc[k] += 1
            first.setdefault(k, p["number"])
            if kinds.get(k, "phone") == "phone":
                kinds[k] = p["kind"]
    most = lambda key: (Counter(f[key] for f, _, _ in found if f[key]).most_common(1) or [(None, 0)])[0][0]   # noqa: E731
    emails = []
    for f, _, _ in found:
        emails += [e for e in f["emails"] if e not in emails]
    newest_sig = next(((lines, ms) for f, lines, ms in found if lines), ([], None))
    return {"title": next((f["title"] for f, _, _ in found if f["title"]), None), "company": most("company"),
            "phones": [{"number": first[k], "kind": kinds[k]} for k, _ in pc.most_common(3)], "emails": emails[:4],
            "website": most("website"), "address": most("address"), "linkedin": most("linkedin"),
            "sig_text": "\n".join(newest_sig[0]) or None, "found_ms": newest_sig[1]}


def read_person(con, pid, name, email):
    rows = con.execute("SELECT m.id, m.internal_ms, m.body_text FROM messages m JOIN threads t ON t.id=m.thread_id "
                       "WHERE m.person_id=? AND m.direction='in' AND m.is_bulk=0 AND t.excluded IS NULL AND m.body_text IS NOT NULL "
                       "ORDER BY m.internal_ms DESC LIMIT ?", (pid, PER_PERSON)).fetchall()
    found = []
    for r in rows:
        lines = block(r["body_text"], name)
        if lines:
            f = parse(lines, name, email)
            if any(f[k] for k in ("title", "company", "phones", "website", "address", "linkedin", "emails")):
                found.append((f, lines, r["internal_ms"]))
    return (rows[0]["id"] if rows else None), _merge(found)


def _save(con, pid, top, d):
    con.execute("INSERT INTO person_signatures(person_id,title,company,phones,emails,website,address,linkedin,sig_text,message_id,found_ms) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(person_id) DO UPDATE SET title=excluded.title, company=excluded.company, "
                "phones=excluded.phones, emails=excluded.emails, website=excluded.website, address=excluded.address, "
                "linkedin=excluded.linkedin, sig_text=excluded.sig_text, message_id=excluded.message_id, found_ms=excluded.found_ms, "
                "updated_at=strftime('%Y-%m-%dT%H:%M:%SZ','now')",
                (pid, d.get("title"), d.get("company"), json.dumps(d.get("phones") or []), json.dumps(d.get("emails") or []),
                 d.get("website"), d.get("address"), d.get("linkedin"), d.get("sig_text"), top, d.get("found_ms")))
    p = con.execute("SELECT phone, phone_src, role, role_src, linkedin_url, linkedin_src, name FROM people WHERE id=?", (pid,)).fetchone()
    phones = d.get("phones") or []
    best = next((x for x in phones if x["kind"] == "mobile"), phones[0] if phones else None)
    if best and p["phone_src"] != "user" and (not p["phone"] or p["phone_src"] == "sig") and p["phone"] != best["number"]:
        con.execute("UPDATE people SET phone=?, phone_src='sig' WHERE id=?", (best["number"], pid))
    t = d.get("title")
    if t and p["role_src"] != "user" and (not p["role"] or p["role_src"] == "sig") and p["role"] != t:
        con.execute("UPDATE people SET role=?, role_src='sig' WHERE id=?", (t, pid))
    li = d.get("linkedin")
    if li and not p["linkedin_url"] and not p["linkedin_src"] and _slug_has_name(li, p["name"]):
        con.execute("UPDATE people SET linkedin_url=?, linkedin_src='mail' WHERE id=?", (li, pid))


def _slug_has_name(url, name):
    slug = url.rsplit("/", 1)[-1].lower()
    return any(w in slug for w in _name_words(name) if len(w) >= 3)


def find(con, user_id, internal_domains=(), pid=None) -> int:
    """Read signatures of external people with newer mail than last time (one person with `pid`). Returns people read."""
    sql = ("SELECT p.id, p.name, p.key email, o.kind, (SELECT MAX(m.id) FROM messages m WHERE m.person_id=p.id AND m.direction='in') top, "
           "s.message_id seen FROM people p LEFT JOIN organizations o ON o.id=p.org_id "
           "LEFT JOIN person_signatures s ON s.person_id=p.id WHERE p.user_id=?")
    args = [user_id]
    if pid:
        sql += " AND p.id=?"
        args.append(pid)
    todo = [p for p in con.execute(sql, args).fetchall() if p["top"] and p["top"] != p["seen"]]
    if not todo:
        return 0
    wrote = written_to(con, user_id)
    n = 0
    for p in todo:
        mine = any(e in wrote for (e,) in con.execute("SELECT email FROM person_emails WHERE person_id=?", (p["id"],)))
        if p["kind"] == "internal" or domain(p["email"] or "") in internal_domains or not mine:
            continue                      # colleagues, and senders you never wrote to (shops, newsletters)
        top, d = read_person(con, p["id"], p["name"], p["email"])
        if d:                             # colleagues' addresses in their signature are not theirs
            d["emails"] = [e for e in d["emails"] if domain(e) not in internal_domains]
        _save(con, p["id"], top, d)
        n += 1
    return n


def written_to(con, user_id) -> set:
    """Every address you have sent mail to (To / Cc of your sent emails)."""
    out = set()
    for to, cc in con.execute("SELECT m.to_emails, m.cc_emails FROM messages m JOIN mailboxes b ON b.id=m.mailbox_id "
                              "WHERE b.user_id=? AND m.direction='out'", (user_id,)):
        for js in (to, cc):
            try:
                out.update(str(e).lower() for e in json.loads(js or "[]"))
            except ValueError:
                pass
    return out


def get(con, pid):
    r = con.execute("SELECT * FROM person_signatures WHERE person_id=?", (pid,)).fetchone()
    if not r:
        return None
    d = dict(r)
    d["phones"], d["emails"] = json.loads(d["phones"] or "[]"), json.loads(d["emails"] or "[]")
    return d


__all__ = ["find", "get", "block", "parse"]
