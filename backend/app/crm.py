"""People and companies: categories, edits, emails, merge. App state only — nothing here changes Gmail.

Every edit bumps the `crm_rev` setting so cached dashboards know they are out of date. Edits that change who a
message belongs to (merge, add / remove an email) also mark those conversations for recount (people_stats).
"""
import re

from .shared_names import team_name
from .classify import FREEMAIL, domain
from .db import Tx

# Person category. NULL in the DB = follow the company type (KIND_TO_CATEGORY).
CATEGORIES = ("customer", "prospect", "partner", "contractor", "supplier", "colleague", "investor", "advisor",
              "personal", "other")
KIND_TO_CATEGORY = {"customer": "customer", "prospect": "prospect", "lead": "prospect", "partner": "partner",
                    "vendor": "supplier", "former": "customer", "internal": "colleague", "newsletter": "other"}
ORG_KINDS = ("customer", "prospect", "lead", "vendor", "partner", "former", "internal", "newsletter", "unknown")
PERSON_FIELDS = ("name", "role", "relationship", "importance", "notes", "instructions", "category", "phone", "active")
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class EditError(ValueError):
    def __init__(self, status, msg):
        super().__init__(msg)
        self.status = status


def bump(con, user_id, key="crm_rev") -> int:
    con.execute("INSERT INTO settings(user_id,key,value) VALUES (?,?, '1') "
                "ON CONFLICT(user_id,key) DO UPDATE SET value=CAST(value AS INTEGER)+1", (user_id, key))
    return rev(con, user_id, key)


def rev(con, user_id, key="crm_rev") -> int:
    r = con.execute("SELECT value FROM settings WHERE user_id=? AND key=?", (user_id, key)).fetchone()
    return int(r[0]) if r else 0


def is_internal(email, kind, internal_domains) -> bool:
    return kind == "internal" or domain(email or "") in internal_domains


def effective_category(category, kind, internal) -> str:
    if category:
        return category
    if internal:
        return "colleague"
    return KIND_TO_CATEGORY.get(kind or "", "unsorted")


def _slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-") or "org"


def find_or_create_org(con, user_id, name: str) -> int:
    name = name.strip()
    if not name:
        raise EditError(400, "Company name is empty")
    r = con.execute("SELECT id FROM organizations WHERE user_id=? AND lower(name)=lower(?)", (user_id, name)).fetchone()
    if r:
        return r[0]
    key, n = _slug(name), 1
    while con.execute("SELECT 1 FROM organizations WHERE user_id=? AND key=?", (user_id, key)).fetchone():
        n += 1
        key = f"{_slug(name)}-{n}"
    return con.execute("INSERT INTO organizations(user_id,key,name,kind) VALUES (?,?,?,'unknown')", (user_id, key, name)).lastrowid


def _person(con, user_id, pid):
    p = con.execute("SELECT * FROM people WHERE id=? AND user_id=?", (pid, user_id)).fetchone()
    if not p:
        raise EditError(404, "No such person")
    return p


def _recount_threads_for(con, *, person_ids=(), emails=()):
    """Forget the stats of conversations touching these people / addresses: the next refresh recounts them."""
    ids = set()
    for pid in person_ids:
        ids |= {r[0] for r in con.execute("SELECT DISTINCT thread_id FROM stat_rows WHERE person_id=?", (pid,))}
        ids |= {r[0] for r in con.execute("SELECT DISTINCT thread_id FROM messages WHERE person_id=?", (pid,))}
    for e in emails:
        like = f'%"{e}"%'
        ids |= {r[0] for r in con.execute("SELECT DISTINCT thread_id FROM messages WHERE from_email=? OR to_emails LIKE ? "
                                          "OR cc_emails LIKE ?", (e, like, like))}
    for t in ids:
        con.execute("DELETE FROM stat_threads WHERE thread_id=?", (t,))
    return len(ids)


def update_person(con, user_id, pid, body: dict):
    _person(con, user_id, pid)
    if "importance" in body and body["importance"] not in ("vip", "normal", "low"):
        raise EditError(400, "importance must be vip, normal or low")
    if "category" in body:
        body["category"] = body["category"] or None
        if body["category"] and body["category"] not in CATEGORIES:
            raise EditError(400, "category must be one of " + ", ".join(CATEGORIES) + " (or empty = from the company)")
    if "name" in body and not (body["name"] or "").strip():
        raise EditError(400, "Name is empty")
    if "active" in body:                            # status (R189): active / not active
        if body["active"] not in (True, False, 0, 1):
            raise EditError(400, "active must be true or false")
        body["active"] = int(body["active"])
    with Tx(con):
        for f in PERSON_FIELDS:
            if f in body:
                v = body[f].strip() if isinstance(body[f], str) else body[f]
                con.execute(f"UPDATE people SET {f}=? WHERE id=?", (v, pid))
        if "org_name" in body:                      # move to a company by name (created if new)
            oid = find_or_create_org(con, user_id, body["org_name"]) if (body["org_name"] or "").strip() else None
            con.execute("UPDATE people SET org_id=? WHERE id=?", (oid, pid))
        elif "org_id" in body:
            oid = body["org_id"]
            if oid is not None and not con.execute("SELECT 1 FROM organizations WHERE id=? AND user_id=?", (oid, user_id)).fetchone():
                raise EditError(400, "No such company")
            con.execute("UPDATE people SET org_id=? WHERE id=?", (oid, pid))
        con.execute("UPDATE people SET updated_at=strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE id=?", (pid,))
        bump(con, user_id)


def add_email(con, user_id, pid, email: str):
    _person(con, user_id, pid)
    email = (email or "").strip().lower()
    if not EMAIL.match(email):
        raise EditError(400, "Not an email address")
    owner = con.execute("SELECT p.id, p.name FROM person_emails pe JOIN people p ON p.id=pe.person_id "
                        "WHERE pe.email=? AND p.user_id=?", (email, user_id)).fetchone()
    if owner and owner[0] == pid:
        return
    if owner:
        raise EditError(409, f"{email} belongs to {owner[1]}. Use Merge to make them one person.")
    with Tx(con):
        con.execute("INSERT INTO person_emails(person_id,email,confirmed) VALUES (?,?,1)", (pid, email))
        con.execute("UPDATE messages SET person_id=? WHERE from_email=? AND direction='in' AND person_id IS NULL", (pid, email))
        _recount_threads_for(con, emails=[email])
        bump(con, user_id)


def remove_email(con, user_id, pid, email: str) -> int:
    """Split an address out into its own person (its mail goes with it). Returns the new person's id."""
    p = _person(con, user_id, pid)
    email = email.strip().lower()
    emails = [r[0] for r in con.execute("SELECT email FROM person_emails WHERE person_id=? ORDER BY email", (pid,))]
    if email not in emails:
        raise EditError(404, "This person has no such email")
    if len(emails) == 1:
        raise EditError(400, "A person needs at least one email")
    with Tx(con):
        con.execute("DELETE FROM person_emails WHERE person_id=? AND email=?", (pid, email))
        if p["key"] == email:                        # the key is the address: hand it over to the new person
            con.execute("UPDATE people SET key=? WHERE id=?", (next(e for e in emails if e != email), pid))
        d = domain(email)
        org = None if not d or d in FREEMAIL else con.execute(
            "SELECT o.id FROM org_domains od JOIN organizations o ON o.id=od.org_id WHERE od.domain=? AND o.user_id=?",
            (d, user_id)).fetchone()
        key = email if not con.execute("SELECT 1 FROM people WHERE user_id=? AND key=?", (user_id, email)).fetchone() else f"{email}#{pid}"
        name = con.execute("SELECT from_name FROM messages WHERE from_email=? AND from_name IS NOT NULL ORDER BY internal_ms DESC LIMIT 1",
                           (email,)).fetchone()
        new = con.execute("INSERT INTO people(user_id,key,name,org_id) VALUES (?,?,?,?)",
                          (user_id, key, team_name(email, name[0] if name else None) or (name[0] if name else None) or email,
                           org[0] if org else None)).lastrowid
        con.execute("INSERT INTO person_emails(person_id,email) VALUES (?,?)", (new, email))
        con.execute("UPDATE messages SET person_id=? WHERE from_email=? AND person_id=?", (new, email, pid))
        _recount_threads_for(con, emails=[email])
        bump(con, user_id)
    return new


def merge(con, user_id, pid, into: int):
    """Make `pid` part of `into`: emails and mail move over, VIP and notes are kept, `pid` is removed."""
    if pid == into:
        raise EditError(400, "Pick a different person")
    a, b = _person(con, user_id, pid), _person(con, user_id, into)
    with Tx(con):
        _recount_threads_for(con, person_ids=[pid, into])
        con.execute("UPDATE OR IGNORE person_emails SET person_id=? WHERE person_id=?", (into, pid))
        con.execute("DELETE FROM person_emails WHERE person_id=?", (pid,))
        con.execute("UPDATE messages SET person_id=? WHERE person_id=?", (into, pid))
        rank = {"vip": 2, "normal": 1, "low": 0}
        fields = {"importance": a["importance"] if rank[a["importance"]] > rank[b["importance"]] else b["importance"]}
        for f in ("role", "relationship", "category", "phone", "org_id", "linkedin_url", "linkedin_src"):
            if b[f] is None and a[f] is not None:
                fields[f] = a[f]
        for f in ("notes", "instructions"):          # the card: both texts kept
            if a[f]:
                fields[f] = (b[f] + "\n" if b[f] else "") + a[f]
        for f, v in fields.items():
            con.execute(f"UPDATE people SET {f}=? WHERE id=?", (v, into))
        con.execute("UPDATE person_profiles SET person_id=? WHERE person_id=?", (into, pid))   # else deleted with the person
        con.execute("UPDATE key_facts SET person_id=?, pos=pos+1000 WHERE person_id=?", (into, pid))   # kept, after theirs
        con.execute("DELETE FROM stat_rows WHERE person_id=?", (pid,))
        con.execute("DELETE FROM people WHERE id=?", (pid,))
        bump(con, user_id)


def update_org(con, user_id, oid, body: dict):
    if not con.execute("SELECT 1 FROM organizations WHERE id=? AND user_id=?", (oid, user_id)).fetchone():
        raise EditError(404, "No such company")
    body = resolve_kind(con, user_id, body)
    if "name" in body and not (body["name"] or "").strip():
        raise EditError(400, "Name is empty")
    with Tx(con):
        for f in ("name", "kind", "type_id", "owner", "notes", "instructions", "since"):
            if f in body:
                con.execute(f"UPDATE organizations SET {f}=? WHERE id=?", (body[f], oid))
        for d in body.get("add_domains") or []:
            d = d.strip().lower().lstrip("@")
            if not d or "." not in d:
                raise EditError(400, f"Not a domain: {d}")
            other = con.execute("SELECT o.name FROM org_domains od JOIN organizations o ON o.id=od.org_id "
                                "WHERE od.domain=? AND o.user_id=? AND o.id!=?", (d, user_id, oid)).fetchone()
            if other:
                raise EditError(409, f"{d} belongs to {other[0]}")
            con.execute("INSERT OR IGNORE INTO org_domains VALUES (?,?)", (oid, d))
        for d in body.get("remove_domains") or []:
            con.execute("DELETE FROM org_domains WHERE org_id=? AND domain=?", (oid, d.strip().lower()))
        bump(con, user_id)


# ---------- company types the user adds (018) ----------
def org_types(con, user_id) -> list:
    return [dict(r) for r in con.execute(
        "SELECT t.id, t.label, t.base_kind, (SELECT COUNT(*) FROM organizations o WHERE o.type_id=t.id) companies "
        "FROM org_types t WHERE t.user_id=? ORDER BY lower(t.label)", (user_id,))]


def resolve_kind(con, user_id, body: dict) -> dict:
    """A type is a built-in kind ("partner") or a custom one ("t:7"). A custom type sets kind = its base kind and
    type_id; a built-in kind clears type_id."""
    if "kind" not in body:
        return body
    k = body["kind"]
    if isinstance(k, str) and k.startswith("t:"):
        r = con.execute("SELECT id, base_kind FROM org_types WHERE id=? AND user_id=?",
                        (int(k[2:]) if k[2:].isdigit() else -1, user_id)).fetchone()
        if not r:
            raise EditError(400, "No such company type")
        return {**body, "kind": r["base_kind"], "type_id": r["id"]}
    if k not in ORG_KINDS:
        raise EditError(400, "type must be one of " + ", ".join(ORG_KINDS))
    return {**body, "type_id": None}


def add_org_type(con, user_id, label, base_kind="partner") -> dict:
    label = (label or "").strip()
    if not label:
        raise EditError(400, "Name is empty")
    if base_kind not in ORG_KINDS:
        raise EditError(400, "works like must be one of " + ", ".join(ORG_KINDS))
    if con.execute("SELECT 1 FROM org_types WHERE user_id=? AND lower(label)=lower(?)", (user_id, label)).fetchone():
        raise EditError(409, f"{label} already exists")
    with Tx(con):
        cur = con.execute("INSERT INTO org_types(user_id, label, base_kind) VALUES (?,?,?)", (user_id, label, base_kind))
        bump(con, user_id)
    return dict(con.execute("SELECT id, label, base_kind FROM org_types WHERE id=?", (cur.lastrowid,)).fetchone())


def update_org_type(con, user_id, tid, body: dict) -> None:
    if not con.execute("SELECT 1 FROM org_types WHERE id=? AND user_id=?", (tid, user_id)).fetchone():
        raise EditError(404, "No such company type")
    if "label" in body and not (body["label"] or "").strip():
        raise EditError(400, "Name is empty")
    if "label" in body and con.execute("SELECT 1 FROM org_types WHERE user_id=? AND lower(label)=lower(?) AND id<>?",
                                       (user_id, body["label"].strip(), tid)).fetchone():
        raise EditError(409, f"{body['label'].strip()} already exists")
    if "base_kind" in body and body["base_kind"] not in ORG_KINDS:
        raise EditError(400, "works like must be one of " + ", ".join(ORG_KINDS))
    with Tx(con):
        if "label" in body:
            con.execute("UPDATE org_types SET label=? WHERE id=?", (body["label"].strip(), tid))
        if "base_kind" in body:
            con.execute("UPDATE org_types SET base_kind=? WHERE id=?", (body["base_kind"], tid))
            con.execute("UPDATE organizations SET kind=? WHERE type_id=?", (body["base_kind"], tid))
        bump(con, user_id)


def delete_org_type(con, user_id, tid) -> None:
    """Companies of a deleted type keep its base kind."""
    with Tx(con):
        con.execute("UPDATE organizations SET type_id=NULL WHERE type_id=? AND user_id=?", (tid, user_id))
        con.execute("DELETE FROM org_types WHERE id=? AND user_id=?", (tid, user_id))
        bump(con, user_id)
