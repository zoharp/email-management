"""Data sources (R214, D102): a library of web links with a name, a description and Claude's search description."""
import os
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app import ai_usage, crm, datasources
from test_customers import NOW, put, raw

DAY = 86_400_000


def _put_guide(env):
    put(env, "DS1", raw("DS1a", "DS1", "Hi, the validation guide is at https://docs.vesco.test/validation-guide/ "
                        "and it covers IQ and OQ steps.", NOW - 2 * DAY, "Dana <dana@vesco.test>", "Validation of release 5"))


def test_save_from_a_conversation_keeps_the_email_line(env):
    _put_guide(env)
    s = datasources.save(env.con, env.uid, env.mid, {"url": "https://docs.vesco.test/validation-guide", "name": "Validation guide",
                                                     "description": "For customers validating a release", "gmail_thread_id": "DS1"})
    assert s["host"] == "docs.vesco.test" and s["found_subject"] == "Validation of release 5"
    assert "IQ and OQ" in s["context"]
    # the same address again (with a closing /) updates it, no second row
    s2 = datasources.save(env.con, env.uid, env.mid, {"url": "https://docs.vesco.test/validation-guide/", "name": "Validation guide v5"})
    assert s2["id"] == s["id"] and s2["name"] == "Validation guide v5" and s2["description"] == "For customers validating a release"
    assert datasources.keys(env.con, env.uid) == {"https://docs.vesco.test/validation-guide": s["id"]}


def test_name_from_the_address_and_bad_links(env):
    s = datasources.save(env.con, env.uid, env.mid, {"url": "portal.vesco.test/price-list.html"})
    assert s["url"] == "https://portal.vesco.test/price-list.html" and s["name"] == "portal.vesco.test · price list"
    for bad in ("", "javascript:alert(1)", "https://x", "ftp://files.vesco.test/a"):
        with pytest.raises(crm.EditError):
            datasources.save(env.con, env.uid, env.mid, {"url": bad})


def test_search_every_word_name_first(env):
    a = datasources.save(env.con, env.uid, env.mid, {"url": "https://a.vesco.test/guide", "name": "Validation guide",
                                                     "description": "IQ OQ steps"})
    b = datasources.save(env.con, env.uid, env.mid, {"url": "https://b.vesco.test/prices", "name": "Price list 2027",
                                                     "description": "Licence prices, validation add-on"})
    ids = lambda q: [x["id"] for x in datasources.search(env.con, env.uid, env.mid, q)["sources"]]
    assert ids("validation") == [a["id"], b["id"]]          # name match beats description match
    assert ids("validation price") == [b["id"]]             # every word must match
    assert ids("b.vesco") == [b["id"]]                      # the address counts
    assert ids("nothing-like-this") == []
    env.con.execute("UPDATE data_sources SET ai_keywords='[\"pricing\"]' WHERE id=?", (b["id"],))
    assert ids("pricing") == [b["id"]]                      # Claude's keywords count


def test_use_counts_and_the_conversation_comes_first(env):
    _put_guide(env)
    a = datasources.save(env.con, env.uid, env.mid, {"url": "https://other.vesco.test/x", "name": "Other"})
    b = datasources.save(env.con, env.uid, env.mid, {"url": "https://docs.vesco.test/validation-guide", "name": "Guide"})
    for _ in range(3):
        datasources.use(env.con, env.uid, a["id"], "ELSEWHERE")
    assert datasources.search(env.con, env.uid, env.mid)["sources"][0]["id"] == a["id"]       # most used first
    top = datasources.search(env.con, env.uid, env.mid, gid="DS1")["sources"][0]
    assert top["id"] == b["id"] and top["near"]               # its link is in this conversation
    u = datasources.use(env.con, env.uid, b["id"], "DS1")
    assert u["used_count"] == 1 and u["uses"][0]["subject"] == "Validation of release 5"


def test_edit_and_delete(env):
    a = datasources.save(env.con, env.uid, env.mid, {"url": "https://a.vesco.test/1", "name": "One"})
    b = datasources.save(env.con, env.uid, env.mid, {"url": "https://a.vesco.test/2", "name": "Two"})
    env.con.execute("UPDATE data_sources SET ai_description='old' WHERE id=?", (a["id"],))
    assert datasources.update(env.con, env.uid, a["id"], {"description": "new words"})["ai_description"] == "old"
    assert datasources.update(env.con, env.uid, a["id"], {"url": "https://a.vesco.test/1b"})["ai_description"] is None  # new link: describe again
    with pytest.raises(crm.EditError, match="already"):
        datasources.update(env.con, env.uid, a["id"], {"url": "https://a.vesco.test/2/"})
    with pytest.raises(crm.EditError, match="name"):
        datasources.update(env.con, env.uid, a["id"], {"name": " "})
    datasources.use(env.con, env.uid, b["id"], "T")
    datasources.delete(env.con, env.uid, b["id"])
    assert env.con.execute("SELECT COUNT(*) FROM data_source_uses").fetchone()[0] == 0
    with pytest.raises(crm.EditError):
        datasources.get(env.con, env.uid, b["id"])


class _Client:
    def __init__(self):
        self.sent = None
        self.beta = SimpleNamespace(messages=SimpleNamespace(parse=self.parse))

    def parse(self, **kw):
        self.sent = kw
        out = datasources.Described(description="Validation guide for customers.", keywords=["IQ", "OQ", "validation how-to"])
        return SimpleNamespace(parsed_output=out, stop_reason="end_turn", model=kw["model"],
                               usage=SimpleNamespace(input_tokens=200, output_tokens=40, cache_read_input_tokens=0,
                                                     cache_creation_input_tokens=0))


def test_claude_description_is_saved_and_recorded(env):
    _put_guide(env)
    s = datasources.save(env.con, env.uid, env.mid, {"url": "https://docs.vesco.test/validation-guide", "name": "Guide", "gmail_thread_id": "DS1"})
    c = _Client()
    d = datasources.describe(env.con, env.uid, s["id"], client=c)
    assert d["ai_description"] == "Validation guide for customers." and d["ai_keywords"] == ["IQ", "OQ", "validation how-to"]
    prompt = c.sent["messages"][0]["content"]
    assert "<email_line>" in prompt and "IQ and OQ" in prompt and "tools" not in c.sent
    assert env.con.execute("SELECT source FROM ai_usage ORDER BY id DESC LIMIT 1").fetchone()[0] == "source_describe"
    assert "source_describe" in ai_usage.SOURCES
    assert [x["id"] for x in datasources.search(env.con, env.uid, env.mid, "how-to")["sources"]] == [s["id"]]


@pytest.fixture(scope="module")
def client():
    os.environ["GMAIL_MODE"] = "fake"
    from app import main
    with TestClient(main.app) as c:
        yield c


def test_api(client):
    r = client.post("/api/data-sources", json={"url": "https://kb.vesco.test/api-ref", "name": "API reference", "description": "REST calls"})
    assert r.status_code == 200
    sid = r.json()["id"]
    assert any(x["id"] == sid for x in client.get("/api/data-sources?q=rest").json()["sources"])
    assert client.get("/api/data-sources/keys").json()["https://kb.vesco.test/api-ref"] == sid
    assert client.post(f"/api/data-sources/{sid}/use", json={"gmail_thread_id": "x"}).json()["used_count"] == 1
    assert client.patch(f"/api/data-sources/{sid}", json={"url": "nope"}).status_code == 400
    assert client.post("/api/data-sources", json={"url": "javascript:x"}).status_code == 400
    assert client.delete(f"/api/data-sources/{sid}").status_code == 200
    assert client.get(f"/api/data-sources/{sid}").status_code == 404
