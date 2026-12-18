"""Gmail adapter interface. Read methods may be called from anywhere; WRITE methods (prefixed `_write_`) may only be
called from app/gmail/guard.py — tests/test_safety.py enforces this by scanning the source tree."""
from typing import Iterator, Protocol


class GmailAdapter(Protocol):
    mode: str            # 'fake' | 'live'
    can_write: bool      # labels / trash. Live: only with the separate gmail.modify token (Settings > Allow Gmail changes, D37)
    can_send: bool       # send an approved reply (D70): live needs the separate gmail.send token
    can_draft: bool      # drafts only (D31): live needs the separate gmail.compose token

    # ---- read ----
    def profile(self) -> dict: ...
    def list_labels(self) -> list[dict]: ...
    def iter_thread_ids(self, query: str) -> Iterator[str]: ...
    def get_thread(self, thread_id: str) -> dict: ...          # Gmail threads.get format=full
    def get_message(self, message_id: str) -> dict: ...        # messages.get format=full, one quick try (the user waits)
    def get_attachment(self, message_id: str, attachment_id: str) -> dict: ...   # messages.attachments.get: {data, size}
    def history_since(self, history_id: str, page_token: str | None = None) -> dict | None: ...  # None = expired

    # ---- write (guard.py only) ----
    def _write_modify_messages(self, ids: list[str], add: list[str], remove: list[str]) -> None: ...
    def _write_trash_message(self, msg_id: str) -> None: ...
    def _write_untrash_message(self, msg_id: str) -> None: ...                       # Undo of a trash (D78)
    def _write_delete_draft(self, draft_id: str) -> None: ...                        # Undo of a saved draft (D78)
    def _write_create_draft(self, thread_id: str, to: list[str], cc: list[str], subject: str, body: str,
                            in_reply_to: str | None, references: str | None) -> str: ...
    def _write_update_draft(self, draft_id: str, to: list[str], cc: list[str], subject: str, body: str,
                            in_reply_to: str | None, references: str | None, thread_id: str | None = None) -> str: ...
    def _write_deliver(self, thread_id: str, to: list[str], cc: list[str], subject: str, body: str,
                       in_reply_to: str | None, references: str | None, files: list[tuple[str, str, bytes]] = ()) -> str: ...   # SENDS the email; returns its id
    def list_draft_ids(self, thread_id: str) -> list[str]: ...


class WritesNotAllowed(RuntimeError):
    pass


class GmailBusy(RuntimeError):
    """A click's Gmail read was refused (too many requests) or got no answer; nothing was changed. Try again shortly."""


class NotSent(RuntimeError):
    """The email certainly did not go out (refused by Gmail, or failed before the call)."""
