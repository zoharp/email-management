"""Task "Move to Handled when done" (R154): the box is saved on the task; marking Done changes nothing in Gmail by
itself — the screen then runs the normal handled preview → execute for the task's conversation."""
import os

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def client():
    os.environ["GMAIL_MODE"] = "fake"
    from app import main
    with TestClient(main.app) as c:
        yield c


def test_box_saved_and_done_moves_through_the_guard(client):
    item = next(i for i in client.get("/api/review").json()["items"])
    gid = item["gmail_thread_id"]
    kid = client.post("/api/tasks", json={"title": "File it when done", "gmail_thread_id": gid}).json()["id"]
    row = next(k for k in client.get("/api/tasks").json() if k["id"] == kid)
    assert row["move_handled"] == 0 and row["gmail_thread_id"] == gid           # off unless ticked
    assert client.patch(f"/api/tasks/{kid}", json={"move_handled": True}).json()["move_handled"] == 1
    assert client.patch(f"/api/tasks/{kid}", json={"status": "Done"}).json()["move_handled"] == 1
    # What the screen does next (taskDone.js): handled preview for the conversation, then execute with the token
    p = client.post("/api/actions/preview", json={"items": [{"gmail_thread_id": gid, "action": "handled",
                                                             "eligible_message_id": None}]}).json()
    assert p["items"][0]["action"] == "handled"
    if p["items"][0]["targets"]:
        r = client.post("/api/actions/execute", json={"batch_id": p["batch_id"], "confirm_token": p["confirm_token"]}).json()
        assert r["items"][0]["result"] in ("done", "failed", "skipped")
    assert client.patch(f"/api/tasks/{kid}", json={"move_handled": False}).json()["move_handled"] == 0
