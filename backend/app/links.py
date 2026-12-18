"""Links found in mail (R213): every http(s) address in a conversation, a company's mail and a person's mail.

Plain text reading, no Claude, no Gmail call: the saved email text (`messages.body_text`) only. Each email's own text
first (`body_text` = the new part), so a link is credited to whoever first wrote it; then the quoted / forwarded
history (`message_quotes`), for links whose first email is not saved. Wrapped safe links (Outlook safelinks, Proofpoint urldefense, google.com/url) are
unwrapped (also Cisco secure-web). Unsubscribe / preference / tracking addresses and pictures are left out. A link in
`FOOTER_MIN`+ emails, or a social page, is marked `footer` (signatures, newsletters): the screen folds those away.
Links in the user's own signature (`my_links`: at the end of `MY_SIG_MIN`+ of the newest `MY_SENT` sent emails, and the
home page of the domains they send from) are left out
everywhere, also when quoted (user, 2026-12-09: "no links from my signature").

A company or person: their conversations of the last `DAYS` days by default (`days=0` = all time, still plain and
cheap), automatic (bulk) emails skipped, newest use first, with how many emails had it.
"""
import json
import re
import time
from urllib.parse import parse_qs, unquote, urlsplit

from . import deals

DAYS = 30
MAX_LINKS = 200
URL_RE = re.compile(r"https?://[^\s<>\"'\[\]{}|\\^`]+", re.I)
_SKIP = re.compile(r"unsubscribe|optout|opt-out|opt_out|email-?preferences|manage-?preferences|/preferences\b|"
                   r"list-manage\.com/(track|unsub)|/track(ing)?/|/open\.(gif|png)|/pixel|/beacon|"
                   r"aka\.ms/LearnAboutSenderIdentification|\.(png|jpe?g|gif|bmp|ico|svg)(\?|$)", re.I)
_LABEL = re.compile(r"([^\n<>\[\]]{2,80}?)\s*[<\[]\s*$")


def unwrap(url: str) -> str:
    """The real address inside a safe-link wrapper, else the address itself."""
    try:
        u = urlsplit(url)
    except ValueError:
        return url
    host = (u.hostname or "").lower()
    q = parse_qs(u.query)
    if host.endswith("safelinks.protection.outlook.com") and q.get("url"):
        return q["url"][0]
    if host in ("www.google.com", "google.com") and u.path == "/url" and (q.get("q") or q.get("url")):
        return (q.get("q") or q.get("url"))[0]
    if host == "urldefense.com" and "/__" in url:
        m = re.search(r"/__(.+?)__;", url)
        if m:
            return unquote(m.group(1))
    if host == "secure-web.cisco.com":
        m = re.search(r"/(https?(%3A|:).+)$", u.path, re.I)
        if m:
            return unquote(m.group(1))
    if host == "urldefense.proofpoint.com" and q.get("u"):
        return q["u"][0].replace("-", "%").replace("_", "/")
    return url


def _clean(url: str) -> str | None:
    while url and url[-1] in ".,;:!?)]}'\"*>":
        if url[-1] == ")" and url.count("(") >= url.count(")"):
            break                                  # https://x.test/a(b) keeps its own bracket
        url = url[:-1]
    url = unwrap(url)
    if not re.match(r"https?://[^/\s]+\.[^/\s]+", url, re.I) or _SKIP.search(url):
        return None
    return url


def find(text) -> list[dict]:
    """[{url, label}] in the order they appear, each address once. `label` = the words before `<url>` / `[url]`."""
    s = text or ""
    out, seen = [], set()
    for m in URL_RE.finditer(s):
        url = _clean(m.group())
        if not url or url.lower().rstrip("/") in seen:
            continue
        seen.add(url.lower().rstrip("/"))
        lm = _LABEL.search(s[max(0, m.start() - 82):m.start()])
        label = lm.group(1).strip(" -:*") if lm else ""
        if label and (URL_RE.search(label) or len(label) < 2):
            label = ""
        out.append({"url": url, "label": label[:80]})
    return out


def host(url: str) -> str:
    h = (urlsplit(url).hostname or "").lower()
    return h[4:] if h.startswith("www.") else h


def _own_text(text):
    m = deals._QUOTE.search(text or "")
    return (text or "")[:m.start()] if m else (text or "")


def key(url: str) -> str:
    return url.lower().rstrip("/")


MY_SENT = 300      # newest sent emails read for the user's own signature
MY_SIG_MIN = 5     # a link at the end of this many of them = the user's signature (live: 60+; a link sent twice is not)
SIG_LINES = 15     # the end of an email = its last lines of own text
_my_cache: dict = {}


def my_links(con) -> set:
    """Keys of the links in the user's own signature: at the end of `MY_SIG_MIN`+ sent emails. Cached on the sent mail."""
    stamp = tuple(con.execute("SELECT COUNT(*), MAX(id) FROM messages WHERE direction='out'").fetchone())
    hit = _my_cache.get(id(con))
    if hit and hit[0] == stamp:
        return hit[1]
    counts: dict = {}
    for r in con.execute("SELECT body_text FROM messages WHERE direction='out' ORDER BY internal_ms DESC LIMIT ?", (MY_SENT,)):
        lines = [ln for ln in _own_text(r[0]).splitlines() if ln.strip()]
        for k in {key(x["url"]) for x in find("\n".join(lines[-SIG_LINES:]))}:
            counts[k] = counts.get(k, 0) + 1
    mine = {k for k, n in counts.items() if n >= MY_SIG_MIN}
    for (d,) in con.execute("SELECT DISTINCT lower(substr(from_email, instr(from_email, '@') + 1)) FROM messages "
                            "WHERE direction='out' AND from_email LIKE '%@%'"):
        mine |= {f"{w}{d}" for w in ("http://", "https://", "http://www.", "https://www.")}   # my own home page
    return _remember(con, stamp, mine)


def _remember(con, stamp, mine):
    _my_cache[id(con)] = (stamp, mine)
    return mine


def _add(acc, rows, gid=None, subject=None, skip=frozenset()):
    """Fold the links of `rows` (messages, oldest first) into `acc` {key: link}. `skip` = keys left out (my signature)."""
    for pass_ in ("own", "quoted"):
        for r in rows:
            text = _own_text(r["body_text"] or r["snippet"] or "") if pass_ == "own" else (r["quoted_text"] or "")
            for x in find(text):
                k = key(x["url"])
                if k in skip:
                    continue
                v = acc.get(k)
                if v is None:
                    v = acc[k] = {"url": x["url"], "label": x["label"], "host": host(x["url"]), "count": 0, "first_ms": None,
                                  "last_ms": None, "who": None, "quoted": pass_ == "quoted", "_mids": set(),
                                  "gmail_thread_id": gid, "subject": subject}
                if pass_ == "own" and v["quoted"]:      # quoted elsewhere first, written here: credit the writer
                    v.update(quoted=False, count=0, first_ms=None, last_ms=None, who=None, _mids=set())
                if not v["label"] and x["label"]:
                    v["label"] = x["label"]
                if pass_ == "own" or v["quoted"]:
                    if r["id"] not in v["_mids"]:
                        v["_mids"].add(r["id"])
                        v["count"] += 1
                    if v["first_ms"] is None or (pass_ == "own" and r["internal_ms"] < v["first_ms"]):
                        v["first_ms"] = r["internal_ms"]
                        v["who"] = None if pass_ == "quoted" else (r["from_name"] or r["from_email"] or "")
                    if v["last_ms"] is None or r["internal_ms"] >= v["last_ms"]:
                        v["last_ms"] = r["internal_ms"]
                        if gid is not None:
                            v["gmail_thread_id"], v["subject"] = gid, subject


FOOTER_MIN = 3     # a link in this many emails is a signature / footer link (company site, social icons, privacy page)
_SOCIAL = re.compile(r"^(facebook\.com|twitter\.com|x\.com|instagram\.com|youtube\.com|tiktok\.com|"
                     r"linkedin\.com/(company|school|showcase)/)", re.I)


def _out(acc, order):
    items = sorted(acc.values(), key=order)
    for v in items:
        v.pop("_mids", None)
        tail = urlsplit(v["url"]).path.strip("/")
        v["footer"] = v["count"] >= FOOTER_MIN or bool(_SOCIAL.match(v["host"] + "/" + tail + "/"))
    return items


_COLS = ("m.id, m.internal_ms, m.from_name, m.from_email, m.body_text, m.snippet, m.direction, q.quoted_text")
_JOIN = "messages m LEFT JOIN message_quotes q ON q.mailbox_id=m.mailbox_id AND q.gmail_message_id=m.gmail_message_id"


def for_thread(con, mailbox_id, gid):
    """Every link in one conversation, in the order first written. None = no such conversation."""
    t = con.execute("SELECT id FROM threads WHERE mailbox_id=? AND gmail_thread_id=?", (mailbox_id, gid)).fetchone()
    if t is None:
        return None
    rows = con.execute(f"SELECT {_COLS} FROM {_JOIN} WHERE m.thread_id=? AND m.direction!='draft' ORDER BY m.internal_ms",
                       (t["id"],)).fetchall()
    acc = {}
    _add(acc, rows, skip=my_links(con))
    return {"links": _out(acc, lambda v: (v["quoted"], v["first_ms"] or 0))[:MAX_LINKS]}


def _since(days, now_ms=None):
    return None if not days else (now_ms or int(time.time() * 1000)) - int(days) * 86_400_000


def _collect(con, thread_ids, since, msg_filter=None):
    acc = {}
    if not thread_ids:
        return acc
    skip = my_links(con)
    for i in range(0, len(thread_ids), 500):
        part = thread_ids[i:i + 500]
        q = ",".join("?" * len(part))
        ts = {r["id"]: r for r in con.execute(f"SELECT id, gmail_thread_id, subject FROM threads WHERE id IN ({q})", part)}
        rows = con.execute(f"SELECT {_COLS}, m.thread_id, m.to_emails, m.cc_emails, m.person_id FROM {_JOIN} WHERE m.thread_id IN ({q}) "
                           f"AND m.direction!='draft' AND (m.is_bulk=0 OR m.direction='out')"
                           + (" AND m.internal_ms>=?" if since else "") + " ORDER BY m.thread_id, m.internal_ms",
                           [*part, *([since] if since else [])]).fetchall()
        by = {}
        for r in rows:
            if msg_filter is None or msg_filter(r):
                by.setdefault(r["thread_id"], []).append(r)
        for tid, ms in by.items():
            t = ts.get(tid)
            _add(acc, ms, t and t["gmail_thread_id"], t and t["subject"], skip)
    return acc


def _view(acc, days):
    items = _out(acc, lambda v: -(v["last_ms"] or 0))
    return {"days": days or 0, "total": len(items), "links": items[:MAX_LINKS]}


def for_org(con, user_id, mailbox_id, oid, days=DAYS, now_ms=None):
    """Links in the company's conversations (its own + any with its domain in From / To / Cc). None = no such company."""
    o = con.execute("SELECT * FROM organizations WHERE id=? AND user_id=?", (oid, user_id)).fetchone()
    if o is None:
        return None
    since = _since(days, now_ms)
    ds = deals._domains(con, o)
    from . import customers
    doms, _ = customers.thread_domains(con, mailbox_id)
    rows = con.execute("SELECT id, org_id FROM threads WHERE mailbox_id=? AND excluded IS NULL"
                       + (" AND latest_ms>=?" if since else ""), [mailbox_id, *([since] if since else [])]).fetchall()
    ids = [t["id"] for t in rows if t["org_id"] == oid or (ds & doms.get(t["id"], set()))]
    return _view(_collect(con, ids, since), days)


def for_person(con, user_id, pid, days=DAYS, now_ms=None):
    """Links in emails they wrote, and in emails you sent them. None = no such person."""
    p = con.execute("SELECT id FROM people WHERE id=? AND user_id=?", (pid, user_id)).fetchone()
    if p is None:
        return None
    since = _since(days, now_ms)
    emails = {r[0].lower() for r in con.execute("SELECT email FROM person_emails WHERE person_id=?", (pid,))}

    def theirs(r):
        if r["person_id"] == pid:
            return True
        if r["direction"] != "out":
            return False
        for js in (r["to_emails"], r["cc_emails"]):
            try:
                if emails & {str(e).lower() for e in json.loads(js or "[]")}:
                    return True
            except ValueError:
                pass
        return False

    args = [pid, *([since] if since else [])]
    cond = " AND internal_ms>=?" if since else ""
    ids = [r[0] for r in con.execute(f"SELECT DISTINCT thread_id FROM messages WHERE person_id=?{cond}", args)]
    if emails:
        like = " OR ".join("lower(to_emails) LIKE ? OR lower(cc_emails) LIKE ?" for _ in emails)
        ids += [r[0] for r in con.execute(
            f"SELECT DISTINCT thread_id FROM messages WHERE direction='out' AND ({like}){cond}",
            [x for e in emails for x in (f'%"{e}"%', f'%"{e}"%')] + ([since] if since else []))]
    ids = list(dict.fromkeys(ids))
    return _view(_collect(con, ids, since, theirs), days)
