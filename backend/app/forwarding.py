"""What a forward contains (D74): the user's note, the original email as plain text, and its attachments.
Reads only. Sending stays in sending.py, with the same preview, one-time token and single path as a reply (D70)."""
import base64
import re

from .actions import _emails, references
from .gmail.parse import history_block, older_than
from .gmail.parse import _b64, html_to_text

MAX_BYTES = 18_000_000        # attachments grow by a third when encoded; Gmail refuses an email over 25 MB
_LINK = re.compile(r"""(?is)<a\b[^>]*?\bhref\s*=\s*["'](https?://[^"'<>]+)["'][^>]*>(.*?)</a>""")


def _html(h):
    """Plain text that keeps the web links: text (address)."""
    def link(m):
        return m.group(2) if m.group(1) in m.group(2) else f"{m.group(2)} ({m.group(1)})"
    return html_to_text(_LINK.sub(link, h))


def _read(p, files):
    """Text of one MIME part; everything that is not text goes to `files`."""
    mt, body, kids = p.get("mimeType", ""), p.get("body") or {}, p.get("parts") or []
    if kids and not body.get("attachmentId"):
        got = [(k.get("mimeType"), _read(k, files)) for k in kids]
        texts = [t for _, t in got if t.strip()]
        if mt == "multipart/alternative":                       # the same text in several formats: one is enough
            plain = [t for m, t in got if m == "text/plain" and t.strip()]
            return (plain or texts[-1:] or [""])[0]
        return "\n\n".join(texts)
    if not (body.get("attachmentId") or body.get("data")):
        return ""
    if not p.get("filename") and body.get("data") and mt in ("text/plain", "text/html"):
        return _b64(body["data"]) if mt == "text/plain" else _html(_b64(body["data"]))
    name = " ".join((p.get("filename") or "").split())
    if not name:
        ext = {"text/calendar": "ics", "message/rfc822": "eml", "text/html": "html", "text/plain": "txt"}.get(mt)
        name = f"attachment-{len(files) + 1}" + (f".{ext}" if ext else "")
    files.append({"id": str(p.get("partId") or f"n{len(files)}"), "name": name, "mime": mt, "size": int(body.get("size") or 0), "part": p})
    return ""


def read(raw_msg):
    files = []
    text = _read(raw_msg.get("payload") or {}, files)
    return text.replace("\r\n", "\n").strip(), files


def payload(raw_msg, parent, note, to, cc, skip=None, thread=()):
    """(payload as stored in the outbox, every attachment of the email with `on`). When the email carries no history of
    its own, the conversation before it follows, quoted (R151): the reader gets the context."""
    to = _emails(to)
    cc = [e for e in _emails(cc) if e not in to]
    if not to:
        raise ValueError("Add at least one person in To.")
    heads = {h["name"].lower(): " ".join(h["value"].split()) for h in raw_msg["payload"].get("headers", [])}
    text, files = read(raw_msg)
    lines = ["---------- Forwarded message ---------"]
    lines += [f"{k}: {heads[k.lower()]}" for k in ("From", "Date", "Subject", "To", "Cc") if heads.get(k.lower())]
    before = older_than(thread, parent)
    if before and not (parent.get("quoted_text") or "").strip():
        text = (text + "\n\n" if text else "") + history_block(before[0], before[1:])
    body = (note.strip() + "\n\n" if note.strip() else "") + "\n".join(lines) + "\n\n" + text
    skip = {str(x) for x in skip or []}
    shown = [{**{k: f[k] for k in ("id", "name", "mime", "size")}, "on": f["id"] not in skip} for f in files]
    subj = parent["subject"]
    if not re.match(r"(?i)\s*fwd?\s*:", subj):
        subj = "Fwd: " + subj
    return {"kind": "forward", "to": to, "cc": cc, "subject": subj, "body": body,
            "in_reply_to": parent["rfc_message_id"], "references": references(parent),
            "files": [{k: f[k] for k in ("id", "name", "mime", "size")} for f in shown if f["on"]]}, shown


def too_big(p):
    return sum(f["size"] for f in p.get("files", [])) > MAX_BYTES


def load(adapter, raw_msg, wanted):
    """The attachments the user was shown, as (name, mime, bytes). Attachment ids change on every read, so each is found
    by its part. Anything missing or different raises: a forward never goes out with a file less than was shown."""
    have = {f["id"]: f for f in read(raw_msg)[1]}
    out = []
    for w in wanted:
        f = have.get(w["id"])
        if not f or any(f[k] != w[k] for k in ("name", "mime", "size")):
            raise ValueError("attachment changed")
        b = f["part"]["body"]
        data = b.get("data") or adapter.get_attachment(raw_msg["id"], b["attachmentId"])["data"]
        data = base64.urlsafe_b64decode(data + "=" * (-len(data) % 4))
        if not data and w["size"]:
            raise ValueError("attachment is empty")
        out.append((w["name"], w["mime"], data))
    return out
