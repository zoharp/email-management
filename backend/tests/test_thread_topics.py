"""Topics of a conversation (R77): several at once, taking out of one keeps the others, adding never changes the topic."""
import os

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def client():
    os.environ["GMAIL_MODE"] = "fake"
    from app import main
    with TestClient(main.app) as c:
        yield c
        main.S.con.execute("DELETE FROM topics")


def test_conversation_in_several_topics(client):
    from app.main import S
    gid = S.con.execute("SELECT gmail_thread_id FROM threads WHERE excluded IS NULL LIMIT 1").fetchone()[0]
    keys = [client.post("/api/topics/learn", json={"title": t, "query": "", "category": "Vendor", "use_ai": False}).json()["topic"]["key"]
            for t in ("Thread topic A", "Thread topic B")]

    def topics():
        return sorted(t["key"] for t in client.get("/api/threads/" + gid).json()["topics"])

    def put(key, **kw):
        assert client.post(f"/api/topics/{key}/threads", json={"gmail_thread_id": gid, **kw}).status_code == 200

    client.put(f"/api/topics/{keys[0]}", json={"query": "invoice"})
    for k in keys:
        put(k)
        put(k)                                   # adding twice is harmless
    assert topics() == sorted(keys)
    t = client.get("/api/topics/" + keys[0]).json()
    assert t["query"] == "invoice" and t["category"] == "Vendor"      # adding keeps the words and the category
    put(keys[0], remove=True)
    assert topics() == [keys[1]]
    # Remove in Add to topic (R158): the labels map drops it too, so the dialog shows Add again
    assert [t["key"] for t in client.get("/api/thread-topics").json()[gid]] == [keys[1]]
    put(keys[0])                                 # and it can come back
    assert topics() == sorted(keys)
