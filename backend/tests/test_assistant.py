"""My assistant (017): instructions -> plain rules or Claude; acts on app state with Undo; Gmail steps only suggested."""
import datetime as dt
from types import SimpleNamespace

from app import assistant, vip
from app.review import run_review

from conftest import INTERNAL


def _org(env, kind):
    return env.con.execute("SELECT id, name FROM organizations WHERE kind=? AND EXISTS (SELECT 1 FROM threads t WHERE "
                           "t.org_id=organizations.id AND t.excluded IS NULL) LIMIT 1", (kind,)).fetchone()


def _run(env, **kw):
    return assistant.run(env.con, env.uid, env.mid, INTERNAL, env.now_ms, **kw)



def test_understand(env):
    p = assistant.understand(env.con, env.uid, "A customer asked me something and nobody answered in 2 days: make me a P1 task")
    assert p["clear"] and p["when"] == {"kinds": ["customer"], "question": True, "unanswered_days": 2}
    assert p["do"] == [{"do": "task", "priority": "P1", "owner": None}]
    p = assistant.understand(env.con, env.uid, "Anyone who writes about an audit: P1, assign to Nancy")
    assert p["clear"] and p["do"] == [{"do": "handle", "priority": "P1", "owner": "Nancy"}] and p["when"]["words"] == ["audit"]
    p = assistant.understand(env.con, env.uid, "Newsletters: move to Handled")
    assert p["clear"] and p["do"] == [{"do": "review", "value": "handled"}] and p["when"] == {"bulk": True}
    # nothing it can do, or too many words it can't place: Claude reads it
    assert not assistant.understand(env.con, env.uid, "If the email sounds annoyed, tell me")["clear"]
    assert not assistant.understand(env.con, env.uid, "A new company that asks for a demo or a quote: mark it a prospect")["clear"]


def test_rule_makes_a_task_once_and_undo_is_not_redone(env):
    org = _org(env, "customer")
    iid = assistant.add(env.con, env.uid, f"Mail from {org['name'].split()[0]}: make me a P1 task")
    assert assistant.instructions(env.con, env.uid)[0]["uses"] == "rules"
    r = _run(env)
    assert r["actions"] >= 1 and "task" in r["changed"]
    k = env.con.execute("SELECT * FROM tasks WHERE dedup_key LIKE 'assistant:%'").fetchone()
    assert k["priority"] == "P1" and k["org_id"] == org["id"] and "your assistant" in k["notes"].lower()
    assert _run(env)["actions"] == 0                                                   # nothing twice
    aid = env.con.execute("SELECT id FROM assistant_actions WHERE instruction_id=? AND kind='task'", (iid,)).fetchone()[0]
    assistant.undo(env.con, env.uid, aid)
    assert env.con.execute("SELECT status FROM tasks WHERE id=?", (k["id"],)).fetchone()[0] == "Canceled"
    assert _run(env)["actions"] == 0                                                   # an undo is never redone


def test_gmail_step_is_only_a_suggestion_in_review(env):
    org = _org(env, "vendor")
    assistant.add(env.con, env.uid, f"Mail from {org['name'].split()[0]}: move to Handled")
    _run(env)
    a = env.con.execute("SELECT * FROM assistant_actions WHERE kind='review'").fetchone()
    assert a["status"] == "proposed" and a["value"] == "handled"
    rv = run_review(env.con, env.uid, env.mid, 0, env.now_ms + 86_400_000, "range", INTERNAL, dt.date(2026, 11, 28))
    item = next((i for i in rv["items"] if i["thread_id"] == a["thread_id"]), None)
    assert item                                    # the Review card carries the suggestion, still unapproved
    assert item["disposition"] == "handled" and item["assistant"]["id"] == a["id"] and "Your assistant" in item["reason"]
    assistant.undo(env.con, env.uid, a["id"])
    assert env.con.execute("SELECT status FROM assistant_actions WHERE id=?", (a["id"],)).fetchone()[0] == "dismissed"


def test_vip_and_company_type_with_undo(env):
    org = _org(env, "customer")
    assistant.add(env.con, env.uid, f"{org['name'].split()[0]} contacts are VIP")
    _run(env)
    a = env.con.execute("SELECT * FROM assistant_actions WHERE kind='vip'").fetchone()
    p = env.con.execute("SELECT importance, vip_set FROM people WHERE id=?", (a["target_id"],)).fetchone()
    assert (p["importance"], p["vip_set"]) == ("vip", "assistant")
    vip.apply(env.con, env.uid, INTERNAL)                                              # VIP rules leave the assistant's mark
    assert env.con.execute("SELECT importance FROM people WHERE id=?", (a["target_id"],)).fetchone()[0] == "vip"
    assistant.undo(env.con, env.uid, a["id"])
    assert env.con.execute("SELECT importance, vip_set FROM people WHERE id=?", (a["target_id"],)).fetchone()["vip_set"] is None
    # company type: only an unsorted company changes; a type you set stays
    oid = org["id"]
    env.con.execute("UPDATE organizations SET kind='unknown' WHERE id=?", (oid,))
    assistant.add(env.con, env.uid, f"Mail from {org['name'].split()[0]}: mark the company as customer")
    _run(env)
    assert env.con.execute("SELECT kind FROM organizations WHERE id=?", (oid,)).fetchone()[0] == "customer"
    ct = env.con.execute("SELECT id FROM assistant_actions WHERE kind='company_type'").fetchone()[0]
    assistant.undo(env.con, env.uid, ct)
    assert env.con.execute("SELECT kind FROM organizations WHERE id=?", (oid,)).fetchone()[0] == "unknown"


class _Stub:
    """A fake Claude client: answers with the decisions it was given, and a usage that costs money."""

    def __init__(self, decide, cost_tokens=1000):
        self.calls, self.decide, self.tok = [], decide, cost_tokens
        self.beta = SimpleNamespace(messages=SimpleNamespace(parse=self._parse))

    def _parse(self, **kw):
        self.calls.append(kw)
        text = kw["messages"][0]["content"]
        out = assistant.Decisions(decisions=self.decide(text))
        return SimpleNamespace(parsed_output=out, stop_reason="end_turn", model="claude-opus-5-5",
                               usage=SimpleNamespace(input_tokens=self.tok, output_tokens=100, cache_read_input_tokens=0,
                                                     cache_creation_input_tokens=0, server_tool_use=None))


def test_claude_reads_unclear_instructions_within_the_cap(env):
    import re
    iid = assistant.add(env.con, env.uid, "If the email sounds annoyed, make it P1")
    assistant.update(env.con, env.uid, iid, {"engine": "ai"})

    def decide(text):
        ids = [int(x) for x in re.findall(r'<conversation id="(\d+)"', text)]
        return [assistant.Decision(conversation_id=ids[0], instruction_id=iid, action="handle", value="P1", reason="Sounds upset."),
                assistant.Decision(conversation_id=ids[0], instruction_id=999, action="vip", reason="not asked"),   # ignored
                assistant.Decision(conversation_id=99999, instruction_id=iid, action="task", reason="not shown"),  # ignored
                assistant.Decision(conversation_id=ids[-1], instruction_id=iid, action="send", reason="bad")]      # ignored
    stub = _Stub(decide)
    r = _run(env, client=stub)
    assert r["ai_calls"] >= 1 and r["actions"] == 1
    assert env.con.execute("SELECT engine FROM assistant_actions").fetchone()[0] == "ai"
    assert "<conversations>" in stub.calls[0]["messages"][0]["content"] and not stub.calls[0].get("tools")
    assert env.con.execute("SELECT COUNT(*) FROM ai_usage WHERE source='assistant'").fetchone()[0] == r["ai_calls"]
    n = len(stub.calls)
    _run(env, client=stub)
    assert len(stub.calls) == n                                                        # each revision read once
    # cap: nothing more is spent once today's assistant spend reaches it
    assistant.update(env.con, env.uid, iid, {"text": "If the email sounds angry, make it P1"})   # new words: read again
    assistant.settings(env.con, env.uid, {"cap": 0.000001})
    r = _run(env, client=stub)
    assert len(stub.calls) == n and "cap" in r["note"]


def test_off_switch_and_no_key(env, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assistant.add(env.con, env.uid, "If the email sounds annoyed, make it P1")
    assert "need Claude" in _run(env)["note"]
    assert assistant.instructions(env.con, env.uid, ai_ok=False)[0]["blocked"]
    assistant.settings(env.con, env.uid, {"on": False})
    assert _run(env).get("skipped")


def test_ideas_learn_from_my_priorities(env):
    org = _org(env, "customer")
    gids = [r[0] for r in env.con.execute("SELECT gmail_thread_id FROM threads WHERE org_id=? LIMIT 2", (org["id"],))]
    if len(gids) == 2:
        for g in gids:
            env.con.execute("INSERT INTO thread_handling(user_id,gmail_thread_id,priority) VALUES (?,?, 'P1')", (env.uid, g))
        assert any("P1" in i["text"] and "You set P1" in i["why"] for i in assistant.ideas(env.con, env.uid))
    first = assistant.ideas(env.con, env.uid)[0]["text"]
    assistant.dismiss_idea(env.con, env.uid, first)
    assert first not in [i["text"] for i in assistant.ideas(env.con, env.uid)]


def test_api(monkeypatch):
    import os
    from fastapi.testclient import TestClient
    os.environ["GMAIL_MODE"] = "fake"
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    from app import main
    with TestClient(main.app) as c:
        s = c.get("/api/assistant").json()
        assert s["on"] and s["cap"] == assistant.DEFAULT_CAP and s["ideas"]
        assert c.post("/api/assistant/understand", json={"text": "Newsletters: move to Handled"}).json()["clear"]
        r = c.post("/api/assistant/instructions", json={"text": "Mail from Halden: make me a P2 task"}).json()
        assert r["instructions"][-1]["uses"] == "rules" and "run" in r
        assert c.post("/api/assistant/instructions", json={"text": "x"}).status_code == 400
        assert c.put("/api/assistant/settings", json={"cap": 500}).status_code == 400
        done = [a for a in r["actions"] if a["status"] == "done"]
        if done:
            assert c.post(f"/api/assistant/actions/{done[0]['id']}/undo").json()["actions"][0]["status"] in ("undone", "done", "proposed")
        iid = r["instructions"][-1]["id"]
        assert c.delete(f"/api/assistant/instructions/{iid}").status_code == 200


def test_plain_rules_never_run_a_sentence_they_could_not_read(env):
    """Forced to Plain rules, an unread condition must not turn into 'every email'."""
    iid = assistant.add(env.con, env.uid, "If the email sounds annoyed, make it P1", "rules")
    assert _run(env)["actions"] == 0
    assert assistant.instructions(env.con, env.uid)[0]["unread"]
    assistant.update(env.con, env.uid, iid, {"text": "Every email: P1"})       # said outright: that is every email
    assert not assistant.instructions(env.con, env.uid)[0]["unread"] and _run(env)["actions"] > 1


def test_undo_keeps_the_handling_you_changed_since(env):
    assistant.add(env.con, env.uid, "Every email: P1", "rules")
    _run(env)
    a, b = env.con.execute("SELECT a.id, t.gmail_thread_id gid FROM assistant_actions a JOIN threads t ON t.id=a.thread_id "
                           "WHERE a.kind='handle' LIMIT 2").fetchall()
    env.con.execute("UPDATE thread_handling SET priority='P3', owners='Dana' WHERE gmail_thread_id=?", (a["gid"],))
    for x in (a, b):
        assistant.undo(env.con, env.uid, x["id"])
    left = dict(env.con.execute("SELECT gmail_thread_id, priority FROM thread_handling").fetchall())
    assert left.get(a["gid"]) == "P3" and b["gid"] not in left


def test_a_review_suggestion_ends_when_new_mail_arrives(env):
    org = _org(env, "vendor")
    assistant.add(env.con, env.uid, f"Mail from {org['name'].split()[0]}: move to Handled")
    _run(env)
    a = env.con.execute("SELECT * FROM assistant_actions WHERE kind='review'").fetchone()
    # suggested for the mail of that day
    env.con.execute("UPDATE assistant_actions SET created_at='2027-01-01T00:00:00Z'")
    assert a["thread_id"] in assistant.review_suggestions(env.con, env.uid, [a["thread_id"]])
    env.con.execute("UPDATE threads SET latest_ms=? WHERE id=?",
                    (int(dt.datetime(2027, 1, 2, tzinfo=dt.timezone.utc).timestamp() * 1000), a["thread_id"]))
    assert assistant.review_suggestions(env.con, env.uid, [a["thread_id"]]) == {}      # not for the newer email
    assert next(x for x in assistant.state(env.con, env.uid)["actions"] if x["id"] == a["id"])["outdated"]


def _auto_mail(env):
    """An automatic conversation in the Inbox that nobody on our side wrote in."""
    tid = env.con.execute("SELECT m.thread_id FROM messages m JOIN message_labels l ON l.message_id=m.id AND l.label_id='INBOX' "
                          "JOIN threads t ON t.latest_message_id=m.gmail_message_id WHERE m.direction='in' AND t.excluded IS NULL "
                          "AND NOT EXISTS (SELECT 1 FROM messages o WHERE o.thread_id=t.id AND o.direction='out') "
                          "ORDER BY m.internal_ms DESC LIMIT 1").fetchone()[0]
    env.con.execute("UPDATE threads SET excluded='auto', org_id=NULL, latest_ms=? WHERE id=?", (env.now_ms, tid))
    env.con.execute("UPDATE messages SET from_email='no-reply@smsbymail.test', internal_ms=?, is_bulk=0, "
                    "person_id=NULL WHERE thread_id=?", (env.now_ms, tid))
    return tid


def test_trash_instruction_reads_automatic_mail(env):
    tid = _auto_mail(env)
    iid = assistant.add(env.con, env.uid, "Commercials, an email or SMS that advertises a product or service: suggest Trash", "ai")
    other = assistant.add(env.con, env.uid, "If the email sounds annoyed, make it P1", "ai")

    def decide(text):
        if f'<conversation id="{tid}"' not in text:
            return []
        D = assistant.Decision
        return [D(conversation_id=tid, instruction_id=iid, action="vip", reason="not allowed"),
                D(conversation_id=tid, instruction_id=iid, action="task", value="P1", reason="not allowed"),
                D(conversation_id=tid, instruction_id=iid, action="review", value="handled", reason="not allowed"),
                D(conversation_id=tid, instruction_id=other, action="handle", value="P1", reason="not asked"),
                D(conversation_id=tid, instruction_id=iid, action="review", value="trash", reason="An advert.")]
    _run(env, client=_Stub(decide))
    acts = env.con.execute("SELECT kind, value, status FROM assistant_actions WHERE thread_id=?", (tid,)).fetchall()
    assert [tuple(a) for a in acts] == [("review", "trash", "proposed")]        # a Trash suggestion and nothing else
    item = next(i for i in run_review(env.con, env.uid, env.mid, 0, env.now_ms + 86_400_000, "range", INTERNAL,
                                      dt.date(2026, 11, 28))["items"] if i["thread_id"] == tid)
    assert item["disposition"] == "trash" and "An advert." in item["reason"]


def test_automatic_mail_stays_out_without_a_trash_instruction_or_with_a_keep_rule(env):
    tid = _auto_mail(env)
    assistant.add(env.con, env.uid, "If the email sounds annoyed, make it P1", "ai")
    stub = _Stub(lambda text: [])
    _run(env, client=stub)
    assert not any(f'<conversation id="{tid}"' in c["messages"][0]["content"] for c in stub.calls)
    f = lambda: [x["id"] for x in assistant._auto_facts(env.con, env.uid, env.mid, env.now_ms - 86_400_000, INTERNAL)]  # noqa: E731
    assert tid in f()
    env.con.execute("INSERT INTO sender_rules(user_id,match_type,pattern,treatment) VALUES (?,'email','no-reply@smsbymail.test','keep')",
                    (env.uid,))
    assert tid not in f()
