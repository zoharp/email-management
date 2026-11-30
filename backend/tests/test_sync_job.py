"""In-app refresh: Scan now runs in the background, one at a time, and reports progress + the result."""
from app.gmail.fake import b64
from app.refresh import refresh
from app.syncjob import SyncJob


def _job(env):
    return SyncJob(lambda: env.con, lambda notify: env.gm, lambda: (env.mid, env.uid, env.me), own_con=False)


def test_scan_now_picks_up_new_mail_and_reports(env):
    env.gm.external_add_message({"id": "mJ1", "threadId": "t-job", "labelIds": ["INBOX"], "internalDate": str(env.now_ms),
                                 "snippet": "hi", "payload": {"mimeType": "text/plain", "headers": [
                                     {"name": "From", "value": "Dana <dana.w@haldensurgical.test>"},
                                     {"name": "Subject", "value": "Quick question"}], "body": {"data": b64("hi")}}})
    job = _job(env)
    assert job.start("button", wait=True)
    st = job.state
    assert st["running"] is False and st["error"] is None
    assert st["last_result"]["kind"] == "update" and st["last_result"]["new"] == 1
    assert env.con.execute("SELECT 1 FROM threads WHERE gmail_thread_id='t-job'").fetchone()


def test_one_run_at_a_time(env):
    job = _job(env)
    job._lock.acquire()                     # a run is in progress
    assert job.start("button") is False
    job._lock.release()


def test_errors_are_plain_and_released(env):
    job = SyncJob(lambda: env.con, lambda notify: (_ for _ in ()).throw(RuntimeError("Not connected to Google.")),
                  lambda: (env.mid, env.uid, env.me), own_con=False)
    job.start("button", wait=True)
    assert job.state["error"] == "Gmail access has expired. Click Connect Gmail." and job.start("button", wait=True)


def test_first_scan_when_never_scanned(raw_env):
    s = refresh(raw_env.con, raw_env.gm, raw_env.mid, raw_env.uid, raw_env.me)
    assert s["kind"] == "first_scan" and s["threads"] > 10
    assert refresh(raw_env.con, raw_env.gm, raw_env.mid, raw_env.uid, raw_env.me)["kind"] == "update"


def test_scan_earlier_waits_for_the_running_update():
    """Scan earlier mail asked for during an update is queued on the server and starts when that run ends."""
    import datetime as dt
    import threading
    from app import syncjob
    gate, ran = threading.Event(), []
    orig_refresh, orig_earlier, orig_rules = syncjob.refresh, syncjob.scan_earlier, syncjob.apply_rules
    syncjob.refresh = lambda *a, **k: (gate.wait(5), {"kind": "update"})[1]
    syncjob.scan_earlier = lambda con, gm, mid, uid, mine, since, **k: (ran.append(since), {"kind": "earlier", "threads": 3})[1]
    syncjob.apply_rules = lambda *a, **k: {"to_junk": 0, "to_kept": 0, "refetched": 0, "repeat_older": 0}
    try:
        job = syncjob.SyncJob(lambda: None, lambda note: object(), lambda: (1, 1, []), own_con=False)
        assert job.start("button")
        assert job.start("earlier", since=dt.date(2026, 3, 1))          # queued, not refused
        assert job.state["queued_from"] == "2026-03-01"
        gate.set()
        for _ in range(100):
            if ran and not job.state["running"]:
                break
            threading.Event().wait(0.05)
        assert ran == [dt.date(2026, 3, 1)] and job.state["last_result"]["kind"] == "earlier"
        assert "queued_from" not in job.state
    finally:
        syncjob.refresh, syncjob.scan_earlier, syncjob.apply_rules = orig_refresh, orig_earlier, orig_rules
