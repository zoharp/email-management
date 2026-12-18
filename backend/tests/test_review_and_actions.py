"""Acceptance checks 1-8 (IMPLEMENTATION_PLAN.md) against the fake Gmail."""
import datetime as dt

from app import actions, fixtures, review
from app.gmail.base import WritesNotAllowed
from app.gmail.fake import b64

TZ = "America/New_York"


def _today(env):
    a, b = review.day_window(fixtures.TODAY, TZ)
    return {i["gmail_thread_id"]: i for i in review.run_review(env.con, env.uid, env.mid, a, b, internal_domains={"orcanos.test"})["items"]}


def _run(env, items):
    p = actions.preview(env.con, env.gm, env.mid, items, "me")
    return p, actions.execute(env.con, env.gm, p["batch_id"], p["confirm_token"], lambda: False, env.uid, env.me)


# 1. Inbox scope
def test_inbox_scope(env):
    items = _today(env)
    assert "t-today-halden" in items                        # Inbox message today
    assert "t-today-tomas" in items                         # handled earlier, new Inbox mail reopens it
    assert "t-today-meridian" not in items                  # Inbox, but yesterday
    assert "t-wait-owen" not in items                       # sent-only
    assert "t-ovl-arden" not in items                       # archived / handled
    backlog = review.run_review(env.con, env.uid, env.mid, 0, 2 ** 62, "backlog", {"orcanos.test"})["items"]
    assert "t-ovl-bw" in {i["gmail_thread_id"] for i in backlog}


# 2. Dates (DST)
def test_day_window_dst():
    for day, hours in ((dt.date(2026, 3, 8), 23), (dt.date(2026, 11, 1), 25), (dt.date(2026, 11, 28), 24)):
        a, b = review.day_window(day, TZ)
        assert (b - a) / 3_600_000 == hours


# 3. Conversation shown once, newest eligible message, later sent activity respected
def test_one_row_per_thread_newest_message(env):
    items = _today(env)
    lena = items["t-today-lena"]
    assert lena["disposition"] == "latest" and len(lena["older_eligible_ids"]) == 2
    assert items["t-today-calder"]["disposition"] == "handled"   # Nadia's short thanks after my reply
    assert items["t-today-kestrel"]["disposition"] == "handled"


# 4. Keep latest
def test_keep_latest_touches_only_older(env):
    it = _today(env)["t-today-lena"]
    _, res = _run(env, [{"gmail_thread_id": "t-today-lena", "action": "latest", "eligible_message_id": it["eligible_message_id"]}])
    assert res["batch"]["status"] == "done"
    newest = env.gm.messages[it["eligible_message_id"]]
    assert "INBOX" in newest["labelIds"]
    for mid in it["older_eligible_ids"]:
        assert "INBOX" not in env.gm.messages[mid]["labelIds"] and fixtures.HANDLED in env.gm.messages[mid]["labelIds"]


# 4b. Older Inbox mail from before the window counts too, and "latest" moves exactly that (R112)
def test_older_inbox_counts_mail_before_the_window(env):
    newest_id = _today(env)["t-today-lena"]["eligible_message_id"]
    ms = env.con.execute("SELECT internal_ms FROM messages WHERE gmail_message_id=?", (newest_id,)).fetchone()[0]
    r = review.run_review(env.con, env.uid, env.mid, ms, ms + 1, "range", {"orcanos.test"})["items"]
    it = next(i for i in r if i["gmail_thread_id"] == "t-today-lena")
    assert it["older_eligible_ids"] == [] and it["older_inbox"] == 2
    p, _ = _run(env, [{"gmail_thread_id": "t-today-lena", "action": "latest", "eligible_message_id": newest_id}])
    assert len(p["items"][0]["targets"]) == 2 and newest_id not in p["items"][0]["targets"]
    assert _today(env)["t-today-lena"]["older_inbox"] == 0


# 5. Stale approval
def test_new_reply_invalidates_preview(env):
    it = _today(env)["t-today-halden"]
    p = actions.preview(env.con, env.gm, env.mid, [{"gmail_thread_id": "t-today-halden", "action": "handled",
                                                     "eligible_message_id": it["eligible_message_id"]}], "me")
    env.gm.external_add_message({"id": "mNEW", "threadId": "t-today-halden", "labelIds": ["INBOX", "UNREAD"],
                                 "internalDate": str(env.now_ms), "snippet": "One more thing",
                                 "payload": {"mimeType": "text/plain", "headers": [
                                     {"name": "From", "value": "Dana <dana.w@haldensurgical.test>"},
                                     {"name": "Subject", "value": "Re: Support account"}], "body": {"data": b64("One more thing")}}})
    res = actions.execute(env.con, env.gm, p["batch_id"], p["confirm_token"], lambda: False, env.uid, env.me)
    assert res["items"][0]["result"] == "skipped_changed"
    assert env.gm.write_log == []


# 6. Handle + Trash, partial failure is retried without rewriting the success
def test_handle_trash_and_partial_retry(env):
    items = _today(env)
    env.gm.fail_next["trash"] = 1
    p, res = _run(env, [
        {"gmail_thread_id": "t-today-bill", "action": "handled", "eligible_message_id": items["t-today-bill"]["eligible_message_id"]},
        {"gmail_thread_id": "t-today-news", "action": "trash", "eligible_message_id": items["t-today-news"]["eligible_message_id"]}])
    assert res["batch"]["status"] == "partial"
    assert sorted(i["result"] for i in res["items"]) == ["done", "failed"]
    writes_before = len(env.gm.write_log)
    res2 = actions.execute(env.con, env.gm, p["batch_id"], p["confirm_token"], lambda: False, env.uid, env.me)
    assert res2["batch"]["status"] == "done"
    assert len(env.gm.write_log) == writes_before + 1           # only the trash was retried
    news = env.gm.messages[items["t-today-news"]["eligible_message_id"]]
    assert "TRASH" in news["labelIds"]                           # recoverable: still exists, in Trash


# 7. Drafts: two rows -> two threaded drafts, retry -> no duplicates, never sent
def test_two_drafts_threaded_no_duplicates(env):
    items = _today(env)
    rows = [{"gmail_thread_id": g, "action": "reply", "eligible_message_id": items[g]["eligible_message_id"], "draft_body": f"Hi {g}"}
            for g in ("t-today-halden", "t-today-tomas")]
    p, res = _run(env, rows)
    assert res["batch"]["status"] == "done" and len(env.gm.drafts) == 2
    for d in env.gm.drafts.values():
        assert d["subject"].startswith("Re: ") and d["inReplyTo"]
    actions.execute(env.con, env.gm, p["batch_id"], p["confirm_token"], lambda: False, env.uid, env.me)
    assert len(env.gm.drafts) == 2
    assert not any(w[0] == "send" for w in env.gm.write_log)
    halden = next(d for d in env.gm.drafts.values() if d["threadId"] == "t-today-halden")
    assert halden["to"] == ["dana.w@haldensurgical.test"]
    # once the draft exists, Review suggests Move to Handled instead of Draft reply
    after = _today(env)
    assert after["t-today-halden"]["disposition"] == "handled" and "draft" in after["t-today-halden"]["reason"]


# 8. Follow up creates a task with no Gmail change; task survives handling
def test_follow_up_task_survives_handling(env):
    items = _today(env)
    eid = items["t-today-halden"]["eligible_message_id"]
    _run(env, [{"gmail_thread_id": "t-today-halden", "action": "follow", "eligible_message_id": eid,
                "task": {"title": "Get restore date from Ravi", "priority": "P1"}}])
    assert env.gm.write_log == []
    _run(env, [{"gmail_thread_id": "t-today-halden", "action": "handled", "eligible_message_id": eid}])
    t = env.con.execute("SELECT status, priority FROM tasks WHERE title='Get restore date from Ravi'").fetchone()
    assert tuple(t) == ("Open", "P1")


import pytest  # noqa: E402


# R148: moved to Trash / Spam / Handled (in the app or in Gmail, seen by the next update) -> not on Review
@pytest.mark.parametrize("label", ["TRASH", "SPAM", fixtures.HANDLED])
def test_trashed_or_handled_mail_leaves_review(env, label):
    from app.sync import _Resolver, store_thread
    assert "t-today-halden" in _today(env)
    for m in [m for m in env.gm.messages.values() if m["threadId"] == "t-today-halden"]:
        keep = [l for l in m["labelIds"] if l != "INBOX"] if label == fixtures.HANDLED else m["labelIds"]
        m["labelIds"] = [*keep, label]          # Trash / Spam with INBOX kept: Review must still leave it out
    store_thread(env.con, env.mid, _Resolver(env.con, env.uid, env.me), env.gm.get_thread("t-today-halden"))
    assert "t-today-halden" not in _today(env)


# R216: moved back to the Inbox in Gmail, 0. Handled label still on -> on Review again, and Move to Handled works again
def test_back_in_inbox_with_handled_label_shows_again(env):
    from app.sync import _Resolver, store_thread
    eid = _today(env)["t-today-halden"]["eligible_message_id"]
    _run(env, [{"gmail_thread_id": "t-today-halden", "action": "handled", "eligible_message_id": eid}])
    assert "t-today-halden" not in _today(env)
    env.gm.external_relabel(eid, add=["INBOX"])        # Gmail "Move to Inbox" from a search: the label stays
    store_thread(env.con, env.mid, _Resolver(env.con, env.uid, env.me), env.gm.get_thread("t-today-halden"))
    assert "t-today-halden" in _today(env)
    p, res = _run(env, [{"gmail_thread_id": "t-today-halden", "action": "handled", "eligible_message_id": eid}])
    assert p["items"][0]["targets"] == [eid] and res["batch"]["status"] == "done"
    assert "INBOX" not in env.gm.messages[eid]["labelIds"]


def _m(i, *labels, d="in"):
    return {"gmail_message_id": str(i), "label_ids": list(labels), "direction": d, "internal_ms": i}


@pytest.mark.parametrize("msgs, insights, review", [
    ([_m(1), _m(2, d="out"), _m(3)], ["3"], []),                         # archived: only Insights labels it
    ([_m(1, "INBOX"), _m(2)], ["2", "1"], ["1"]),                        # newest archived, older in the Inbox
    ([_m(1), _m(2, "L_H")], [], []),                                     # newest already handled: leave the older alone
    ([_m(1), _m(2, d="out")], [], []),                                   # I wrote last
    ([_m(1), _m(2, "TRASH")], ["1"], []),                                # never relabel Trash
    ([_m(1, "INBOX"), _m(2, "INBOX")], ["2", "1"], ["2", "1"]),
    ([_m(1), _m(2, "INBOX", "L_H")], ["2"], ["2"])])                     # back in the Inbox, label still on (R216)
def test_move_to_handled_targets(msgs, insights, review):
    from app.actions import _targets
    assert _targets("handled", msgs, "L_H", None, close=True) == insights
    assert _targets("handled", msgs, "L_H", None) == review


def test_insights_move_to_handled_archived_thread(env):
    from app.gmail.base import WritesNotAllowed
    tid = "t-ovl-arden"
    p = actions.preview(env.con, env.gm, env.mid, [{"gmail_thread_id": tid, "action": "handled",
                                                    "eligible_message_id": None, "close": True}], "me")
    assert env.gm.write_log == [] and len(p["items"][0]["targets"]) == 1
    with pytest.raises(WritesNotAllowed):
        actions.execute(env.con, env.gm, p["batch_id"], "wrong", lambda: False, env.uid, env.me)
    assert env.gm.write_log == []
    r = actions.execute(env.con, env.gm, p["batch_id"], p["confirm_token"], lambda: False, env.uid, env.me)
    assert r["items"][0]["result"] == "done" and len(env.gm.write_log) == 1


# Draft text edited in the check box before approving (R110)
def test_edited_draft_is_what_is_saved(env):
    it = _today(env)["t-today-halden"]
    news = _today(env)["t-today-news"]
    rows = [{"gmail_thread_id": "t-today-halden", "action": "reply", "eligible_message_id": it["eligible_message_id"], "draft_body": "AI text"},
            {"gmail_thread_id": "t-today-news", "action": "keep", "eligible_message_id": news["eligible_message_id"]}]
    p = actions.preview(env.con, env.gm, env.mid, rows, "me")

    def run(bodies, token=p["confirm_token"]):
        return actions.execute(env.con, env.gm, p["batch_id"], token, lambda: False, env.uid, env.me, bodies=bodies)
    for bad in ({"t-today-halden": "  "}, {"t-today-halden": None}, {"t-today-news": "x"}, {"t-none": "x"},
                {"t-today-halden": "half", "t-none": "x"}):       # refused whole: nothing saved, batch still open
        with pytest.raises(ValueError):
            run(bad)
    with pytest.raises(WritesNotAllowed):
        run({"t-today-halden": "x"}, "wrong")
    assert not env.gm.drafts
    assert run({"t-today-halden": "My own words"})["batch"]["status"] == "done"
    d, = env.gm.drafts.values()
    assert d["body"].startswith("My own words") and d["to"] == ["dana.w@haldensurgical.test"]
    assert "wrote:" in d["body"] and "> Can you give us a date" in d["body"]   # the edit keeps the quote (R151)
    run({"t-today-halden": "later"})                              # a finished batch never changes
    assert [x["body"].split(chr(10))[0] for x in env.gm.drafts.values()] == ["My own words"]
