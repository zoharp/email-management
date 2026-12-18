"""Reminders (Tasks → Coming up): dates found in kept mail + reminders added by hand. App state only, never Gmail."""
import datetime as dt

from app import fixtures, reminders, review
from app.gmail.fake import b64

SENT = dt.date(2026, 11, 28)
TZ = "America/New_York"


def _one(text):
    got = reminders.find_in(text, SENT)
    assert len(got) == 1, got
    return got[0]


def test_delivery_window_with_signature():
    r = _one("We're on it! Lenovo LOQ 15.6\" laptop. Arrives Thu, Dec 4 - Mon, Dec 8. Signature required.")
    assert (r["kind"], r["start"], r["end"]) == ("delivery", dt.date(2026, 12, 4), dt.date(2026, 12, 8))
    assert r["note"].startswith("Signature needed.")


def test_meeting_time_deadline_payment_renewal():
    m = _one("Nov 30 at 2 p.m. ET works. Invite sent.")
    assert (m["kind"], m["start"], m["at_time"]) == ("meeting", dt.date(2026, 11, 30), "2:00 PM")
    d = _one("Please send the signed contract by Friday.")
    assert (d["kind"], d["start"]) == ("deadline", dt.date(2026, 12, 4))       # the Friday after Sat Nov 28
    assert _one("Your invoice #123 is due December 15, 2026.")["kind"] == "payment"
    r = _one("Your licence expires on 4 January.")
    assert (r["kind"], r["start"]) == ("renewal", dt.date(2027, 1, 4))          # January written in November = next year
    assert _one("Meeting moved to 2026-12-02 at 10:30am")["at_time"] == "10:30 AM"


def test_history_noise_and_quotes_are_skipped():
    assert reminders.find_in("On Nov 3 we talked about it. Thanks!", SENT) == []      # before the email was written
    assert reminders.find_in("Dec 10 is a Thursday.", SENT) == []                       # nothing happens then
    assert reminders.find_in("You may 5 people bring", SENT) == []                      # "may" is not May
    assert reminders.find_in("Thanks\n\nOn Mon, Nov 24 John wrote:\n> meet Dec 1 at 3pm", SENT) == []   # quoted history


def test_ranges_counts_and_month_wrap():
    one = reminders.find_in("Meeting Nov 30 - 2 Dec at the office", SENT)[0]
    assert (one["start"], one["end"]) == (dt.date(2026, 11, 30), dt.date(2026, 12, 2))
    wrap = reminders.find_in("The shipment arrives Nov 30 - 3.", SENT)[0]
    assert wrap["end"] == dt.date(2026, 12, 3)                                  # same month left out: next month
    demo = reminders.find_in("Demo on December 1 – 4 hours of work", SENT)[0]
    assert (demo["start"], demo["end"]) == (dt.date(2026, 12, 1), None)        # "4 hours" is not the end of a range


def _add(env, thread, mid, when_ms, sender, subject, body):
    env.gm.messages[mid] = {"id": mid, "threadId": thread, "labelIds": ["INBOX"], "internalDate": str(when_ms),
                            "snippet": body[:120], "payload": {"mimeType": "text/plain", "headers": [
                                {"name": "From", "value": sender}, {"name": "To", "value": fixtures.ME},
                                {"name": "Subject", "value": subject}, {"name": "Message-ID", "value": f"<{mid}@mail.test>"}],
                                "body": {"data": b64(body)}}}


def _ms(d, hh=10):
    return int(dt.datetime(d.year, d.month, d.day, hh, tzinfo=fixtures.ET).timestamp() * 1000)


def test_found_in_mail_listed_by_date_and_on_the_review_card(raw_env):
    e = raw_env
    _add(e, "t-order", "mx1", _ms(SENT, 16), "Orders <help@shop.test>", "Thanks for your delivery order",
         "Can you believe it? Your laptop arrives Thu, Dec 4 - Mon, Dec 8. Signature required.")
    e.sync()
    got = reminders.find(e.con, e.mid, e.uid, TZ)
    assert got["added"] >= 2                                                  # the order + the Calder onboarding call
    items = reminders.listing(e.con, e.uid, SENT)
    kinds = {i["kind"]: i for i in items}
    assert kinds["delivery"]["start_date"] == "2026-12-04" and kinds["delivery"]["end_date"] == "2026-12-08"
    assert kinds["meeting"]["start_date"] == "2026-11-30" and kinds["meeting"]["at_time"] == "2:00 PM"
    assert [i["start_date"] for i in items] == sorted(i["start_date"] for i in items)
    assert reminders.find(e.con, e.mid, e.uid, TZ) == {"read": 0, "added": 0, "dropped": 0}   # only new mail next time
    order = kinds["delivery"]
    assert order["sender"]["name"] == "Orders" and order["sender"]["email"] == "help@shop.test"   # who wrote it
    assert not order["from_me"] and order["sent_ms"] and order["gist"]                            # when, and what it is about
    assert all(p["email"] != fixtures.ME for p in order["people"])                                # "to" leaves me out
    assert e.gm.write_log == []                                               # never touches Gmail

    a, b = review.day_window(SENT, TZ)
    card = next(i for i in review.run_review(e.con, e.uid, e.mid, a, b, today=SENT)["items"] if i["gmail_thread_id"] == "t-order")
    assert card["reminder"]["kind"] == "delivery"
    assert card["disposition"] == "keep" and "Coming up" in card["reason"]    # an order confirmation needs no reply


def test_cards_show_the_topics_of_their_conversation(raw_env):
    e = raw_env
    e.sync()
    reminders.find(e.con, e.mid, e.uid, TZ)
    gid = next(i for i in reminders.listing(e.con, e.uid, SENT) if i["gmail_thread_id"])["gmail_thread_id"]
    for n, (title, uid, out) in enumerate([("Zeta", e.uid, 0), ("Alpha", e.uid, 0), ("Taken out", e.uid, 1)]):
        tid = e.con.execute("INSERT INTO topics(user_id,key,title,query,learned_at) VALUES (?,?,?,'','2026-11-28')", (uid, "k%d" % n, title)).lastrowid
        e.con.execute("INSERT INTO topic_threads(topic_id,gmail_thread_id,excluded) VALUES (?,?,?)", (tid, gid, out))
    for i in reminders.listing(e.con, e.uid, SENT):
        assert [t["title"] for t in i["topics"]] == (["Alpha", "Zeta"] if i["gmail_thread_id"] == gid else [])


def test_newer_email_replaces_the_older_date(raw_env):
    e = raw_env
    _add(e, "t-mv", "mv1", _ms(SENT - dt.timedelta(days=2)), "Ana <ana@client.test>", "Kickoff", "Kickoff meeting Dec 3 at 11am?")
    e.sync()
    reminders.find(e.con, e.mid, e.uid, TZ)
    _add(e, "t-mv", "mv2", _ms(SENT), "Ana <ana@client.test>", "Re: Kickoff", "Sorry, can we move the meeting to Dec 9 at 11am?")
    e.sync()
    reminders.find(e.con, e.mid, e.uid, TZ)
    mine = [i for i in reminders.listing(e.con, e.uid, SENT) if i["gmail_thread_id"] == "t-mv"]
    assert [i["start_date"] for i in mine] == ["2026-12-09"]


def test_a_finder_change_drops_what_it_no_longer_finds(raw_env):
    e = raw_env
    e.sync()
    reminders.find(e.con, e.mid, e.uid, TZ)
    tid = e.con.execute("SELECT id, gmail_thread_id FROM threads WHERE excluded IS NULL LIMIT 1").fetchone()
    for k, task in (("old", None), ("kept", "y")):                              # found by an older finder
        e.con.execute("INSERT INTO reminders(user_id,thread_id,gmail_thread_id,kind,title,start_date,end_date,source,dedup_key) "
                      "VALUES (?,?,?,'meeting',?,'2026-12-01','2027-09-04','found',?)", (e.uid, tid[0], tid[1], k, "found:x:" + k))
    kept = e.con.execute("SELECT id FROM reminders WHERE dedup_key='found:x:kept'").fetchone()[0]
    reminders.make_task(e.con, e.uid, kept)                                     # became a task: keep it
    e.con.execute("UPDATE settings SET value='1' WHERE user_id=? AND key='reminders_version'", (e.uid,))
    got = reminders.find(e.con, e.mid, e.uid, TZ)
    assert got["dropped"] == 1 and got["read"] > 0
    titles = [i["title"] for i in reminders.listing(e.con, e.uid, SENT)]
    assert "old" not in titles and "kept" in titles
    assert reminders.find(e.con, e.mid, e.uid, TZ)["read"] == 0               # version saved: next look is new mail only


def test_manual_reminder_task_done_and_skip(raw_env):
    e = raw_env
    e.sync()
    r = reminders.add(e.con, e.uid, e.mid, {"title": "Call the bank", "start_date": "2026-12-02", "at_time": "9:00 AM",
                                            "note": "about the wire", "gmail_thread_id": "t-today-calder"})
    assert r["source"] == "manual" and r["thread_id"] and r["kind"] == "other"
    t = reminders.make_task(e.con, e.uid, r["id"])
    assert reminders.make_task(e.con, e.uid, r["id"]) == t                    # Remind me twice = one task
    task = e.con.execute("SELECT title, due_date FROM tasks WHERE id=?", (t["task_id"],)).fetchone()
    assert tuple(task) == ("Call the bank", "2026-12-02")
    assert reminders.update(e.con, e.uid, r["id"], {"status": "done"})["status"] == "done"
    for bad in ({"title": "", "start_date": "2026-12-02"}, {"title": "x"}, {"title": "x", "start_date": "12/02"}):
        try:
            reminders.add(e.con, e.uid, e.mid, bad)
            raise AssertionError("accepted " + str(bad))
        except ValueError:
            pass

    reminders.find(e.con, e.mid, e.uid, TZ)
    meet = next(i for i in reminders.listing(e.con, e.uid, SENT) if i["kind"] == "meeting")
    try:
        reminders.skip_like(e.con, e.uid, r["id"])
        raise AssertionError("manual reminders have no sender to skip")
    except ValueError:
        pass
    s = reminders.skip_like(e.con, e.uid, meet["id"])
    assert s["dismissed"] >= 1
    assert all(i["id"] != meet["id"] for i in reminders.listing(e.con, e.uid, SENT))
    reminders.find(e.con, e.mid, e.uid, TZ, again=True)                       # Find again respects the skip
    assert not [i for i in reminders.listing(e.con, e.uid, SENT) if i["kind"] == "meeting" and i["from_domain"] == s["domain"]]


def test_api_round_trip():
    import os
    from fastapi.testclient import TestClient
    os.environ["GMAIL_MODE"] = "fake"
    from app import main
    with TestClient(main.app) as c:
        d = c.get("/api/reminders").json()
        assert d["today"] == "2026-11-28" and any(i["kind"] == "meeting" for i in d["items"])
        r = c.post("/api/reminders", json={"title": "Renew passport", "start_date": "2026-12-20", "end_date": "2026-12-22"}).json()
        assert r["end_date"] == "2026-12-22"
        assert c.post("/api/reminders", json={"title": "No date"}).status_code == 400
        assert c.patch(f"/api/reminders/{r['id']}", json={"start_date": "2026-12-21"}).json()["start_date"] == "2026-12-21"
        kid = c.post(f"/api/reminders/{r['id']}/task").json()["task_id"]
        assert kid
        status = lambda: next(i for i in c.get("/api/reminders").json()["items"] if i["id"] == r["id"])["status"]  # noqa: E731
        c.patch(f"/api/tasks/{kid}", json={"status": "Done"})                    # task done = reminder done (R211)
        assert status() == "done"
        c.patch(f"/api/tasks/{kid}", json={"status": "Open"})                    # opened again (Undo) = reminder back
        assert status() == "open"
        c.patch(f"/api/tasks/{kid}", json={"status": "Canceled"})                # canceled: the date still matters
        assert status() == "open"
        assert c.post("/api/reminders/find-again").status_code == 200
        assert c.get("/api/review").status_code == 200


def test_find_again_brings_back_a_dropped_date_but_not_a_moved_or_dismissed_one(raw_env):
    e = raw_env
    _add(e, "t-mv", "mv1", _ms(SENT - dt.timedelta(days=2)), "Ana <ana@client.test>", "Kickoff", "Kickoff meeting Dec 3 at 11am?")
    _add(e, "t-mv", "mv2", _ms(SENT), "Ana <ana@client.test>", "Re: Kickoff", "Can we move the meeting to Dec 9 at 11am?")
    _add(e, "t-no", "no1", _ms(SENT), "Bo <bo@client.test>", "Review", "Review meeting Dec 10 at 1pm?")
    e.sync()
    reminders.find(e.con, e.mid, e.uid, TZ)

    def dates(t):
        return [i["start_date"] for i in reminders.listing(e.con, e.uid, SENT) if i["gmail_thread_id"] == t]
    no = next(i for i in reminders.listing(e.con, e.uid, SENT) if i["gmail_thread_id"] == "t-no")
    reminders.update(e.con, e.uid, no["id"], {"status": "dismissed"})
    e.con.execute("UPDATE threads SET excluded='junk' WHERE gmail_thread_id='t-mv'")
    assert reminders.find(e.con, e.mid, e.uid, TZ, again=True)["dropped"] == 1
    e.con.execute("UPDATE threads SET excluded=NULL WHERE gmail_thread_id='t-mv'")   # kept again
    for _ in range(2):
        reminders.find(e.con, e.mid, e.uid, TZ, again=True)
        assert dates("t-mv") == ["2026-12-09"] and dates("t-no") == []
