"""scan.bat update: only conversations Gmail reports as changed are re-read (new mail, replies, archive)."""
import pytest

from app.gmail.fake import b64
from app.sync import HistoryExpired, run_update


def _msg(mid, tid, ms, subject, labels=("INBOX", "UNREAD")):
    return {"id": mid, "threadId": tid, "labelIds": list(labels), "internalDate": str(ms), "snippet": subject,
            "payload": {"mimeType": "text/plain", "headers": [
                {"name": "From", "value": "Dana <dana.w@haldensurgical.test>"}, {"name": "Subject", "value": subject}],
                "body": {"data": b64(subject)}}}


def _labels(env, tid, mid):
    return {r[0] for r in env.con.execute(
        "SELECT l.label_id FROM message_labels l JOIN messages m ON m.id=l.message_id JOIN threads t ON t.id=m.thread_id "
        "WHERE t.gmail_thread_id=? AND m.gmail_message_id=?", (tid, mid))}


def test_update_reads_only_what_changed(env):
    n_before = env.con.execute("SELECT COUNT(*) FROM threads").fetchone()[0]
    assert run_update(env.con, env.gm, env.mid, env.uid, env.me)["changed"] == 0          # nothing happened
    env.gm.external_add_message(_msg("mR1", "t-today-halden", env.now_ms, "Re: Support account"))   # reply
    env.gm.external_add_message(_msg("mN1", "t-brand-new", env.now_ms, "New question"))            # new thread
    arch = next(m for m in env.gm.messages.values() if "INBOX" in m.get("labelIds", [])
                and m["threadId"] not in ("t-today-halden", "t-brand-new"))
    assert "INBOX" in _labels(env, arch["threadId"], arch["id"])
    env.gm.external_relabel(arch["id"], remove=["INBOX"])                                         # archived in Gmail
    s = run_update(env.con, env.gm, env.mid, env.uid, env.me)
    assert (s["changed"], s["new"], s["updated"], s["failed"]) == (3, 1, 2, 0)
    assert env.con.execute("SELECT COUNT(*) FROM threads").fetchone()[0] == n_before + 1
    assert env.con.execute("SELECT message_count FROM threads WHERE gmail_thread_id='t-today-halden'").fetchone()[0] >= 2
    assert "INBOX" not in _labels(env, arch["threadId"], arch["id"])                                          # archive is seen
    assert run_update(env.con, env.gm, env.mid, env.uid, env.me)["changed"] == 0          # cursor moved on


def test_update_without_cursor_or_expired_falls_back(env):
    env.gm.history_floor = 10 ** 9
    with pytest.raises(HistoryExpired):
        run_update(env.con, env.gm, env.mid, env.uid, env.me)
    env.con.execute("UPDATE mailboxes SET history_cursor=NULL")
    with pytest.raises(HistoryExpired):
        run_update(env.con, env.gm, env.mid, env.uid, env.me)


def _inbox_msg(env, skip=()):
    return next(m for m in env.gm.messages.values() if "INBOX" in m.get("labelIds", []) and m["threadId"] not in skip)


def test_label_change_reported_only_in_typed_lists_is_seen(env, monkeypatch):
    """Gmail may leave a label change out of `messages` and put it only in labelsRemoved / labelsAdded (R223):
    archived, trashed or moved to Handled in Gmail must still drop out of the Inbox here."""
    arch = _inbox_msg(env)
    trashed = _inbox_msg(env, skip=(arch["threadId"],))
    env.gm.external_relabel(arch["id"], remove=["INBOX"])
    env.gm.external_relabel(trashed["id"], add=["TRASH"], remove=["INBOX"])
    page = {"historyId": str(env.gm.history_id), "history": [
        {"id": "1", "labelsRemoved": [{"message": {"id": arch["id"], "threadId": arch["threadId"]}, "labelIds": ["INBOX"]}]},
        {"id": "2", "labelsAdded": [{"message": {"id": trashed["id"], "threadId": trashed["threadId"]}, "labelIds": ["TRASH"]}]}]}
    monkeypatch.setattr(env.gm, "history_since", lambda h, t=None: page)
    s = run_update(env.con, env.gm, env.mid, env.uid, env.me)
    assert s["changed"] == 2 and s["updated"] == 2
    assert "INBOX" not in _labels(env, arch["threadId"], arch["id"])
    assert "TRASH" in _labels(env, trashed["threadId"], trashed["id"])


def test_deleted_for_good_in_gmail_leaves_the_inbox(env):
    """A conversation deleted forever in Gmail (404) is no longer shown as Inbox mail (R223)."""
    gone = _inbox_msg(env)
    tid = gone["threadId"]
    env.gm.history_id += 1
    for k in [k for k, m in env.gm.messages.items() if m["threadId"] == tid]:
        del env.gm.messages[k]
    real = env.gm.history_since
    env.gm.history_since = lambda h, t=None: {**real(h, t), "history": [{"messagesDeleted": [{"message": {"id": gone["id"], "threadId": tid}}]}]}
    s = run_update(env.con, env.gm, env.mid, env.uid, env.me)
    assert s["gone"] == 1
    assert "INBOX" not in _labels(env, tid, gone["id"])


def test_read_or_unread_in_gmail_is_not_a_change(env, monkeypatch):
    """Opening an email in Gmail (UNREAD removed) or Gmail's own tabs do not make the update read it again (R223)."""
    m = _inbox_msg(env)
    page = {"historyId": str(env.gm.history_id), "history": [
        {"id": "1", "messages": [{"id": m["id"], "threadId": m["threadId"]}],
         "labelsRemoved": [{"message": {"id": m["id"], "threadId": m["threadId"]}, "labelIds": ["UNREAD"]}]},
        {"id": "2", "messages": [{"id": m["id"], "threadId": m["threadId"]}],
         "labelsAdded": [{"message": {"id": m["id"], "threadId": m["threadId"]}, "labelIds": ["IMPORTANT", "CATEGORY_UPDATES"]}]}]}
    monkeypatch.setattr(env.gm, "history_since", lambda h, t=None: page)
    assert run_update(env.con, env.gm, env.mid, env.uid, env.me)["changed"] == 0


def test_inbox_check_fixes_a_change_history_never_reported(env, monkeypatch):
    """R226: moved to Handled / archived in Gmail, but history skipped it (before 0.1.90, or a lost cursor): the Inbox
    check on the next update reads it again, so it leaves Review / Home. Conversations still in the Inbox are not read."""
    moved = _inbox_msg(env)
    env.gm.external_relabel(moved["id"], add=["Label_handled"], remove=["INBOX"])
    monkeypatch.setattr(env.gm, "history_since", lambda h, t=None: {"historyId": str(env.gm.history_id), "history": []})
    read = []
    real = env.gm.get_thread
    monkeypatch.setattr(env.gm, "get_thread", lambda tid: read.append(tid) or real(tid))
    s = run_update(env.con, env.gm, env.mid, env.uid, env.me)
    assert s["changed"] == 0 and s["inbox_fixed"] >= 1
    assert moved["threadId"] in read
    assert "INBOX" not in _labels(env, moved["threadId"], moved["id"])
    assert run_update(env.con, env.gm, env.mid, env.uid, env.me)["inbox_fixed"] == 0      # nothing left to fix


def test_stopped_update_goes_on_where_it_stopped(env):
    """R229: an update stopped half-way (restart, error) does not read again what it already read."""
    for i in range(4):
        env.gm.external_add_message(_msg(f"mS{i}", f"t-stop-{i}", env.now_ms - i, f"Q{i}"))
    real, reads = env.gm.get_thread, []

    def dies_on_third(tid):
        if len(reads) == 2:
            raise SystemExit("server stopped")
        reads.append(tid)
        return real(tid)
    env.gm.get_thread = dies_on_third
    with pytest.raises(SystemExit):
        run_update(env.con, env.gm, env.mid, env.uid, env.me)
    env.gm.get_thread = lambda tid: (reads.append(tid), real(tid))[1]
    done = list(reads)
    s = run_update(env.con, env.gm, env.mid, env.uid, env.me)
    assert s["changed"] == 4 and s["resumed"] == 2 and s["threads"] == 4
    assert not set(done) & set(reads[2:])                          # the two read before the stop are not read again
    assert env.con.execute("SELECT COUNT(*) FROM update_progress").fetchone()[0] == 0
    assert run_update(env.con, env.gm, env.mid, env.uid, env.me)["changed"] == 0
