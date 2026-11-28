"""Read-only sync: Gmail adapter -> SQLite. Never calls a write method."""
import hashlib
import json
import time

from .classify import FREEMAIL, classify_thread, domain, sender_key, subject_template
from .db import Tx
from .gmail.parse import parse_message


def ensure_user(con, email: str, name: str | None = None) -> int:
    con.execute("INSERT OR IGNORE INTO users(email, name) VALUES (?, ?)", (email, name))
    return con.execute("SELECT id FROM users WHERE email=?", (email,)).fetchone()[0]


def ensure_mailbox(con, user_id: int, email: str, mode: str, tz="America/New_York") -> int:
    con.execute("INSERT OR IGNORE INTO mailboxes(user_id, email, mode, timezone) VALUES (?,?,?,?)", (user_id, email, mode, tz))
    return con.execute("SELECT id FROM mailboxes WHERE user_id=? AND email=?", (user_id, email)).fetchone()[0]


def seed_orgs(con, user_id: int, seed) -> None:
    for key, name, kind, owner, since, domains in seed:
        con.execute("INSERT OR IGNORE INTO organizations(user_id,key,name,kind,owner,since) VALUES (?,?,?,?,?,?)",
                    (user_id, key, name, kind, owner, since))
        oid = con.execute("SELECT id FROM organizations WHERE user_id=? AND key=?", (user_id, key)).fetchone()[0]
        for d in domains:
            con.execute("INSERT OR IGNORE INTO org_domains VALUES (?,?)", (oid, d))


class _Resolver:
    def __init__(self, con, user_id, my_emails):
        self.con, self.user_id, self.my = con, user_id, {e.lower() for e in my_emails}
        self.my_domains = {domain(e) for e in self.my}
        self._org = {}
        from .playbook import Rules
        self.rules = Rules(con, user_id)

    def org_for(self, email, create):
        d = domain(email)
        if not d or d in FREEMAIL:
            return None
        if d in self._org:
            return self._org[d]
        r = self.con.execute("SELECT o.id, o.kind FROM org_domains od JOIN organizations o ON o.id=od.org_id "
                             "WHERE od.domain=? AND o.user_id=?", (d, self.user_id)).fetchone()
        if r:
            self._org[d] = (r[0], r[1])
        elif create:
            kind = "internal" if d in self.my_domains else "unknown"
            self.con.execute("INSERT OR IGNORE INTO organizations(user_id,key,name,kind) VALUES (?,?,?,?)",
                             (self.user_id, d, d, kind))
            oid = self.con.execute("SELECT id FROM organizations WHERE user_id=? AND key=?", (self.user_id, d)).fetchone()[0]
            self.con.execute("INSERT OR IGNORE INTO org_domains VALUES (?,?)", (oid, d))
            self._org[d] = (oid, kind)
        else:
            return None
        return self._org[d]

    def kind_of(self, email):
        o = self.org_for(email, create=False)
        return o[1] if o else None

    def person(self, email, name, create_org=True):
        if not email or email in self.my:
            return None
        r = self.con.execute("SELECT p.id FROM person_emails pe JOIN people p ON p.id=pe.person_id "
                             "WHERE pe.email=? AND p.user_id=?", (email, self.user_id)).fetchone()
        if r:
            if name and name != email:   # first seen as a recipient (no name) -> take the real name from their own email
                self.con.execute("UPDATE people SET name=? WHERE id=? AND name=key", (name, r[0]))
            return r[0]
        org = self.org_for(email, create_org)
        self.con.execute("INSERT OR IGNORE INTO people(user_id,key,name,org_id) VALUES (?,?,?,?)",
                         (self.user_id, email, name or email, org[0] if org else None))
        pid = self.con.execute("SELECT id FROM people WHERE user_id=? AND key=?", (self.user_id, email)).fetchone()[0]
        self.con.execute("INSERT OR IGNORE INTO person_emails(person_id,email) VALUES (?,?)", (pid, email))
        return pid


def revision(msgs) -> str:
    h = hashlib.sha1()
    for m in sorted(msgs, key=lambda x: x["gmail_message_id"]):
        h.update((m["gmail_message_id"] + ":" + ",".join(sorted(m["label_ids"])) + ";").encode())
    return h.hexdigest()[:16]


def store_thread(con, mailbox_id, res: _Resolver, raw_thread: dict) -> str | None:
    msgs = [parse_message(m) for m in raw_thread["messages"]]
    for m in msgs:
        m["direction"] = "draft" if "DRAFT" in m["label_ids"] else ("out" if m["from_email"] in res.my or "SENT" in m["label_ids"] else "in")
    real = [m for m in msgs if m["direction"] != "draft"] or msgs
    excluded = classify_thread(real, res.kind_of, res.rules.treatment if res.rules else None)
    latest = max(real, key=lambda m: m["internal_ms"])
    gid = raw_thread["id"]
    with Tx(con):
        old = con.execute("SELECT id FROM threads WHERE mailbox_id=? AND gmail_thread_id=?", (mailbox_id, gid)).fetchone()
        if old:
            for (mid,) in con.execute("SELECT id FROM messages WHERE thread_id=?", (old[0],)).fetchall():
                con.execute("INSERT INTO messages_fts(messages_fts, rowid, subject, body_text, from_name) "
                            "SELECT 'delete', id, subject, body_text, from_name FROM messages WHERE id=?", (mid,))
            con.execute("DELETE FROM messages WHERE thread_id=?", (old[0],))
        org = None
        if not excluded:
            for m in real:
                if m["direction"] == "in":
                    o = res.org_for(m["from_email"], create=True)
                    if o and o[1] != "internal":
                        org = o[0]
                        break
            if org is None:
                for m in real:
                    for e in m["to_emails"]:
                        o = res.org_for(e, create=True)
                        if o and o[1] != "internal":
                            org = o[0]
                            break
                    if org:
                        break
        con.execute(
            "INSERT INTO threads(mailbox_id,gmail_thread_id,subject,org_id,latest_message_id,latest_ms,revision,"
            "message_count,sender_key,excluded) VALUES (?,?,?,?,?,?,?,?,?,?) "
            "ON CONFLICT(mailbox_id,gmail_thread_id) DO UPDATE SET subject=excluded.subject, org_id=excluded.org_id,"
            "latest_message_id=excluded.latest_message_id, latest_ms=excluded.latest_ms, revision=excluded.revision,"
            "message_count=excluded.message_count, sender_key=excluded.sender_key, excluded=excluded.excluded",
            (mailbox_id, gid, real[0]["subject"], org, latest["gmail_message_id"], latest["internal_ms"],
             revision(msgs), len(real), sender_key(real), excluded))
        tid = con.execute("SELECT id FROM threads WHERE mailbox_id=? AND gmail_thread_id=?", (mailbox_id, gid)).fetchone()[0]
        # Excluded threads keep only their latest message, without body: enough for counts, nothing to search.
        keep = msgs if not excluded else [latest]
        for m in keep:
            pid = res.person(m["from_email"], m["from_name"]) if (m["direction"] == "in" and not excluded) else None
            if m["direction"] == "out" and not excluded:
                for e in m["to_emails"] + m["cc_emails"]:
                    res.person(e, None)
            body = m["body_text"] if not excluded else None
            cur = con.execute(
                "INSERT INTO messages(mailbox_id,gmail_message_id,thread_id,internal_ms,direction,from_email,from_name,"
                "to_emails,cc_emails,reply_to,subject,snippet,body_text,rfc_message_id,in_reply_to,person_id,is_bulk,words)"
                " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (mailbox_id, m["gmail_message_id"], tid, m["internal_ms"], m["direction"], m["from_email"], m["from_name"],
                 json.dumps(m["to_emails"]), json.dumps(m["cc_emails"]), m["reply_to"], m["subject"],
                 m["snippet"] if not excluded else None, body, m["rfc_message_id"], m["in_reply_to"], pid,
                 int(bool(m["list_unsubscribe"] or m["list_id"])), len((m["body_text"] or "").split())))
            for l in m["label_ids"]:
                con.execute("INSERT OR IGNORE INTO message_labels VALUES (?,?)", (cur.lastrowid, l))
            if not excluded:
                con.execute("INSERT INTO messages_fts(rowid, subject, body_text, from_name) VALUES (?,?,?,?)",
                            (cur.lastrowid, m["subject"], body or "", m["from_name"] or ""))
    return excluded


def collapse_repeats(con, mailbox_id, min_count=4, rules=None) -> int:
    """Threads nobody answered that repeat the same sender + subject template: keep the latest, exclude the rest.
    Senders the user marked keep / important (Playbook) or VIP are never collapsed."""
    n = 0
    rows = con.execute(
        "SELECT sender_key FROM threads t WHERE mailbox_id=? AND excluded IS NULL AND NOT EXISTS "
        "(SELECT 1 FROM messages m WHERE m.thread_id=t.id AND m.direction='out') "
        "GROUP BY sender_key HAVING COUNT(*) >= ?", (mailbox_id, min_count)).fetchall()
    for (key,) in rows:
        if rules and rules.treatment({"from_email": key.split("|", 1)[0], "subject": key.split("|", 1)[1]}) in ("keep", "important"):
            continue
        ids = [r[0] for r in con.execute(
            "SELECT id FROM threads t WHERE mailbox_id=? AND sender_key=? AND excluded IS NULL AND NOT EXISTS "
            "(SELECT 1 FROM messages m WHERE m.thread_id=t.id AND m.direction='out') "
            "AND NOT EXISTS (SELECT 1 FROM messages m WHERE m.thread_id=t.id AND m.reply_to IS NOT NULL) "
            "ORDER BY latest_ms DESC", (mailbox_id, key))]
        for tid in ids[1:]:
            con.execute("UPDATE threads SET excluded='repeat_older' WHERE id=?", (tid,))
            n += 1
    return n


def resolve_handled_label(con, mailbox_id, adapter, name="0. Handled") -> str | None:
    labels = adapter.list_labels()
    with Tx(con):
        for l in labels:
            con.execute("INSERT OR REPLACE INTO labels VALUES (?,?,?)", (mailbox_id, l["id"], l["name"]))
        hit = next((l["id"] for l in labels if l["name"] == name), None)
        con.execute("UPDATE mailboxes SET handled_label_id=? WHERE id=?", (hit, mailbox_id))
    return hit


def run_sync(con, adapter, mailbox_id, user_id, my_emails, query, progress=None) -> dict:
    resolve_handled_label(con, mailbox_id, adapter)
    res = _Resolver(con, user_id, my_emails)
    con.execute("UPDATE mailboxes SET sync_status='running' WHERE id=?", (mailbox_id,))
    stats = {"threads": 0, "kept": 0, "excluded": {}, "started": time.time()}
    for i, tid in enumerate(adapter.iter_thread_ids(query)):
        ex = store_thread(con, mailbox_id, res, adapter.get_thread(tid))
        stats["threads"] += 1
        if ex:
            stats["excluded"][ex] = stats["excluded"].get(ex, 0) + 1
        else:
            stats["kept"] += 1
        if progress and i % 100 == 0:
            progress(stats)
    stats["repeat_older"] = collapse_repeats(con, mailbox_id, rules=res.rules)
    stats["kept"] -= stats["repeat_older"]
    prof = adapter.profile()
    con.execute("UPDATE mailboxes SET sync_status='ok', last_sync_at=strftime('%Y-%m-%dT%H:%M:%SZ','now'), "
                "history_cursor=? WHERE id=?", (prof.get("historyId"), mailbox_id))
    stats["seconds"] = round(time.time() - stats.pop("started"), 1)
    return stats
