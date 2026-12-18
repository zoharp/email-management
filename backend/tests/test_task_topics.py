"""Topics on a task (R170): a task with an email puts its conversation in the topic; a task with no email keeps the
topic itself; the topic page lists both kinds of task."""
import os

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def client():
    os.environ["GMAIL_MODE"] = "fake"
    from app import main
    with TestClient(main.app) as c:
        yield c
        main.S.con.execute("DELETE FROM topics WHERE title LIKE 'Task topic%'")
        main.S.con.execute("DELETE FROM tasks WHERE title LIKE 'Task topic test%'")


def _task(client, kid):
    return next(k for k in client.get("/api/tasks").json() if k["id"] == kid)


def test_task_without_email(client):
    kid = client.post("/api/tasks", json={"title": "Task topic test: renew insurance"}).json()["id"]
    assert _task(client, kid)["topics"] == []
    # a new topic from the task: made at once, no words, no email
    r = client.post(f"/api/tasks/{kid}/topics", json={"title": "Task topic Insurance", "category": "Admin", "icon": "🛡️"})
    assert r.status_code == 200 and r.json()["gmail_thread_id"] is None
    key = r.json()["topic"]["key"]
    assert [t["key"] for t in _task(client, kid)["topics"]] == [key]
    t = client.get("/api/topics/" + key).json()
    assert t["category"] == "Admin" and t["icon"] == "🛡️"
    assert [k["id"] for k in t["tasks"]] == [kid]
    # the same name again adds to that topic, no copy; adding twice is harmless
    assert client.post(f"/api/tasks/{kid}/topics", json={"title": "task topic insurance"}).json()["topic"]["key"] == key
    assert client.post(f"/api/tasks/{kid}/topics", json={"key": key}).status_code == 200
    assert len(_task(client, kid)["topics"]) == 1
    # Remove takes it off the task and off the topic page
    client.post(f"/api/tasks/{kid}/topics", json={"key": key, "remove": True})
    assert _task(client, kid)["topics"] == [] and client.get("/api/topics/" + key).json()["tasks"] == []


def test_task_with_email_files_the_conversation(client):
    from app.main import S
    gid = S.con.execute("SELECT gmail_thread_id FROM threads WHERE excluded IS NULL LIMIT 1").fetchone()[0]
    kid = client.post("/api/tasks", json={"title": "Task topic test: answer", "gmail_thread_id": gid}).json()["id"]
    key = client.post("/api/topics/learn", json={"title": "Task topic Mail", "query": "", "use_ai": False}).json()["topic"]["key"]
    r = client.post(f"/api/tasks/{kid}/topics", json={"key": key}).json()
    assert r["gmail_thread_id"] == gid
    assert key in [t["key"] for t in client.get("/api/thread-topics").json()[gid]]     # same as Add to topic on the email
    assert _task(client, kid)["topics"] == []                                           # nothing kept on the task itself
    assert kid in [k["id"] for k in client.get("/api/topics/" + key).json()["tasks"]]
    client.post(f"/api/tasks/{kid}/topics", json={"key": key, "remove": True})
    assert key not in [t["key"] for t in client.get("/api/thread-topics").json().get(gid, [])]


def test_errors(client):
    assert client.post("/api/tasks/999999/topics", json={"key": "x"}).status_code == 404
    kid = client.post("/api/tasks", json={"title": "Task topic test: no name"}).json()["id"]
    assert client.post(f"/api/tasks/{kid}/topics", json={"title": "  "}).status_code == 400
