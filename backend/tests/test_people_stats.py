"""People: edit everything (company, type, VIP, emails, merge) and the cached dashboard with smart refresh."""
import os

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def client():
    os.environ["GMAIL_MODE"] = "fake"
    from app import main
    with TestClient(main.app) as c:
        yield c


def _person(c, q):
    return c.get("/api/people", params={"q": q}).json()[0]


def test_dashboard_numbers_and_charts(client):
    d = client.get("/api/people/stats", params={"period": "12m", "refresh": 1}).json()
    k = d["kpis"]
    assert k["messages"] == k["msgs_in"] + k["msgs_out"] > 0
    assert k["words"] == k["words_in"] + k["words_out"] > 0
    assert k["avg_words"] == round(k["words"] / k["messages"])
    assert d["by_org"][0]["name"] == "Meridian Orthopedics"            # where most interaction is
    assert {g["key"] for g in d["groups"]["scope"]} == {"Internal", "External"}
    assert {g["key"] for g in d["groups"]["vip"]} <= {"VIP", "Not VIP"}
    assert len(d["heat"]) == 7 and len(d["heat"][0]) == 24
    assert sum(map(sum, d["heat"])) == k["messages"]
    assert sum(m["in"] + m["out"] for m in d["monthly"]) == k["messages"]
    assert all(0 <= c["score"] <= 100 and c["health"] in ("strong", "steady", "weak") for c in d["scorecards"])
    assert set(d["reports"]) == {"going_cold", "one_sided", "suggest_vip", "rising", "unsorted_orgs"}


def test_cache_then_smart_refresh(client):
    client.get("/api/people/stats", params={"period": "all", "refresh": 1})
    c = client.get("/api/people/stats", params={"period": "all"}).json()["cache"]
    assert c["from_cache"] and c["result"] == "cached" and not c["stale"]
    # nothing changed -> refresh reuses the saved dashboard
    assert client.get("/api/people/stats", params={"period": "all", "refresh": 1}).json()["cache"]["result"] == "up_to_date"
    # an edit makes it stale; refresh rebuilds without recounting mail
    p = _person(client, "Susan")
    client.patch(f"/api/people/{p['id']}", json={"importance": "vip"})
    c = client.get("/api/people/stats", params={"period": "all"}).json()["cache"]
    assert c["stale"] and c["edits_since"]
    d = client.get("/api/people/stats", params={"period": "all", "refresh": 1}).json()
    assert d["cache"]["result"] == "rebuilt" and d["cache"]["recounted"] == 0
    assert next(x for x in d["scorecards"] if x["id"] == p["id"])["vip"] is True


def test_only_changed_conversations_are_recounted(client):
    from app import main
    client.get("/api/people/stats", params={"period": "all", "refresh": 1})
    tid = main.S.con.execute("SELECT id FROM threads WHERE excluded IS NULL LIMIT 1").fetchone()[0]
    main.S.con.execute("UPDATE threads SET revision='changed' WHERE id=?", (tid,))
    assert client.get("/api/people/stats", params={"period": "all"}).json()["cache"]["pending"] == 1
    c = client.get("/api/people/stats", params={"period": "all", "refresh": 1}).json()["cache"]
    assert c["recounted"] == 1 and c["result"] == "recounted"


def test_edit_everything_on_a_person(client):
    p = _person(client, "Dana")
    r = client.patch(f"/api/people/{p['id']}", json={"category": "contractor", "org_name": "Dana Consulting", "role": "QA lead",
                                                     "relationship": "decision maker", "phone": "+1 555", "name": "Dana W."}).json()
    assert (r["category"], r["org"], r["role"], r["relationship"], r["phone"], r["name"]) == \
        ("contractor", "Dana Consulting", "QA lead", "decision maker", "+1 555", "Dana W.")
    assert client.patch(f"/api/people/{p['id']}", json={"category": "astronaut"}).status_code == 400
    assert client.patch(f"/api/people/{p['id']}", json={"importance": "huge"}).status_code == 400
    back = client.patch(f"/api/people/{p['id']}", json={"category": "", "org_name": "Halden Surgical"}).json()
    assert back["category"] == "customer" and back["category_set"] is None      # follows the company again
    assert client.get("/api/people", params={"category": "customer", "scope": "external"}).json()


def test_emails_merge_and_split(client):
    a, b = _person(client, "Owen"), _person(client, "Dana")
    assert client.post(f"/api/people/{a['id']}/emails", json={"email": b["email"]}).status_code == 409
    assert client.post(f"/api/people/{a['id']}/emails", json={"email": "not-an-email"}).status_code == 400
    before = client.get(f"/api/people/{b['id']}").json()["stats"]
    owen = client.get(f"/api/people/{a['id']}").json()["stats"]
    merged = client.post(f"/api/people/{a['id']}/merge", json={"into": b["id"]}).json()
    assert {e["email"] for e in merged["emails"]} >= {a["email"], b["email"]}
    assert merged["stats"]["msgs_in"] == before["msgs_in"] + owen["msgs_in"]
    assert client.get(f"/api/people/{a['id']}").status_code == 404
    split = client.delete(f"/api/people/{b['id']}/emails/{a['email']}").json()
    assert a["email"] not in {e["email"] for e in split["emails"]}
    assert client.get(f"/api/people/{split['split_to']}").json()["stats"]["msgs_in"] == owen["msgs_in"]
    assert client.delete(f"/api/people/{split['split_to']}/emails/{a['email']}").status_code == 400   # last email stays


def test_company_domains_and_csv(client):
    o = next(x for x in client.get("/api/orgs").json() if x["name"] == "Calder Cardio")
    r = client.patch(f"/api/orgs/{o['id']}", json={"add_domains": ["calder.test"], "kind": "vendor", "since": "2024"}).json()
    assert "calder.test" in r["domains"] and r["kind"] == "vendor"
    assert client.patch(f"/api/orgs/{o['id']}", json={"add_domains": ["haldensurgical.test"]}).status_code == 409
    assert client.patch(f"/api/orgs/{o['id']}", json={"kind": "bogus"}).status_code == 400
    csv = client.get("/api/people/stats.csv", params={"period": "all"})
    assert csv.status_code == 200 and csv.text.startswith("name,email,org,category,vip")
    assert client.get("/api/people/stats", params={"period": "nope"}).status_code == 400


def test_csv_never_writes_a_formula():
    from app.people_stats import to_csv
    out = to_csv({"scorecards": [{"name": "=HYPERLINK(\"x\")", "email": "a@b.test"}]})
    assert "'=HYPERLINK" in out


def test_scan_earlier_mail_keeps_the_update_cursor():
    """Scan earlier mail reads the older window read-only, skips saved conversations, moves the start back and
    leaves the history cursor so the next update still sees today's changes."""
    import datetime as dt
    from app import refresh
    from app.db import connect

    class Gm:
        def __init__(self): self.queries, self.fetched = [], []
        def iter_thread_ids(self, q): self.queries.append(q); return iter(["old1", "known"])
        def get_thread(self, tid): self.fetched.append(tid); raise RuntimeError("stop here")   # nothing stored
        def profile(self): raise AssertionError("must not move the cursor")
        def list_labels(self): return []

    con = connect(":memory:")
    con.execute("INSERT INTO users(id,email) VALUES (1,'me@x.test')")
    con.execute("INSERT INTO mailboxes(id,user_id,email,mode,history_cursor) VALUES (1,1,'me@x.test','fake','H1')")
    con.execute("INSERT INTO threads(mailbox_id,gmail_thread_id) VALUES (1,'known')")
    gm = Gm()
    assert refresh.scanned_from(con, 1) == dt.date.fromisoformat(refresh.SCAN_SINCE)
    r = refresh.scan_earlier(con, gm, 1, 1, ["me@x.test"], dt.date(2026, 3, 1))
    assert r["kind"] == "earlier" and gm.fetched == ["old1"] and r["failed"] == 1
    assert "after:2026/02/28" in gm.queries[0] and "before:2026/09/02" in gm.queries[0]
    assert con.execute("SELECT history_cursor FROM mailboxes").fetchone()[0] == "H1"
    assert refresh.scanned_from(con, 1) == dt.date.fromisoformat(refresh.SCAN_SINCE)   # one failed: start stays, retry
    gm.iter_thread_ids = lambda q: iter(["known"])
    refresh.scan_earlier(con, gm, 1, 1, ["me@x.test"], dt.date(2026, 3, 1))
    assert refresh.scanned_from(con, 1) == dt.date(2026, 3, 1)
    assert refresh.scan_earlier(con, gm, 1, 1, [], dt.date(2026, 4, 1))["note"] == "already covered"


def test_scan_earlier_api_checks_the_date(client):
    assert client.post("/api/sync", json={"from": "nope"}).status_code == 400
    assert client.post("/api/sync", json={"from": "2099-01-01"}).status_code == 400
    assert client.get("/api/sync").json()["scanned_from"]
