"""Claude model per feature (D81): Sonnet for bulk work by default, Opus for briefs, user choice wins, Haiku has no fallback."""
from types import SimpleNamespace

import pytest

from app import drafts, models


def test_defaults_and_user_choice(env, monkeypatch):
    for v in ("SUMMARY_MODEL", "ASSISTANT_MODEL", "ORGSORT_MODEL", "DRAFT_MODEL", "BRIEF_MODEL", "TOPIC_MODEL"):
        monkeypatch.delenv(v, raising=False)
    assert models.model_for(env.con, env.uid, "summaries") == models.HAIKU          # D87
    assert models.model_for(env.con, env.uid, "brief") == models.SONNET
    assert models.model_for(env.con, env.uid, "topic_brief") == models.OPUS
    assert all(f["hint"] for f in models.status(env.con, env.uid)["features"])
    models.save(env.con, env.uid, {"summaries": models.OPUS})
    assert models.model_for(env.con, env.uid, "summaries") == models.OPUS
    models.save(env.con, env.uid, {"all": models.OPUS})
    assert {f["model"] for f in models.status(env.con, env.uid)["features"]} == {models.OPUS}
    models.save(env.con, env.uid, {f: "default" for f in models.FEATURES})
    assert models.model_for(env.con, env.uid, "draft") == models.SONNET
    with pytest.raises(ValueError):
        models.save(env.con, env.uid, {"draft": "gpt-x"})


def test_env_var_still_works(env, monkeypatch):
    monkeypatch.setenv("DRAFT_MODEL", models.OPUS)
    assert models.model_for(env.con, env.uid, "draft") == models.OPUS


def test_haiku_goes_without_fallback():
    assert "fallbacks" not in models.call_kw(models.HAIKU)
    assert models.call_kw(models.SONNET)["fallbacks"] == "default"


def test_draft_uses_the_chosen_model(env):
    seen = {}

    class Stub:
        class beta:
            class messages:
                @staticmethod
                def create(**kw):
                    seen.update(kw)
                    return SimpleNamespace(stop_reason="end_turn", model=kw["model"],
                                           content=[SimpleNamespace(type="text", text="Thanks!")])

    gid = env.con.execute("SELECT gmail_thread_id FROM threads WHERE mailbox_id=? LIMIT 1", (env.mid,)).fetchone()[0]
    models.save(env.con, env.uid, {"draft": models.HAIKU})
    drafts.write(env.con, env.uid, env.mid, gid, "say thanks", client=Stub())
    assert seen["model"] == models.HAIKU and "fallbacks" not in seen
