"""Key facts & links on a person or a company (R195, D93)."""
import os

import pytest
from fastapi.testclient import TestClient

from app import cards, crm, keyfacts


def test_split_takes_the_link_out_of_a_summary_line():
    assert keyfacts.split("Login URL to enter: https://us.orcanos.com/maranihealth (no /web)") == \
        ("Login URL to enter (no /web)", "https://us.orcanos.com/maranihealth")
    assert keyfacts.split("Risk report: https://traceability.orcanos.ai/risk.") == ("Risk report", "https://traceability.orcanos.ai/risk")
    assert keyfacts.split("Support contacts: Prashant Shukla") == ("Support contacts: Prashant Shukla", None)


def _ids(env):
    oid = env.con.execute("SELECT id FROM organizations WHERE user_id=? LIMIT 1", (env.uid,)).fetchone()[0]
    pid = env.con.execute("SELECT id FROM people WHERE user_id=? LIMIT 1", (env.uid,)).fetchone()[0]
    return oid, pid


def test_add_edit_order_remove(env):
    oid, pid = _ids(env)
    keyfacts.add(env.con, env.uid, {"org": oid, "text": "Support: Prashant", "url": None})
    lst = keyfacts.add(env.con, env.uid, {"org": oid, "text": "Trace dashboard", "url": "traceability.orcanos.ai/trace"})
    assert [(f["text"], f["url"]) for f in lst] == [("Support: Prashant", None), ("Trace dashboard", "https://traceability.orcanos.ai/trace")]
    assert len(keyfacts.add(env.con, env.uid, {"org": oid, "text": "Trace dashboard", "url": "https://traceability.orcanos.ai/trace"})) == 2   # no double
    lst = keyfacts.update(env.con, env.uid, lst[1]["id"], {"move": -1})
    assert lst[0]["text"] == "Trace dashboard"
    lst = keyfacts.update(env.con, env.uid, lst[0]["id"], {"text": "Trace dashboard (prod)"})
    assert lst[0]["text"] == "Trace dashboard (prod)" and lst[0]["url"].startswith("https://")
    assert keyfacts.items(env.con, env.uid, person=pid) == []                  # the company's lines only
    assert len(keyfacts.delete(env.con, env.uid, lst[0]["id"])) == 1


@pytest.mark.parametrize("body,msg", [
    ({"text": "", "url": "https://x.test"}, "short description"),
    ({"text": "", "url": None}, "Write the fact"),
    ({"text": "x", "url": "javascript:alert(1)"}, "http"),
    ({"text": "x" * 301, "url": None}, "one line"),
])
def test_refused(env, body, msg):
    oid, _ = _ids(env)
    with pytest.raises(crm.EditError, match=msg):
        keyfacts.add(env.con, env.uid, {"org": oid, **body})


def test_needs_an_owner_of_this_user(env):
    with pytest.raises(crm.EditError):
        keyfacts.add(env.con, env.uid, {"text": "x"})
    with pytest.raises(crm.EditError):
        keyfacts.add(env.con, env.uid, {"org": 99999, "text": "x"})


def test_used_by_write_the_draft(env):
    oid, pid = _ids(env)
    email = env.con.execute("SELECT email FROM person_emails WHERE person_id=?", (pid,)).fetchone()[0]
    keyfacts.add(env.con, env.uid, {"person": pid, "from_text": "Portal: https://portal.x.test/login"})
    b = cards.block(cards.for_emails(env.con, env.uid, [email]))
    assert "Key facts:\n- Portal — https://portal.x.test/login" in b


def test_kept_when_people_merge(env):
    a, b = [r[0] for r in env.con.execute("SELECT id FROM people WHERE user_id=? LIMIT 2", (env.uid,))]
    keyfacts.add(env.con, env.uid, {"person": a, "text": "Fact A"})
    keyfacts.add(env.con, env.uid, {"person": b, "text": "Fact B"})
    crm.merge(env.con, env.uid, a, b)
    assert [f["text"] for f in keyfacts.items(env.con, env.uid, person=b)] == ["Fact B", "Fact A"]


@pytest.fixture(scope="module")
def client():
    os.environ["GMAIL_MODE"] = "fake"
    from app import main
    with TestClient(main.app) as c:
        yield c


def test_api(client):
    org = client.get("/api/orgs").json()
    oid = (org["orgs"] if isinstance(org, dict) else org)[0]["id"]
    r = client.post("/api/key-facts", json={"org": oid, "from_text": "Docs: https://docs.x.test/login"})
    assert r.status_code == 200 and r.json()[-1]["url"] == "https://docs.x.test/login"
    fid = r.json()[-1]["id"]
    assert client.get(f"/api/key-facts?org={oid}").json()[-1]["text"] == "Docs"
    assert client.patch(f"/api/key-facts/{fid}", json={"url": "ftp://x"}).status_code == 400
    assert client.delete(f"/api/key-facts/{fid}").status_code == 200
    assert client.get("/api/key-facts").status_code == 400
    assert client.delete("/api/key-facts/999999").status_code == 404
