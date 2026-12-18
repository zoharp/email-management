"""One open task per conversation.

A conversation is one Gmail thread, or a later thread with the same subject (Re:/Fwd: removed) and the same company.
Marking a conversation as a task again does not add a second task: the open task (Open / Waiting) is linked to the
newest thread and gets the new information in its notes. Done / Canceled tasks are never touched, so a new task
after one is done is a new task.
"""
import re

OPEN = ("Open", "Waiting")
_PRIO = {"P1": 1, "P2": 2, "P3": 3}


def conv_subject(subject: str | None) -> str:
    s = (subject or "").strip().lower()
    s = re.sub(r"^((re|fwd?|fw|aw|tr)\s*:\s*)+", "", s)
    return re.sub(r"\s+", " ", s).strip()


def _thread(con, thread_id):
    return con.execute("SELECT id, mailbox_id, subject, org_id, latest_ms FROM threads WHERE id=?", (thread_id,)).fetchone()


def conversation_thread_ids(con, thread_id) -> list[int]:
    """This thread and every thread of the same mailbox with the same subject and company."""
    t = _thread(con, thread_id)
    if not t:
        return [thread_id]
    subj = conv_subject(t["subject"])
    if not subj:
        return [t["id"]]
    rows = con.execute("SELECT id, subject FROM threads WHERE mailbox_id=? AND org_id IS ?", (t["mailbox_id"], t["org_id"]))
    return [r["id"] for r in rows if r["id"] == t["id"] or conv_subject(r["subject"]) == subj]


def find_open(con, user_id, thread_id):
    """The open task of this conversation (oldest first), or None."""
    if not thread_id:
        return None
    ids = conversation_thread_ids(con, thread_id)
    return con.execute(f"SELECT * FROM tasks WHERE user_id=? AND status IN ('Open','Waiting') AND thread_id IN ({','.join('?' * len(ids))}) "
                       "ORDER BY id LIMIT 1", (user_id, *ids)).fetchone()


def _newer(con, a, b) -> bool:
    """Thread a is newer than thread b."""
    ta, tb = _thread(con, a), _thread(con, b)
    return bool(ta and (not tb or (ta["latest_ms"] or 0) >= (tb["latest_ms"] or 0)))


def _add_note(notes, line):
    line = (line or "").strip()
    if not line or line in (notes or ""):
        return notes
    return (notes + "\n" if notes else "") + line


def update(con, task, thread_id=None, source_message_id=None, title=None, notes=None, priority=None, due_date=None,
           next_action=None, owner=None) -> int:
    """Put new information on an existing open task. Links it to the newest thread of the conversation."""
    new_notes = task["notes"]
    if title and title != task["title"]:
        new_notes = _add_note(new_notes, title)
    new_notes = _add_note(new_notes, notes)
    tid, src = task["thread_id"], task["source_message_id"]
    if thread_id and thread_id != tid and _newer(con, thread_id, tid):
        tid, src = thread_id, source_message_id or src
    elif thread_id == tid and source_message_id:
        src = source_message_id
    prio = task["priority"]
    if priority in _PRIO and _PRIO[priority] < _PRIO.get(prio, 9):
        prio = priority                                    # the higher priority wins
    due = task["due_date"]
    if due_date and (not due or due_date < due):
        due = due_date                                     # the earlier date wins
    con.execute("UPDATE tasks SET thread_id=?, source_message_id=?, notes=?, priority=?, due_date=?, next_action=COALESCE(?, next_action), "
                "owner=COALESCE(owner, ?), updated_at=strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE id=?",
                (tid, src, new_notes, prio, due, next_action, owner, task["id"]))
    return task["id"]


def merge_duplicates(con, user_id) -> int:
    """Clean up: open tasks of the same conversation become one (the oldest). Returns how many were merged away.
    The others are set to Canceled with a note, never deleted. Done / Canceled tasks are left alone."""
    merged, seen = 0, set()
    rows = con.execute("SELECT * FROM tasks WHERE user_id=? AND status IN ('Open','Waiting') AND thread_id IS NOT NULL ORDER BY id",
                       (user_id,)).fetchall()
    for k in rows:
        if k["id"] in seen:
            continue
        ids = conversation_thread_ids(con, k["thread_id"])
        dups = [d for d in rows if d["id"] != k["id"] and d["id"] not in seen and d["thread_id"] in ids]
        for d in dups:
            keep = con.execute("SELECT * FROM tasks WHERE id=?", (k["id"],)).fetchone()
            update(con, keep, thread_id=d["thread_id"], source_message_id=d["source_message_id"], title=d["title"],
                   notes=d["notes"], priority=d["priority"], due_date=d["due_date"], owner=d["owner"])
            if d["waiting_on"] and not keep["waiting_on"]:
                con.execute("UPDATE tasks SET waiting_on=? WHERE id=?", (d["waiting_on"], k["id"]))
            con.execute("UPDATE tasks SET status='Canceled', notes=?, updated_at=strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE id=?",
                        (_add_note(d["notes"], f"Merged into task #{k['id']} (same conversation)."), d["id"]))
            seen.add(d["id"])
            merged += 1
        seen.add(k["id"])
    return merged
