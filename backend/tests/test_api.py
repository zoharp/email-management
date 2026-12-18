import os

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    os.environ["GMAIL_MODE"] = "fake"
    from app import main
    with TestClient(main.app) as c:
        yield c


def test_status_says_fake(client):
    s = client.get("/api/status").json()
    assert s["mode"] == "fake" and s["gmail_can_send"] is True and s["live_writes_allowed"] is False


def test_status_reports_claude_light(client, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert client.get("/api/status").json()["claude_ready"] is False
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")
    assert client.get("/api/status").json()["claude_ready"] is True


def test_release_notes_api_matches_version(client):
    from app.main import VERSION
    notes = client.get("/api/release-notes").json()
    assert notes[0]["version"] == VERSION == client.get("/api/status").json()["version"]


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


def test_live_switch_is_remembered_until_turned_off(client):
    from app import main
    assert client.post("/api/settings/live-writes", json={"enabled": True, "confirm": "ALLOW"}).json()["live_writes_allowed"]
    main.S.live_writes_allowed = False                     # as after a restart
    assert main._load_live_writes() is True
    client.post("/api/settings/live-writes", json={"enabled": False})
    assert main._load_live_writes() is False


def test_insights_crm_search_playbook_tasks_help(client):
    i = client.get("/api/insights").json()
    assert i["overlooked"] and i["excluded"]["promo"] > 0
    orgs = client.get("/api/orgs").json()
    halden = next(o for o in orgs if o["name"] == "Halden Surgical")
    years = client.get(f"/api/orgs/{halden['id']}").json()["years"]
    assert years
    # R145: each conversation in the company history names who wrote its newest email
    items = [x for y in years for x in y["items"]]
    assert all(x["last_from"] for x in items)
    assert all("<" not in x["last_from"] for x in items)
    ppl = client.get("/api/people", params={"q": "Dana"}).json()
    assert client.patch(f"/api/people/{ppl[0]['id']}", json={"importance": "vip", "notes": "Prefers short emails"}).json()["importance"] == "vip"
    assert client.get("/api/playbook").json()["vips"][0]["name"] == "Dana Whitlock"
    assert client.post("/api/playbook/rules", json={"match_type": "domain", "pattern": "spam.test", "treatment": "junk"}).status_code == 200
    assert client.post("/api/playbook/import-rules", json={"md": "- domain: a.test -> junk"}).json()["applied"] is False
    hits = client.get("/api/search", params={"q": "support account"}).json()["results"]
    assert any("Support account" in h["subject"] for h in hits)
    assert client.post("/api/tasks", json={"title": "Call Dana", "priority": "P1"}).json()["created"]
    assert "Orcanos Mail" in client.get("/api/help").json()["markdown"]


def test_scan_now_endpoint(client):
    import time
    for _ in range(50):   # a rule change earlier in this module starts a rules pass (D42): let it finish
        if not client.get("/api/sync").json()["running"]:
            break
        time.sleep(0.1)
    st = client.post("/api/sync").json()
    for _ in range(50):
        st = client.get("/api/sync").json()
        if not st["running"]:
            break
        time.sleep(0.1)
    assert st["running"] is False and st["error"] is None and st["last_result"]["kind"] == "update"
    assert st["last_sync_at"] and st["gmail_connected"] is True
    # Review's quiet update on open (R148): skipped, no error, right after an update
    q = client.post("/api/sync", json={"quiet": True}).json()
    assert q.get("skipped") is True and q["running"] is False


def test_review_card_keeps_its_task_after_refresh(client):
    item = client.get("/api/review").json()["items"][0]
    assert item["task"] is None
    body = {"title": "Follow up: " + item["subject"], "gmail_thread_id": item["gmail_thread_id"],
            "dedup_key": "review:" + item["gmail_thread_id"]}
    first = client.post("/api/tasks", json=body).json()
    again = client.post("/api/tasks", json=body).json()          # same card clicked twice → same task, its id returned
    assert first["created"] and not again["created"] and again["id"] == first["id"]
    reloaded = next(i for i in client.get("/api/review").json()["items"] if i["gmail_thread_id"] == item["gmail_thread_id"])
    assert reloaded["task"]["id"] == first["id"] and reloaded["task"]["status"] == "Open"


def test_thread_side_panel_tasks(client):
    gid = client.get("/api/review").json()["items"][0]["gmail_thread_id"]
    path = "/api/threads/" + gid
    kid = client.post("/api/tasks", json={"title": "Send the quote", "gmail_thread_id": gid}).json()["id"]
    d = client.get(path).json()
    assert kid in {k["id"] for k in d["tasks"]} and kid in {k["id"] for k in d["org"]["tasks"]}
    # A task of the same company on no / another conversation: in the company list only (Other open tasks)
    other = client.post("/api/tasks", json={"title": "Renew contract", "org_id": d["org"]["id"]}).json()["id"]
    d = client.get(path).json()
    assert other in {k["id"] for k in d["org"]["tasks"]} and other not in {k["id"] for k in d["tasks"]}
    client.patch(f"/api/tasks/{kid}", json={"due_date": "2026-12-01"})
    assert client.patch(f"/api/tasks/{kid}", json={"due_date": ""}).json()["due_date"] is None      # cleared = no date, not ''
    client.patch(f"/api/tasks/{kid}", json={"notes": "Call first\nשלום"})
    row = next(k for k in client.get("/api/tasks").json() if k["id"] == kid)
    assert row["notes"] == "Call first\nשלום"
    assert row["thread_last_ms"] > 0                          # last email date of the conversation, shown on the task
    assert client.patch(f"/api/tasks/{kid}", json={"status": "Done"}).json()["status"] == "Done"


def test_orgs_mark_type_one_or_many(client):
    orgs = client.get("/api/orgs").json()
    assert all("suggestion" in o for o in orgs)
    st = client.get("/api/orgs-sort").json()
    assert {"suggested", "ai_todo", "ai_ready"} <= set(st)
    ids = [o["id"] for o in orgs if o["kind"] == "unknown"][:2]
    assert ids
    assert client.post("/api/orgs-sort/bulk", json={"ids": ids, "kind": "nope"}).status_code == 400
    assert client.post("/api/orgs-sort/bulk", json={"ids": ids, "kind": "customer"}).json() == {"updated": len(ids)}
    got = {o["id"]: o["kind"] for o in client.get("/api/orgs?kind=customer").json()}
    assert all(got.get(i) == "customer" for i in ids)
    assert client.patch(f"/api/orgs/{ids[0]}", json={"kind": "unknown"}).json()["kind"] == "unknown"
    assert client.post(f"/api/orgs/{ids[0]}/suggestion/dismiss", json={"kind": "prospect"}).json() == {"ok": True}
    assert all(o["kind"] == "unknown" for o in client.get("/api/orgs?kind=suggested").json())


def test_ask_claude_needs_a_key(client, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert client.post("/api/orgs-sort/ai", json={}).status_code == 400
    assert client.get("/api/orgs-sort").json()["ai"]["running"] is False


def test_accept_all_suggestions(client):
    sug = [o for o in client.get("/api/orgs?kind=suggested").json()]
    r = client.post("/api/orgs-sort/accept-all", json={}).json()
    assert r["updated"] == len(sug)
    assert client.get("/api/orgs-sort").json()["suggested"] == 0
    kinds = {o["id"]: o["kind"] for o in client.get("/api/orgs").json()}
    assert all(kinds.get(o["id"]) == o["suggestion"]["kind"] for o in sug)



def test_orgs_for_emails_kind_and_company(client):
    """R230: each To / Cc address gets its company (logo) and colour kind: internal / customer / other."""
    from app.main import S
    me = next(iter(S.internal_domains))
    r = client.get("/api/orgs-for-emails", params={"emails": f"x@haldensurgical.test,a@gmail.com,b@{me}"}).json()
    assert r["x@haldensurgical.test"]["kind"] == "customer" and r["x@haldensurgical.test"]["name"]
    assert r["a@gmail.com"] == {"kind": "other"}
    assert r[f"b@{me}"]["kind"] == "internal"
