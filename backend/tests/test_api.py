import os

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    os.environ["GMAIL_MODE"] = "fake"
    from app import main
    with TestClient(main.app) as c:
        yield c


def test_status_says_fake_and_never_sends(client):
    s = client.get("/api/status").json()
    assert s["mode"] == "fake" and s["sends_email"] is False and s["live_writes_allowed"] is False


def test_review_and_thread(client):
    r = client.get("/api/review").json()
    assert r["items"] and r["items"][0]["priority"] == "P1"
    t = client.get(f"/api/threads/{r['items'][0]['gmail_thread_id']}").json()
    assert t["messages"] and t["org"]["name"] == "Halden Surgical"


def test_preview_then_execute(client):
    item = next(i for i in client.get("/api/review").json()["items"] if i["disposition"] == "trash")
    p = client.post("/api/actions/preview", json={"items": [{"gmail_thread_id": item["gmail_thread_id"], "action": "trash",
                                                             "eligible_message_id": item["eligible_message_id"]}]}).json()
    assert "Trash" in p["items"][0]["description"]
    assert client.post("/api/actions/execute", json={"batch_id": p["batch_id"], "confirm_token": "nope"}).status_code == 403
    ok = client.post("/api/actions/execute", json={"batch_id": p["batch_id"], "confirm_token": p["confirm_token"]}).json()
    assert ok["batch"]["status"] == "done"
    assert client.get("/api/activity").json()[0]["result"] == "done"


def test_live_switch_needs_typed_confirmation(client):
    assert client.post("/api/settings/live-writes", json={"enabled": True}).status_code == 400
    assert client.post("/api/settings/live-writes", json={"enabled": False}).json()["live_writes_allowed"] is False


def test_insights_crm_search_playbook_tasks_help(client):
    i = client.get("/api/insights").json()
    assert i["overlooked"] and i["excluded"]["promo"] > 0
    orgs = client.get("/api/orgs").json()
    halden = next(o for o in orgs if o["name"] == "Halden Surgical")
    assert client.get(f"/api/orgs/{halden['id']}").json()["years"]
    ppl = client.get("/api/people", params={"q": "Dana"}).json()
    assert client.patch(f"/api/people/{ppl[0]['id']}", json={"importance": "vip", "notes": "Prefers short emails"}).json()["importance"] == "vip"
    assert client.get("/api/playbook").json()["vips"][0]["name"] == "Dana Whitlock"
    assert client.post("/api/playbook/rules", json={"match_type": "domain", "pattern": "spam.test", "treatment": "junk"}).status_code == 200
    assert client.post("/api/playbook/import-rules", json={"md": "- domain: a.test -> junk"}).json()["applied"] is False
    hits = client.get("/api/search", params={"q": "support account"}).json()["results"]
    assert any("Support account" in h["subject"] for h in hits)
    assert client.post("/api/tasks", json={"title": "Call Dana", "priority": "P1"}).json()["created"]
    assert "Orcanos Mail" in client.get("/api/help").json()["markdown"]
