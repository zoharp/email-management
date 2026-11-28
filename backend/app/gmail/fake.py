"""In-memory Gmail with the same resource shapes as the Gmail REST API. Every write is recorded in `write_log`."""
import base64
import copy
import itertools
import re

from .base import WritesNotAllowed  # noqa: F401  (re-export for callers)


def _hdr(msg, name):
    for h in msg["payload"]["headers"]:
        if h["name"].lower() == name.lower():
            return h["value"]
    return ""


class FakeGmail:
    mode = "fake"
    can_write = True

    def __init__(self, email: str, labels: list[dict], messages: list[dict]):
        self.email = email
        self.labels = {l["id"]: dict(l) for l in labels}
        self.messages = {m["id"]: copy.deepcopy(m) for m in messages}
        self.drafts: dict[str, dict] = {}
        self.write_log: list[tuple] = []
        self.history_id = 1000
        self._ids = itertools.count(1)
        self.fail_next: dict[str, int] = {}   # test hook: method name -> remaining failures

    # ---------- read ----------
    def profile(self):
        return {"emailAddress": self.email, "historyId": str(self.history_id), "messagesTotal": len(self.messages)}

    def list_labels(self):
        return list(self.labels.values())

    def iter_thread_ids(self, query: str = ""):
        """Supports the query subset the app uses: after:YYYY/MM/DD before:YYYY/MM/DD -in:spam -in:trash label:X."""
        import datetime as dt
        after = before = None
        m = re.search(r"after:(\d{4})/(\d{2})/(\d{2})", query)
        if m:
            after = dt.datetime(*map(int, m.groups()), tzinfo=dt.timezone.utc).timestamp() * 1000
        m = re.search(r"before:(\d{4})/(\d{2})/(\d{2})", query)
        if m:
            before = dt.datetime(*map(int, m.groups()), tzinfo=dt.timezone.utc).timestamp() * 1000
        seen = []
        for msg in sorted(self.messages.values(), key=lambda x: -int(x["internalDate"])):
            t = int(msg["internalDate"])
            labels = msg.get("labelIds", [])
            if after and t < after or before and t >= before:
                continue
            if "-in:spam" in query and "SPAM" in labels or "-in:trash" in query and "TRASH" in labels:
                continue
            if "DRAFT" in labels:
                continue
            if msg["threadId"] not in seen:
                seen.append(msg["threadId"])
        yield from seen

    def get_thread(self, thread_id):
        msgs = sorted((copy.deepcopy(m) for m in self.messages.values() if m["threadId"] == thread_id),
                      key=lambda x: int(x["internalDate"]))
        if not msgs:
            raise KeyError(thread_id)
        return {"id": thread_id, "historyId": str(self.history_id), "messages": msgs}

    def history_since(self, history_id):
        return {"historyId": str(self.history_id), "history": []}

    def list_draft_ids(self, thread_id):
        return [d for d, v in self.drafts.items() if v["threadId"] == thread_id]

    # ---------- write (guard.py only) ----------
    def _maybe_fail(self, name):
        if self.fail_next.get(name):
            self.fail_next[name] -= 1
            raise RuntimeError(f"simulated failure in {name}")

    def _write_modify_messages(self, ids, add, remove):
        self._maybe_fail("modify")
        for i in ids:
            labels = self.messages[i].setdefault("labelIds", [])
            for a in add:
                if a not in labels:
                    labels.append(a)
            self.messages[i]["labelIds"] = [l for l in labels if l not in remove]
        self.history_id += 1
        self.write_log.append(("modify", tuple(ids), tuple(add), tuple(remove)))

    def _write_trash_message(self, msg_id):
        self._maybe_fail("trash")
        labels = [l for l in self.messages[msg_id].get("labelIds", []) if l != "INBOX"]
        self.messages[msg_id]["labelIds"] = labels + ["TRASH"]
        self.history_id += 1
        self.write_log.append(("trash", msg_id))

    def _write_create_draft(self, thread_id, to, cc, subject, body, in_reply_to, references):
        self._maybe_fail("draft")
        did = f"r-{next(self._ids)}"
        self.drafts[did] = {"threadId": thread_id, "to": to, "cc": cc, "subject": subject, "body": body,
                            "inReplyTo": in_reply_to, "references": references}
        self.history_id += 1
        self.write_log.append(("draft_create", did, thread_id))
        return did

    def _write_update_draft(self, draft_id, to, cc, subject, body, in_reply_to, references):
        self.drafts[draft_id].update({"to": to, "cc": cc, "subject": subject, "body": body})
        self.write_log.append(("draft_update", draft_id))
        return draft_id

    # ---------- test helpers (simulate the outside world, not app writes) ----------
    def external_add_message(self, msg: dict):
        self.messages[msg["id"]] = copy.deepcopy(msg)
        self.history_id += 1


def b64(text: str) -> str:
    return base64.urlsafe_b64encode(text.encode()).decode().rstrip("=")
