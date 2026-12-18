"""THE ONLY module that may call adapter `_write_*` methods (D12). tests/test_safety.py enforces it.

A write passes only if ALL hold:
  1. it belongs to an action batch the user approved with the one-time confirm token from the preview, and
  2. the adapter is fake, OR (mode is live AND the adapter has the separate gmail.modify token (D37) AND the user switched on
     "Allow live Gmail changes" in this server run).
Drafts (D31) need 1. plus, in live mode, the separate drafts-only permission (Settings > Allow drafts, gmail.compose).
They do not need the ALLOW switch: a draft changes no existing mail and is never sent; the user sees the exact text and
recipients and clicks Save draft for each one.
Sending (D70, replaces D13) needs the separate Settings > Allow sending permission (gmail.send) plus the user's approval
of that one email. `deliver` is called only by sending.py; batches cannot reach it.
Undo (D78) passes the same gates as the action it takes back (labels / Trash: ALLOW switch; a draft: Allow drafts), and only
for an item of an approved batch that ran, on the user's Undo click. A sent email cannot be undone."""
from .base import WritesNotAllowed


class Guard:
    def __init__(self, adapter, live_writes_allowed):
        self.adapter = adapter
        self._live_ok = live_writes_allowed   # callable -> bool (runtime switch, resets on restart)

    def check(self, batch_approved: bool):
        if not batch_approved:
            raise WritesNotAllowed("No approved batch.")
        if self.adapter.mode == "live":
            if not getattr(self.adapter, "can_write", False):
                raise WritesNotAllowed("Gmail changes are not allowed yet. Settings > Allow Gmail changes.")
            if not self._live_ok():
                raise WritesNotAllowed("Live Gmail changes are switched off in Settings.")

    def modify(self, approved, ids, add, remove):
        self.check(approved)
        self.adapter._write_modify_messages(ids, add, remove)

    def trash(self, approved, msg_id):
        self.check(approved)
        self.adapter._write_trash_message(msg_id)

    def untrash(self, approved, msg_id):
        self.check(approved)
        self.adapter._write_untrash_message(msg_id)

    def check_draft(self, batch_approved: bool):
        if not batch_approved:
            raise WritesNotAllowed("No approved batch.")
        if self.adapter.mode == "live" and not getattr(self.adapter, "can_draft", False):
            raise WritesNotAllowed("Drafts are not allowed yet. Settings > Allow drafts.")

    def create_draft(self, approved, **kw):
        self.check_draft(approved)
        return self.adapter._write_create_draft(**kw)

    def check_outgoing(self, approved: bool):
        if not approved:
            raise WritesNotAllowed("This email was not approved.")
        if not getattr(self.adapter, "can_send", False):
            raise WritesNotAllowed("Sending is not allowed yet. Settings > Allow sending.")

    def deliver(self, approved, **kw):
        self.check_outgoing(approved)
        return self.adapter._write_deliver(**kw)

    def update_draft(self, approved, draft_id, **kw):
        self.check_draft(approved)
        return self.adapter._write_update_draft(draft_id, **kw)

    def delete_draft(self, approved, draft_id):
        """Undo of a saved draft (D78): drafts.delete, never a sent message."""
        self.check_draft(approved)
        self.adapter._write_delete_draft(draft_id)
