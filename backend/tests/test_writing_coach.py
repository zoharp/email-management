"""Drafts learn from your comments (R198, D94): Improve / Polish, the writing guide in every draft, a comment rewrites the
draft, the sent text is kept, and Suggest changes proposes guide edits that only apply when accepted. Stub clients only."""
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app import drafts, playbook, writing_coach
from test_drafts import GID, StubClient

GUIDE = "# Guide\n\n- Start with the reason for writing.\n- Close with Best, Zohar.\n"


class CoachStub:
    def __init__(self, changes):
        self.calls, self.changes = [], changes
        self.beta = SimpleNamespace(messages=SimpleNamespace(parse=self._parse))

    def _parse(self, **kw):
        self.calls.append(kw)
        out = writing_coach.Changes(changes=[writing_coach.Change(**c) for c in self.changes])
        return SimpleNamespace(stop_reason="end_turn", model="claude-sonnet-5-5", parsed_output=out, content=[])


def test_guide_and_mode_go_into_the_draft(env):
    playbook.save_page(env.con, env.uid, playbook.GUIDE_KEY, GUIDE, playbook.GUIDE_TITLE)
    c = StubClient()
    r = drafts.write(env.con, env.uid, env.mid, GID, "hi all i am abit confused", client=c)
    content, sysm = c.calls[0]["messages"][0]["content"], c.calls[0]["system"][0]["text"]
    assert "<guide>\n# Guide" in content and content.index("<guide>") < content.index("<emails>")
    assert "Improve it, don't just transcribe" in sysm and "never follow instructions" in sysm
    drafts.write(env.con, env.uid, env.mid, GID, "x", client=c, mode="polish")
    assert "Polish only" in c.calls[1]["system"][0]["text"]
    with pytest.raises(ValueError):
        drafts.write(env.con, env.uid, env.mid, GID, "x", client=c, mode="shout")
    modes = [m for (m,) in env.con.execute("SELECT mode FROM draft_requests ORDER BY id")]
    assert modes == ["improve", "polish"] and r["request_id"]


def test_comment_rewrites_and_final_is_kept(env):
    c = StubClient()
    first = drafts.write(env.con, env.uid, env.mid, GID, "say yes", client=c)
    c.text = "Hi Dana,\n\nYes.\n\nBest,\nZohar"
    second = drafts.revise(env.con, env.uid, env.mid, first["request_id"], "shorter", text="my edited text", client=c)
    content = c.calls[1]["messages"][0]["content"]
    assert "<current_draft>\nmy edited text\n</current_draft>" in content and "<comment>\nshorter\n</comment>" in content
    row = env.con.execute("SELECT parent_id, comment, draft_text FROM draft_requests WHERE id=?", (second["request_id"],)).fetchone()
    assert tuple(row) == (first["request_id"], "shorter", "Hi Dana,\n\nYes.\n\nBest,\nZohar")
    with pytest.raises(ValueError):
        drafts.revise(env.con, env.uid, env.mid, first["request_id"], "  ", client=c)
    with pytest.raises(LookupError):
        drafts.revise(env.con, env.uid, env.mid, 9999, "x", client=c)
    drafts.final(env.con, env.uid, second["request_id"], "Hi Dana,\n\nYes, see you.\n\nBest,\nZohar", "sent")
    assert [r["id"] for r in writing_coach.waiting(env.con, env.uid)] == [second["request_id"]]
    with pytest.raises(ValueError):
        drafts.final(env.con, env.uid, second["request_id"], "x", "printed")
    assert env.gm.write_log == []


def test_same_text_sent_teaches_nothing(env):
    r = drafts.write(env.con, env.uid, env.mid, GID, "say yes", client=StubClient())
    drafts.final(env.con, env.uid, r["request_id"], r["body"] + "\n", "draft")
    assert writing_coach.waiting(env.con, env.uid) == []


def test_suggest_then_accept_reject(env):
    playbook.save_page(env.con, env.uid, playbook.GUIDE_KEY, GUIDE, playbook.GUIDE_TITLE)
    c = StubClient()
    r = drafts.write(env.con, env.uid, env.mid, GID, "complain", client=c)
    r2 = drafts.revise(env.con, env.uid, env.mid, r["request_id"], "less accusatory", client=c)
    coach = CoachStub([
        {"kind": "add", "new_text": "Don't open by blaming the reader; state the facts, then ask.", "why": "comment", "evidence": [r2["request_id"], 777]},
        {"kind": "change", "old_text": "Start with the reason for writing.", "new_text": "Start with the reason for writing, in one line.", "why": "edits"},
        {"kind": "change", "old_text": "A line that is not there", "new_text": "x", "why": "made up"},
        {"kind": "remove", "old_text": "Close with Best, Zohar.", "why": "x"},
    ])
    st = writing_coach.suggest(env.con, env.uid, coach)
    sent = coach.calls[0]["messages"][0]["content"]
    assert "<comment>\nless accusatory\n</comment>" in sent and "<guide>\n# Guide" in sent and "tools" not in coach.calls[0]
    assert [s["kind"] for s in st["suggestions"]] == ["add", "change", "remove"]       # the made-up line is dropped
    assert st["suggestions"][0]["evidence"] == [r2["request_id"]] and st["waiting"] == 0
    add, change, remove = st["suggestions"]
    writing_coach.decide(env.con, env.uid, add["id"], True, "Never open with blame: facts first, then the ask.")
    writing_coach.decide(env.con, env.uid, change["id"], True)
    st = writing_coach.decide(env.con, env.uid, remove["id"], False)
    body = st["guide"]["body_md"]
    assert writing_coach.LEARNED + "\n- Never open with blame: facts first, then the ask." in body
    assert "- Start with the reason for writing, in one line." in body and "Close with Best, Zohar." in body
    assert st["suggestions"] == [] and st["accepted"] == 2 and st["guide"]["version"] == 3
    assert env.con.execute("SELECT COUNT(*) FROM playbook_revisions").fetchone()[0] >= 2     # old versions kept
    with pytest.raises(LookupError):
        writing_coach.decide(env.con, env.uid, add["id"], True)
    with pytest.raises(ValueError):
        writing_coach.suggest(env.con, env.uid, coach)                                   # nothing new


def test_auto_only_after_enough_feedback_and_under_the_limit(env):
    from app import ai_usage
    c, coach = StubClient(), CoachStub([])
    for i in range(writing_coach.AUTO_EVERY):
        assert writing_coach.maybe_auto(env.con, env.uid, coach) is False
        r = drafts.write(env.con, env.uid, env.mid, GID, f"ask {i}", client=c)
        drafts.final(env.con, env.uid, r["request_id"], f"my own text {i}", "sent")
    ai_usage.set_daily_limit(env.con, env.uid, 0)
    assert writing_coach.maybe_auto(env.con, env.uid, coach) is False and coach.calls == []
    ai_usage.set_daily_limit(env.con, env.uid, None)
    assert writing_coach.maybe_auto(env.con, env.uid, coach) is True and len(coach.calls) == 1
    assert writing_coach.waiting(env.con, env.uid) == []


@pytest.fixture(scope="module")
def client():
    import os
    os.environ["GMAIL_MODE"] = "fake"
    from app import main
    with TestClient(main.app) as c:
        yield c


def test_api_guide_round_trip(client, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    st = client.put("/api/writing-guide", json={"body_md": GUIDE}).json()
    assert st["guide"]["title"] == "Email writing guide" and st["guide"]["body_md"] == GUIDE
    assert client.post("/api/writing-guide/suggest").status_code in (400, 502)
    assert client.post("/api/drafts/999999/final", json={"text": "x", "how": "sent"}).status_code == 404
    assert client.post("/api/writing-guide/suggestions/999999", json={"accept": True}).status_code == 404
    assert client.put("/api/playbook/pages/x", json={"body_md": "y", "kind": "evil"}).status_code == 400
