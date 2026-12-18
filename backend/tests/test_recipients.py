"""To me / Cc (R173, D88): the role on each email, the map for lists, and Review ranking Cc one level lower."""
import json

from app import fixtures, recipients, review


def test_role():
    mine = {"me@orcanos.test"}
    assert recipients.role('["Me@Orcanos.test", "a@x.test"]', "[]", mine) == "to"
    assert recipients.role('["a@x.test"]', '["me@orcanos.test"]', mine) == "cc"
    assert recipients.role(["me@orcanos.test"], ["me@orcanos.test"], mine) == "to"      # in both: To wins
    assert recipients.role('["team@orcanos.test"]', None, mine) == "other"               # group / Bcc


def _backlog(env, mine=True):
    return {i["gmail_thread_id"]: i for i in review.run_review(env.con, env.uid, env.mid, 0, 2 ** 62, "backlog", {"orcanos.test"},
                                                               my_emails=env.me if mine else ())["items"]}


def test_review_cc_is_one_level_lower(env):
    items = _backlog(env)
    to = [i for i in items.values() if i["disposition"] == "reply" and i["my_role"] == "to" and not i["vip"]
          and i["priority"] in ("P1", "P2") and not i.get("handling") and not i.get("suggested")]
    assert to, "the demo needs a question written to me"
    it = to[0]
    # Move me from To to Cc on that email
    to_list = [e for e in json.loads(env.con.execute("SELECT to_emails FROM messages WHERE gmail_message_id=?",
                                                     (it["eligible_message_id"],)).fetchone()[0]) if e not in env.me] or ["x@y.test"]
    env.con.execute("UPDATE messages SET to_emails=?, cc_emails=? WHERE gmail_message_id=?",
                    (json.dumps(to_list), json.dumps(list(env.me)), it["eligible_message_id"]))
    after = _backlog(env)[it["gmail_thread_id"]]
    assert after["my_role"] == "cc"
    assert after["priority"] == {"P1": "P2", "P2": "P3"}[it["priority"]]
    assert "only in Cc" in after["reason"]


def test_addresses_i_sent_from_count_as_mine(env):
    assert fixtures.ME in recipients.my_addresses(env.con, env.mid)           # no MY_EMAILS: found from my sent mail
    assert {i["my_role"] for i in _backlog(env, mine=False).values()} & {"to", "cc", "other"}


def test_thread_map(env):
    m = recipients.thread_map(env.con, env.mid, env.me)
    assert m and set(m.values()) <= set(recipients.ROLES)
    sent_only = env.con.execute("SELECT gmail_thread_id FROM threads t WHERE NOT EXISTS (SELECT 1 FROM messages m "
                                "WHERE m.thread_id=t.id AND m.direction='in')").fetchone()
    if sent_only:
        assert sent_only[0] not in m
