"""Company types the user adds (018): each works like a built-in type."""
import os
import time

import pytest
from fastapi.testclient import TestClient

from app import crm


@pytest.fixture(scope="module")
def client():
    os.environ["GMAIL_MODE"] = "fake"
    from app import main
    with TestClient(main.app) as c:
        yield c


def _org(con, uid):
    return con.execute("SELECT id FROM organizations WHERE user_id=? LIMIT 1", (uid,)).fetchone()[0]


def test_custom_type_sets_base_kind_and_clears(env):
    con, uid = env.con, env.uid
    t = crm.add_org_type(con, uid, "Distributor", "customer")
    oid = _org(con, uid)
    crm.update_org(con, uid, oid, {"kind": f"t:{t['id']}"})
    o = con.execute("SELECT kind, type_id FROM organizations WHERE id=?", (oid,)).fetchone()
    assert (o["kind"], o["type_id"]) == ("customer", t["id"])
    crm.update_org_type(con, uid, t["id"], {"base_kind": "vendor"})
    assert con.execute("SELECT kind FROM organizations WHERE id=?", (oid,)).fetchone()[0] == "vendor"
    crm.update_org(con, uid, oid, {"kind": "partner"})
    o = con.execute("SELECT kind, type_id FROM organizations WHERE id=?", (oid,)).fetchone()
    assert (o["kind"], o["type_id"]) == ("partner", None)


def test_delete_keeps_base_kind_and_rejects_bad(env):
    con, uid = env.con, env.uid
    t = crm.add_org_type(con, uid, "Reseller", "partner")
    oid = _org(con, uid)
    crm.update_org(con, uid, oid, {"kind": f"t:{t['id']}"})
    crm.delete_org_type(con, uid, t["id"])
    o = con.execute("SELECT kind, type_id FROM organizations WHERE id=?", (oid,)).fetchone()
    assert (o["kind"], o["type_id"]) == ("partner", None)
    with pytest.raises(crm.EditError):
        crm.add_org_type(con, uid, " ", "partner")
    crm.add_org_type(con, uid, "Consultant", "partner")
    with pytest.raises(crm.EditError):
        crm.add_org_type(con, uid, "consultant", "partner")
    with pytest.raises(crm.EditError):
        crm.update_org(con, uid, oid, {"kind": "t:99999"})


def test_rename_keeps_companies_and_rejects_taken_name(client):
    n = time.time_ns()
    a = client.post("/api/org-types", json={"label": f"Shop {n}"}).json()
    client.post("/api/org-types", json={"label": f"Other {n}"})
    oid = client.get("/api/orgs").json()[0]["id"]
    client.post("/api/orgs-sort/bulk", json={"ids": [oid], "kind": f"t:{a['id']}"})
    url = f"/api/org-types/{a['id']}"
    assert client.patch(url, json={"label": f"other {n}"}).status_code == 409
    assert client.patch(url, json={"label": " "}).status_code == 400
    assert client.patch(url, json={"label": f"SHOP {n}"}).status_code == 200      # same name, other case
    t = [x for x in client.get("/api/org-types").json() if x["id"] == a["id"]][0]
    assert (t["label"], t["companies"]) == (f"SHOP {n}", 1)


def test_api_filter_and_options(client):
    t = client.post("/api/org-types", json={"label": f"Integrator {time.time_ns()}", "base_kind": "partner"}).json()
    oid = client.get("/api/orgs").json()[0]["id"]
    assert client.post("/api/orgs-sort/bulk", json={"ids": [oid], "kind": f"t:{t['id']}"}).status_code == 200
    assert [o["id"] for o in client.get(f"/api/orgs?kind=t:{t['id']}").json()] == [oid]
    assert oid not in [o["id"] for o in client.get("/api/orgs?kind=partner").json()]
    assert any(x["id"] == t["id"] for x in client.get("/api/crm/options").json()["org_types"])
    assert client.post("/api/orgs-sort/bulk", json={"ids": [oid], "kind": "nope"}).status_code == 400
