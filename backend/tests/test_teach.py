"""Teach AI: save / version / lookup, and the taught text reaching the Claude prompt (stub client, no API cost)."""
import os

import pytest
from fastapi.testclient import TestClient

from app import teach, topics
from test_topics import StubClient


def test_save_versions_and_relevance(env):
    t = teach.save(env.con, env.uid, "Ask Paul", "Our AI assistant inside Orcanos.", "AskPaul")
    assert t["key"] == "ask-paul" and t["version"] == 1
    t = teach.save(env.con, env.uid, "ask paul", "Our AI assistant. Rami owns it.")
    assert t["version"] == 2 and t["body_md"].endswith("Rami owns it.")
    assert env.con.execute("SELECT COUNT(*) FROM teaching_revisions").fetchone()[0] == 1
    assert [x["key"] for x in teach.relevant(env.con, env.uid, "Re: Please send me all on ASK PAUL")] == ["ask-paul"]
    assert teach.relevant(env.con, env.uid, "Ask Pauline about the invoice") == []          # whole words only
    with pytest.raises(ValueError):
        teach.save(env.con, env.uid, "Ask Paul", "  ")
    assert env.gm.write_log == []


def test_taught_text_goes_into_the_brief_prompt(env):
    teach.save(env.con, env.uid, "Meridian validation", "Meridian is our biggest customer; validation is for 6.0.2.")
    c = StubClient()
    topics.learn(env.con, env.uid, env.mid, "Meridian validation", "validation account:Meridian", client=c)
    content = c.calls[0]["messages"][0]["content"]
    assert "<taught>" in content and "biggest customer" in content and "written by Zohar himself" in content
    assert content.index("<taught>") < content.index("<emails>")


def test_no_taught_block_when_nothing_applies(env):
    c = StubClient()
    topics.learn(env.con, env.uid, env.mid, "Meridian validation", "validation", client=c)
    assert "<taught>" not in c.calls[0]["messages"][0]["content"]


@pytest.fixture(scope="module")
def client():
    os.environ["GMAIL_MODE"] = "fake"
    from app import main
    with TestClient(main.app) as c:
        yield c


def test_teach_api(client):
    item = client.get("/api/review").json()["items"][0]
    gid, subject = item["gmail_thread_id"], item["subject"]
    assert client.post("/api/teach", json={"term": "", "body_md": "x"}).status_code == 400
    t = client.post("/api/teach", json={"term": subject, "body_md": "What it is.", "gmail_thread_id": gid}).json()
    k = client.get("/api/teach/lookup", params={"term": subject}).json()
    assert k["taught"]["key"] == t["key"] and k["emails"] >= 1
    assert any(x["key"] == t["key"] for x in client.get(f"/api/threads/{gid}").json()["taught"])
    assert [x["key"] for x in client.get("/api/teach").json()] == [t["key"]]
    client.delete(f"/api/teach/{t['key']}")
    assert client.get("/api/teach").json() == []
