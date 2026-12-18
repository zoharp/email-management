"""Bring the local copy up to date with Gmail — READ-ONLY. One entry point for the app (Scan now button, auto-update)
and the CLI (scan.py).

  * There is a history cursor from a finished scan  -> only what changed since then (history API, cheap).
  * Gmail dropped that history (~1 week)             -> re-read every conversation with mail since the last scan date.
  * Never scanned                                    -> the window since SCAN_SINCE, resuming what is already saved.
"""
import datetime as dt
import os

from .sync import HistoryExpired, run_sync, run_update

SCAN_SINCE = os.getenv("SCAN_SINCE", "2026-09-01")   # default window (user, 2026-11-28)
BASE_QUERY = "-in:spam -in:trash -in:chats"


def refresh(con, gm, mailbox_id, user_id, my_emails, since: dt.date | None = None, progress=None, on_error=None,
            on_phase=None, first_days=False) -> dict:
    """first_days: the Review period (days, None = all Inbox) whose Inbox mail is read first (R227); False = no order.
    Returns the stats plus 'kind': update | catch_up | first_scan."""
    phase = on_phase or (lambda kind, text: None)
    row = con.execute("SELECT last_sync_at, history_cursor FROM mailboxes WHERE id=?", (mailbox_id,)).fetchone()
    if row and row[1]:
        phase("update", "Checking Gmail for changes")
        try:
            return {**run_update(con, gm, mailbox_id, user_id, my_emails, progress, on_error,
                                  first_days=first_days, on_phase=phase), "kind": "update"}
        except HistoryExpired:
            pass
    if row and row[0] and row[1]:
        start = dt.date.fromisoformat(row[0][:10]) - dt.timedelta(days=1)
        phase("catch_up", f"Catching up since {start:%b %d}")
        stats = run_sync(con, gm, mailbox_id, user_id, my_emails, f"after:{start:%Y/%m/%d} {BASE_QUERY}",
                         progress, on_error, skip_known=False)
        return {**stats, "kind": "catch_up"}
    start = since or dt.date.fromisoformat(SCAN_SINCE)
    phase("first_scan", f"First scan: mail since {start:%b %d, %Y}")
    stats = run_sync(con, gm, mailbox_id, user_id, my_emails, f"after:{start:%Y/%m/%d} {BASE_QUERY}",
                     progress, on_error, skip_known=True)
    return {**stats, "kind": "first_scan"}


def scanned_from(con, user_id) -> dt.date:
    """The earliest date the saved mail fully covers (the first scan's window, moved back by Scan earlier mail)."""
    r = con.execute("SELECT value FROM settings WHERE user_id=? AND key='scan_from'", (user_id,)).fetchone()
    return dt.date.fromisoformat(r[0]) if r else dt.date.fromisoformat(SCAN_SINCE)


def scan_earlier(con, gm, mailbox_id, user_id, my_emails, since: dt.date, progress=None, on_error=None,
                 on_phase=None) -> dict:
    """Read the mail between `since` and the current start (READ-ONLY). Resumes: conversations already saved are
    skipped. The history cursor is left alone, so the next update still picks up today's changes."""
    phase = on_phase or (lambda kind, text: None)
    until = scanned_from(con, user_id)
    if since >= until:
        return {"kind": "earlier", "threads": 0, "kept": 0, "failed": 0, "note": "already covered"}
    phase("earlier", f"Scanning earlier mail: {since:%b %d, %Y} to {until:%b %d, %Y}")
    stats = run_sync(con, gm, mailbox_id, user_id, my_emails,
                     f"after:{since - dt.timedelta(days=1):%Y/%m/%d} before:{until + dt.timedelta(days=1):%Y/%m/%d} {BASE_QUERY}",
                     progress, on_error, skip_known=True, set_cursor=False)
    if not stats["failed"]:   # some could not be read: keep the old start, so asking again retries only those
        con.execute("INSERT INTO settings(user_id,key,value) VALUES (?,'scan_from',?) "
                    "ON CONFLICT(user_id,key) DO UPDATE SET value=excluded.value", (user_id, since.isoformat()))
    return {**stats, "kind": "earlier"}
