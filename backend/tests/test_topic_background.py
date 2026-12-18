"""Add to topic -> Create: saved at once, the AI brief written afterwards without undoing what the user did meanwhile."""
import os

import pytest
from fastapi.testclient import TestClient

G = "t-opp-northbeam"


@pytest.fixture()
def client(monkeypatch):
    os.environ["GMAIL_MODE"] = "fake"
    from app import main
    with TestClient(main.app) as c:
        assert main.MODE == "fake"      # in-memory demo, never the real mailbox
        yield c
        main.S.con.execute("DELETE FROM topics")


def create(client, title="Background", query="Northbeam", **kw):
    r = client.post("/api/topics/learn", json={"title": title, "query": query, "category": "Legal", "threads": [G],
                                               "add_if_exists": True, "use_ai": False, **kw})
    assert r.status_code == 200
    return r.json()


def brief(during=None, fail=False):
    """Stands in for topics.ask_claude; `during` runs while "Claude" is writing."""
    def ask(title, rows, *a, **k):
        from app import topics
        if during:
            during()
        if fail:
            raise RuntimeError("no answer")
        return topics.extractive(title, rows), "stub-ai"
    return ask


@pytest.fixture()
def ai(monkeypatch):
    from app import topics
    monkeypatch.setenv("ANTHROPIC_API_KEY", "stub")
    return lambda **k: monkeypatch.setattr(topics, "ask_claude", brief(**k))


def test_create_saves_at_once_then_brief(client, ai):
    ai()
    t = create(client)["topic"]
    assert t["engine"] == "extractive" and t["category"] == "Legal"
    assert client.post("/api/topics/brief", json={"id": t["id"]}).json()["written"]
    got = client.get("/api/topics/" + t["key"]).json()
    assert got["engine"] == "stub-ai" and [r["version"] for r in got["revisions"]] == [1]


def test_trying_again_adds_and_keeps_words_and_category(client):
    a = create(client)["topic"]
    b = create(client, title="bACKGROUND", query="other words", category="Vendor")
    assert b["existed"] and b["topic"]["id"] == a["id"]
    got = client.get("/api/topics/" + a["key"]).json()
    assert (got["query"], got["category"]) == ("Northbeam", "Legal")


def test_failed_brief_is_reported_and_topic_stays(client, ai):
    ai(fail=True)
    t = create(client)["topic"]
    r = client.post("/api/topics/brief", json={"id": t["id"]})
    assert r.status_code == 502 and "AI brief failed" in r.json()["detail"]
    assert client.get("/api/topics/" + t["key"]).json()["engine"] == "extractive"


def test_rename_and_new_words_while_the_brief_is_written(client, ai):
    t = create(client)["topic"]
    ai(during=lambda: client.put("/api/topics/" + t["key"], json={"title": "Renamed", "query": "newword"}))
    assert client.post("/api/topics/brief", json={"id": t["id"]}).json()["written"]
    got = client.get("/api/topics").json()
    assert [(x["title"], x["query"], x["engine"]) for x in got] == [("Renamed", "newword", "stub-ai")]


def test_edited_brief_is_not_overwritten(client, ai):
    t = create(client)["topic"]
    ai(during=lambda: client.put("/api/topics/" + t["key"], json={"brief_md": "Mine"}))
    assert not client.post("/api/topics/brief", json={"id": t["id"]}).json()["written"]
    assert client.get("/api/topics/" + t["key"]).json()["brief_md"] == "Mine"


def test_deleted_topic_does_not_come_back(client, ai):
    t = create(client)["topic"]
    ai(during=lambda: client.delete("/api/topics/" + t["key"]))
    assert not client.post("/api/topics/brief", json={"id": t["id"]}).json()["written"]
    assert client.get("/api/topics").json() == []


def test_no_key_no_call(client, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    t = create(client)["topic"]
    assert client.post("/api/topics/brief", json={"id": t["id"]}).json() == {"ok": True, "written": False}
