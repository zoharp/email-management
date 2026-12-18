"""Attachments under an email (R152): listed with the conversation, opened from Gmail on click, never stored."""
import base64
import json
import os

import pytest
from fastapi.testclient import TestClient

from app import attachments
from app.gmail.fake import b64
from app.sync import store_thread

PDF = b"%PDF-1.4 \x00\xff bytes"
PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==")


def _b(data):
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def _attach(gm, mid):
    """Body in two formats, a picture inside the email (cid:), a PDF (by id), an HTML file (inline data), an attached email."""
    m = gm.messages[mid]
    gm.attachments["a-pdf"] = {"size": len(PDF), "data": _b(PDF)}
    gm.attachments["a-png"] = {"size": len(PNG), "data": _b(PNG)}
    gm.attachments["a-eml"] = {"size": 5, "data": _b(b"From:")}
    m["payload"] = {"mimeType": "multipart/mixed", "headers": m["payload"]["headers"], "body": {}, "parts": [
        {"partId": "0", "mimeType": "multipart/related", "body": {}, "parts": [
            {"partId": "0.0", "mimeType": "text/html", "filename": "", "body": {"data": b64('<p>Hi</p><img src="cid:logo">')}},
            {"partId": "0.1", "mimeType": "image/png", "filename": "logo.png", "headers": [{"name": "Content-ID", "value": "<logo>"}],
             "body": {"attachmentId": "a-png", "size": len(PNG)}}]},
        {"partId": "1", "mimeType": "application/pdf", "filename": "Quote Q-17 (סופי).pdf", "body": {"attachmentId": "a-pdf", "size": len(PDF)}},
        {"partId": "2", "mimeType": "text/html", "filename": "page.html", "body": {"data": b64("<script>alert(1)</script>"), "size": 25}},
        {"partId": "3", "mimeType": "message/rfc822", "filename": "", "body": {"attachmentId": "a-eml", "size": 5},
         "parts": [{"partId": "3.0", "mimeType": "application/pdf", "filename": "inner.pdf", "body": {"attachmentId": "x", "size": 1}}]}]}
    return mid


def _any_mid(gm):
    return next(m["id"] for m in gm.messages.values() if "DRAFT" not in (m.get("labelIds") or []))


def test_list_leaves_out_pictures_inside_the_email_and_parts_of_an_attached_email(env):
    mid = _attach(env.gm, _any_mid(env.gm))
    got = attachments.listing(env.gm.get_message(mid))
    assert [(f["id"], f["name"], f["mime"]) for f in got] == [
        ("1", "Quote Q-17 (סופי).pdf", "application/pdf"), ("2", "page.html", "text/html"), ("3", "attachment-3.eml", "message/rfc822")]


def test_scan_saves_the_list_and_fetch_reads_the_bytes(env):
    mid = _attach(env.gm, _any_mid(env.gm))
    from app.sync import _Resolver
    store_thread(env.con, env.mid, _Resolver(env.con, env.uid, env.me), env.gm.get_thread(env.gm.messages[mid]["threadId"]))
    saved = attachments.load(env.con, env.mid, mid)
    assert [f["name"] for f in saved] == ["Quote Q-17 (סופי).pdf", "page.html", "attachment-3.eml"]
    assert attachments.fetch(env.gm, mid, "1") == ("Quote Q-17 (סופי).pdf", "application/pdf", PDF)
    assert attachments.fetch(env.gm, mid, "2")[2] == b"<script>alert(1)</script>"
    with pytest.raises(KeyError):
        attachments.fetch(env.gm, mid, "0.1")                       # a picture inside the email is not a file to open
    assert env.gm.write_log == []


def test_email_saved_before_lists_is_read_once_then_saved(env):
    mid = _attach(env.gm, _any_mid(env.gm))
    env.con.execute("UPDATE messages SET attachments=NULL WHERE gmail_message_id=?", (mid,))
    assert attachments.load(env.con, env.mid, mid) is None
    assert len(attachments.read_and_save(env.con, env.gm, env.mid, mid)) == 3
    assert len(attachments.load(env.con, env.mid, mid)) == 3


@pytest.fixture(scope="module")
def client():
    os.environ["GMAIL_MODE"] = "fake"
    from app import main
    with TestClient(main.app) as c:
        yield c, main


def test_api_lists_and_opens_safely(client):
    c, main = client
    gm = main.S.adapter
    mid = main.S.con.execute("SELECT gmail_message_id FROM messages WHERE mailbox_id=? AND direction='in' LIMIT 1",
                             (main.S.mailbox_id,)).fetchone()[0]
    _attach(gm, mid)
    main.S.con.execute("UPDATE messages SET attachments=NULL WHERE gmail_message_id=?", (mid,))
    gid = gm.messages[mid]["threadId"]
    m = next(x for x in c.get(f"/api/threads/{gid}").json()["messages"] if x["gmail_message_id"] == mid)
    assert m["attachments"] is None                                 # not read yet: the screen asks
    assert [f["id"] for f in c.get(f"/api/messages/{mid}/attachments").json()] == ["1", "2", "3"]
    m = next(x for x in c.get(f"/api/threads/{gid}").json()["messages"] if x["gmail_message_id"] == mid)
    assert json.dumps(m["attachments"]) and len(m["attachments"]) == 3

    r = c.get(f"/api/messages/{mid}/attachments/1")                 # PDF opens in the tab
    assert r.status_code == 200 and r.content == PDF and r.headers["content-type"] == "application/pdf"
    assert r.headers["content-disposition"].startswith("inline;") and "filename*=UTF-8''Quote%20Q-17" in r.headers["content-disposition"]
    assert r.headers["x-content-type-options"] == "nosniff" and "no-store" in r.headers["cache-control"]

    r = c.get(f"/api/messages/{mid}/attachments/2")                 # HTML is never shown as this app: downloaded
    assert r.headers["content-disposition"].startswith("attachment;") and r.headers["content-type"] == "application/octet-stream"

    assert c.get(f"/api/messages/{mid}/attachments/9").status_code == 404
    assert c.get("/api/messages/not-mine/attachments").status_code == 404
    assert c.get("/api/messages/not-mine/attachments/1").status_code == 404


# ---- Open online (R160) ---------------------------------------------------------------------------------------------
import io
import zipfile

W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
S = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'


def _zipped(files):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for k, v in files.items():
            z.writestr(k, v)
    return b.getvalue()


DOCX = _zipped({"word/document.xml": f'<w:document {W}><w:body>'
                '<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>Quote &lt;b&gt;</w:t></w:r></w:p>'
                '<w:p><w:r><w:t>שלום world</w:t></w:r></w:p>'
                '<w:tbl><w:tr><w:tc><w:p><w:r><w:t>Item</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>Price</w:t></w:r></w:p></w:tc></w:tr></w:tbl>'
                '</w:body></w:document>'})
XLSX = _zipped({
    "xl/workbook.xml": f'<workbook {S}><sheets><sheet name="Prices" sheetId="1" r:id="rId1"/></sheets></workbook>',
    "xl/_rels/workbook.xml.rels": '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                                  '<Relationship Id="rId1" Target="worksheets/sheet1.xml"/></Relationships>',
    "xl/sharedStrings.xml": f'<sst {S}><si><t>Item</t></si><si><t>&lt;script&gt;</t></si></sst>',
    "xl/worksheets/sheet1.xml": f'<worksheet {S}><sheetData><row r="1"><c r="A1" t="s"><v>0</v></c><c r="C1"><v>42.5</v></c></row>'
                                '<row r="2"><c r="B2" t="s"><v>1</v></c></row></sheetData></worksheet>'})
PPTX = _zipped({f"ppt/slides/slide{n}.xml": f'<p:sld xmlns:p="x" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
                f'<a:p><a:r><a:t>Slide text {n}</a:t></a:r></a:p></p:sld>' for n in (2, 10, 1)})


def test_kind_picks_the_way_to_open():
    assert attachments.kind("a.pdf", "application/pdf") == "inline"
    assert attachments.kind("Offer.docx", "application/octet-stream") == "word"
    assert attachments.kind("x", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet") == "excel"
    assert attachments.kind("deck.pptx", "application/octet-stream") == "slides"
    assert attachments.kind("list.csv", "text/csv") == "csv"
    assert attachments.kind("invite.ics", "text/calendar") == "text"
    assert attachments.kind("setup.exe", "application/octet-stream") is None
    assert attachments.kind("old.doc", "application/msword") is None


def test_preview_of_office_files_is_escaped_text():
    w = attachments.preview("a.docx", "application/octet-stream", DOCX)
    assert "<h2" in w and "Quote &lt;b&gt;" in w and "שלום world" in w and "<td>" in w and "Price" in w
    x = attachments.preview("a.xlsx", "application/octet-stream", XLSX)
    assert "<h2>Prices</h2>" in x and "42.5" in x and "&lt;script&gt;" in x and "<script>" not in x
    assert ">C<" in x                                                    # column letters as in Excel
    p = attachments.preview("a.pptx", "application/octet-stream", PPTX)
    assert p.index("Slide text 1") < p.index("Slide text 2") < p.index("Slide text 10")
    c = attachments.preview("a.csv", "text/csv", "name;sum\nא;<i>3</i>\n".encode())
    assert "<td dir=\"auto\">א</td>" in c and "&lt;i&gt;3&lt;/i&gt;" in c
    h = attachments.preview("p.html", "text/html", b"<p>Hi</p><script>alert(1)</script>")
    assert "Hi" in h and "<script" not in h
    e = attachments.preview("m.eml", "message/rfc822", b"From: a@x.test\r\nSubject: Hello\r\n\r\nBody text\r\n")
    assert "Hello" in e and "Body text" in e
    assert attachments.preview("x.exe", "application/octet-stream", b"MZ") is None


def test_api_open_online_is_a_sandboxed_page(client):
    c, main = client
    gm = main.S.adapter
    mid = main.S.con.execute("SELECT gmail_message_id FROM messages WHERE mailbox_id=? AND direction='in' LIMIT 1",
                             (main.S.mailbox_id,)).fetchone()[0]
    _attach(gm, mid)
    gm.attachments["a-docx"] = {"size": len(DOCX), "data": _b(DOCX)}
    gm.messages[mid]["payload"]["parts"].append(
        {"partId": "4", "mimeType": "application/octet-stream", "filename": "Offer.docx", "body": {"attachmentId": "a-docx", "size": len(DOCX)}})
    r = c.get(f"/api/messages/{mid}/attachments/4/view")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/html")
    csp = r.headers["content-security-policy"]
    assert csp.startswith("sandbox") and "allow-scripts" not in csp and "default-src 'none'" in csp
    assert "Quote &lt;b&gt;" in r.text and f"/attachments/4?download=1" in r.text
    r = c.get(f"/api/messages/{mid}/attachments/2/view")              # HTML file: cleaned, sandboxed, never raw
    assert "<script" not in r.text and r.headers["content-security-policy"].startswith("sandbox")
    r = c.get(f"/api/messages/{mid}/attachments/1/view")              # PDF: the file itself
    assert r.content == PDF and r.headers["content-type"] == "application/pdf"
    assert c.get(f"/api/messages/{mid}/attachments/4?download=1").headers["content-disposition"].startswith("attachment;")
    assert gm.write_log == []


def test_review_card_lists_the_files_of_every_email(client):
    """R196: the Review card shows the files of the whole conversation, newest email first; unknown lists come as None."""
    c, main = client
    it = c.get("/api/review?scope=backlog").json()["items"][0]
    mid = it["eligible_message_id"]
    tid = main.S.con.execute("SELECT thread_id FROM messages WHERE gmail_message_id=?", (mid,)).fetchone()[0]
    main.S.con.execute("UPDATE messages SET attachments='[]' WHERE thread_id=?", (tid,))
    main.S.con.execute("UPDATE messages SET attachments=? WHERE gmail_message_id=?",
                       (json.dumps([{"id": "1", "name": "LOGIN_FIX.md", "mime": "text/markdown", "size": 900}]), mid))
    it = next(x for x in c.get("/api/review?scope=backlog").json()["items"] if x["eligible_message_id"] == mid)
    assert [(a["message_id"], [f["name"] for f in a["files"]]) for a in it["attachments"]] == [(mid, ["LOGIN_FIX.md"])]
    main.S.con.execute("UPDATE messages SET attachments=NULL WHERE gmail_message_id=?", (mid,))
    it = next(x for x in c.get("/api/review?scope=backlog").json()["items"] if x["eligible_message_id"] == mid)
    assert it["attachments"] == [{"message_id": mid, "from": it["attachments"][0]["from"], "ms": it["date_ms"], "files": None}]
