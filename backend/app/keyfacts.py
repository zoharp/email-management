"""Key facts & links on a person, a company (040, R195, D93) or a topic (043, R201).

Short lines the user keeps for quick tracking: a fact ("Support contacts: Prashant Shukla") or a link with a one-line
description ("Trace dashboard" + https://...). Written by the user, or kept with one click from a Claude summary
(`split` takes the first web address out of the line). Trusted like the card: Write the draft gets them in <cards>.
"""
import re

from .crm import EditError

MAX_TEXT = 300
MAX_URL = 2000
_URL = re.compile(r"https?://[^\s<>\"')\]]+", re.I)


OWNERS = (("person", "people", "person_id"), ("org", "organizations", "org_id"), ("topic", "topics", "topic_id"))


def _owner(con, user_id, person=None, org=None, topic=None):
    given = [(t, c, v) for (_, t, c), v in zip(OWNERS, (person, org, topic)) if v is not None]
    if len(given) != 1:
        raise EditError(400, "Give a person, a company or a topic")
    table, col, eid = given[0]
    if not con.execute(f"SELECT 1 FROM {table} WHERE id=? AND user_id=?", (eid, user_id)).fetchone():
        raise EditError(404, "Not found")
    return col, int(eid)


def split(text: str):
    """("Login URL to enter (no /web)", "https://...") from "Login URL to enter: https://... (no /web)"."""
    text = " ".join((text or "").split())
    m = _URL.search(text)
    if not m:
        return text, None
    url = m.group(0).rstrip(".,;:")
    rest = (text[:m.start()] + " " + text[m.start() + len(url):]).strip()
    rest = re.sub(r"\s*[:\-–—]?\s*[.,;]?$", "", re.sub(r"\s+", " ", rest)).strip(" :-–—")
    rest = re.sub(r"\s*[:\-–—]\s+(?=\()", " ", rest)
    return rest, url


def _clean(text, url):
    text = " ".join((text or "").split())
    url = (url or "").strip() or None
    if url and not re.match(r"^https?://", url, re.I):
        if re.match(r"^[\w.-]+\.[a-z]{2,}(/|$)", url, re.I):
            url = "https://" + url
        else:
            raise EditError(400, "A link starts with http:// or https://")
    if url and (len(url) > MAX_URL or re.search(r"\s", url)):
        raise EditError(400, "That link is not valid")
    if not text and url:
        raise EditError(400, "Add a short description of the link (one line)")
    if not text:
        raise EditError(400, "Write the fact")
    if len(text) > MAX_TEXT:
        raise EditError(400, f"Keep it to one line (up to {MAX_TEXT} characters)")
    return text, url


def _row(r):
    return {"id": r["id"], "text": r["text"], "url": r["url"], "pos": r["pos"], "updated_at": r["updated_at"]}


def items(con, user_id, person=None, org=None, topic=None) -> list:
    col, eid = _owner(con, user_id, person, org, topic)
    return [_row(r) for r in con.execute(
        f"SELECT * FROM key_facts WHERE {col}=? AND user_id=? ORDER BY pos, id", (eid, user_id))]


def add(con, user_id, body: dict) -> list:
    """{person | org | topic, text, url?}. With `from_text` (a line of a Claude summary) the link is taken out of the line."""
    person, org, topic = body.get("person"), body.get("org"), body.get("topic")
    col, eid = _owner(con, user_id, person, org, topic)
    text, url = (split(body["from_text"]) if body.get("from_text") else (body.get("text"), body.get("url")))
    text, url = _clean(text, url)
    if con.execute(f"SELECT 1 FROM key_facts WHERE {col}=? AND user_id=? AND text=? AND url IS ?",
                   (eid, user_id, text, url)).fetchone():
        return items(con, user_id, person, org, topic)               # kept already: no double line
    pos = con.execute(f"SELECT COALESCE(MAX(pos), 0) + 1 FROM key_facts WHERE {col}=?", (eid,)).fetchone()[0]
    con.execute(f"INSERT INTO key_facts (user_id, {col}, text, url, pos) VALUES (?,?,?,?,?)", (user_id, eid, text, url, pos))
    return items(con, user_id, person, org, topic)


def _get(con, user_id, fid):
    r = con.execute("SELECT * FROM key_facts WHERE id=? AND user_id=?", (fid, user_id)).fetchone()
    if not r:
        raise EditError(404, "Not found")
    return r


def _col(r):
    return next(c for _, _, c in OWNERS if r[c] is not None)


def _list_of(con, user_id, r):
    col = _col(r)
    return items(con, user_id, **{next(k for k, _, c in OWNERS if c == col): r[col]})


def update(con, user_id, fid, body: dict) -> list:
    """{text?, url?, move: -1 | 1}."""
    r = _get(con, user_id, fid)
    if body.get("move") in (-1, 1):
        col = _col(r)
        rows = [x["id"] for x in con.execute(f"SELECT id FROM key_facts WHERE {col}=? ORDER BY pos, id", (r[col],))]
        i = rows.index(fid)
        j = i + body["move"]
        if 0 <= j < len(rows):
            rows[i], rows[j] = rows[j], rows[i]
            for n, x in enumerate(rows, 1):
                con.execute("UPDATE key_facts SET pos=? WHERE id=?", (n, x))
    if "text" in body or "url" in body:
        text, url = _clean(body.get("text", r["text"]), body.get("url", r["url"]))
        con.execute("UPDATE key_facts SET text=?, url=?, updated_at=datetime('now') WHERE id=?", (text, url, fid))
    return _list_of(con, user_id, r)


def delete(con, user_id, fid) -> list:
    r = _get(con, user_id, fid)
    con.execute("DELETE FROM key_facts WHERE id=?", (fid,))
    return _list_of(con, user_id, r)


def lines(con, user_id, person=None, org=None, topic=None, limit=20) -> list:
    """Plain lines for a prompt: "text — url"."""
    col, eid = next((c, v) for (_, _, c), v in zip(OWNERS, (person, org, topic)) if v is not None)
    return [r["text"] + (f" — {r['url']}" if r["url"] else "") for r in con.execute(
        f"SELECT text, url FROM key_facts WHERE {col}=? AND user_id=? ORDER BY pos, id LIMIT ?", (eid, user_id, limit))]
