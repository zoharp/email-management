"""One open task per conversation (R149): a second Mark as task, also on a later thread with the same subject, updates
the open task; the cleanup merges existing open duplicates; Done tasks are left alone."""
import os

import pytest
from fastapi.testclient import TestClient

from app import tasklink


@pytest.fixture
def client():
    os.environ["GMAIL_MODE"] = "fake"
    from app import main
    with TestClient(main.app) as c:
        yield c


def _later_thread(con, t, ms_offset=1000):
    """A new Gmail thread of the same conversation (Re: subject, same company), newer than t."""
    cur = con.execute("INSERT INTO threads(mailbox_id,gmail_thread_id,subject,org_id,latest_ms) VALUES (?,?,?,?,?)",
                      (t["mailbox_id"], t["gmail_thread_id"] + "-later", "RE: " + t["subject"], t["org_id"], (t["latest_ms"] or 0) + ms_offset))
    return con.execute("SELECT * FROM threads WHERE id=?", (cur.lastrowid,)).fetchone()


def test_mark_twice_on_later_thread_updates_one_task(client):
    from app.main import S
    gid = client.get("/api/review").json()["items"][0]["gmail_thread_id"]
    t = S.con.execute("SELECT * FROM threads WHERE gmail_thread_id=?", (gid,)).fetchone()
    first = client.post("/api/tasks", json={"title": "Reply to Sue", "gmail_thread_id": gid, "priority": "P2"}).json()
    later = _later_thread(S.con, t)
    again = client.post("/api/tasks", json={"title": "Follow up: " + t["subject"], "gmail_thread_id": later["gmail_thread_id"],
                                            "priority": "P1"}).json()
    assert first["created"] and again == {"id": first["id"], "created": False, "updated": True}
    k = S.con.execute("SELECT * FROM tasks WHERE id=?", (first["id"],)).fetchone()
    assert k["thread_id"] == later["id"]                       # linked to the newest thread
    assert k["priority"] == "P1" and "Follow up: " in k["notes"] and k["title"] == "Reply to Sue"
    open_ids = [x["id"] for x in client.get("/api/tasks").json() if x["status"] in tasklink.OPEN and x["thread_id"] in (t["id"], later["id"])]
    assert open_ids == [first["id"]]


def test_done_task_is_not_reused(client):
    from app.main import S
    gid = client.get("/api/review").json()["items"][0]["gmail_thread_id"]
    first = client.post("/api/tasks", json={"title": "Send the quote", "gmail_thread_id": gid}).json()
    client.patch(f"/api/tasks/{first['id']}", json={"status": "Done"})
    second = client.post("/api/tasks", json={"title": "Send the new quote", "gmail_thread_id": gid}).json()
    assert second["created"] and second["id"] != first["id"]
    assert S.con.execute("SELECT status FROM tasks WHERE id=?", (first["id"],)).fetchone()[0] == "Done"


def test_cleanup_merges_open_duplicates_only(env):
    t = env.con.execute("SELECT * FROM threads WHERE subject IS NOT NULL AND subject<>'' ORDER BY id LIMIT 1").fetchone()
    later = _later_thread(env.con, t)
    ins = "INSERT INTO tasks(user_id,thread_id,title,priority,status,due_date,dedup_key) VALUES (?,?,?,?,?,?,?)"
    a = env.con.execute(ins, (env.uid, t["id"], "Reply to Sue", "P2", "Open", None, "a")).lastrowid
    b = env.con.execute(ins, (env.uid, later["id"], "Follow up", "P1", "Open", "2026-12-10", "b")).lastrowid
    done = env.con.execute(ins, (env.uid, t["id"], "Old one", "P3", "Done", None, "c")).lastrowid
    assert tasklink.merge_duplicates(env.con, env.uid) == 1
    ka, kb, kd = (env.con.execute("SELECT * FROM tasks WHERE id=?", (i,)).fetchone() for i in (a, b, done))
    assert ka["status"] == "Open" and ka["thread_id"] == later["id"] and ka["priority"] == "P1" and ka["due_date"] == "2026-12-10"
    assert kb["status"] == "Canceled" and f"#{a}" in kb["notes"]
    assert kd["status"] == "Done"
    assert tasklink.merge_duplicates(env.con, env.uid) == 0       # nothing left to merge


def test_other_subject_or_company_is_another_conversation():
    assert tasklink.conv_subject("RE: Fwd: Orcanos 6.0.2 validation for GE") == "orcanos 6.0.2 validation for ge"
    assert tasklink.conv_subject("Orcanos 6.0.3 validation") != tasklink.conv_subject("Orcanos 6.0.2 validation")
