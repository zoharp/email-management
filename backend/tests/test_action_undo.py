"""Undo an approved action (D78): only what the action changed is put back, through the guard, with the same gates."""
import os

import pytest
from fastapi.testclient import TestClient

from app import actions, fixtures, review
from app.gmail.base import WritesNotAllowed


def _today(env):
    a, b = review.day_window(fixtures.TODAY, "America/New_York")
    return {i["gmail_thread_id"]: i for i in review.run_review(env.con, env.uid, env.mid, a, b, internal_domains={"orcanos.test"})["items"]}


def _run(env, gtid, action, **kw):
    it = _today(env)[gtid]
    p = actions.preview(env.con, env.gm, env.mid, [{"gmail_thread_id": gtid, "action": action,
                                                     "eligible_message_id": it["eligible_message_id"], **kw}], "me")
    res = actions.execute(env.con, env.gm, p["batch_id"], p["confirm_token"], lambda: False, env.uid, env.me)
    assert res["batch"]["status"] == "done"
    return it, res["items"][0]["id"]


def _undo(env, *ids, live=lambda: False, gm=None):
    return actions.undo(env.con, gm or env.gm, ids, live, env.uid, env.me)


def _labels(env, gtid):
    return {m["id"]: sorted(m.get("labelIds", [])) for m in env.gm.get_thread(gtid)["messages"]}


def test_undo_handled_puts_it_back_in_the_inbox(env):
    before = _labels(env, "t-today-halden")
    _, iid = _run(env, "t-today-halden", "handled")
    assert _labels(env, "t-today-halden") != before
    r = _undo(env, iid)
    assert r[0]["ok"] and "Inbox" in r[0]["detail"]
    assert _labels(env, "t-today-halden") == before
    assert "t-today-halden" in _today(env)                 # back on Review (the DB was re-synced)
    assert env.con.execute("SELECT undone_at FROM action_items WHERE id=?", (iid,)).fetchone()[0]


def test_undo_trash_brings_it_out_of_trash(env):
    before = _labels(env, "t-today-news")
    _, iid = _run(env, "t-today-news", "trash")
    assert _undo(env, iid)[0]["ok"]
    assert _labels(env, "t-today-news") == before
    assert ("untrash", next(iter(before))) in env.gm.write_log or any(w[0] == "untrash" for w in env.gm.write_log)


def test_undo_keeps_changes_made_in_gmail_since(env):
    it, iid = _run(env, "t-today-halden", "handled")
    mid = it["eligible_message_id"]
    env.gm.external_relabel(mid, add=["INBOX"])             # the user put it back in Gmail already
    n = len(env.gm.write_log)
    r = _undo(env, iid)
    assert r[0]["ok"]
    assert "INBOX" in env.gm.messages[mid]["labelIds"] and fixtures.HANDLED not in env.gm.messages[mid]["labelIds"]
    assert all(w[0] != "modify" or "INBOX" not in w[2] for w in env.gm.write_log[n:])   # INBOX not added twice


def test_undo_twice_does_nothing_more(env):
    _, iid = _run(env, "t-today-halden", "handled")
    _undo(env, iid)
    n = len(env.gm.write_log)
    assert _undo(env, iid)[0]["detail"] == "Already undone."
    assert len(env.gm.write_log) == n


def test_undo_draft_deletes_it_and_refuses_when_gone(env):
    _, iid = _run(env, "t-today-tomas", "reply", draft_body="Thanks, will do.")
    assert env.gm.drafts
    assert _undo(env, iid)[0]["detail"] == "Draft deleted." and env.gm.drafts == {}
    _, iid2 = _run(env, "t-today-tomas", "reply", draft_body="Second try.")
    env.gm.drafts.clear()                                      # sent or deleted in Gmail
    r = _undo(env, iid2)
    assert not r[0]["ok"] and "no longer in Gmail" in r[0]["detail"]


def test_undo_follow_cancels_the_task(env):
    _, iid = _run(env, "t-today-halden", "follow", task={"title": "Call Dana"})
    assert _undo(env, iid)[0]["detail"] == "Task canceled."
    assert env.con.execute("SELECT status FROM tasks WHERE title='Call Dana'").fetchone()[0] == "Canceled"


def test_undo_needs_the_same_permission_as_the_action(env):
    _, iid = _run(env, "t-today-halden", "handled")

    class Live:                                 # live Gmail without the ALLOW switch
        mode, can_write = "live", True
    n = len(env.gm.write_log)
    with pytest.raises(WritesNotAllowed):
        _undo(env, iid, gm=Live())
    assert len(env.gm.write_log) == n


@pytest.fixture
def client():
    os.environ["GMAIL_MODE"] = "fake"
    from app import main
    with TestClient(main.app) as c:
        yield c


def test_undo_api_by_batch_and_activity_shows_it(client):
    it = next(i for i in client.get("/api/review?scope=backlog").json()["items"] if i["disposition"] == "handled")
    p = client.post("/api/actions/preview", json={"items": [{"gmail_thread_id": it["gmail_thread_id"], "action": "handled",
                                                             "eligible_message_id": it["eligible_message_id"]}]}).json()
    client.post("/api/actions/execute", json={"batch_id": p["batch_id"], "confirm_token": p["confirm_token"]})
    r = client.post("/api/actions/undo", json={"batch_id": p["batch_id"]})
    assert r.status_code == 200 and r.json()["items"][0]["ok"]
    row = next(a for a in client.get("/api/activity").json() if a.get("batch") == p["batch_id"])
    assert row["undone_at"] and row["item"]
    assert client.post("/api/actions/undo", json={"batch_id": p["batch_id"]}).status_code == 400   # nothing left
