"""Handling: priority / owners / work type / topic on a conversation, and the work type suggested next time."""
import os

import pytest
from fastapi.testclient import TestClient

from app import handling, review


@pytest.fixture(scope="module")
def client():
    os.environ["GMAIL_MODE"] = "fake"
    from app import main
    with TestClient(main.app) as c:
        yield c


def _backlog(env):
    return review.run_review(env.con, env.uid, env.mid, 0, 2 ** 62, "backlog", {"orcanos.test"})["items"]


def _pick(env):
    """A conversation with no stronger signal, so the suggestion is visible."""
    return next(i for i in _backlog(env) if i["disposition"] in ("keep", "follow", "reply"))


def test_bracket_tag_and_names():
    assert handling.bracket_tag("FW: [PC-VERIFICATION] 1st Follow-Up") == "PC-VERIFICATION"
    assert handling.bracket_tag("no tag") == ""
    assert handling._names(" Nancy,Nikunj ; Nancy,") == "Nancy, Nikunj"


def test_match_needs_domain_and_words():
    types = [{"id": 1, "name": "GE maintenance", "match_domain": "gehealthcare.com", "match_words": "PC-VERIFICATION, patch",
              "uses": 0, "enabled": 1}]
    assert handling.match(types, "orly@gehealthcare.com", "FW: [PC-VERIFICATION] 1st", "")["name"] == "GE maintenance"
    assert handling.match(types, "orly@eu.gehealthcare.com", "security patch due", "")      # subdomain counts
    assert handling.match(types, "orly@gehealthcare.com", "Quarterly business review", "") is None   # words must match
    assert handling.match(types, "x@other.com", "[PC-VERIFICATION]", "") is None                 # domain must match
    types[0]["enabled"] = 0
    assert handling.match(types, "orly@gehealthcare.com", "[PC-VERIFICATION]", "") is None


def test_save_sets_priority_owner_task_topic_and_teaches(env):
    i = _pick(env)
    gid, dom = i["gmail_thread_id"], i["from_email"].split("@")[1]
    r = handling.save(env.con, env.uid, env.mid, gid, priority="P1", owners="Nancy, Nikunj", work_type="Maintenance",
                      topic="Maintenance topic", remember=True, match_domain=dom, match_words="", action="follow",
                      subject=i["subject"])
    assert r["remembered"] and r["task_id"] and r["topic_key"] == "maintenance-topic"
    task = env.con.execute("SELECT owner, priority, title FROM tasks WHERE id=?", (r["task_id"],)).fetchone()
    assert task["owner"] == "Nancy, Nikunj" and task["priority"] == "P1" and task["title"].startswith("Maintenance: ")
    assert env.con.execute("SELECT 1 FROM topic_threads WHERE gmail_thread_id=?", (gid,)).fetchone()

    again = {x["gmail_thread_id"]: x for x in _backlog(env)}[gid]
    assert again["priority"] == "P1" and again["handling"]["owners"] == "Nancy, Nikunj" and "suggested" not in again

    # another conversation from the same domain now gets the taught suggestion
    other = [x for x in _backlog(env) if x["gmail_thread_id"] != gid and x["from_email"].endswith("@" + dom)]
    for x in other:
        assert x["suggested"]["name"] == "Maintenance" and x["priority"] == "P1" and x["owner"] == "Nancy, Nikunj"
        assert x["reason"].startswith("Looks like Maintenance")


def test_save_twice_updates_one_task_and_type(env):
    i = _pick(env)
    gid = i["gmail_thread_id"]
    handling.save(env.con, env.uid, env.mid, gid, priority="P2", owners="Nancy", work_type="Upkeep", remember=True, match_words="zzz")
    handling.save(env.con, env.uid, env.mid, gid, priority="P3", owners="Nikunj", work_type="upkeep", remember=True, match_words="zzz")
    assert env.con.execute("SELECT COUNT(*) FROM tasks WHERE dedup_key=?", ("review:" + gid,)).fetchone()[0] == 1
    w = env.con.execute("SELECT * FROM work_types WHERE name='Upkeep'").fetchone()
    assert w["owners"] == "Nikunj" and w["priority"] == "P3" and w["uses"] == 2


def test_priority_only_makes_no_task_and_unknown_thread_fails(env):
    i = _pick(env)
    r = handling.save(env.con, env.uid, env.mid, i["gmail_thread_id"], priority="P1")
    assert r["task_id"] is None and r["work_type_id"] is None
    try:
        handling.save(env.con, env.uid, env.mid, "nope", priority="P1")
        assert False
    except ValueError:
        pass


def test_api_handling_and_work_types(client):
    item = next(i for i in client.get("/api/review?scope=backlog").json()["items"] if i["disposition"] in ("keep", "follow", "reply"))
    r = client.post("/api/handling", json={"gmail_thread_id": item["gmail_thread_id"], "priority": "P1", "owners": "Nancy",
                                           "work_type": "API type", "remember": True, "match_words": "qqq-never"}).json()
    assert r["remembered"]
    types = client.get("/api/work-types").json()
    w = next(t for t in types if t["name"] == "API type")
    assert client.get("/api/handling/options").json()["work_types"]
    assert next(t for t in client.put(f"/api/work-types/{w['id']}", json={"enabled": False}).json() if t["id"] == w["id"])["enabled"] == 0
    assert all(t["id"] != w["id"] for t in client.delete(f"/api/work-types/{w['id']}").json())
    assert client.post("/api/handling", json={}).status_code == 400


def test_task_or_handling_turns_trash_into_keep(env):
    a = next(i for i in _backlog(env) if i["disposition"] == "trash")
    g = a["gmail_thread_id"]
    task = env.con.execute("INSERT INTO tasks(user_id, thread_id, title, status) VALUES (?,?,?, 'Open')",
                           (env.uid, a["thread_id"], "Look at this")).lastrowid           # task made
    it = next(i for i in _backlog(env) if i["gmail_thread_id"] == g)
    assert it["disposition"] == "keep" and it["reason"].startswith("You made a task or set its handling")
    env.con.execute("DELETE FROM tasks WHERE id=?", (task,))
    assert next(i for i in _backlog(env) if i["gmail_thread_id"] == g)["disposition"] == "trash"
    handling.save(env.con, env.uid, env.mid, g, priority="P3")                            # meaning given
    assert next(i for i in _backlog(env) if i["gmail_thread_id"] == g)["disposition"] == "keep"


def test_insights_carry_priority_and_dates_for_ordering(client):
    """Insights lists carry the user's priority (Review → Handle) and the last message date, so the screen can order them."""
    i = client.get("/api/insights").json()
    o = i["overlooked"][0]
    assert all("last_ms" in x and "priority" in x for x in i["overlooked"] + i["waiting_on_them"] + i["long_threads"])
    assert o["priority"] is None
    client.post("/api/handling", json={"gmail_thread_id": o["thread"], "priority": "P1"})
    again = {x["thread"]: x for x in client.get("/api/insights").json()["overlooked"]}
    assert again[o["thread"]]["priority"] == "P1"


def test_insights_card_keeps_its_task(client):
    """A card shows the task made from it (tick + Open task), also after a refresh; an open task wins over a done one."""
    o = client.get("/api/insights").json()["overlooked"][0]
    card = lambda: next(x for x in client.get("/api/insights").json()["overlooked"] if x["thread"] == o["thread"])  # noqa: E731
    assert o["task"] is None
    a = client.post("/api/tasks", json={"title": "A", "gmail_thread_id": o["thread"]}).json()["id"]
    assert card()["task"] == {"id": a, "status": "Open", "title": "A"}
    client.post("/api/tasks", json={"title": "B", "gmail_thread_id": o["thread"], "status": "Done"})
    assert card()["task"]["id"] == a


def test_insights_waiting_and_long_know_the_vip(client, monkeypatch):
    """Priority order puts VIPs next on every list: Waiting looks at the recipient, Long at who wrote to me."""
    from app import analysis, main
    monkeypatch.setattr(analysis, "LONG_MSGS", 1)
    main.S.insights_cache = {}
    main.S.con.execute("UPDATE people SET importance='normal'")
    i = client.get("/api/insights").json()
    assert i["waiting_on_them"] and i["long_threads"]
    assert not any(x["vip"] for x in i["waiting_on_them"] + i["long_threads"])
    w = i["waiting_on_them"][0]
    pid = main.S.con.execute("SELECT person_id FROM person_emails WHERE email=?", (w["to_email"],)).fetchone()[0]
    main.S.con.execute("UPDATE people SET importance='vip' WHERE id=?", (pid,))
    main.S.insights_cache = {}
    i = client.get("/api/insights").json()
    assert next(x for x in i["waiting_on_them"] if x["thread"] == w["thread"])["vip"] is True
    wrote = main.S.con.execute("SELECT DISTINCT t.gmail_thread_id FROM messages m JOIN threads t ON t.id=m.thread_id "
                               "WHERE m.person_id=? AND m.direction='in'", (pid,)).fetchall()
    assert {x["thread"] for x in i["long_threads"] if x["vip"]} <= {r[0] for r in wrote}
    assert any(x["vip"] for x in i["long_threads"])


def test_topic_labels_for_every_list(client):
    """R126: a topic added on the conversation, or with Handle, is in the map behind the labels; taken out or deleted, it is gone."""
    gid = client.get("/api/review?scope=backlog").json()["items"][0]["gmail_thread_id"]

    def titles():
        return [t["title"] for t in client.get("/api/thread-topics").json().get(gid, [])]
    before = titles()
    key = client.post("/api/topics/learn", json={"title": "Card topic", "query": "", "threads": [gid], "use_ai": False}).json()["topic"]["key"]
    assert titles() == sorted(before + ["Card topic"])
    client.post("/api/handling", json={"gmail_thread_id": gid, "topic": "Card topic two"})
    assert titles() == sorted(before + ["Card topic", "Card topic two"])
    client.post(f"/api/topics/{key}/threads", json={"gmail_thread_id": gid, "remove": True})
    assert titles() == sorted(before + ["Card topic two"])
    client.delete("/api/topics/card-topic")
    client.delete("/api/topics/card-topic-two")
    assert titles() == before
