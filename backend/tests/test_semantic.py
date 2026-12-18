"""Search by meaning: vectors for every message, re-attached after a thread re-sync, merged with keyword search."""
import os

import pytest
from fastapi.testclient import TestClient

from app import semantic


def test_extension_loads(env):
    assert env.con.vec is True


def test_index_every_message_then_nothing_to_do(env):
    e = semantic.HashEmbedder()
    n = semantic.index_pending(env.con, e, env.mid)
    c = semantic.counts(env.con, env.mid)
    assert n == c["total"] == c["indexed"] > 0
    assert semantic.index_pending(env.con, e, env.mid) == 0


def test_resynced_message_keeps_its_vector_without_reembedding(env):
    e = semantic.HashEmbedder()
    semantic.index_pending(env.con, e, env.mid)
    old_id, gid = env.con.execute("SELECT id, gmail_message_id FROM messages ORDER BY id LIMIT 1").fetchone()
    new_id = env.con.execute("SELECT MAX(id)+100 FROM messages").fetchone()[0]
    env.con.execute("PRAGMA foreign_keys=OFF")
    env.con.execute("UPDATE messages SET id=? WHERE id=?", (new_id, old_id))   # what a thread re-sync does to row ids
    calls = []
    orig = e.embed
    e.embed = lambda t, query=False: calls.append(len(t)) or orig(t)
    assert semantic.index_pending(env.con, e, env.mid) == 0 and not calls
    assert env.con.execute("SELECT gid FROM message_vec WHERE rowid=?", (new_id,)).fetchone()[0] == gid
    assert env.con.execute("SELECT COUNT(*) FROM message_vec WHERE rowid=?", (old_id,)).fetchone()[0] == 0


def test_nearest_finds_the_message_by_its_own_words(env):
    e = semantic.HashEmbedder()
    semantic.index_pending(env.con, e, env.mid)
    mid, subj = env.con.execute("SELECT id, subject FROM messages WHERE subject <> '' ORDER BY id LIMIT 1").fetchone()
    hits = semantic.nearest(env.con, e, env.mid, subj, k=5)
    assert hits and mid in [h[0] for h in hits[:5]] and 0 <= hits[0][1] <= 1


def test_model_change_starts_the_index_over(env):
    e = semantic.HashEmbedder()
    semantic.index_pending(env.con, e, env.mid)
    e.name = "another-model"
    assert semantic.index_pending(env.con, e, env.mid) == semantic.counts(env.con, env.mid)["total"]


@pytest.fixture(scope="module")
def client():
    os.environ["GMAIL_MODE"] = "fake"
    from app import main
    with TestClient(main.app) as c:
        yield c


def test_api_modes_and_switch(client):
    s = client.get("/api/settings/semantic").json()
    assert s["available"] and s["enabled"] and s["indexed"] == s["total"] > 0
    r = client.get("/api/search", params={"q": "support account"}).json()
    assert r["semantic"] and r["results"] and {x["match"] for x in r["results"]} <= {"words", "meaning", "both"}
    m = client.get("/api/search", params={"q": "support account", "mode": "meaning"}).json()
    assert m["results"] and all(x["match"] == "meaning" and "distance" in x for x in m["results"])
    ex = client.get("/api/search", params={"q": "support account", "mode": "exact"}).json()
    assert all(x["match"] == "words" for x in ex["results"])
    assert client.post("/api/settings/semantic", json={"enabled": False}).json()["enabled"] is False
    off = client.get("/api/search", params={"q": "support account", "mode": "meaning"}).json()
    assert off["semantic"] is False and off["results"] and all(x["match"] == "words" for x in off["results"])
    assert client.post("/api/settings/semantic", json={"enabled": True}).json()["enabled"] is True


def test_sort_by_date(client):
    """Search "Newest first": same matches as Best match (smart / meaning), newest first; exact = newest with every word."""
    for mode in ("smart", "meaning", "exact"):
        best = client.get("/api/search", params={"q": "support account", "mode": mode}).json()
        new = client.get("/api/search", params={"q": "support account", "mode": mode, "sort": "date"}).json()
        assert best["sort"] == "best" and new["sort"] == "date" and new["results"], mode
        ms = [x["internal_ms"] for x in new["results"]]
        assert ms == sorted(ms, reverse=True), mode
        if mode != "exact":
            assert {x["gmail_thread_id"] for x in best["results"]} <= {x["gmail_thread_id"] for x in new["results"]}, mode


def test_broken_model_download_is_deleted_and_fetched_again(tmp_path, monkeypatch):
    """A cut-off download (bad .onnx) used to stop search by meaning for good; now it heals itself once."""
    import sys
    import types
    bad = tmp_path / "models--Qdrant--paraphrase-multilingual-MiniLM-L12-v2-onnx-Q"
    (bad / "snapshots").mkdir(parents=True)
    other = tmp_path / "models--someone--other-model"
    other.mkdir()
    calls = []

    class FakeTE:
        def __init__(self, name, cache_dir=None):
            calls.append(bad.exists())
            if len(calls) == 1:
                raise RuntimeError("[ONNXRuntimeError] : 7 : INVALID_PROTOBUF : Protobuf parsing failed.")

    monkeypatch.setitem(sys.modules, "fastembed", types.SimpleNamespace(TextEmbedding=FakeTE))
    monkeypatch.setenv("EMBED_CACHE", str(tmp_path))
    e = semantic.LocalEmbedder("sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2")
    assert e._get() is not None
    assert calls == [True, False] and other.exists()     # only this model's folder was removed


def test_other_model_errors_are_not_hidden(tmp_path, monkeypatch):
    import sys
    import types

    class FakeTE:
        def __init__(self, name, cache_dir=None):
            raise ValueError("Model x is not supported")

    monkeypatch.setitem(sys.modules, "fastembed", types.SimpleNamespace(TextEmbedding=FakeTE))
    monkeypatch.setenv("EMBED_CACHE", str(tmp_path))
    with pytest.raises(ValueError):
        semantic.LocalEmbedder("x")._get()
