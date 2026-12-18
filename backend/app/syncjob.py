"""Background mailbox refresh for the app: the Scan now button and the automatic update.

One run at a time, on its own thread and its own SQLite connection (WAL: the app keeps reading while it writes).
Read-only Gmail; progress and Google's slow-down notices are kept in `state` for the UI to poll.
"""
import threading
import time
import traceback
from pathlib import Path

from .refresh import refresh, scan_earlier
from . import charges, profiles, reminders, sales, signatures
from .sync import apply_rules


class SyncJob:
    def __init__(self, make_con, make_adapter, ids, on_done=None, errlog: Path | None = None, own_con=True):
        """make_con() / make_adapter(notify) -> connection / adapter; ids() -> (mailbox_id, user_id, my_emails).
        own_con=False: make_con returns the app's shared connection (demo, in-memory) and it is not closed."""
        self.make_con, self.make_adapter, self.ids, self.on_done, self.errlog = make_con, make_adapter, ids, on_done, errlog
        self.own_con = own_con
        self.first_days = 0   # R227: today's Inbox first until Review says otherwise
        self._lock = threading.Lock()
        self.state = {"running": False, "kind": None, "phase": "", "read": 0, "total": None, "new": 0, "failed": 0,
                      "note": "", "started_at": None, "finished_at": None, "last_result": None, "error": None, "trigger": None}

    def start(self, trigger="button", wait=False, since=None, first_days=False) -> bool:
        """first_days: Review's period, read first and remembered for the automatic updates (R227).
        trigger 'rules' = only re-apply the Playbook rules to saved mail (D42); others = refresh, then the rules."""
        if not self._lock.acquire(blocking=False):
            if trigger == "rules":
                self._rules_again = True   # the run in progress applies them once more at its end
            elif trigger == "earlier":
                self.state["queued_from"] = since.isoformat()   # starts by itself when the current run ends
                return True
            return False
        if first_days is not False:
            self.first_days = first_days
        self._rules_again = False
        self._since = since   # trigger 'earlier': scan from this date back to the current start
        self.state.update(running=True, kind=None, phase="Starting", read=0, total=None, new=0, failed=0, note="",
                          started_at=time.time(), error=None, trigger=trigger)
        t = threading.Thread(target=self._run, name="mail-refresh", daemon=True)
        t.start()
        if wait:
            t.join()
        return True

    def _note(self, text):
        self.state["note"] = " ".join(text.split())[:200]

    def _phase(self, kind, text):
        self.state.update(kind=kind, phase=text)

    def _progress(self, s):
        self.state.update(read=s["threads"], total=s.get("changed"), new=s.get("new", s["threads"]), failed=s["failed"])

    def _on_error(self, tid, e):
        if self.errlog:   # thread id + error type only; no email content
            self.errlog.parent.mkdir(parents=True, exist_ok=True)
            with self.errlog.open("a", encoding="utf-8") as f:
                f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} thread={tid} {type(e).__name__}: {str(e)[:200]}\n")

    def _run(self):
        con = None
        try:
            con = self.make_con()
            try:
                gm = self.make_adapter(self._note)
            except Exception:  # noqa: BLE001 — no Gmail: the rules still apply locally, just nothing is read again
                if self.state["trigger"] != "rules":
                    raise
                gm = None
            mid, uid, mine = self.ids()
            if self.state["trigger"] == "rules":
                stats = {"kind": "rules"}
            elif self.state["trigger"] == "earlier":
                stats = scan_earlier(con, gm, mid, uid, mine, self._since, progress=self._progress,
                                     on_error=self._on_error, on_phase=self._phase)
            else:
                stats = refresh(con, gm, mid, uid, mine, progress=self._progress, on_error=self._on_error, on_phase=self._phase,
                                first_days=self.first_days)
            self._phase("rules", "Applying your Playbook rules")
            while True:
                ap = apply_rules(con, gm, mid, uid, mine, on_error=self._on_error)
                if not self._rules_again:
                    break
                self._rules_again = False
            stats = {**stats, "rules": {k: ap[k] for k in ("to_junk", "to_kept", "refetched", "repeat_older")}}
            try:
                tz = (con.execute("SELECT timezone FROM mailboxes WHERE id=?", (mid,)).fetchone() or ["America/New_York"])[0]
                stats["reminders"] = reminders.find(con, mid, uid, tz or "America/New_York")
                stats["charges"] = charges.find(con, mid, uid)
                stats["sales"] = sales.find(con, mid, uid, {e.rsplit("@", 1)[-1] for e in mine})
                stats["linkedin"] = profiles.find_linkedin(con, uid)
                stats["signatures"] = signatures.find(con, uid, {e.rsplit("@", 1)[-1] for e in mine})
            except Exception as e:  # noqa: BLE001 — dates are a bonus; the scan itself succeeded
                self._on_error("-", e)
            self.state["last_result"] = {k: stats.get(k) for k in
                                         ("kind", "changed", "threads", "new", "updated", "gone", "kept", "failed", "seconds", "rules")}
            if self.on_done:
                self.on_done()
        except Exception as e:  # noqa: BLE001 — shown to the user; the next run retries
            self.state["error"] = _plain(e)
            if self.errlog:
                self._on_error("-", e)
                with self.errlog.open("a", encoding="utf-8") as f:
                    f.write("".join(traceback.format_exception_only(type(e), e))[:300] + "\n")
        finally:
            if con is not None and self.own_con:
                try:
                    con.close()
                except Exception:  # noqa: BLE001
                    pass
            self.state.update(running=False, finished_at=time.time(), phase="", note="")
            self._lock.release()
            queued = self.state.pop("queued_from", None)
            if queued:   # Scan earlier mail asked for while this run was going
                import datetime as _dt
                self.start("earlier", since=_dt.date.fromisoformat(queued))


def _plain(e) -> str:
    msg = str(e)
    if "invalid_grant" in msg or "Not connected to Google" in msg or "RefreshError" in type(e).__name__:
        return "Gmail access has expired. Click Connect Gmail."
    if "kept refusing" in msg:
        return "Google kept asking us to slow down. The next update will continue."
    return f"Update failed ({type(e).__name__}). It will try again."


class AutoRefresh:
    """Starts a run every `minutes` while the server is up (first one shortly after start)."""

    def __init__(self, job: SyncJob, minutes: float, first_delay=20):
        self.job, self.minutes, self.first_delay = job, minutes, first_delay
        self.next_at = time.time() + first_delay
        self._stop = threading.Event()

    def start(self):
        threading.Thread(target=self._loop, name="mail-auto-refresh", daemon=True).start()

    def stop(self):
        self._stop.set()

    def _loop(self):
        while not self._stop.wait(5):
            if time.time() >= self.next_at:
                self.job.start("auto")
                self.next_at = time.time() + self.minutes * 60
