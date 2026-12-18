"""The action picked on a Review card is kept until it runs or a newer email arrives (R136)."""
import pytest

from app import actions, review


def _cards(env):
    return {i["gmail_thread_id"]: i for i in review.run_review(env.con, env.uid, env.mid, 0, 2 ** 62, "backlog", {"orcanos.test"})["items"]}


def _pick(env, i, action):
    review.save_choice(env.con, env.uid, env.mid, i["gmail_thread_id"], i["eligible_message_id"], action)


def _run(env, i, action):
    p = actions.preview(env.con, env.gm, env.mid, [{"gmail_thread_id": i["gmail_thread_id"], "action": action,
                        "eligible_message_id": i["eligible_message_id"]}], actor=env.me[0])
    r = actions.execute(env.con, env.gm, p["batch_id"], p["confirm_token"], lambda: True, env.uid, env.me)
    assert [x["result"] for x in r["items"]] == ["done"]


def test_kept_and_changed_without_touching_gmail(env):
    i = next(iter(_cards(env).values()))
    gid = i["gmail_thread_id"]
    assert i["choice"] is None
    before = env.gm.get_thread(gid)
    for a in ("trash", "handled"):
        _pick(env, i, a)
        x = _cards(env)[gid]
        assert x["choice"] == a and x["disposition"] == i["disposition"]
    assert env.gm.get_thread(gid) == before


def test_newer_email_clears_it(env):
    i = next(iter(_cards(env).values()))
    _pick(env, i, "trash")
    env.con.execute("UPDATE review_choices SET message_id='older'")
    assert _cards(env)[i["gmail_thread_id"]]["choice"] is None


def test_running_it_clears_it_but_keep_stays(env):
    i = next(iter(_cards(env).values()))
    left = lambda: [r[0] for r in env.con.execute("SELECT action FROM review_choices")]  # noqa: E731
    _pick(env, i, "keep")
    _run(env, i, "keep")
    assert left() == ["keep"]
    _pick(env, i, "handled")
    _run(env, i, "handled")
    assert left() == []


def test_refuses_unknown(env):
    i = next(iter(_cards(env).values()))
    with pytest.raises(ValueError):
        _pick(env, i, "send")
    with pytest.raises(ValueError):
        review.save_choice(env.con, env.uid, env.mid, "nope", "nope", "trash")


def test_draft_reply_is_dropped_once_answered(env, monkeypatch):
    i = next(iter(_cards(env).values()))
    real = review.recommend
    monkeypatch.setattr(review, "recommend", lambda *a: {**real(*a), "replied_ms": 1})
    for action, shown in (("reply", None), ("trash", "trash")):
        _pick(env, i, action)
        assert _cards(env)[i["gmail_thread_id"]]["choice"] == shown
