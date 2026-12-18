"""R9-R12, R17, R19: junk / repeat filtering, Playbook rules, overlooked, waiting, long threads, behaviour."""
import datetime as dt

from app import analysis, playbook
from app.sync import collapse_repeats


def _insights(env):
    return analysis.analyze(env.con, env.mid, dt.date(2026, 1, 1), dt.date(2027, 1, 1), env.now_ms,
                            internal_domains={"orcanos.test"})


def test_junk_is_skipped_and_leads_are_kept(env):
    ex = dict(env.con.execute("SELECT gmail_thread_id, excluded FROM threads").fetchall())
    assert ex["t-news3"] == "promo" and ex["t-bill3"] == "auto"
    assert ex["t-form0"] is None and ex["t-form1"] is None           # form with a lead's Reply-To is kept
    assert "t-spam" not in ex                                         # spam is not even listed by the query
    assert ex["t-today-halden"] is None and ex["t-long"] is None
    # excluded threads keep only their latest message and no body
    n, body = env.con.execute("SELECT COUNT(*), MAX(body_text) FROM messages m JOIN threads t ON t.id=m.thread_id "
                              "WHERE t.gmail_thread_id='t-news3'").fetchone()
    assert n == 1 and body is None


def test_repeats_keep_only_the_latest(raw_env):
    e = raw_env
    from app.gmail.fake import b64
    for k in range(5):   # five identical system alerts nobody answers, no bulk headers
        e.gm.external_add_message({"id": f"al{k}", "threadId": f"t-alert{k}", "labelIds": ["INBOX"],
                                   "internalDate": str(1767600000000 + k * 86_400_000), "snippet": "alert",
                                   "payload": {"mimeType": "text/plain", "headers": [
                                       {"name": "From", "value": "Monitor <monitor@tools.test>"},
                                       {"name": "Subject", "value": f"Disk usage at {80 + k}% on server {k}"}],
                                       "body": {"data": b64("Disk usage high")}}})
    stats = e.sync()
    assert stats["repeat_older"] == 4
    kept = e.con.execute("SELECT gmail_thread_id FROM threads WHERE sender_key LIKE 'monitor@tools.test|%' AND excluded IS NULL").fetchall()
    assert [r[0] for r in kept] == ["t-alert4"]
    assert collapse_repeats(e.con, e.mid) == 0                       # idempotent


def test_playbook_rules_win(raw_env):
    e = raw_env
    e.con.execute("INSERT INTO sender_rules(user_id,match_type,pattern,treatment) VALUES (?, 'domain', 'medtechweekly.test', 'keep')", (e.uid,))
    e.con.execute("INSERT INTO sender_rules(user_id,match_type,pattern,treatment) VALUES (?, 'domain', 'nordlys.test', 'junk')", (e.uid,))
    e.sync()
    ex = dict(e.con.execute("SELECT gmail_thread_id, excluded FROM threads").fetchall())
    assert ex["t-news3"] is None                                      # user said keep
    assert ex["t-today-lena"] == "rule_junk"                          # user said junk


def test_overlooked_and_waiting(env):
    r = _insights(env)
    ov = {o["thread"]: o for o in r["overlooked"]}
    assert {"t-ovl-arden", "t-ovl-bw", "t-ovl-ines2"} <= set(ov)
    assert "t-rami-ok" not in ov                                      # Rami answered the customer
    assert ov["t-ovl-ines2"]["pings"] == 2 and "concerned" in ov["t-ovl-ines2"]["signals"]
    assert ov["t-ovl-arden"]["state"].startswith("Archived")
    assert ov["t-ovl-ines2"]["labels"][0] == "Inbox"                 # Gmail labels shown on the card
    # moved to "0. Handled" in Gmail = handled, even without a written reply
    assert "t-opp-northbeam" not in ov
    assert [o["thread"] for o in r["overlooked_handled"]] == ["t-opp-northbeam"]
    assert r["overlooked_handled"][0]["labels"] == ["0. Handled"]
    assert [w["thread"] for w in r["waiting_on_them"]] == ["t-wait-owen"]


def test_clean_ask_drops_signature_rules_and_quotes():
    text = "______\n\nPlease confirm the date?\n\nOn Mon, X wrote:\n> old"
    assert analysis.clean_ask(text) == "Please confirm the date?"


def test_newsletter_is_not_overlooked(raw_env):
    e = raw_env
    from app.gmail.fake import b64
    e.gm.external_add_message({"id": "nl1", "threadId": "t-nl", "labelIds": ["INBOX"], "internalDate": "1790000000000",
                               "snippet": "x", "payload": {"mimeType": "text/plain", "headers": [
                                   {"name": "From", "value": "AI Weekly <news@aiweekly.test>"},
                                   {"name": "Subject", "value": "How can you start with agents?"}],
                                   "body": {"data": b64("Is it urgent? Read more. Unsubscribe here.")}}})
    e.sync()
    assert "t-nl" not in {o["thread"] for o in _insights(e)["overlooked"]}


def test_vip_ranks_first(env):
    pid = env.con.execute("SELECT person_id FROM person_emails WHERE email='therrera@brightwaterdx.test'").fetchone()[0]
    env.con.execute("UPDATE people SET importance='vip' WHERE id=?", (pid,))
    r = _insights(env)
    bw = next(o for o in r["overlooked"] if o["thread"] == "t-ovl-bw")
    assert bw["vip"] is True


def test_long_and_fragmented(env):
    r = _insights(env)
    assert [t["thread"] for t in r["long_threads"]] == ["t-long"]
    assert any(f["threads"] == 5 and "invoice" in f["subject"].lower() for f in r["fragmented"])


def test_behaviour(env):
    r = _insights(env)
    p = {x["name"]: x for x in r["people"]}
    assert p["Susan Kowal"]["their_median_reply_h"] <= 4
    assert p["Owen Price"]["their_median_reply_h"] >= 48
    assert p["Nadia Ferrer"]["avg_follow_ups"] >= 1.5 and any("follow-up" in t for t in p["Nadia Ferrer"]["tips"])
    me = r["me"]
    assert me["weekend_pct"] > 10 and any("weekend" in t for t in me["tips"])
    assert len(me["chasing"]) >= 6


def test_playbook_markdown_round_trip(env):
    env.con.execute("INSERT INTO sender_rules(user_id,match_type,pattern,treatment,note) VALUES (?, 'email', 'x@y.test', 'junk', 'noise')", (env.uid,))
    files = playbook.export_markdown(env.con, env.uid)
    assert {"tone.md", "sender-rules.md", "vip-people.md"} <= set(files)
    assert ("email", "x@y.test", "junk", "noise", "") in playbook.parse_sender_rules(files["sender-rules.md"])


def test_new_mail_after_handled_is_not_handled(raw_env):
    """Moved to 0. Handled, then the customer writes again: back in Overlooked."""
    e = raw_env
    from app.fixtures import HANDLED
    from app.gmail.fake import b64
    for i, lab in enumerate(([HANDLED], ["INBOX", "UNREAD"])):
        e.gm.external_add_message({"id": f"h{i}", "threadId": "t-h", "labelIds": lab, "internalDate": str(1790000000000 + i * 86_400_000),
                                   "snippet": "x", "payload": {"mimeType": "text/plain", "headers": [
                                       {"name": "From", "value": "Ines Duarte <ines@ardendental.test>"},
                                       {"name": "Subject", "value": "Export question"}],
                                       "body": {"data": b64("Can you confirm the export date?")}}})
    e.sync()
    r = _insights(e)
    o = next(o for o in r["overlooked"] if o["thread"] == "t-h")
    assert o["state"] == "In Inbox, no reply" and "0. Handled" in o["labels"]
