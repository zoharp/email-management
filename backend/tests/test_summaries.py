"""Review card summaries: plain topic + description without AI, AI summaries cached until a new email comes."""
from types import SimpleNamespace

from app import review, summaries


def test_plain_summary_strips_prefix_greeting_and_quotes():
    s = summaries.plain("RE: Fwd: [Ext] Ask Paul", "Hi Zohar and Rami,\nCan you send me all the info on Ask Paul? "
                        "The more detailed, the better. I want a proper brief.\n\nOn Mon, X wrote:\n> old text")
    assert s["topic"] == "Ask Paul" and s["engine"] == "plain"
    assert s["gist"].startswith("Can you send me all the info on Ask Paul?") and "old text" not in s["gist"]
    assert summaries.topic_of("") == "(no subject)"


class FakeClient:
    def __init__(self):
        self.calls = 0
        self.beta = SimpleNamespace(messages=SimpleNamespace(parse=self.parse))

    def parse(self, **kw):
        self.calls += 1
        ids = [int(x.split('"')[0]) for x in kw["messages"][0]["content"].split('thread_id="')[1:]]
        assert "<emails" in kw["messages"][0]["content"] and "tools" not in kw
        items = [summaries.Item(id=i, topic=f"Topic {i}", gist=f"Gist {i}.") for i in ids]
        return SimpleNamespace(stop_reason="end_turn", parsed_output=summaries.Batch(items=items), model="claude-opus-5-5")


def test_ai_summaries_cached_per_revision_and_shown_in_review(env):
    r = review.run_review(env.con, env.uid, env.mid, 0, 2 ** 62, "backlog", env.me)
    assert r["items"] and all(i["engine"] == "plain" and i["topic"] for i in r["items"])
    tids = [i["thread_id"] for i in r["items"]]
    fake = FakeClient()
    got = summaries.summarize(env.con, tids, client=fake)
    skip = {t for t in tids if summaries.low_value(env.con, t)}                 # newsletters, notices: no call (D85)
    assert skip and set(got) == set(tids) - skip and fake.calls >= 1
    calls = fake.calls
    summaries.summarize(env.con, tids, client=fake)          # cached: no new call
    assert fake.calls == calls
    r2 = review.run_review(env.con, env.uid, env.mid, 0, 2 ** 62, "backlog", env.me)
    first = next(i for i in r2["items"] if i["thread_id"] not in skip)
    assert first["topic"] == f"Topic {first['thread_id']}" and first["engine"] == "claude-opus-5-5"
    env.con.execute("UPDATE threads SET revision='labels-changed' WHERE id=?", (first["thread_id"],))
    summaries.summarize(env.con, [first["thread_id"]], client=fake)   # a label change is not new mail: no new call
    assert fake.calls == calls
    env.con.execute("UPDATE threads SET latest_message_id='newer' WHERE id=?", (first["thread_id"],))
    r3 = review.run_review(env.con, env.uid, env.mid, 0, 2 ** 62, "backlog", env.me)
    assert next(i for i in r3["items"] if i["thread_id"] == first["thread_id"])["engine"] == "plain"
    summaries.summarize(env.con, [first["thread_id"]], client=fake)
    assert fake.calls == calls + 1


def test_summaries_endpoint_without_key_returns_nothing_new(monkeypatch):
    import os
    from fastapi.testclient import TestClient
    os.environ["GMAIL_MODE"] = "fake"
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    from app import main
    with TestClient(main.app) as c:
        r = c.get("/api/review?scope=backlog").json()
        assert r["ai_summaries"] is False and r["items"][0]["gist"]
        out = c.post("/api/review/summaries", json={"gmail_thread_ids": [r["items"][0]["gmail_thread_id"]]}).json()
        assert out == {"items": {}}


def test_junk_without_text_gets_no_ai_summary(env):
    """Junk threads keep no body: the AI is not asked (it could only say "the body is empty"), old AI rows are dropped,
    and the plain card says why there is no summary."""
    tid = env.con.execute("SELECT id FROM threads WHERE excluded IS NOT NULL LIMIT 1").fetchone()[0]
    env.con.execute("UPDATE messages SET body_text=NULL, snippet=NULL WHERE thread_id=?", (tid,))
    rev = env.con.execute("SELECT revision FROM threads WHERE id=?", (tid,)).fetchone()[0]
    env.con.execute("INSERT OR REPLACE INTO thread_summaries(thread_id,revision,topic,gist,engine) VALUES (?,?,?,?,?)",
                    (tid, rev, "Old", "Message body is empty.", "claude-opus-5-5"))
    fake = FakeClient()
    got = summaries.summarize(env.con, [tid], client=fake)
    assert got == {} and fake.calls == 0
    assert not env.con.execute("SELECT 1 FROM thread_summaries WHERE thread_id=?", (tid,)).fetchone()
    s = summaries.plain("Big sale", "", "promo")
    assert s["gist"].startswith("Promotion.") and "no summary" in s["gist"]
    assert summaries.plain("Hi", "", None)["gist"] == ""


def _thread(env, subject, sender, *, bulk=0, out=False, text="Can you send the signed quote by Friday?"):
    import itertools
    n = next(_seq)
    env.con.execute("INSERT INTO threads(mailbox_id,gmail_thread_id,subject,latest_message_id,latest_ms,revision,message_count) "
                    "VALUES (?,?,?,?,?,?,1)", (env.mid, f"lv{n}", subject, f"lvm{n}", 1, "r1"))
    tid = env.con.execute("SELECT id FROM threads WHERE gmail_thread_id=?", (f"lv{n}",)).fetchone()[0]
    env.con.execute("INSERT INTO messages(mailbox_id,thread_id,gmail_message_id,internal_ms,direction,from_email,subject,body_text,is_bulk) "
                    "VALUES (?,?,?,?,?,?,?,?,?)", (env.mid, tid, f"lvm{n}", 1, "in", sender, subject, text, bulk))
    if out:
        env.con.execute("INSERT INTO messages(mailbox_id,thread_id,gmail_message_id,internal_ms,direction,from_email,subject,body_text) "
                        "VALUES (?,?,?,?,?,?,?,?)", (env.mid, tid, f"lvo{n}", 2, "out", "me@orcanos.test", subject, "Sure."))
    return tid


import itertools  # noqa: E402
_seq = itertools.count(1)


def test_low_value_mail_gets_no_claude_call(env):
    """D85: invites, newsletters / notices and junk keep the plain card; a person's email, or one you answered, is summarized."""
    invite = _thread(env, "Invitation: Weekly sync @ Wed Dec 3, 2026 10am", "anna@client.test")
    news = _thread(env, "December newsletter", "news@shop.test", bulk=1)
    answered = _thread(env, "December newsletter", "news@shop.test", bulk=1, out=True)
    person = _thread(env, "Quote", "anna@client.test")
    assert summaries.low_value(env.con, invite) == "invite" and summaries.low_value(env.con, news) == "automatic"
    assert summaries.low_value(env.con, answered) is None and summaries.low_value(env.con, person) is None
    env.con.execute("UPDATE threads SET excluded='promo' WHERE id=?", (person,))
    assert summaries.low_value(env.con, person) == "junk"
    env.con.execute("UPDATE threads SET excluded=NULL WHERE id=?", (person,))
    fake = FakeClient()
    got = summaries.summarize(env.con, [invite, news, answered, person], client=fake)
    assert set(got) == {answered, person} and fake.calls == 1


def test_daily_limit_stops_automatic_summaries(env):
    from app import ai_usage
    tid = _thread(env, "Quote", "anna@client.test")
    ai_usage.set_daily_limit(env.con, env.uid, 0)
    fake = FakeClient()
    assert summaries.summarize(env.con, [tid], client=fake) == {} and fake.calls == 0
    ai_usage.set_daily_limit(env.con, env.uid, None)
    assert ai_usage.daily_limit(env.con, env.uid) == ai_usage.DAILY_LIMIT
    assert tid in summaries.summarize(env.con, [tid], client=fake) and fake.calls == 1
