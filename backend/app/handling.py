"""Handling: the user's priority / owners / work type / topic for a conversation, and the work types they teach.
A work type ("GE maintenance") remembers how to treat similar mail; Review then suggests it for the next matching email.
App state only: never writes to Gmail."""
import re

from . import tasklink, topics
from .classify import domain

PRIOS = ("P1", "P2", "P3")
ACTIONS = ("reply", "follow", "keep", "latest", "handled", "trash")


def _names(s) -> str:
    """'nancy,  Nikunj ,' -> 'nancy, Nikunj' (order kept, duplicates dropped)."""
    parts = [p.strip() for p in re.split(r"[,;]", s or "") if p.strip()]
    return ", ".join(dict.fromkeys(parts))


def _prio(p):
    return p if p in PRIOS else None


def bracket_tag(subject: str) -> str:
    """'FW: [PC-VERIFICATION] 1st Follow-Up' -> 'PC-VERIFICATION': a good default word to match on."""
    m = re.search(r"\[([^\]]{3,40})\]", subject or "")
    return m[1].strip() if m else ""


def work_types(con, user_id) -> list[dict]:
    rows = [dict(r) for r in con.execute(
        "SELECT w.*, t.title topic_title FROM work_types w LEFT JOIN topics t ON t.user_id=w.user_id AND t.key=w.topic_key "
        "WHERE w.user_id=? ORDER BY w.name COLLATE NOCASE", (user_id,))]
    return rows


def match(types: list[dict], from_email: str, subject: str, body: str) -> dict | None:
    """Best enabled work type for an email: domain and words must both hold where set; more conditions + more uses win."""
    d = domain((from_email or "").lower())
    text = f"{subject or ''}\n{body or ''}".lower()
    best, score = None, None
    for w in types:
        if not w["enabled"]:
            continue
        dom = (w["match_domain"] or "").lower().lstrip("@")
        words = [x.strip().lower() for x in (w["match_words"] or "").split(",") if x.strip()]
        if not dom and not words:
            continue
        if dom and not (d == dom or d.endswith("." + dom)):
            continue
        if words and not any(x in text for x in words):
            continue
        s = (bool(dom) + bool(words), w["uses"])
        if score is None or s > score:
            best, score = w, s
    return best


def for_threads(con, user_id, gids) -> dict:
    gids = list(gids)
    if not gids:
        return {}
    q = ",".join("?" * len(gids))
    return {r["gmail_thread_id"]: dict(r) for r in con.execute(
        f"SELECT h.*, w.name work_type FROM thread_handling h LEFT JOIN work_types w ON w.id=h.work_type_id "
        f"WHERE h.user_id=? AND h.gmail_thread_id IN ({q})", [user_id, *gids])}


def topic_map(con, user_id) -> dict:
    """{gmail_thread_id: [{id, key, title, icon}]}: the topics each conversation was added to (not taken out), as on its page."""
    out = {}
    for r in con.execute("SELECT tt.gmail_thread_id gid, t.id, t.key, t.title, t.icon FROM topic_threads tt JOIN topics t ON t.id=tt.topic_id "
                         "WHERE t.user_id=? AND tt.excluded=0 ORDER BY t.title", (user_id,)):
        out.setdefault(r["gid"], []).append({"id": r["id"], "key": r["key"], "title": r["title"], "icon": r["icon"]})
    return out


def apply_to(item: dict, handled: dict | None, wt: dict | None):
    """Put the user's own handling (or a taught work type's suggestion) on a Review item. Mutates item."""
    if handled:
        item["handling"] = {"priority": handled["priority"], "owners": handled["owners"], "work_type": handled["work_type"]}
        if handled["priority"]:
            item["priority"] = handled["priority"]
        if handled["owners"]:
            item["owner"] = handled["owners"]
        return
    if not wt:
        return
    item["suggested"] = {k: wt[k] for k in ("id", "name", "priority", "owners", "topic_key", "topic_title", "action", "uses", "note")}
    if wt["priority"]:
        item["priority"] = wt["priority"]
    if wt["owners"]:
        item["owner"] = wt["owners"]
        if not item.get("replied_ms"):                     # already answered: nothing next
            item["next_action"] = item.get("next_action") or f"{wt['owners']} to handle."
    if wt["action"] in ACTIONS and item["disposition"] in ("reply", "follow", "keep", "latest"):
        item["disposition"] = wt["action"]
    item["reason"] = f"Looks like {wt['name']} (you taught this). " + item["reason"]


def save(con, user_id, mailbox_id, gid, *, priority=None, owners="", work_type=None, topic=None,
         remember=False, match_domain=None, match_words="", action=None, subject="", source_message_id=None):
    """Store the user's handling for one conversation: priority, owners, work type, topic link, task.
    remember=True also saves / updates the work type so the next similar email is recognised."""
    t = con.execute("SELECT id, org_id, subject FROM threads WHERE mailbox_id=? AND gmail_thread_id=?", (mailbox_id, gid)).fetchone()
    if not t:
        raise ValueError("No such conversation")
    priority, owners = _prio(priority), _names(owners)
    action = action if action in ACTIONS else None
    name = (work_type or "").strip()
    topic = (topic or "").strip()

    topic_key = None
    if topic:
        topic_key = topics.find_key(con, user_id, topic)
        if topic_key:
            tid = con.execute("SELECT id FROM topics WHERE user_id=? AND key=?", (user_id, topic_key)).fetchone()[0]
            con.execute("INSERT INTO topic_threads(topic_id,gmail_thread_id,excluded) VALUES (?,?,0) "
                        "ON CONFLICT(topic_id,gmail_thread_id) DO UPDATE SET excluded=0", (tid, gid))
        else:      # a new topic made of this conversation (no AI here; learn it later on the Topics screen)
            r = topics.learn(con, user_id, mailbox_id, topic, "", use_ai=False, pin=[gid])
            topic_key = r["topic"]["key"] if r.get("ok") else None

    wid = None
    if name:
        old = con.execute("SELECT * FROM work_types WHERE user_id=? AND name=? COLLATE NOCASE", (user_id, name)).fetchone()
        if remember or not old:
            vals = (priority, owners, topic_key, action, (match_domain or "").strip().lower().lstrip("@") or None,
                    ", ".join(w.strip() for w in (match_words or "").split(",") if w.strip()))
            if old:
                con.execute("UPDATE work_types SET priority=?, owners=?, topic_key=?, action=?, match_domain=?, match_words=?, "
                            "uses=uses+1, enabled=1, updated_at=strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE id=?", (*vals, old["id"]))
                wid = old["id"]
            else:
                wid = con.execute("INSERT INTO work_types(user_id,name,priority,owners,topic_key,action,match_domain,match_words,"
                                  "uses,enabled) VALUES (?,?,?,?,?,?,?,?,1,?)",
                                  (user_id, name, *vals, 1 if remember else 0)).lastrowid
        else:
            wid = old["id"]
            con.execute("UPDATE work_types SET uses=uses+1 WHERE id=?", (wid,))

    con.execute("INSERT INTO thread_handling(user_id,gmail_thread_id,priority,owners,work_type_id) VALUES (?,?,?,?,?) "
                "ON CONFLICT(user_id,gmail_thread_id) DO UPDATE SET priority=excluded.priority, owners=excluded.owners, "
                "work_type_id=excluded.work_type_id, updated_at=strftime('%Y-%m-%dT%H:%M:%SZ','now')",
                (user_id, gid, priority, owners, wid))

    task_id = None
    if owners or name:     # assigned work = a task (one per conversation from Review)
        title = (f"{name}: " if name else "") + (subject or t["subject"] or "(no subject)")
        key = "review:" + gid
        row = con.execute("SELECT id FROM tasks WHERE user_id=? AND dedup_key=?", (user_id, key)).fetchone()
        open_task = None if row else tasklink.find_open(con, user_id, t["id"])
        if open_task:          # the conversation already has an open task (maybe on an earlier thread): update that one
            task_id = tasklink.update(con, open_task, thread_id=t["id"], source_message_id=source_message_id, priority=priority)
            con.execute("UPDATE tasks SET owner=COALESCE(?, owner) WHERE id=?", (owners or None, task_id))
        elif row:
            task_id = row[0]
            con.execute("UPDATE tasks SET title=?, owner=?, priority=COALESCE(?, priority), "
                        "updated_at=strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE id=?", (title, owners or None, priority, task_id))
        else:
            task_id = con.execute("INSERT INTO tasks(user_id,thread_id,source_message_id,org_id,title,priority,owner,dedup_key) "
                                  "VALUES (?,?,?,?,?,?,?,?)", (user_id, t["id"], source_message_id, t["org_id"], title,
                                                              priority or "P2", owners or None, key)).lastrowid
    return {"gmail_thread_id": gid, "priority": priority, "owners": owners, "work_type_id": wid, "work_type": name or None,
            "topic_key": topic_key, "task_id": task_id, "remembered": bool(name and remember)}


def options(con, user_id, internal_domains=()) -> dict:
    """What the Handle panel offers: work types, topics, and names to assign (team first)."""
    people = [r[0] for r in con.execute(
        "SELECT DISTINCT p.name FROM people p JOIN person_emails e ON e.person_id=p.id WHERE p.user_id=? AND "
        "(" + (" OR ".join("e.email LIKE ?" for _ in internal_domains) or "0") + ") ORDER BY p.name",
        [user_id, *("%@" + d for d in internal_domains)])]
    return {"work_types": work_types(con, user_id),
            "topics": [dict(r) for r in con.execute("SELECT key, title FROM topics WHERE user_id=? ORDER BY title", (user_id,))],
            "people": people}


def update_type(con, user_id, wid, body: dict):
    sets = {"name": (body.get("name") or "").strip() or None, "match_domain": (body.get("match_domain") or "").strip().lower() or None,
            "match_words": body.get("match_words"), "priority": _prio(body.get("priority")), "owners": _names(body.get("owners")),
            "topic_key": body.get("topic_key") or None, "action": body.get("action") if body.get("action") in ACTIONS else None,
            "note": body.get("note"), "enabled": 1 if body.get("enabled", True) else 0}
    for k, v in sets.items():
        if k in body and not (k == "name" and v is None):
            con.execute(f"UPDATE work_types SET {k}=?, updated_at=strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE id=? AND user_id=?",
                        (v, wid, user_id))
