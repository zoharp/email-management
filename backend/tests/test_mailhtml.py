"""Formatted email (D72): read on click, cleaned, pictures from the web never loaded by the cleaning itself."""
import re
from pathlib import Path

import pytest

from app import mailhtml
from app.gmail.fake import b64

FRONT = Path(__file__).resolve().parents[2] / "frontend" / "src"


def _halden(env):
    return [m for m in env.gm.messages.values() if m["threadId"] == "t-today-halden"][-1]["id"]


@pytest.mark.parametrize("bad", [
    "<script>alert(1)</script>", "<img src=x onerror=alert(1)>", '<a href="javascript:alert(1)">x</a>',
    '<a href="java\nscript:alert(1)">x</a>', '<a href=" &#106;avascript:alert(1)">x</a>', "<iframe src='https://a.test'></iframe>",
    "<svg onload=alert(1)><script>alert(1)</script></svg>", "<form action='https://a.test'><input name=p></form>",
    "<meta http-equiv=refresh content='0;url=https://a.test'>", "<base href='https://a.test'>", "<link rel=stylesheet href='https://a.test'>",
    "<style></style><script>alert(1)</script>", "<style>@import 'https://a.test/x.css';</style>",
    "<div style='background:url(https://a.test/t.gif)'>x</div>", "<div style='background:u\\72l(https://a.test)'>x</div>",
    '<div title="x" onclick="alert(1)">x</div>', "<scr<script>ipt>alert(1)</script>", '<p title="a&quot; onclick=&quot;alert(1)">x</p>',
])
def test_nothing_active_survives(bad):
    out, _ = mailhtml.clean(bad)
    tags = re.findall(r"<[^>]*>", re.sub(r'"[^"]*"', '""', out))
    assert not re.search(r"(?i)<(script|iframe|svg|form|input|meta|base|link)|\son\w+=", " ".join(tags)), out
    assert not re.search(r"(?i)javascript:|https://a\.test", out), out


def test_links_open_outside_and_show_where_they_go():
    out, _ = mailhtml.clean('<a href="https://a.test/?x=1&amp;y=2">go</a>')
    assert 'href="https://a.test/?x=1&amp;y=2"' in out and 'title="https://a.test/' in out
    assert 'target="_blank"' in out and "noopener" in out


@pytest.mark.parametrize("src,kept", [
    ("https://cdn.a.test/x.png", "https://cdn.a.test/x.png"), ("http://cdn.a.test/x.png", "https://cdn.a.test/x.png"),
    ("//cdn.a.test/x.png", "https://cdn.a.test/x.png"), ("http://localhost:8040/api/x", None), ("https://127.0.0.1/x", None),
    ("https://[::1]/x", None), ("https://nas.local/x", None), ("/api/status", None), ("file:///c:/x.png", None),
    ("data:image/svg+xml;base64,AAAA", None)])
def test_web_pictures(src, kept):
    out, remote = mailhtml.clean(f'<img src="{src}">')
    assert (f'src="{kept}"' in out and remote == 1) if kept else ("src=" not in out and remote == 0)


def test_formatted_email_with_its_picture(env):
    v = mailhtml.view(env.gm, _halden(env))
    assert "<b>date</b>" in v["html"] and 'src="data:image/png;base64,iVBOR' in v["html"]
    assert v["remote"] == 1 and v["missing"] == 0
    assert "<details><summary>Earlier emails</summary>On Friday" in v["html"] and v["html"].endswith("</details>")
    assert env.gm.write_log == []


def test_missing_picture_does_not_hide_the_email(env):
    env.gm.attachments.clear()
    v = mailhtml.view(env.gm, _halden(env))
    assert "<b>date</b>" in v["html"] and v["missing"] == 1


def test_forwarded_email_is_not_folded_away():
    out, _ = mailhtml.clean('<div class="gmail_quote">---------- Forwarded message ---------<br>the content</div>')
    assert "<details" not in out and "the content" in out


def test_forward_in_hebrew_is_not_folded_away():
    out, _ = mailhtml.clean('<div class="gmail_quote"><div dir="rtl" class="gmail_attr">---------- הודעה שהועברה ---------<br>x</div></div>')
    assert "<details" not in out
    out, _ = mailhtml.clean('<div class="gmail_quote"><div class="gmail_attr">On Mon, Dana wrote:<br></div>-----</div>')
    assert "<details" in out                                   # a reply still folds


@pytest.mark.parametrize("css", ["min-height:100vh", "height:100dvh", "height:calc(100VH - 10px)", "height:50vmax"])
def test_sizes_by_window_height_are_removed(css):
    """They would grow the frame without end (the frame follows the email's height)."""
    for out, _ in (mailhtml.clean(f'<div style="{css}">x</div>'), mailhtml.clean(f"<style>div{{{css}}}</style>")):
        assert not re.search(r"(?i)\dd?v(h|max)", out), out


def test_outlook_email_is_not_lost_in_its_comments():
    """Outlook ends its hidden blocks with <![endif]-->: the --> must stay, or the whole email is read as a comment."""
    src = ('<html><head><style><!-- p.MsoNormal{margin:0} --></style><!--[if gte mso 9]><xml><o:shapedefaults v:ext="edit" '
           'spidmax="1026" /></xml><![endif]--><!--[if gte mso 9]><xml><o:shapelayout v:ext="edit"></o:shapelayout></xml>'
           '<![endif]--></head><body lang=EN-US><div class=WordSection1><p class=MsoNormal>Hi Zohar, design inputs<o:p></o:p>'
           '</p><![if !supportLists]><span>1.</span><![endif]></div></body></html>')
    out, _ = mailhtml.clean(src)
    assert "Hi Zohar, design inputs" in out and "1." in out
    assert "shapedefaults" not in out and "endif" not in out


def test_plain_text_email_gets_links():
    out = mailhtml.text_to_html("See <b> https://a.test/x?a=1&b=2. or www.b.test, me@www.c.test")
    assert 'href="https://a.test/x?a=1&amp;b=2"' in out and 'href="http://www.b.test"' in out
    assert "&lt;b&gt;" in out and "www.c.test\"" not in out


def test_other_charset(env):
    m = env.gm.messages[_halden(env)]
    import base64
    m["payload"] = {"mimeType": "text/html", "headers": [{"name": "Content-Type", "value": "text/html; charset=windows-1255"}],
                    "body": {"data": base64.urlsafe_b64encode("<p>שלום</p>".encode("windows-1255")).decode()}}
    assert "שלום" in mailhtml.view(env.gm, m["id"])["html"]


def test_body_kept_by_gmail_as_attachment(env):
    m = env.gm.messages[_halden(env)]
    m["payload"] = {"mimeType": "text/html", "headers": [], "body": {"attachmentId": "big"}}
    env.gm.attachments["big"] = {"data": b64("<p>long</p>")}
    assert "<p>long</p>" in mailhtml.view(env.gm, m["id"])["html"]


def test_frame_never_allows_scripts():
    s = (FRONT / "EmailBody.jsx").read_text(encoding="utf-8")
    assert re.search(r"const SANDBOX = 'allow-same-origin allow-popups allow-popups-to-escape-sandbox'", s)
    assert "sandbox={SANDBOX}" in s and "default-src 'none'" in s and "script-src" not in s


def test_api(tmp_path, monkeypatch):
    monkeypatch.setenv("GMAIL_MODE", "fake")
    from fastapi.testclient import TestClient
    from app import main
    with TestClient(main.app) as c:
        mid = c.get("/api/threads/t-today-halden").json()["messages"][-1]["gmail_message_id"]
        r = c.get(f"/api/messages/{mid}/formatted")
        assert r.status_code == 200 and "<b>date</b>" in r.json()["html"] and r.headers["cache-control"] == "no-store"
        assert c.get("/api/messages/not-mine/formatted").status_code == 404
        real, main.S.adapter = main.S.adapter, None
        assert c.get(f"/api/messages/{mid}/formatted").status_code == 409
        main.S.adapter = real
        del main.S.adapter.messages[mid]
        assert c.get(f"/api/messages/{mid}/formatted").status_code == 404
