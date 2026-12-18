"""Turn a Gmail API message resource (format=full) into a flat dict. Used by both the fake and the live adapter."""
import base64
import html
import re
from email.utils import getaddresses, parseaddr

from ..attachments import listing

_TAG = re.compile(r"<[^>]+>")
_WS = re.compile(r"[ \t]+")


def _b64(data: str) -> str:
    if not data:
        return ""
    pad = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + pad).decode("utf-8", errors="replace")


def _walk(part, out):
    mt = part.get("mimeType", "")
    body = part.get("body", {}) or {}
    if mt == "text/plain" and body.get("data"):
        out.setdefault("plain", []).append(_b64(body["data"]))
    elif mt == "text/html" and body.get("data"):
        out.setdefault("html", []).append(_b64(body["data"]))
    for p in part.get("parts", []) or []:
        _walk(p, out)


def html_to_text(h: str) -> str:
    h = re.sub(r"(?is)<(script|style|head).*?</\1>", " ", h)
    h = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</li>|</tr>", "\n", h)
    t = html.unescape(_TAG.sub(" ", h))
    return "\n".join(_WS.sub(" ", l).strip() for l in t.splitlines() if l.strip())


def _stub(plain: str, html_text: str, subject: str = "") -> bool:
    """The text/plain part is only a stub (e.g. Stripe / Supabase invoices put just the subject there) while the HTML
    part holds the email: use the HTML text then (R161)."""
    p = len(plain.strip())
    if p >= 300 or len(html_text) <= p:
        return False
    return plain.strip() == subject.strip() or len(html_text) > 3 * max(p, 1)


def split_quoted(text: str) -> tuple[str, str]:
    """(new text, quoted / forwarded history). The history is kept apart: analysis sees only the new text."""
    out, old = [], []
    lines = text.splitlines()
    for i, line in enumerate(lines):
        s = line.strip()
        if s.startswith(">"):
            old.append(re.sub(r"^(\s*>)+ ?", "", line))
            continue
        if re.match(r"^(On .{5,200} wrote:|-----\s*Original Message\s*-----|From: .+@.+)$", s):
            old += [re.sub(r"^(\s*>)+ ?", "", x) for x in lines[i:]]
            break
        out.append(line)
    return "\n".join(out).strip(), "\n".join(old).strip()


def strip_quoted(text: str) -> str:
    """Drop the quoted reply history ("On ... wrote:" and '>' lines) so analysis sees only the new text."""
    return split_quoted(text)[0]


def parse_message(m: dict) -> dict:
    payload = m.get("payload", {}) or {}
    headers = {h["name"].lower(): h["value"] for h in payload.get("headers", [])}
    parts = {}
    _walk(payload, parts)
    plain = "\n".join(parts.get("plain") or [])
    html_text = html_to_text("\n".join(parts["html"])) if parts.get("html") else ""
    body = plain if plain.strip() and not _stub(plain, html_text, headers.get("subject", "")) else html_text or plain
    new_text, quoted = split_quoted(body)
    from_name, from_email = parseaddr(headers.get("from", ""))
    return {
        "gmail_message_id": m["id"],
        "gmail_thread_id": m["threadId"],
        "label_ids": list(m.get("labelIds", []) or []),
        "internal_ms": int(m.get("internalDate", 0)),
        "from_email": (from_email or "").lower(),
        "from_name": from_name or from_email,
        "to_emails": [e.lower() for _, e in getaddresses([headers.get("to", "")]) if e],
        "cc_emails": [e.lower() for _, e in getaddresses([headers.get("cc", "")]) if e],
        "reply_to": parseaddr(headers.get("reply-to", ""))[1].lower() or None,
        "subject": headers.get("subject", ""),
        "snippet": html.unescape(m.get("snippet", "")),
        "body_text": new_text[:20000],
        "quoted_text": quoted[:60000],
        "full_text": body.replace("\r\n", "\n").strip()[:100000],     # the email as written, history included (reply quote)
        "references": " ".join((headers.get("references") or "").split()) or None,
        "rfc_message_id": headers.get("message-id"),
        "in_reply_to": headers.get("in-reply-to"),
        "list_unsubscribe": bool(headers.get("list-unsubscribe")),
        "list_id": headers.get("list-id"),
        "precedence": (headers.get("precedence") or "").lower(),
        "auto_submitted": (headers.get("auto-submitted") or "no").lower(),
        "attachments": listing(m),                                    # [{id, name, mime, size}] (R152)
    }


def _when(ms: int) -> str:
    from datetime import datetime
    d = datetime.fromtimestamp(ms / 1000)
    h = d.hour % 12 or 12
    return f"{d:%a}, {d:%b} {d.day}, {d.year} at {h}:{d:%M} {'AM' if d.hour < 12 else 'PM'}"


def history_block(parent: dict, earlier=()) -> str:
    """The conversation under a reply or forward, as Gmail writes it: "On <date> <name> <email> wrote:" and the email
    with '> '. An email that carries no history of its own (e.g. sent without a quote) gets the emails before it
    nested under it, so the reader never loses the context. `earlier`: the older emails, newest first."""
    def block(m, rest):
        text = m.get("full_text") or m.get("body_text") or ""
        if rest and not (m.get("quoted_text") or "").strip():
            text = (text + "\n\n" if text else "") + block(rest[0], rest[1:])
        who = m.get("from_name") or m["from_email"]
        who = f"{who} <{m['from_email']}>" if who != m["from_email"] else f"<{m['from_email']}>"
        return f"On {_when(m['internal_ms'])} {who} wrote:\n" + "\n".join(
            ">" + (" " + l if l and not l.startswith(">") else l) for l in text.splitlines())
    return block(parent, list(earlier))


def older_than(msgs, parent):
    """The real (not draft) emails before `parent`, newest first."""
    return sorted((m for m in msgs if "DRAFT" not in m["label_ids"] and m["internal_ms"] < parent["internal_ms"]),
                  key=lambda m: -m["internal_ms"])
