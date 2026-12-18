"""Email groups (025): a named list of addresses for a reply's To / Cc. Never sent as a group: the box gets the addresses,
so every preview shows each person (D70)."""
import json
import re

from .crm import EditError

EMAIL = re.compile(r"[^\s@<>,;]+@[^\s@<>,;]+\.[^\s@<>,;]+")
MAX = 50            # same as a recipient box


def all_groups(con, user_id) -> list[dict]:
    return [{"id": r["id"], "name": r["name"], "emails": json.loads(r["emails"])} for r in con.execute(
        "SELECT id, name, emails FROM email_groups WHERE user_id=? ORDER BY name COLLATE NOCASE", (user_id,)).fetchall()]


def save(con, user_id, body: dict, gid: int | None = None) -> list[dict]:
    """Add a group, or replace the name and addresses of one."""
    name, raw = body.get("name"), body.get("emails")
    if not isinstance(name, str) or not name.strip():
        raise EditError(400, "Give the group a name")
    name = " ".join(name.split())
    if len(name) > 60 or re.search(r"[@,;<>]", name):
        raise EditError(400, "A group name has up to 60 characters, without @ , ; < >")
    if not isinstance(raw, list) or not all(isinstance(e, str) for e in raw):
        raise EditError(400, "emails must be a list of addresses")
    emails = {}
    for e in (e.strip() for e in raw):
        if not EMAIL.fullmatch(e):
            raise EditError(400, f"Not an email address: {e}")
        emails.setdefault(e.lower(), e)
    if not emails:
        raise EditError(400, "Add at least one email address")
    if len(emails) > MAX:
        raise EditError(400, f"A group can have up to {MAX} addresses")
    groups = all_groups(con, user_id)
    if gid is not None and not any(g["id"] == gid for g in groups):
        raise EditError(404, "No such group")
    if any(g["name"].lower() == name.lower() and g["id"] != gid for g in groups):
        raise EditError(409, f"There is already a group called {name}. Edit it, or use another name.")
    data = json.dumps(list(emails.values()))
    if gid is None:
        con.execute("INSERT INTO email_groups(user_id, name, emails) VALUES (?,?,?)", (user_id, name, data))
    else:
        con.execute("UPDATE email_groups SET name=?, emails=?, updated_at=strftime('%Y-%m-%dT%H:%M:%SZ','now') "
                    "WHERE id=? AND user_id=?", (name, data, gid, user_id))
    return all_groups(con, user_id)


def delete(con, user_id, gid: int) -> list[dict]:
    if not con.execute("DELETE FROM email_groups WHERE id=? AND user_id=?", (gid, user_id)).rowcount:
        raise EditError(404, "No such group")
    return all_groups(con, user_id)
