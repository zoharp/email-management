"""Star / remove star on a conversation, as in Gmail (R144, D79): through the approved-action path and the guard."""
from app import actions, analysis

GT = "t-today-halden"


def _do(env, action, live=lambda: False):
    p = actions.preview(env.con, env.gm, env.mid, [{"gmail_thread_id": GT, "action": action, "eligible_message_id": None}], "me")
    return p, actions.execute(env.con, env.gm, p["batch_id"], p["confirm_token"], live, env.uid, env.me)


def _starred(env):
    return [m["id"] for m in env.gm.get_thread(GT)["messages"] if "STARRED" in m.get("labelIds", [])]


def test_star_then_unstar(env):
    assert not _starred(env)
    p, r = _do(env, "star")
    assert p["items"][0]["writes_gmail"] and r["batch"]["status"] == "done"
    newest = max(env.gm.get_thread(GT)["messages"], key=lambda m: int(m["internalDate"]))["id"]
    assert _starred(env) == [newest]
    assert analysis.star_map(env.con, env.mid)[GT] == "Starred"          # DB re-synced: the icon shows at once
    p, r = _do(env, "unstar")
    assert r["batch"]["status"] == "done" and not _starred(env)
    assert GT not in analysis.star_map(env.con, env.mid)


def test_star_twice_changes_nothing(env):
    _do(env, "star")
    p, _ = _do(env, "star")
    assert p["items"][0]["targets"] == [] and not p["items"][0]["writes_gmail"]


def test_undo_star(env):
    _, r = _do(env, "star")
    out = actions.undo(env.con, env.gm, [r["items"][0]["id"]], lambda: False, env.uid, env.me)
    assert out[0]["ok"] and out[0]["detail"] == "Star removed." and not _starred(env)


def test_star_needs_the_allow_switch_in_live_mode(env):
    import pytest
    from app.gmail.base import WritesNotAllowed

    class Live:
        mode, can_write = "live", True

        def __getattr__(self, k):
            return getattr(env.gm, k)
    p = actions.preview(env.con, env.gm, env.mid, [{"gmail_thread_id": GT, "action": "star", "eligible_message_id": None}], "me")
    with pytest.raises(WritesNotAllowed):
        actions.execute(env.con, Live(), p["batch_id"], p["confirm_token"], lambda: False, env.uid, env.me)
    assert not _starred(env)


# Star types (R147, D80)
def _typed(env, t):
    p = actions.preview(env.con, env.gm, env.mid, [{"gmail_thread_id": GT, "action": "star", "eligible_message_id": None,
                                                     "star_type": t}], "me")
    return actions.execute(env.con, env.gm, p["batch_id"], p["confirm_token"], lambda: False, env.uid, env.me)


def _labels_of_newest(env):
    return max(env.gm.get_thread(GT)["messages"], key=lambda m: int(m["internalDate"]))["labelIds"]


def test_star_type_goes_to_gmail_and_changes(env):
    _typed(env, "RED_CIRCLE")
    assert {"STARRED", "RED_CIRCLE"} <= set(_labels_of_newest(env))
    assert analysis.star_map(env.con, env.mid)[GT] == "Red bang"
    _typed(env, "GREEN_CIRCLE")                                           # another type replaces it
    ls = _labels_of_newest(env)
    assert "GREEN_CIRCLE" in ls and "RED_CIRCLE" not in ls
    assert analysis.star_map(env.con, env.mid)[GT] == "Green check"
    _do(env, "unstar")
    assert not {"STARRED", "GREEN_CIRCLE"} & set(_labels_of_newest(env)) and GT not in analysis.star_map(env.con, env.mid)


def test_gmail_refuses_star_types_plain_star_and_the_app_keeps_the_type(env):
    env.gm.refuse_star_types = True
    r = _typed(env, "PURPLE_CIRCLE")
    assert r["items"][0]["result"] == "done" and "plain star" in r["items"][0]["result_detail"]
    assert "STARRED" in _labels_of_newest(env) and "PURPLE_CIRCLE" not in _labels_of_newest(env)
    assert analysis.star_map(env.con, env.mid)[GT] == "Purple question"
    _do(env, "unstar")
    assert GT not in analysis.star_map(env.con, env.mid)
    assert not env.con.execute("SELECT 1 FROM star_choices").fetchone()


def test_unknown_star_type_refused(env):
    import pytest
    with pytest.raises(ValueError):
        _typed(env, "INBOX")


def test_undo_a_type_change_puts_the_old_type_back(env):
    _typed(env, "RED_CIRCLE")
    r = _typed(env, "GREEN_CIRCLE")
    actions.undo(env.con, env.gm, [r["items"][0]["id"]], lambda: False, env.uid, env.me)
    ls = _labels_of_newest(env)
    assert "RED_CIRCLE" in ls and "GREEN_CIRCLE" not in ls and "STARRED" in ls
