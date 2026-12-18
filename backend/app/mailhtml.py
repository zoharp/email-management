"""Formatted view of one email (D72): read from Gmail when the user asks, cleaned to an allow-list, never stored.

The result is shown only in a sandboxed frame without scripts (frontend EmailBody.jsx): the cleaning here and that frame's
CSP each block active content. Pictures inside the email come as data: URLs; pictures from the web stay https links, and
the frame's CSP blocks them until the user clicks Show images (loading one tells the sender the email was opened).
"""
import base64
import html
import re
from email.message import Message
from html.parser import HTMLParser
from urllib.parse import unquote, urlsplit

TAGS = set("a abbr address b big blockquote br caption center cite code col colgroup dd del dfn div dl dt em font h1 h2 h3 h4 "
           "h5 h6 hr i img ins kbd li mark ol p pre q s samp small span strike strong sub sup table tbody td tfoot th thead tr "
           "tt u ul var wbr".split())
VOID = {"br", "col", "hr", "img", "wbr"}
DROP = {"script", "title", "iframe", "object", "noscript", "template", "textarea", "select", "svg", "math", "xmp",
        "noembed", "noframes", "audio", "video", "canvas"}             # dropped with everything inside
ATTRS = {"align", "alt", "bgcolor", "border", "cellpadding", "cellspacing", "class", "color", "colspan", "dir", "face", "height",
         "lang", "rowspan", "size", "span", "start", "style", "title", "type", "valign", "width"}
IMAGES = {"image/png", "image/jpeg", "image/jpg", "image/gif", "image/webp", "image/bmp"}   # no SVG
MAX_INLINE = 10 * 1024 * 1024
_URL = re.compile(r"""(https?://[^\s<>"']+|(?<![\w.@/])www\.[^\s<>"']+)""", re.I)

# Gmail's forward line in any language ("---------- Forwarded message ---------", "---------- הודעה שהועברה ---------")
_FORWARD = re.compile(r"(?i)-{3,}\s*Forwarded message|gmail_quote[^>]*>(?:\s|<[^>]{0,500}>)*-{5,}\s")


def _safe_css(css: str) -> str:
    """Colors and layout only: nothing that loads a file or hides behind escapes."""
    if re.search(r"[\\<]", css):
        return ""
    css = re.sub(r"(?s)/\*.*?\*/|<!--|-->", "", css)
    css = re.sub(r"(?i)@import[^;]*;?|url\([^)]*\)?", "none", css)
    # Sizes by window height: the frame grows to fit the email, so the email would grow with it without end.
    css = re.sub(r"(?i)[\d.]+[dsl]?v(h|b|min|max)\b", "auto", css)
    return "" if re.search(r"(?i)image-set|expression\(|javascript:|/\*", css) else css


def _href(url: str) -> str | None:
    u = re.sub(r"[\x00-\x20\x7f]", "", url or "")
    return u if re.match(r"(?i)(https?://|mailto:|tel:)", u) else None


def _remote(url: str) -> str | None:
    """A picture on the web: https only (so never this app or another http service on the computer)."""
    u = (url or "").strip()
    u = "https:" + u if u.startswith("//") else re.sub(r"(?i)^http://", "https://", u)
    try:
        host = urlsplit(u).hostname or ""
    except ValueError:
        return None
    ok = u.lower().startswith("https://") and re.search(r"\.[a-z][a-z0-9-]*$", host, re.I) and \
        not host.lower().endswith((".local", ".localhost", ".internal"))
    return u if ok else None


class _Clean(HTMLParser):
    def __init__(self, pictures: dict[str, str], forwarded: bool):
        super().__init__(convert_charrefs=True)
        self.pictures, self.forwarded = pictures, forwarded
        self.out, self.stack, self.remote, self.skip, self.css = [], [], 0, None, None
        self.quoted = False

    def handle_starttag(self, tag, attrs):
        if self.skip:
            self.skip[1] += tag == self.skip[0]
            return
        if tag in DROP:
            self.skip = [tag, 1]
            return
        if tag == "style":
            self.css = []
            return
        if tag not in TAGS:
            return
        a = {k: v or "" for k, v in reversed(attrs)}                    # the first of two equal attributes wins
        if tag == "div" and not self.quoted and re.search(r"(^|\s)gmail_quote", a.get("class", "")) and not self.forwarded:
            self.quoted = True
            self.out.append("<details><summary>Earlier emails</summary>")
            self.stack.append("details")
            return
        keep = {k: v for k, v in a.items() if k in ATTRS}
        if "style" in keep:
            keep["style"] = _safe_css(keep["style"])
        if tag == "a":
            u = _href(a.get("href"))
            if u:
                keep.update(href=u, title=u, target="_blank", rel="noopener noreferrer")
        if tag == "img":
            src = a.get("src", "").strip()
            if src.lower().startswith("cid:"):
                src = self.pictures.get(unquote(src[4:]).lower())
            elif re.match(r"(?i)data:image/(png|jpe?g|gif|webp|bmp);base64,", src):
                pass
            else:
                src = _remote(src)
                self.remote += bool(src)
            if src:
                keep["src"] = src
            elif not keep.get("alt"):
                return
        self.out.append(f"<{tag}" + "".join(f' {k}="{html.escape(v)}"' for k, v in keep.items()) + ">")
        if tag not in VOID:
            self.stack.append(tag)

    handle_startendtag = handle_starttag

    def handle_endtag(self, tag):
        if self.skip:
            if tag == self.skip[0]:
                self.skip[1] -= 1
                if not self.skip[1]:
                    self.skip = None
            return
        if tag == "style":
            if self.css is not None:
                self.out.append("<style>" + _safe_css("".join(self.css)) + "</style>")
            self.css = None
            return
        if tag in VOID or tag not in TAGS:
            return
        # the quoted history opened as <details> in place of its <div>
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i] == tag or (tag == "div" and self.stack[i] == "details"):
                while len(self.stack) > i:
                    self.out.append(f"</{self.stack.pop()}>")
                return
            if tag != "table" and self.stack[i] == "table":              # a stray </div> never closes the table around it
                return

    def handle_data(self, data):
        if self.css is not None:
            self.css.append(data)
        elif not self.skip:
            self.out.append(html.escape(data, quote=False))


def clean(source: str, pictures: dict[str, str] | None = None) -> tuple[str, int]:
    """(safe HTML, number of pictures from the web)."""
    # Office writes <!--[if mso]> blocks; the parser drops comments, and <![if ...]> declarations with them.
    # Only the bare <![if ...]> / <![endif]>: in Outlook's <![endif]--> the --> closes a comment and must stay, or the
    # rest of the email is read as that comment and the formatted view comes out empty.
    source = re.sub(r"(?i)<!\[(?:if\b[^\]>]*|endif)\]>", "", source)
    p = _Clean(pictures or {}, bool(_FORWARD.search(source)))
    p.feed(source)
    p.close()
    p.out += [f"</{t}>" for t in reversed(p.stack)]
    return "".join(p.out), p.remote


def text_to_html(text: str) -> str:
    """A plain-text email: same text, links clickable."""
    out, at = [], 0
    for m in _URL.finditer(text):
        u = m.group(0).rstrip(".,;:!?)]*")
        href = html.escape(u if u.lower().startswith("http") else "http://" + u)
        out += [html.escape(text[at:m.start()]), f'<a href="{href}" title="{href}" target="_blank" rel="noopener noreferrer">{html.escape(u)}</a>']
        at = m.start() + len(u)
    return '<div dir="auto" style="white-space:pre-wrap">' + "".join(out) + html.escape(text[at:]) + "</div>"


_MARKS = [(re.compile(r"\*\*(?=\S)(.+?)(?<=\S)\*\*"), "b"), (re.compile(r"__(?=\S)(.+?)(?<=\S)__"), "u"),
          (re.compile(r"(?<![\w*])\*(?=\S)([^*\n]+?)(?<=\S)\*(?![\w*])"), "i")]
_BULLET = re.compile(r"^[ \t]*[-•][ \t]+")


def _inline(line: str) -> str:
    """One line of the reply box: escaped, links clickable, **bold** *italic* __underline__ as tags."""
    links, text, at = [], "", 0                  # links swapped for \0n\0 so the marks never touch a URL
    for m in _URL.finditer(line):
        u = m.group(0).rstrip(".,;:!?)]*_")
        href = html.escape(u if u.lower().startswith("http") else "http://" + u)
        text += html.escape(line[at:m.start()]) + f"\0{len(links)}\0"
        links.append(f'<a href="{href}">{html.escape(u)}</a>')
        at = m.start() + len(u)
    text += html.escape(line[at:])
    for rx, tag in _MARKS:
        text = rx.sub(lambda m, t=tag: f"<{t}>{m.group(1)}</{t}>", text)
    return re.sub(r"\0(\d+)\0", lambda m: links[int(m.group(1))], text)


def reply_html(text: str) -> str:
    """The reply box text as the email's HTML part: lines kept, '- ' lines as a list, marks as formatting."""
    parts, items = [], []
    for line in text.split("\n"):
        if _BULLET.match(line):
            items.append("<li>" + _inline(_BULLET.sub("", line)) + "</li>"); continue
        if items:
            parts.append('<ul style="margin:0 0 0 20px;padding:0">' + "".join(items) + "</ul>"); items = []
        parts.append(_inline(line) + "<br>")
    if items:
        parts.append('<ul style="margin:0 0 0 20px;padding:0">' + "".join(items) + "</ul>")
    return ('<!DOCTYPE html><html><body><div dir="auto" style="font-family:Arial,sans-serif;font-size:14px">'
            + "".join(parts) + "</div></body></html>")


def reply_plain(text: str) -> str:
    """The plain-text part: the same text without the formatting marks."""
    links = []                                   # URLs kept as they are
    text = _URL.sub(lambda m: links.append(m.group(0)) or f"\0{len(links) - 1}\0", text)
    for rx, _ in _MARKS:
        text = rx.sub(r"\1", text)
    return re.sub(r"\0(\d+)\0", lambda m: links[int(m.group(1))], text)


def _raw(data: str) -> bytes:
    return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4))


def _header(part, name):
    return next((h["value"] for h in part.get("headers") or [] if h["name"].lower() == name), "")


def _parts(part):
    yield part
    for p in part.get("parts") or []:
        if p.get("mimeType") != "message/rfc822":                       # an attached email is not this email
            yield from _parts(p)


def _bytes(adapter, mid, part) -> bytes:
    body = part.get("body") or {}
    data = body.get("data")
    if not data and body.get("attachmentId"):
        data = adapter.get_attachment(mid, body["attachmentId"]).get("data")
    return _raw(data or "")


def _text(adapter, mid, part) -> str:
    raw = _bytes(adapter, mid, part)
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        h = Message()
        h["Content-Type"] = _header(part, "content-type") or "text/plain"
        try:
            return raw.decode(h.get_content_charset() or "windows-1252", errors="replace")
        except LookupError:
            return raw.decode("utf-8", errors="replace")


def view(adapter, message_id: str) -> dict:
    """{html, remote, missing}: remote = pictures from the web, missing = embedded pictures that could not be shown."""
    parts = list(_parts(adapter.get_message(message_id).get("payload") or {}))
    bodies = [p for p in parts if not p.get("filename")]
    src = "\n".join(_text(adapter, message_id, p) for p in bodies if p.get("mimeType") == "text/html")
    if not src.strip():
        return {"html": text_to_html("\n".join(_text(adapter, message_id, p) for p in bodies if p.get("mimeType") == "text/plain")),
                "remote": 0, "missing": 0}
    wanted = {unquote(html.unescape(c)).lower() for c in re.findall(r"""(?i)\bsrc\s*=\s*["']?cid:([^"'\s>]+)""", src)}
    pictures, left = {}, MAX_INLINE
    for p in parts:
        cid, kind = _header(p, "content-id").strip().strip("<>").lower(), (p.get("mimeType") or "").lower()
        if cid not in wanted or cid in pictures or kind not in IMAGES or (p.get("body") or {}).get("size", 0) > left:
            continue
        try:
            raw = _bytes(adapter, message_id, p)
        except Exception:  # noqa: BLE001 — one picture that fails must not hide the email
            continue
        if raw and len(raw) <= left:
            left -= len(raw)
            pictures[cid] = f"data:{kind};base64," + base64.b64encode(raw).decode()
    out, remote = clean(src, pictures)
    return {"html": out, "remote": remote, "missing": len(wanted - pictures.keys())}
