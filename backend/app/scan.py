"""Read-only scan of the real mailbox into data/mail.db, then an insights report.

    python -m app.scan --update --since 2026-09-01   (scan.bat): only what changed since the last scan; the first
                                                     time (or after a long break) it scans the window instead
    python -m app.scan --year 2026

Uses scope gmail.readonly only: Google rejects any change made with this token. Nothing is sent, labeled or trashed.
"""
import argparse
import datetime as dt
import json
import sys
import time
import traceback
from pathlib import Path

from . import analysis, playbook
from .db import connect
from .gmail.live import LiveGmailReadOnly, load_credentials
from .refresh import refresh
from .sync import ensure_mailbox, ensure_user, run_sync

DATA = Path(__file__).resolve().parents[1] / "data"


def report_md(r: dict) -> str:
    L = [f"# Mail insights {r['window'][0]} → {r['window'][1]}", "",
         f"Conversations analyzed (junk and repeats removed): **{r['threads_analyzed']}**", ""]
    L += ["## Overlooked — requests nobody on our side answered", ""]
    for o in r["overlooked"][:40]:
        L.append(f"- **{o['subject']}** — {o['from']} ({o['org'] or '—'}, {o['kind']}) · waiting {o['waiting_days']} d · "
                 f"{o['pings']} ping(s) · {o['state']}" + (f" · signals: {', '.join(o['signals'])}" if o["signals"] else "")
                 + (" · VIP" if o.get("vip") else ""))
    L += ["", "## Waiting on them — your requests with no answer", ""]
    for w in r["waiting_on_them"][:40]:
        L.append(f"- **{w['subject']}** → {w['to']} · {w['waiting_days']} d")
    L += ["", "## Too long or split up", ""]
    for t in r["long_threads"][:25]:
        L.append(f"- **{t['subject']}** ({t['org'] or '—'}) · {t['messages']} messages, {t['turns']} turns, {t['days']} days")
    for f in r["fragmented"][:25]:
        L.append(f"- **{f['subject']}** ({f['org']}) · split across {f['threads']} threads")
    me = r["me"]
    L += ["", "## You", "", f"- Sent: {me['sent']} · median reply {me['median_reply_h']} h · same day {me['same_day_pct']}%",
          f"- After hours {me['after_hours_pct']}% · weekends {me['weekend_pct']}% · avg {me['avg_words']} words · "
          f"{me['long_emails']} long emails", f"- By kind (median hours): {json.dumps(me['median_reply_h_by_kind'])}", ""]
    L += [f"- {t}" for t in me["tips"]]
    L += ["", "## People (most contact first)", ""]
    for p in r["people"][:60]:
        L.append(f"- **{p['name']}** ({p['org'] or '—'}) · from them {p['from_them']}, to them {p['to_them']} · "
                 f"their reply {p['their_median_reply_h']} h · yours {p['my_median_reply_h']} h · "
                 f"answer rate {p['answer_rate']} · {'; '.join(p['tips'])}")
    return "\n".join(L) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--year", type=int, default=dt.date.today().year)
    ap.add_argument("--since", help="YYYY-MM-DD: scan from this day to today instead of the whole year")
    ap.add_argument("--also", default="", help="your other addresses / aliases, comma-separated")
    ap.add_argument("--tz", default="America/New_York")
    ap.add_argument("--fresh", action="store_true", help="re-read conversations already stored (default: resume)")
    ap.add_argument("--update", action="store_true", help="only what changed since the last finished scan")
    a = ap.parse_args(argv)

    print("Connecting to Gmail with READ-ONLY access (gmail.readonly). A browser opens the first time.")
    gm = LiveGmailReadOnly(load_credentials(interactive=True))
    prof = gm.profile()
    email = prof["emailAddress"].lower()
    print(f"Signed in as {email}. {prof.get('messagesTotal')} messages in the mailbox.")
    con = connect(str(DATA / "mail.db"))
    uid = ensure_user(con, email)
    mid = ensure_mailbox(con, uid, email, "live", a.tz)
    playbook.seed(con, uid)
    mine = [email] + [e.strip().lower() for e in a.also.split(",") if e.strip()]
    if a.since:
        start = dt.date.fromisoformat(a.since)
        end = dt.date.today() + dt.timedelta(days=1)
    else:
        start, end = dt.date(a.year, 1, 1), dt.date(a.year + 1, 1, 1)
    print(f"Window: {start} to {end - dt.timedelta(days=1)}")
    q = f"after:{start:%Y/%m/%d} before:{end:%Y/%m/%d} -in:spam -in:trash -in:chats"
    t0 = time.time()

    def progress(s):
        if s["threads"] % 50 != 1:
            return
        mins = max(1e-9, (time.time() - t0) / 60)
        print(f"  {s['threads']} new conversations ({s['skipped_known']} already saved) · kept {s['kept']} · "
              f"junk skipped {sum(s['excluded'].values())} · errors {s['failed']} · "
              f"{s['threads'] / mins:.0f}/min · {round(time.time() - t0)} s", flush=True)

    errlog = DATA / "reports" / "scan-errors.log"
    errlog.parent.mkdir(parents=True, exist_ok=True)

    def on_error(tid, e):
        # Thread id + error type + code location only; no email text in the log.
        tb = traceback.extract_tb(e.__traceback__)
        where = " <- ".join(f"{Path(f.filename).name}:{f.lineno}" for f in tb[-4:])
        with errlog.open("a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} thread={tid} {type(e).__name__}: {str(e)[:200]} @ {where}\n")
        print(f"  ! skipped one conversation ({type(e).__name__}) - see {errlog.name}", flush=True)

    if a.update:
        stats = refresh(con, gm, mid, uid, mine, start, progress, on_error, on_phase=lambda k, t: print(t + "...", flush=True))
        print(f"Done ({stats['kind']}): {stats['threads']} conversations read · {stats.get('new', stats['threads'])} new · "
              f"errors {stats['failed']} · {stats['seconds']} s. The app shows it at once (or click Scan now in the app).")
        return 0
    stats = run_sync(con, gm, mid, uid, mine, q, progress, on_error, skip_known=not a.fresh)
    print("Scan done:", json.dumps(stats))
    r = analysis.analyze(con, mid, start, end, int(time.time() * 1000), a.tz, {e.rsplit('@', 1)[-1] for e in mine})
    out = DATA / "reports" / (f"insights-{start}-to-{end - dt.timedelta(days=1)}.md" if a.since else f"insights-{a.year}.md")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(report_md(r), encoding="utf-8")
    print(f"Report: {out}")
    print(f"Overlooked: {len(r['overlooked'])} · waiting on them: {len(r['waiting_on_them'])} · "
          f"long threads: {len(r['long_threads'])} · split topics: {len(r['fragmented'])}")


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\nStopped. Run scan.bat again to continue where it stopped.")
        sys.exit(1)
    except Exception:
        log = DATA / "reports" / "scan-crash.log"
        log.parent.mkdir(parents=True, exist_ok=True)
        log.write_text(traceback.format_exc(), encoding="utf-8")
        traceback.print_exc()
        print(f"\nThe scan stopped with an error (saved in {log}). Run scan.bat again to continue.")
        sys.exit(1)
