"""THE ONLY module that may call adapter `_write_*` methods (D12). tests/test_safety.py enforces it.

A write passes only if ALL hold:
  1. it belongs to an action batch the user approved with the one-time confirm token from the preview, and
  2. the adapter is fake, OR (mode is live AND the adapter has write scope AND the user switched on
     "Allow live Gmail changes" in this server run).
There is no send method anywhere: the app never sends email (D13)."""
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
                raise WritesNotAllowed("Connected with read-only access. Reconnect with write access to apply changes.")
            if not self._live_ok():
                raise WritesNotAllowed("Live Gmail changes are switched off in Settings.")

    def modify(self, approved, ids, add, remove):
        self.check(approved)
        self.adapter._write_modify_messages(ids, add, remove)

    def trash(self, approved, msg_id):
        self.check(approved)
        self.adapter._write_trash_message(msg_id)

    def create_draft(self, approved, **kw):
        self.check(approved)
        return self.adapter._write_create_draft(**kw)

    def update_draft(self, approved, draft_id, **kw):
        self.check(approved)
        return self.adapter._write_update_draft(draft_id, **kw)
