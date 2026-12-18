"""Was I in To or only in Cc (R173, D88)? Read from the saved To / Cc of each email; nothing new is stored.

'to'    one of my addresses is in To: the email is written to me.
'cc'    I am only in Cc: for my information, less important.
'other' I am in neither (Bcc, or a group / mailing list address that reached me).
My addresses = the mailbox address + MY_EMAILS + every address I have sent from."""
import json

ROLES = ("to", "cc", "other")


def my_addresses(con, mailbox_id, my_emails=()) -> set:
    mine = {e.lower() for e in my_emails if e}
    mine |= {r[0].lower() for r in con.execute(
        "SELECT DISTINCT from_email FROM messages WHERE mailbox_id=? AND direction='out' AND from_email IS NOT NULL", (mailbox_id,))}
    return mine


def role(to_emails, cc_emails, mine) -> str:
    """to_emails / cc_emails: JSON text (as saved) or lists."""
    load = lambda v: json.loads(v or "[]") if isinstance(v, str) or v is None else v  # noqa: E731
    if {e.lower() for e in load(to_emails)} & mine:
        return "to"
    if {e.lower() for e in load(cc_emails)} & mine:
        return "cc"
    return "other"


_cache = {}


def thread_map(con, mailbox_id, my_emails=()) -> dict:
    """{gmail_thread_id: 'to' | 'cc' | 'other'} for the newest email I received in each conversation.
    Conversations with only my own emails are left out. Cached until a newer email is saved."""
    key = (mailbox_id, *con.execute("SELECT count(*), max(id) FROM messages WHERE mailbox_id=?", (mailbox_id,)).fetchone())
    if _cache.get("key") == key:
        return _cache["map"]
    mine = my_addresses(con, mailbox_id, my_emails)
    out = {}
    for gid, to, cc in con.execute(
            "SELECT t.gmail_thread_id, m.to_emails, m.cc_emails FROM messages m JOIN threads t ON t.id=m.thread_id "
            "WHERE m.mailbox_id=? AND m.direction='in' AND m.internal_ms=(SELECT max(x.internal_ms) FROM messages x "
            "WHERE x.thread_id=m.thread_id AND x.direction='in')", (mailbox_id,)):
        out[gid] = role(to, cc, mine)
    _cache.update(key=key, map=out)
    return out


def listing(con, to_emails, cc_emails, mine) -> dict:
    """To and Cc of one email for the card (R240): {'to': [{email, name, me}], 'cc': [...]}. Names come from People;
    'me' marks my own addresses so the screen can highlight them."""
    load = lambda v: json.loads(v or "[]") if isinstance(v, str) or v is None else v  # noqa: E731
    to, cc = [e.lower() for e in load(to_emails)], [e.lower() for e in load(cc_emails)]
    every = list(dict.fromkeys(to + cc))
    names = dict(con.execute(
        f"SELECT pe.email, p.name FROM person_emails pe JOIN people p ON p.id=pe.person_id "
        f"WHERE pe.email IN ({','.join('?' * len(every))})", every).fetchall()) if every else {}
    one = lambda e: {"email": e, "name": names.get(e) if names.get(e) != e else None, "me": e in mine}  # noqa: E731
    return {"to": [one(e) for e in to], "cc": [one(e) for e in cc]}
