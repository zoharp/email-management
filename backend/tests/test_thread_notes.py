"""A short note on a conversation (R219): saved per conversation, empty removes it, app only."""
import os

import pytest
from fastapi.testclient import TestClient

from app import crm, notes


def test_save_edit_remove(env):
    assert notes.save(env.con, env.uid, "t-1", "  waiting for the PO  ")["note"] == "waiting for the PO"
    notes.save(env.con, env.uid, "t-1", "call Thursday")
    assert notes.note_map(env.con, env.uid)["t-1"]["note"] == "call Thursday"   # one note per conversation
    assert notes.save(env.con, env.uid, "t-1", "") is None
    assert "t-1" not in notes.note_map(env.con, env.uid)


def test_refused(env):
    with pytest.raises(crm.EditError, match="short"):
        notes.save(env.con, env.uid, "t-1", "x" * 501)
    with pytest.raises(crm.EditError):
        notes.save(env.con, env.uid, "", "x")


@pytest.fixture(scope="module")
def client():
    os.environ["GMAIL_MODE"] = "fake"
    from app import main
    with TestClient(main.app) as c:
        yield c


def test_api(client):
    gid = client.get("/api/review").json()["items"][0]["gmail_thread_id"]
    assert client.put(f"/api/thread-notes/{gid}", json={"note": "Ask Maor about the PO"}).json()["note"]["note"] == "Ask Maor about the PO"
    assert client.get("/api/thread-notes").json()[gid]["note"] == "Ask Maor about the PO"
    assert client.put(f"/api/thread-notes/{gid}", json={"note": "x" * 600}).status_code == 400
    assert client.put(f"/api/thread-notes/{gid}", json={"note": ""}).json() == {"note": None}
    assert gid not in client.get("/api/thread-notes").json()
