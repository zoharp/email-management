"""0.1.3: insight marks (remove / comment), topic fact sheet + pinned threads + category, AI wizard prompts and runs.
Claude is a stub here: no API cost, and we check the emails go in as data and only the web tool is offered."""
import os
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app import topics, wizard


class StubClient:
    def __init__(self):
        self.calls = []
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self.create))

    def create(self, **kw):
        self.calls.append(kw)
        return SimpleNamespace(stop_reason="end_turn", model="claude-opus-5-5",
                               content=[SimpleNamespace(type="text", text="## Recommendation\n**Explore carefully** [1]")])


@pytest.fixture(scope="module")
def client():
    os.environ["GMAIL_MODE"] = "fake"
    from app import main
    with TestClient(main.app) as c:
        yield c


def test_remove_restore_and_comment_an_insight(client):
    ov = client.get("/api/insights").json()["overlooked"]
    gid = ov[0]["thread"]
    assert ov[0]["mark"] is None and "labels" in ov[0]
    client.put("/api/insights/marks", json={"kind": "overlooked", "thread": gid, "note": "Called them on Monday"})
    r = client.put("/api/insights/marks", json={"kind": "overlooked", "thread": gid, "status": "removed"}).json()
    assert r["status"] == "removed" and r["note"] == "Called them on Monday"     # removing keeps the comment
    item = next(o for o in client.get("/api/insights").json()["overlooked"] if o["thread"] == gid)
    assert item["mark"]["status"] == "removed"
    assert client.put("/api/insights/marks", json={"kind": "overlooked", "thread": gid, "status": "open"}).json()["status"] == "open"
    t = client.get(f"/api/threads/{gid}").json()
    assert t["notes"][0]["note"] == "Called them on Monday" and t["labels"]
    assert client.put("/api/insights/marks", json={"kind": "bogus", "thread": gid}).status_code == 400


def test_add_to_topic_with_category_and_fact_sheet(client):
    r = client.post("/api/topics/learn", json={"title": "Northbeam investment", "query": "Northbeam",
                                               "category": "Business opportunity", "threads": ["t-opp-northbeam"],
                                               "use_ai": False}).json()
    key = r["topic"]["key"]
    t = client.get(f"/api/topics/{key}").json()
    f = t["facts"]
    assert t["category"] == "Business opportunity" and t["pinned"] == ["t-opp-northbeam"]
    assert f["conversations"] == 1 and f["emails"] == 2 and f["last_from"] == "Aubrey Lane"
    assert f["people"][0]["email"] == "aubrey@northbeam-capital.test" and f["people"][0]["from_them"] == 2
    assert f["threads"][0]["labels"] == ["0. Handled"] and f["threads"][0]["state"] == "Handled"
    listed = next(x for x in client.get("/api/topics").json() if x["key"] == key)
    assert listed["summary"]["people"] == ["Aubrey Lane"] and listed["category"] == "Business opportunity"
    # take the thread out: the topic no longer has it
    t = client.post(f"/api/topics/{key}/threads", json={"gmail_thread_id": "t-opp-northbeam", "remove": True}).json()
    assert t["facts"] is None and t["taken_out"] == ["t-opp-northbeam"]
    client.post(f"/api/topics/{key}/threads", json={"gmail_thread_id": "t-opp-northbeam"})
    assert client.put(f"/api/topics/{key}", json={"category": "Investor"}).json()["category"] == "Investor"


def test_prompts_are_seeded_and_editable(client):
    d = client.get("/api/wizard/prompts").json()
    keys = {p["key"]: p for p in d["prompts"]}
    assert {"investment_ma", "partnership", "customer_lead", "status"} <= set(keys)
    assert keys["investment_ma"]["web"] == 1 and "portfolio" in keys["investment_ma"]["body"]
    assert "Business opportunity" in d["categories"]
    d = client.put("/api/wizard/prompts/investment_ma", json={**keys["investment_ma"], "body": "My own version"}).json()
    p = next(p for p in d["prompts"] if p["key"] == "investment_ma")
    assert p["body"] == "My own version" and p["version"] == 2
    assert client.put("/api/wizard/prompts/x", json={"title": "", "body": ""}).status_code == 400


def test_wizard_without_key_says_so(client, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    client.post("/api/topics/learn", json={"title": "Northbeam investment", "query": "Northbeam", "use_ai": False})
    r = client.post("/api/topics/northbeam-investment/analyze", json={"prompt_key": "status"})
    assert r.status_code == 409 and "anthropic_key.txt" in r.json()["detail"]


def test_wizard_run_with_stub(env):
    topics.learn(env.con, env.uid, env.mid, "Northbeam", "Northbeam", use_ai=False, pin=["t-opp-northbeam"])
    t = dict(env.con.execute("SELECT * FROM topics WHERE key='northbeam'").fetchone())
    c = StubClient()
    a = wizard.run(env.con, env.mid, t, "Investment / M&A opportunity", "Check their portfolio.", web=True, client=c,
                   prompt_key="investment_ma")
    kw = c.calls[0]
    assert kw["tools"] == [wizard.WEB_TOOL] and kw["model"] == "claude-opus-5-5" and kw["fallbacks"] == "default"
    user = kw["messages"][0]["content"]
    assert "<emails>" in user and "<task>\nCheck their portfolio.\n</task>" in user and "data" in kw["system"][0]["text"]
    assert a["result_md"].startswith("## Recommendation") and "## Sources" in a["result_md"] and a["web"] == 1
    c2 = StubClient()
    wizard.run(env.con, env.mid, t, "Status", "Where are we?", web=False, client=c2)
    assert "tools" not in c2.calls[0]                                  # no web unless the prompt asks for it
    assert env.con.execute("SELECT COUNT(*) FROM topic_analyses").fetchone()[0] == 2


def test_rename_topic_keeps_its_mail_and_key_follows(client):
    client.post("/api/topics/learn", json={"title": "Northbeam investment", "query": "Northbeam",
                                          "threads": ["t-opp-northbeam"], "use_ai": False})
    client.post("/api/topics/learn", json={"title": "Other", "query": "Northbeam", "use_ai": False})
    t = client.put("/api/topics/northbeam-investment", json={"title": "Northbeam round A"}).json()
    assert t["title"] == "Northbeam round A" and t["key"] == "northbeam-round-a" and t["pinned"] == ["t-opp-northbeam"]
    assert client.get("/api/topics/northbeam-investment").status_code == 404
    assert client.put("/api/topics/northbeam-round-a", json={"title": "Other"}).status_code == 409
    assert client.put("/api/topics/northbeam-round-a", json={"title": "  "}).status_code == 400


def test_topic_people_hide_take_out_and_move(client):
    """People involved, one by one: hide, show, take out their conversations, move them to another topic."""
    key = client.post("/api/topics/learn", json={"title": "Northbeam investment", "query": "",
                                                 "threads": ["t-opp-northbeam"], "use_ai": False}).json()["topic"]["key"]
    other = client.post("/api/topics/learn", json={"title": "Investors", "query": "", "use_ai": False}).json()["topic"]["key"]
    email = "aubrey@northbeam-capital.test"
    p = client.get(f"/api/topics/{key}").json()["facts"]["people"][0]
    assert p["email"] == email and p["threads"] == ["t-opp-northbeam"] and p["category"]
    f = client.post(f"/api/topics/{key}/people", json={"email": email, "action": "hide"}).json()["facts"]
    assert email not in [x["email"] for x in f["people"]] and f["hidden_people"][0]["email"] == email
    assert f["conversations"] == 1                                   # hiding keeps the conversations
    f = client.post(f"/api/topics/{key}/people", json={"email": email, "action": "show"}).json()["facts"]
    assert f["people"][0]["email"] == email and not f["hidden_people"]
    t = client.post(f"/api/topics/{key}/people", json={"email": email, "action": "move", "to": other}).json()
    assert t["facts"] is None and t["taken_out"] == ["t-opp-northbeam"]
    assert client.get(f"/api/topics/{other}").json()["pinned"] == ["t-opp-northbeam"]
    assert client.post(f"/api/topics/{key}/people", json={"email": email, "action": "nope"}).status_code == 400


def test_topic_move_to_missing_topic_changes_nothing(client):
    key = client.post("/api/topics/learn", json={"title": "Move check", "query": "", "threads": ["t-opp-northbeam"],
                                                 "use_ai": False}).json()["topic"]["key"]
    body = {"email": "aubrey@northbeam-capital.test", "action": "move"}
    for to, code in (("no-such-topic", 404), (key, 400)):
        assert client.post(f"/api/topics/{key}/people", json={**body, "to": to}).status_code == code
        t = client.get(f"/api/topics/{key}").json()
        assert not t["facts"]["hidden_people"] and t["taken_out"] == []


def test_new_topic_with_a_taken_name_keeps_its_words(client):
    learn = lambda q: client.post("/api/topics/learn", json={"title": "Taken name", "query": q, "use_ai": False}).json()["topic"]
    assert learn("Northbeam")["query"] == "Northbeam"
    assert learn("")["query"] == "Northbeam"
    assert client.put("/api/topics/taken-name", json={"query": ""}).json()["query"] == ""    # Remove word matches
