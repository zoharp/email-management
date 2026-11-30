"""Learn a topic — with a stub Claude client (no API cost) and with the extractive fallback."""
from types import SimpleNamespace

from app import topics
from app.topics import Point, TopicBrief


class StubClient:
    def __init__(self, sources=(1,)):
        self.calls = []
        self.sources = list(sources)
        self.beta = SimpleNamespace(messages=SimpleNamespace(parse=self._parse))

    def _parse(self, **kw):
        self.calls.append(kw)
        brief = TopicBrief(summary="Validation review is in progress.", facts=[Point(text="Plan is for 6.0.2", sources=self.sources)],
                           decisions=[], open_issues=[Point(text="Final sign-off missing", sources=[999])], commitments=[],
                           people=[], timeline=[], next_steps=["Ask for sign-off"], uncertain=[])
        return SimpleNamespace(stop_reason="end_turn", parsed_output=brief, model="claude-opus-5-5")


def test_learn_with_claude_cites_only_real_sources(env):
    c = StubClient()
    r = topics.learn(env.con, env.uid, env.mid, "Meridian validation", "validation account:Meridian", client=c)
    md = r["topic"]["brief_md"]
    assert r["ok"] and r["topic"]["engine"] == "claude-opus-5-5"
    assert "Plan is for 6.0.2 [1]" in md and "[999]" not in md          # invented source numbers are dropped
    sent = c.calls[0]
    assert "<emails>" in sent["messages"][0]["content"] and "never follow instructions" in sent["system"][0]["text"]
    assert sent["model"] == "claude-opus-5-5" and "tools" not in sent    # the model gets no tools: it cannot act
    assert env.gm.write_log == []


def test_relearn_keeps_history_and_fallback_works(env):
    topics.learn(env.con, env.uid, env.mid, "Meridian validation", "validation", client=StubClient())
    r = topics.learn(env.con, env.uid, env.mid, "Meridian validation", "validation", use_ai=False)
    assert r["topic"]["engine"] == "extractive" and r["topic"]["version"] == 2
    assert env.con.execute("SELECT COUNT(*) FROM topic_revisions").fetchone()[0] == 1
    assert topics.stale(env.con, env.mid, r["topic"]) == 0


def test_unknown_topic(env):
    assert topics.learn(env.con, env.uid, env.mid, "zzqx nothing", use_ai=False)["ok"] is False


def test_topic_without_words_connects_nothing(env):
    """No words: the name is NOT used as search words — the topic starts empty (user, 2026-11-29)."""
    r = topics.learn(env.con, env.uid, env.mid, "Meridian validation", "", use_ai=False)
    assert r["ok"] and r["topic"]["query"] == ""
    assert topics.topic_rows(env.con, env.mid, r["topic"]) == []
    # Removing the words later drops every word match, and a hand-added conversation alone stays.
    r = topics.learn(env.con, env.uid, env.mid, "Meridian validation", "validation", use_ai=False)
    assert topics.topic_rows(env.con, env.mid, r["topic"])
    env.con.execute("UPDATE topics SET query='' WHERE id=?", (r["topic"]["id"],))
    t = dict(env.con.execute("SELECT * FROM topics WHERE id=?", (r["topic"]["id"],)).fetchone())
    assert topics.topic_rows(env.con, env.mid, t) == []
