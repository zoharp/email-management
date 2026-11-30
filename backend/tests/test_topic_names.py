"""Topic names: two topics never overwrite each other, whatever their slugs; a rename changes one topic only."""
import os

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def client():
    os.environ["GMAIL_MODE"] = "fake"
    from app import main
    with TestClient(main.app) as c:
        yield c


@pytest.fixture(autouse=True)
def clean(client):
    yield
    from app.main import MODE, S
    assert MODE == 'fake'      # in-memory demo, never the real mailbox
    S.con.execute("DELETE FROM topics")
    S.con.execute("DELETE FROM work_types")


LEARN = "/api/topics/learn"
HEB1, HEB2 = "\u05d7\u05d5\u05d6\u05d4", "\u05d5\u05d9\u05d6\u05d4"


def make(client, title, **kw):
    return client.post(LEARN, json={"title": title, "query": "", "use_ai": False, **kw}).json()["topic"]


def titles(client):
    r = client.get("/api/topics").json()
    return sorted(t["title"] for t in (r["topics"] if isinstance(r, dict) else r))


@pytest.mark.parametrize("a,b", [("M&A", "M A"), (HEB1, HEB2), ("x" * 60 + "1", "x" * 60 + "2")])
def test_creating_a_topic_never_renames_another(client, a, b):
    ta, tb = make(client, a), make(client, b)
    assert ta["id"] != tb["id"] and ta["key"] != tb["key"]
    assert {a, b} <= set(titles(client))


@pytest.mark.parametrize("a,b", [("M&A", "M A"), (HEB1, HEB2)])
def test_rename_to_a_name_with_the_same_slug(client, a, b):
    ta, other = make(client, a), make(client, "Other")
    t = client.put(f"/api/topics/{other['key']}", json={"title": b}).json()
    assert t["id"] == other["id"] and t["key"] != ta["key"]
    assert client.get(f"/api/topics/{ta['key']}").json()["title"] == a


def test_same_name_is_the_same_topic(client):
    assert make(client, "M&A")["id"] == make(client, "m&a")["id"]


def test_learn_again_on_a_renamed_topic_stays_on_it(client):
    t = make(client, "Alpha")
    r = client.put(f"/api/topics/{t['key']}", json={"title": "Beta"}).json()
    assert make(client, "Alpha", key=r["key"])["id"] == t["id"]
    assert "Alpha" not in titles(client)
    stale = client.post(LEARN, json={"key": t["key"], "title": "Alpha", "query": "", "use_ai": False})
    assert stale.status_code == 404 and "Alpha" not in titles(client)


def test_rename_moves_the_kind_of_work_only_for_that_topic(client):
    a, b = make(client, "Alpha"), make(client, "Beta")
    from app.main import S
    for n, k in (("W1", a["key"]), ("W2", b["key"])):
        S.con.execute("INSERT INTO work_types(user_id,name,topic_key) VALUES (?,?,?)", (S.user_id, n, k))
    client.put(f"/api/topics/{a['key']}", json={"title": "Gamma"})
    assert dict(S.con.execute("SELECT name, topic_key FROM work_types WHERE name IN ('W1','W2')").fetchall()) == {"W1": "gamma", "W2": "beta"}


def test_create_refuses_a_name_already_used(client):
    t = make(client, "M&A", query="Northbeam")
    r = client.post(LEARN, json={"title": "m&a", "query": "", "create": True, "use_ai": False})
    assert r.status_code == 409 and client.get(f"/api/topics/{t['key']}").json()["query"] == "Northbeam"
