"""Already Replied (R133, D75): an answer sent from Gmail marks the Review card and suggests Move to Handled."""
import json

import pytest

from app import assistant, review

GID = "t-today-halden"


def card(env):
    return next(i for i in review.run_review(env.con, env.uid, env.mid, 0, 2 ** 62, "backlog", {"orcanos.test"})["items"]
                if i["gmail_thread_id"] == GID)


def add(env, card, direction="out", to=None, subject="Re: hello", body="Done, all set.", after=1, labels=("SENT",)):
    me = env.me[0]
    cur = env.con.execute(
        "INSERT INTO messages(mailbox_id,gmail_message_id,thread_id,internal_ms,direction,from_email,from_name,to_emails,"
        "cc_emails,subject,snippet,body_text) VALUES (?,?,?,?,?,?,?,?,'[]',?,?,?)",
        (env.mid, f"x{after}", card["thread_id"], card["date_ms"] + after * 60000, direction,
         me if direction == "out" else card["from_email"], "X", json.dumps(to or [card["from_email"]]), subject, body, body))
    env.con.executemany("INSERT INTO message_labels(message_id,label_id) VALUES (?,?)", [(cur.lastrowid, x) for x in labels])


def test_not_replied_before(env):
    c = card(env)
    assert c["replied_ms"] is None and c["disposition"] != "handled"


@pytest.mark.parametrize("body", ["Done, all set.", "Can you please send me the file?"])
def test_reply_suggests_handled(env, body):
    c = card(env)
    add(env, c, body=body)
    r = card(env)
    assert r["disposition"] == "handled" and r["replied_ms"] == c["date_ms"] + 60000
    assert ("Waiting on them" in r["reason"]) == ("?" in body)


def test_sent_draft_and_junk_mark_do_not_hide_it(env):
    c = card(env)
    env.con.execute("UPDATE threads SET excluded='promo' WHERE id=?", (c["thread_id"],))
    add(env, c, direction="draft", after=1, labels=("DRAFT",))
    add(env, c, after=2)
    r = card(env)
    assert r["disposition"] == "handled" and r["reason"].startswith("Already replied")


@pytest.mark.parametrize("kw", [{"subject": "Fwd: hello"}, {"to": ["someone@else.test"]}, {"to": ["shir@orcanos.test"]},
                                {"subject": "Automatic reply: hello"}])
def test_not_an_answer(env, kw):
    add(env, card(env), **kw)
    assert card(env)["replied_ms"] is None


def test_newer_mail_clears_it(env):
    c = card(env)
    add(env, c, after=1)
    add(env, c, direction="in", after=2, to=env.me, labels=("INBOX",), body="One more question?")
    assert card(env)["replied_ms"] is None


def test_newer_mail_outside_the_window_is_not_moved(env):
    c = card(env)
    add(env, c, after=1)
    add(env, c, direction="in", after=2, to=env.me, labels=("INBOX",))
    items = review.run_review(env.con, env.uid, env.mid, 0, c["date_ms"] + 90000, "today", {"orcanos.test"})["items"]
    assert next(i for i in items if i["gmail_thread_id"] == GID)["replied_ms"] is None


def test_assistant_does_not_ask_for_a_draft(env):
    item = {"disposition": "handled", "replied_ms": 1, "reason": "", "priority": "P3"}
    assistant.apply_to_review(item, {"id": 1, "action": "reply", "instruction": "x", "reason": ""}, False)
    assert item["disposition"] == "handled"
