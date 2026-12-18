"""Files attached to an email (R152): listed under the email in the conversation, opened on click.

The list ({id, name, mime, size}) is saved with the email at scan time (`messages.attachments`, 031). Email saved before
that has NULL there and the list is read from Gmail the first time the email is shown, then saved. The file itself is
never stored: it is read from Gmail when the user clicks it. Attachment ids change on every Gmail read, so a file is
found by its MIME part id.
"""
import base64
import csv
import email
import html as _h
import io
import json
import re
import zipfile
from email import policy
from xml.etree import ElementTree as ET

# Opened in the browser tab. Everything else is downloaded (an HTML or SVG file shown from this app's address could act
# as the app).
INLINE = {"application/pdf", "image/png", "image/jpeg", "image/gif", "image/webp", "image/bmp", "text/plain"}
_EXT = {"text/calendar": "ics", "message/rfc822": "eml", "text/html": "html", "text/plain": "txt"}


def _header(part, name):
    return next((h["value"] for h in part.get("headers") or [] if h["name"].lower() == name), "")


def _is_file(p) -> bool:
    body = p.get("body") or {}
    if not (body.get("attachmentId") or (p.get("filename") and body.get("data"))):
        return False
    # a picture shown inside the email (cid:) is part of the email, not an attachment, as in Gmail
    attached = _header(p, "content-disposition").strip().lower().startswith("attachment")
    if (p.get("mimeType") or "").startswith("image/") and _header(p, "content-id") and not attached:
        return False
    return True


def _walk(p, out):
    if _is_file(p):
        out.append(p)
        return                                                   # an attached email is one file, not more parts of this one
    for k in p.get("parts") or []:
        _walk(k, out)


def files(raw_msg) -> list[dict]:
    """[{id, name, mime, size, part}] of a Gmail message resource (format=full)."""
    found = []
    _walk(raw_msg.get("payload") or {}, found)
    out = []
    for i, p in enumerate(found):
        mime = (p.get("mimeType") or "application/octet-stream").lower()
        name = " ".join((p.get("filename") or "").split())
        if not name:
            ext = _EXT.get(mime)
            name = f"attachment-{i + 1}" + (f".{ext}" if ext else "")
        out.append({"id": str(p.get("partId") or f"n{i}"), "name": name, "mime": mime,
                    "size": int((p.get("body") or {}).get("size") or 0), "part": p})
    return out


def listing(raw_msg) -> list[dict]:
    return [{k: f[k] for k in ("id", "name", "mime", "size")} for f in files(raw_msg)]


def as_json(raw_msg) -> str:
    return json.dumps(listing(raw_msg))


def load(con, mailbox_id, gmail_message_id):
    """The saved list, or None when the email was saved before lists were kept."""
    r = con.execute("SELECT attachments FROM messages WHERE mailbox_id=? AND gmail_message_id=?",
                    (mailbox_id, gmail_message_id)).fetchone()
    return None if not r or r[0] is None else json.loads(r[0])


def read_and_save(con, adapter, mailbox_id, gmail_message_id) -> list[dict]:
    lst = listing(adapter.get_message(gmail_message_id))
    con.execute("UPDATE messages SET attachments=? WHERE mailbox_id=? AND gmail_message_id=?",
                (json.dumps(lst), mailbox_id, gmail_message_id))
    return lst


def fetch(adapter, gmail_message_id, part_id) -> tuple[str, str, bytes]:
    """(name, mime, bytes) of one file, read from Gmail now. KeyError when the email or the file is gone."""
    raw = adapter.get_message(gmail_message_id)
    f = next((x for x in files(raw) if x["id"] == str(part_id)), None)
    if not f:
        raise KeyError(part_id)
    body = f["part"].get("body") or {}
    data = body.get("data") or adapter.get_attachment(gmail_message_id, body["attachmentId"]).get("data") or ""
    return f["name"], f["mime"], base64.urlsafe_b64decode(data + "=" * (-len(data) % 4))


# ---- Open online (R160): a read-only page for files the browser can't show by itself --------------------------------
# The page is built here from the file's text (Word, Excel, PowerPoint, CSV, HTML, an attached email, a calendar invite,
# plain text) and served with a CSP sandbox: no scripts, no outside requests, so nothing in the file can act as the app.

MAX_ROWS, MAX_COLS, MAX_UNZIP = 2000, 60, 60 * 1024 * 1024
_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_S = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
_A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
_R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
_KIND = {"docx": "word", "docm": "word", "xlsx": "excel", "xlsm": "excel", "pptx": "slides", "pptm": "slides",
         "csv": "csv", "tsv": "csv", "html": "html", "htm": "html", "eml": "email", "ics": "text", "txt": "text",
         "json": "text", "xml": "text", "log": "text", "md": "text", "vcf": "text"}
_MIME_KIND = {"application/vnd.openxmlformats-officedocument.wordprocessingml.document": "word",
              "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": "excel",
              "application/vnd.openxmlformats-officedocument.presentationml.presentation": "slides",
              "text/csv": "csv", "text/html": "html", "message/rfc822": "email", "text/calendar": "text",
              "application/json": "text", "text/xml": "text", "application/xml": "text"}


def kind(name: str, mime: str) -> str | None:
    """'inline' (the browser shows the file itself), a preview kind, or None (download only)."""
    if mime in INLINE:
        return "inline"
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    return _MIME_KIND.get(mime) or _KIND.get(ext) or ("text" if mime.startswith("text/") else None)


def _zip(data: bytes):
    z = zipfile.ZipFile(io.BytesIO(data))
    if sum(i.file_size for i in z.infolist()) > MAX_UNZIP:
        raise ValueError("too big to show")
    return z


def _xml(z, path):
    try:
        return ET.fromstring(z.read(path))
    except KeyError:
        return None


def _word(data: bytes) -> str:
    body = _xml(_zip(data), "word/document.xml").find(f"{_W}body")

    def para(p):
        out = []
        for r in p.iter():
            if r.tag == f"{_W}t":
                t = _h.escape(r.text or "")
                out.append(t)
            elif r.tag == f"{_W}tab":
                out.append("&emsp;")
            elif r.tag in (f"{_W}br", f"{_W}cr"):
                out.append("<br>")
        style = p.find(f"{_W}pPr/{_W}pStyle")
        val = (style.get(f"{_W}val") if style is not None else "") or ""
        m = re.match(r"(?i)heading\s*([1-6])|title", val)
        tag = f"h{min(int(m.group(1)) + 1, 6)}" if m and m.group(1) else ("h2" if m else "p")
        return f'<{tag} dir="auto">{"".join(out) or "&nbsp;"}</{tag}>'

    def table(t):
        rows = []
        for tr in t.findall(f"{_W}tr"):
            cells = ["<td>" + "".join(para(p) for p in tc.iter(f"{_W}p")) + "</td>" for tc in tr.findall(f"{_W}tc")]
            rows.append("<tr>" + "".join(cells) + "</tr>")
        return "<table>" + "".join(rows) + "</table>"

    return "".join(para(e) if e.tag == f"{_W}p" else table(e) if e.tag == f"{_W}tbl" else "" for e in body)


def _col(ref: str) -> int:
    n = 0
    for ch in re.match(r"[A-Z]*", ref).group(0):
        n = n * 26 + ord(ch) - 64
    return max(n - 1, 0)


def _excel(data: bytes) -> str:
    z = _zip(data)
    shared = []
    sst = _xml(z, "xl/sharedStrings.xml")
    if sst is not None:
        shared = ["".join(t.text or "" for t in si.iter(f"{_S}t")) for si in sst.findall(f"{_S}si")]
    rels = _xml(z, "xl/_rels/workbook.xml.rels")
    target = {r.get("Id"): r.get("Target") for r in (rels if rels is not None else [])}
    out = []
    for sh in _xml(z, "xl/workbook.xml").iter(f"{_S}sheet"):
        path = (target.get(sh.get(f"{_R}id")) or "").lstrip("/")
        path = path if path.startswith("xl/") else "xl/" + path
        root = _xml(z, path)
        if root is None:
            continue
        grid, width = [], 0
        for row in root.iter(f"{_S}row"):
            if len(grid) >= MAX_ROWS:
                break
            cells = {}
            for c in row.findall(f"{_S}c"):
                i = _col(c.get("r") or "")
                if i >= MAX_COLS:
                    continue
                t, v = c.get("t"), c.find(f"{_S}v")
                if t == "s" and v is not None:
                    val = shared[int(v.text)] if (v.text or "").isdigit() and int(v.text) < len(shared) else ""
                elif t == "inlineStr":
                    val = "".join(x.text or "" for x in c.iter(f"{_S}t"))
                elif t == "b" and v is not None:
                    val = "TRUE" if v.text == "1" else "FALSE"
                else:
                    val = v.text if v is not None and v.text else ""
                cells[i] = val
            grid.append(cells)
            width = max([width] + [k + 1 for k in cells])
        while grid and not grid[-1]:
            grid.pop()
        head = "<tr><th></th>" + "".join(f"<th>{_h.escape(_letters(i))}</th>" for i in range(width)) + "</tr>"
        rows = "".join(f"<tr><th>{n + 1}</th>" + "".join(f'<td dir="auto">{_h.escape(r.get(i, ""))}</td>' for i in range(width))
                       + "</tr>" for n, r in enumerate(grid))
        out.append(f"<h2>{_h.escape(sh.get('name') or 'Sheet')}</h2>" + (f"<table class=grid>{head}{rows}</table>" if grid else "<p class=meta>Empty</p>"))
    return "".join(out)


def _letters(i: int) -> str:
    s = ""
    i += 1
    while i:
        i, r = divmod(i - 1, 26)
        s = chr(65 + r) + s
    return s


def _slides(data: bytes) -> str:
    z = _zip(data)
    names = sorted((n for n in z.namelist() if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)),
                   key=lambda n: int(re.search(r"\d+", n.rsplit("/", 1)[1]).group(0)))
    out = []
    for i, n in enumerate(names, 1):
        paras = ["".join(_h.escape(t.text or "") for t in p.iter(f"{_A}t")) for p in _xml(z, n).iter(f"{_A}p")]
        paras = [p for p in paras if p.strip()]
        out.append(f'<section class=slide><div class=meta>Slide {i}</div>' + "".join(f'<p dir="auto">{p}</p>' for p in paras) + "</section>")
    return "".join(out)


def _decode(data: bytes) -> str:
    for enc in ("utf-8-sig", "cp1255", "latin-1"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", "replace")


def _csv(data: bytes, name: str) -> str:
    text = _decode(data)
    try:
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t|")
    except csv.Error:
        dialect = "excel-tab" if name.lower().endswith(".tsv") else "excel"
    rows = [r[:MAX_COLS] for _, r in zip(range(MAX_ROWS), csv.reader(io.StringIO(text), dialect))]
    return "<table class=grid>" + "".join("<tr>" + "".join(f'<td dir="auto">{_h.escape(c)}</td>' for c in r) + "</tr>" for r in rows) + "</table>"


def _email(data: bytes) -> str:
    from . import mailhtml
    msg = email.message_from_bytes(data, policy=policy.default)
    head = "".join(f"<div><b>{k}:</b> {_h.escape(str(msg[k]))}</div>" for k in ("From", "To", "Cc", "Date", "Subject") if msg[k])
    body = msg.get_body(preferencelist=("html", "plain"))
    if body is None:
        text = ""
    elif body.get_content_type() == "text/html":
        text = mailhtml.clean(body.get_content())[0]
    else:
        text = mailhtml.text_to_html(body.get_content())
    files = [p.get_filename() for p in msg.iter_attachments() if p.get_filename()]
    more = f"<p class=meta>Attached: {_h.escape(', '.join(files))}</p>" if files else ""
    return f"<div class=mailhead>{head}</div>{more}{text}"


def preview(name: str, mime: str, data: bytes) -> str | None:
    """Body HTML of the read-only page, or None when this kind of file can't be shown (it is downloaded instead).
    ValueError / zipfile / XML errors mean a damaged file; the caller shows *can't show* with Download."""
    from . import mailhtml
    k = kind(name, mime)
    if k == "word":
        return _word(data)
    if k == "excel":
        return _excel(data)
    if k == "slides":
        return _slides(data)
    if k == "csv":
        return _csv(data, name)
    if k == "html":
        return mailhtml.clean(_decode(data))[0]
    if k == "email":
        return _email(data)
    if k == "text":
        return f'<pre dir="auto">{_h.escape(_decode(data))}</pre>'
    return None


def page(name: str, body: str | None, download_url: str) -> str:
    """The whole read-only page around a preview (or the *can't show* note)."""
    note = ("<p>This file can't be shown here. Download it to open it on your computer.</p>" if body is None else "")
    return f"""<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{_h.escape(name)}</title><style>
body{{font:14px/1.5 system-ui,Segoe UI,Arial,sans-serif;color:#1f2330;margin:0;background:#f6f7fb}}
header{{position:sticky;top:0;display:flex;gap:12px;align-items:center;padding:10px 18px;background:#fff;border-bottom:1px solid #e3e5ee}}
header b{{flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}}
header a{{color:#5b3fd6;text-decoration:none;border:1px solid #cfc6f5;border-radius:8px;padding:4px 12px}}
main{{max-width:1100px;margin:16px auto;padding:18px 24px;background:#fff;border:1px solid #e3e5ee;border-radius:10px;overflow:auto}}
table{{border-collapse:collapse;margin:8px 0}} td,th{{border:1px solid #d9dce6;padding:3px 8px;vertical-align:top;text-align:start}}
table.grid th{{background:#f1f2f7;color:#666;font-weight:500}} pre{{white-space:pre-wrap;word-break:break-word}}
.meta{{color:#777;font-size:12px}} .slide{{border:1px solid #e3e5ee;border-radius:8px;padding:10px 16px;margin:0 0 12px}}
.mailhead{{border-bottom:1px solid #e3e5ee;padding-bottom:8px;margin-bottom:10px}} img{{max-width:100%}}
</style></head><body><header><b title="{_h.escape(name)}">{_h.escape(name)}</b><a href="{_h.escape(download_url)}" download>⬇ Download</a></header>
<main>{note}{body or ''}</main></body></html>"""
