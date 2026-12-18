"""The user's own short note on a conversation (R219, 047): Review card + conversation page. App only, never Gmail."""
from .crm import EditError

MAX = 500


def note_map(con, user_id):
    """{gmail_thread_id: {note, updated_at}} for every conversation with a note (NoteTag.jsx loads it once)."""
    return {r["gmail_thread_id"]: {"note": r["note"], "updated_at": r["updated_at"]}
            for r in con.execute("SELECT gmail_thread_id, note, updated_at FROM thread_notes WHERE user_id=?", (user_id,))}


def save(con, user_id, gid, note):
    """Set the note; empty text removes it. Returns the saved note or None."""
    gid = (gid or "").strip()
    if not gid:
        raise EditError(400, "Which conversation?")
    note = (note or "").strip()
    if len(note) > MAX:
        raise EditError(400, f"Keep the note short (up to {MAX} characters).")
    if not note:
        con.execute("DELETE FROM thread_notes WHERE user_id=? AND gmail_thread_id=?", (user_id, gid))
        return None
    con.execute("INSERT INTO thread_notes(user_id, gmail_thread_id, note) VALUES (?,?,?) "
                "ON CONFLICT(user_id, gmail_thread_id) DO UPDATE SET note=excluded.note, updated_at=datetime('now')",
                (user_id, gid, note))
    return note_map(con, user_id).get(gid)
