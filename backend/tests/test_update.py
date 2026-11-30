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
