"""Email groups (025): saved lists of addresses for To / Cc."""

import pytest
from fastapi.testclient import TestClient

from app import groups
from app.crm import EditError
from app.sync import ensure_user


def test_save_edit_delete(env):
    gs = groups.save(env.con, env.uid, {"name": "  Fireflies   team ", "emails": ["a@x.test", " A@x.test", "b@x.test"]})
    assert [(g["name"], g["emails"]) for g in gs] == [("Fireflies team", ["a@x.test", "b@x.test"])]
    gs = groups.save(env.con, env.uid, {"name": "fireflies team", "emails": ["c@x.test"]}, gs[0]["id"])   # own name is fine
    assert [(g["name"], g["emails"]) for g in gs] == [("fireflies team", ["c@x.test"])]
    assert groups.delete(env.con, env.uid, gs[0]["id"]) == []


@pytest.mark.parametrize("name,emails,status", [
    ("", ["a@x.test"], 400), (None, ["a@x.test"], 400), ("a@b", ["a@x.test"], 400), ("x" * 61, ["a@x.test"], 400),
    ("G", [], 400), ("G", "a@x.test", 400), ("G", [1], 400), ("G", ["not an address"], 400),
    ("G", ["a@x.test\r\nBcc: z@x.test"], 400), ("G", [f"p{i}@x.test" for i in range(51)], 400), ("TEAM", ["a@x.test"], 409)])
def test_refused(env, name, emails, status):
    groups.save(env.con, env.uid, {"name": "Team", "emails": ["a@x.test"]})
    with pytest.raises(EditError) as e:
        groups.save(env.con, env.uid, {"name": name, "emails": emails})
    assert e.value.status == status and len(groups.all_groups(env.con, env.uid)) == 1


def test_other_user_cannot_see_or_change(env):
    g = groups.save(env.con, env.uid, {"name": "Team", "emails": ["a@x.test"]})[0]
    other = ensure_user(env.con, "other@else.test")
    assert groups.all_groups(env.con, other) == []
    for f in (lambda: groups.delete(env.con, other, g["id"]),
              lambda: groups.save(env.con, other, {"name": "X", "emails": ["a@x.test"]}, g["id"])):
        with pytest.raises(EditError) as e:
            f()
        assert e.value.status == 404
    assert groups.all_groups(env.con, env.uid) == [g]


def test_api(monkeypatch):
    monkeypatch.setenv("GMAIL_MODE", "fake")
    from app import main
    with TestClient(main.app) as c:
        body = {"name": "Api team", "emails": ["a@x.test"]}
        g = c.post("/api/email-groups", json=body).json()[0]
        assert c.post("/api/email-groups", json=body).status_code == 409
        assert c.put(f"/api/email-groups/{g['id']}", json={**body, "name": "Renamed"}).json()[0]["name"] == "Renamed"
        assert c.get("/api/email-groups").json()[0]["emails"] == ["a@x.test"]
        assert c.delete(f"/api/email-groups/{g['id']}").json() == []
