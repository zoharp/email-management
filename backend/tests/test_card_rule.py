"""A rule made on a Review card (R140): From / Subject picked from the email -> priority, owner, task, Review step."""
import pytest

from app import assistant

from conftest import INTERNAL


def _run(env):
    return assistant.run(env.con, env.uid, env.mid, INTERNAL, env.now_ms)


def _recent(env):
    """A recent conversation with mail from someone outside, as the rules see it."""
    facts = assistant._facts(env.con, env.uid, env.mid, env.now_ms - assistant.RULE_DAYS * 86_400_000, set(INTERNAL))
    return next(f for f in facts if not f["internal"] and f["subject"])


def test_from_and_subject_set_priority_and_suggest_a_step(env):
    f = _recent(env)
    iid = assistant.rule_from_card(env.con, env.uid, {
        "from_email": f["last_in"]["from_email"].upper(), "subject": f["subject"][:12], "priority": "P3", "review": "handled"})
    ins = assistant.instructions(env.con, env.uid)[-1]
    assert ins["id"] == iid and ins["uses"] == "rules" and not ins["unread"]
    assert f["last_in"]["from_email"].lower() in ins["text"] and "Move to Handled" in ins["said"]
    _run(env)
    h = env.con.execute("SELECT priority FROM thread_handling WHERE gmail_thread_id=?", (f["gid"],)).fetchone()
    assert h and h["priority"] == "P3"
    a = env.con.execute("SELECT value, status FROM assistant_actions WHERE thread_id=? AND kind='review'", (f["id"],)).fetchone()
    assert a["value"] == "handled" and a["status"] == "proposed"        # Gmail still waits for Approve and run


def test_other_sender_or_subject_does_not_match(env):
    f = _recent(env)
    when = {"emails": ["nobody@else.example"]}
    assert not assistant.matches(when, f, env.now_ms)
    assert not assistant.matches({"subject": ["zz-not-in-any-subject"]}, f, env.now_ms)
    assert assistant.matches({"domains": [f["from_domain"]], "subject": [f["subject"][:5].lower()]}, f, env.now_ms)


@pytest.mark.parametrize("body, msg", [
    ({"priority": "P1"}, "condition"),
    ({"from_domain": "acme.com"}, "thing to do"),
    ({"from_email": "not an email", "priority": "P1"}, "email address"),
    ({"from_domain": "acme com", "priority": "P1"}, "domain"),
])
def test_refused(env, body, msg):
    with pytest.raises(ValueError, match=msg):
        assistant.rule_from_card(env.con, env.uid, body)


def _topic(env, key="rule-topic", title="Rule topic"):
    return env.con.execute("INSERT INTO topics(user_id,key,title,query) VALUES (?,?,?,?)", (env.uid, key, title, "")).lastrowid


def test_topic_alone_adds_the_conversation_and_undo_takes_it_out(env):
    """R209: ＋ Rule can add mail like this to a topic; Undo removes only what the rule added."""
    f = _recent(env)
    tid = _topic(env)
    assistant.rule_from_card(env.con, env.uid, {"from_email": f["last_in"]["from_email"], "topic": "rule-topic"})
    ins = assistant.instructions(env.con, env.uid)[-1]
    assert "add to topic “Rule topic”" in ins["said"]
    _run(env)
    assert env.con.execute("SELECT excluded FROM topic_threads WHERE topic_id=? AND gmail_thread_id=?", (tid, f["gid"])).fetchone()[0] == 0
    a = env.con.execute("SELECT id FROM assistant_actions WHERE thread_id=? AND kind='topic'", (f["id"],)).fetchone()
    assistant.undo(env.con, env.uid, a["id"])
    assert not env.con.execute("SELECT 1 FROM topic_threads WHERE topic_id=? AND gmail_thread_id=?", (tid, f["gid"])).fetchone()
    _run(env)                                                    # an undone action is never redone
    assert not env.con.execute("SELECT 1 FROM topic_threads WHERE topic_id=? AND gmail_thread_id=?", (tid, f["gid"])).fetchone()


def test_topic_rule_keeps_a_conversation_you_took_out(env):
    f = _recent(env)
    tid = _topic(env)
    env.con.execute("INSERT INTO topic_threads(topic_id,gmail_thread_id,excluded) VALUES (?,?,1)", (tid, f["gid"]))
    assistant.rule_from_card(env.con, env.uid, {"from_email": f["last_in"]["from_email"], "topic": "rule-topic"})
    _run(env)
    assert env.con.execute("SELECT excluded FROM topic_threads WHERE topic_id=? AND gmail_thread_id=?", (tid, f["gid"])).fetchone()[0] == 1


def test_unknown_topic_refused(env):
    with pytest.raises(ValueError, match="no such topic"):
        assistant.rule_from_card(env.con, env.uid, {"from_domain": "acme.com", "topic": "nope"})
