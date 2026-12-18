"""Topic icons (R143): set on create, changed or cleared on the topic page, shown with the topic everywhere it is listed."""
import os

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def client():
    os.environ["GMAIL_MODE"] = "fake"
    from app import main
    with TestClient(main.app) as c:
        yield c
        main.S.con.execute("DELETE FROM topics")


def test_icon_on_create_change_and_lists(client):
    from app.main import S
    gid = S.con.execute("SELECT gmail_thread_id FROM threads WHERE excluded IS NULL LIMIT 1").fetchone()[0]
    r = client.post("/api/topics/learn", json={"title": "Icon topic", "query": "", "category": "", "icon": "🛒",
                                               "threads": [gid], "add_if_exists": True, "use_ai": False}).json()
    key = r["topic"]["key"]
    assert r["topic"]["icon"] == "🛒" and r["topic"]["category"] is None          # no category = none
    assert next(t for t in client.get("/api/topics").json() if t["key"] == key)["icon"] == "🛒"
    assert any(t["key"] == key and t["icon"] == "🛒" for t in client.get("/api/thread-topics").json()[gid])
    assert any(t["key"] == key and t["icon"] == "🛒" for t in client.get("/api/threads/" + gid).json()["topics"])

    # Same name again from another card: the topic keeps its own icon.
    client.post("/api/topics/learn", json={"title": "Icon topic", "icon": "📦", "threads": [gid], "add_if_exists": True, "use_ai": False})
    assert client.get("/api/topics/" + key).json()["icon"] == "🛒"

    assert client.put("/api/topics/" + key, json={"icon": "📦"}).json()["icon"] == "📦"
    assert client.put("/api/topics/" + key, json={"icon": ""}).json()["icon"] is None       # No icon
    assert client.put("/api/topics/" + key, json={"category": "Vendor"}).json()["icon"] is None   # other edits leave it


def test_no_icon_given_is_none(client):
    r = client.post("/api/topics/learn", json={"title": "Plain topic", "query": "", "use_ai": False}).json()
    assert r["topic"].get("icon") is None
