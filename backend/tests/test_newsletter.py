"""Review: mail from a machine is not a question to me, whatever words are in it (R111, D68)."""
from app.classify import machine_mail
from app.review import recommend
from app.playbook import Rules
from app import assistant

from conftest import INTERNAL

LONG = "December at a glance. Did you need a sponsor spot? Please call us. " * 20
FOOT = "\nUnsubscribe"


def test_machine_mail():
    nr = "donotreply@chamber.test"
    assert machine_mail(nr, "info@town.test", LONG + FOOT, 0) == "newsletter"      # no bulk headers, other Reply-To
    assert machine_mail("no.reply.alerts@bank.test", None, "New alert", 0) == "auto"
    assert machine_mail(nr, None, "Code?" + FOOT, 0) == "auto"                     # too short to be a newsletter
    assert machine_mail("school@list.test", "office@school.test", LONG + FOOT, 1) == "auto"   # real Reply-To: never Trash
    assert machine_mail("noreply@forms.test", "lead@clinic.test", "Can you send a quote?", 0) is None   # website form
    assert machine_mail("dana@clinic.test", None, LONG + FOOT, 0) is None
    assert machine_mail("dana@clinic.test", None, "Please help. Unsubscribe from this group", 1) is None


def _thread(env, text, sender="donotreply@chamber.test", kind="unknown"):
    """A single incoming email turned into this one."""
    m = env.con.execute("SELECT m.* FROM messages m JOIN threads t ON t.id=m.thread_id WHERE t.excluded IS NULL AND "
                        "t.message_count=1 AND m.direction='in' LIMIT 1").fetchone()
    env.con.execute("UPDATE messages SET from_email=?, reply_to='info@town.test', body_text=?, person_id=NULL WHERE id=?",
                    (sender, text, m["id"]))
    env.con.execute("UPDATE threads SET org_id=(SELECT id FROM organizations WHERE kind=? LIMIT 1), subject='News' WHERE id=?",
                    (kind, m["thread_id"]))
    return recommend(env.con, env.uid, env.mid, m["thread_id"], [m["gmail_message_id"]], Rules(env.con, env.uid), INTERNAL)


def test_newsletter_is_trash_p3(env):
    r = _thread(env, LONG + FOOT)
    assert (r["disposition"], r["priority"], r["next_action"]) == ("trash", "P3", None)


def test_not_trash_when_it_matters(env):
    assert _thread(env, LONG + "Amount due: $40" + FOOT)["disposition"] == "keep"
    assert _thread(env, LONG + FOOT, kind="customer")["disposition"] == "reply"
    env.con.execute("INSERT INTO sender_rules(user_id,match_type,pattern,treatment) VALUES (?,'domain','chamber.test','keep')", (env.uid,))
    assert _thread(env, LONG + FOOT)["disposition"] == "keep"


def test_assistant_trash_clears_the_old_priority():
    item = {"disposition": "reply", "priority": "P2", "next_action": "Reply to X.", "owner": "Zohar", "reason": "Direct question to you."}
    assistant.apply_to_review(item, {"id": 1, "action": "trash", "instruction": "Newsletters: Trash", "reason": "Chamber news."}, False)
    assert item["priority"] == "P3" and item["next_action"] is None and "Direct question" not in item["reason"]
