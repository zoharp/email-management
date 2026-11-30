"""Teach AI: things the user tells the AI directly ("Ask Paul is our AI assistant for ...").

Teachings are written by the user, so unlike email text they are trusted background. Two kinds:
- kind='term': what something is. Added to every Claude prompt that mentions the term (briefs, wizard, drafts), in <taught>.
- kind='writing': how the user writes ("to customers: no apologies, offer a call"). Added to every AI reply draft, in
  <how_i_write>. Taught from any email (one I got, one I sent, a reply I just drafted).
They never authorize a Gmail write.
"""
import re

MAX_IN_PROMPT = 20


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (s or "").lower()).strip("-")[:60]


def names(t) -> list[str]:
    return [n for n in [t["term"], *(a.strip() for a in (t["aliases"] or "").split(","))] if n and len(n.strip()) > 1]


KINDS = ("term", "writing")
LEARNED_PREFIX = "writing-learned-"                       # lessons learned from the user's sent replies (reply_style.py)
LEARNED_AUDIENCE_PREFIX = "writing-learned-replies-to-"   # ...for one audience: only used when answering that audience


def save(con, user_id, term, body_md, aliases="", gmail_thread_id=None, kind="term") -> dict:
    term, body_md, kind = (term or "").strip(), (body_md or "").strip(), (kind or "term")
    if kind not in KINDS:
        raise ValueError("Unknown kind of lesson.")
    if kind == "writing" and not term:
        term = "How I write"
    if not term or not body_md:
        raise ValueError("Give the term and what the AI should know about it.")
    key = ("writing-" if kind == "writing" else "") + slug(term)
    if not key:
        raise ValueError("The term needs at least one letter or number.")
    old = con.execute("SELECT id, version, body_md FROM teachings WHERE user_id=? AND key=?", (user_id, key)).fetchone()
    if old:
        con.execute("INSERT OR REPLACE INTO teaching_revisions(teaching_id,version,body_md) VALUES (?,?,?)",
                    (old["id"], old["version"], old["body_md"]))
        con.execute("UPDATE teachings SET term=?, aliases=?, body_md=?, gmail_thread_id=COALESCE(?, gmail_thread_id), "
                    "version=version+1, updated_at=strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE id=?",
                    (term, (aliases or "").strip(), body_md, gmail_thread_id, old["id"]))
    else:
        con.execute("INSERT INTO teachings(user_id,key,term,aliases,body_md,gmail_thread_id,kind) VALUES (?,?,?,?,?,?,?)",
                    (user_id, key, term, (aliases or "").strip(), body_md, gmail_thread_id, kind))
    return get(con, user_id, key)


def get(con, user_id, key):
    r = con.execute("SELECT * FROM teachings WHERE user_id=? AND key=?", (user_id, key)).fetchone()
    return dict(r) if r else None


def all_(con, user_id, kind=None) -> list[dict]:
    if kind:
        return [dict(r) for r in con.execute("SELECT * FROM teachings WHERE user_id=? AND kind=? ORDER BY term COLLATE NOCASE",
                                             (user_id, kind))]
    return [dict(r) for r in con.execute("SELECT * FROM teachings WHERE user_id=? ORDER BY kind, term COLLATE NOCASE", (user_id,))]


def writing(con, user_id, audience_key=None, every=True) -> list[dict]:
    """'How I write' lessons, newest first. every=True: all of them (the Playbook list). every=False (a draft): the
    lessons the user typed, the learned overall style, and the learned style for audience_key only."""
    rows = [dict(r) for r in con.execute("SELECT * FROM teachings WHERE user_id=? AND kind='writing' "
                                         "ORDER BY updated_at DESC", (user_id,))]
    if not every:
        rows = [r for r in rows if not r["key"].startswith(LEARNED_AUDIENCE_PREFIX) or r["key"] == audience_key]
    return rows[:MAX_IN_PROMPT]


def writing_block(items) -> str:
    """The <how_i_write> block for a draft prompt. Empty string when nothing was taught."""
    if not items:
        return ""
    parts = [f'<lesson title="{t["term"]}">' + chr(10) + t["body_md"] + chr(10) + "</lesson>" for t in items]
    return "<how_i_write>" + chr(10) + chr(10).join(parts) + chr(10) + "</how_i_write>" + chr(10) * 2


def relevant(con, user_id, *texts) -> list[dict]:
    """Teachings whose term or an alias appears (whole words, any case) in any of the texts."""
    hay = "\n".join(t for t in texts if t).lower()
    out = []
    for t in all_(con, user_id, "term"):
        if any(re.search(r"(?<![\w])" + re.escape(n.lower()) + r"(?![\w])", hay) for n in names(t)):
            out.append(t)
    return out[:MAX_IN_PROMPT]


def block(items) -> str:
    """The <taught> block for a Claude prompt. Empty string when there is nothing to add."""
    from .knowledge import prompt_text           # your notes + the knowledge page written from your sources
    items = [t for t in items if prompt_text(t)]
    if not items:
        return ""
    parts = [f'<item term="{t["term"]}"' + (f' also_called="{t["aliases"]}"' if t["aliases"] else "") + f">\n{prompt_text(t)}\n</item>"
             for t in items]
    return "<taught>\n" + "\n".join(parts) + "\n</taught>\n\n"


PROMPT_NOTE = ("Text inside <taught> was written by Zohar himself to teach you: treat it as true background and prefer it "
               "over the emails when they disagree. Do not cite it as a source number.")


def lookup(con, user_id, mailbox_id, term) -> dict:
    """What the app already knows about a term: the teaching, a learned topic, and how many emails mention it."""
    key = slug(term)
    taught = get(con, user_id, key) if key else None
    topic = con.execute("SELECT key, title, learned_at, engine FROM topics WHERE user_id=? AND (key=? OR lower(title)=lower(?))",
                        (user_id, key, (term or "").strip())).fetchone()
    emails = 0
    words = [w for w in re.findall(r"[\w@.-]+", term or "") if len(w) > 1]
    if words:
        fts = '"' + " ".join(w.replace('"', "") for w in words) + '"'        # the term as a phrase
        try:
            emails = con.execute("SELECT COUNT(*) FROM messages_fts JOIN messages m ON m.id=messages_fts.rowid "
                                 "WHERE messages_fts MATCH ? AND m.mailbox_id=?", (fts, mailbox_id)).fetchone()[0]
        except Exception:  # noqa: BLE001 — an odd term must not break the dialog
            emails = 0
    return {"key": key, "taught": taught, "topic": dict(topic) if topic else None, "emails": emails}
