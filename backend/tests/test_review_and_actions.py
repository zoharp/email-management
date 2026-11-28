"""Acceptance checks 1-8 (IMPLEMENTATION_PLAN.md) against the fake Gmail."""
import datetime as dt

from app import actions, fixtures, review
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
