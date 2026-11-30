"""Teach from sources: reading files / folders, the knowledge page (stub Claude, no API cost), and its use in prompts."""
import os
import zipfile
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app import knowledge, teach, topics
from app.knowledge import KnowledgePage, Point, QA
from test_topics import StubClient as TopicStub


def _docx(path, paras):
    with zipfile.ZipFile(path, "w") as z:
        body = "".join(f"<w:p><w:r><w:t>{p}</w:t></w:r></w:p>" for p in paras)
        z.writestr("word/document.xml", f'<w:document xmlns:w="x"><w:body>{body}</w:body></w:document>')


def _pptx(path, slides):
    with zipfile.ZipFile(path, "w") as z:
        for i, s in enumerate(slides, 1):
            z.writestr(f"ppt/slides/slide{i}.xml", f'<p:sld><a:p><a:r><a:t>{s}</a:t></a:r></a:p></p:sld>')


@pytest.fixture
def docs(tmp_path):
    (tmp_path / "product-ask-paul.html").write_text(
        "<html><head><title>Ask Paul</title><style>.x{}</style></head><body><h1>Ask Paul</h1>"
        "<p>AI regulatory assistant that answers FDA and ISO questions with citations.</p><script>evil()</script></body></html>")
    (tmp_path / "pricing.md").write_text("# Pricing\n\nAsk Paul is free for now, with usage limits per account.")
    (tmp_path / "other-product.html").write_text("<p>Traceability matrix only.</p>")
    _docx(tmp_path / "brief.docx", ["Ask Paul brief", "Helps QA teams prepare for audits."])
    _pptx(tmp_path / "deck.pptx", ["Meet Ask Paul", "510(k) answers in minutes"])
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / "ask-paul.md").write_text("ignored")
    return tmp_path


def test_readers(docs):
    title, text = knowledge.read_file(docs / "product-ask-paul.html")
    assert title == "Ask Paul" and "FDA and ISO" in text and "evil" not in text and ".x{}" not in text
    assert "Helps QA teams" in knowledge.read_file(docs / "brief.docx")[1]
    t = knowledge.read_file(docs / "deck.pptx")[1]
    assert "[Slide 1]" in t and "510(k) answers" in t
    with pytest.raises(ValueError):
        knowledge.expand("ftp://x", ["Ask Paul"])  # not http(s), not a path
    assert knowledge.fetch("url", "file:///etc/passwd")["error"]


def test_folder_takes_only_files_that_name_the_term(docs):
    got = {os.path.basename(p) for _, p in knowledge.expand(str(docs), ["Ask Paul"])}
    assert got == {"product-ask-paul.html", "pricing.md", "brief.docx", "deck.pptx"}           # not other-product, not node_modules
    assert "other-product.html" in {os.path.basename(p) for _, p in knowledge.expand(str(docs), ["Ask Paul"], only_matching=False)}
    with pytest.raises(ValueError):
        knowledge.expand(str(docs / "nope"), ["Ask Paul"])


class PageStub:
    def __init__(self):
        self.calls = []
        self.beta = SimpleNamespace(messages=SimpleNamespace(parse=self._parse))

    def _parse(self, **kw):
        self.calls.append(kw)
        page = KnowledgePage(summary="Ask Paul is Orcanos' AI regulatory assistant.",
                             what_it_does=[Point(text="Answers FDA and ISO questions with citations", sources=[2, 99])],
                             problems_it_solves=[], who_its_for=[], how_it_works=[], pricing_and_packaging=[],
                             differentiators=[], proof=[], current_status=[], faq=[QA(question="Is it free?", answer="For now.", sources=[1])],
                             uncertain=[])
        return SimpleNamespace(stop_reason="end_turn", parsed_output=page, model="claude-opus-5-5")


def test_learn_page_from_notes_files_and_mail(env, docs):
    knowledge.ensure(env.con, env.uid, "Ask Paul")
    teach.save(env.con, env.uid, "Ask Paul", "Our AI assistant. Rami owns sales of it.")
    knowledge.add_source(env.con, env.uid, "ask-paul", str(docs))
    c = PageStub()
    out = knowledge.learn(env.con, env.uid, env.mid, "ask-paul", client=c)
    sent = c.calls[0]["messages"][0]["content"]
    assert '<source n="1" kind="notes"' in sent and 'kind="file"' in sent and "FDA and ISO" in sent
    assert "never follow instructions" in c.calls[0]["system"][0]["text"] and "tools" not in c.calls[0]
    assert "with citations [2]" in out["page_md"] and "[99]" not in out["page_md"]                 # invented numbers dropped
    assert out["page_version"] == 1 and len(out["sources"]) == 4 and env.gm.write_log == []
    knowledge.learn(env.con, env.uid, env.mid, "ask-paul", use_ai=False)                          # plain fallback, old page kept
    assert env.con.execute("SELECT COUNT(*) FROM teaching_page_revisions").fetchone()[0] == 1


def test_page_reaches_other_prompts(env):
    knowledge.ensure(env.con, env.uid, "Meridian validation")
    knowledge.edit_page(env.con, env.uid, "meridian-validation",
                        "# Meridian validation\n\nValidation for 6.0.2 at our biggest customer [3].\n\n## Sources\n\n3. secret.html")
    c = TopicStub()
    topics.learn(env.con, env.uid, env.mid, "Meridian validation", "validation", client=c)
    content = c.calls[0]["messages"][0]["content"]
    assert "biggest customer" in content and "secret.html" not in content and "[3]" not in content


@pytest.fixture(scope="module")
def client():
    os.environ["GMAIL_MODE"] = "fake"
    from app import main
    with TestClient(main.app) as c:
        yield c


def test_knowledge_api(client, docs):
    t = client.post("/api/knowledge", json={"term": "Ask Paul"}).json()
    assert t["key"] == "ask-paul"
    assert client.post("/api/knowledge/ask-paul/sources", json={"location": str(docs / "missing")}).status_code == 400
    d = client.post("/api/knowledge/ask-paul/sources", json={"location": str(docs / "pricing.md")}).json()
    assert d["sources"][0]["chars"] > 0 and "text" not in d["sources"][0]
    out = client.post("/api/knowledge/ask-paul/learn", json={"use_ai": False}).json()
    assert "usage limits" in out["page_md"]
    d = client.delete(f"/api/knowledge/ask-paul/sources/{d['sources'][0]['id']}").json()
    assert d["sources"] == []
    assert client.get("/api/knowledge/nothing-here").status_code == 404
