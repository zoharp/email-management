"""People profiles (016): LinkedIn link (typed / from the signature) and the web profile.
Claude is a stub: no API cost; we check only web search is offered and the result is saved and recorded."""
import os
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app import profiles
from app.crm import EditError


class Stub:
    def __init__(self, text):
        self.calls, self.text = [], text
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self.create))

    def create(self, **kw):
        self.calls.append(kw)
        usage = SimpleNamespace(input_tokens=9000, output_tokens=800, cache_read_input_tokens=0, cache_creation_input_tokens=0,
                                server_tool_use=SimpleNamespace(web_search_requests=3))
        return SimpleNamespace(stop_reason="end_turn", model="claude-opus-5-5", usage=usage,
                               content=[SimpleNamespace(type="text", text=self.text)])


@pytest.fixture(scope="module")
def client():
    os.environ["GMAIL_MODE"] = "fake"
    from app import main
    with TestClient(main.app) as c:
        yield c, main


def _external(client):
    c, main = client
    return next(p for p in c.get("/api/people?scope=external").json() if p["threads"])


def test_norm_linkedin():
    assert profiles.norm_linkedin("linkedin.com/in/jane-doe-123/") == "https://www.linkedin.com/in/jane-doe-123"
    assert profiles.norm_linkedin("https://il.linkedin.com/in/jane?trk=x") == "https://www.linkedin.com/in/jane"
    assert profiles.norm_linkedin("") is None
    with pytest.raises(EditError):
        profiles.norm_linkedin("https://example.test/jane")


def test_type_clear_and_search_link(client):
    c, _ = client
    p = _external(client)
    d = c.patch(f"/api/people/{p['id']}", json={"linkedin_url": "linkedin.com/in/someone-x"}).json()
    assert d["linkedin_url"] == "https://www.linkedin.com/in/someone-x" and d["linkedin_src"] == "user"
    assert d["linkedin_search"].startswith("https://www.linkedin.com/search/results/people/?keywords=")
    assert c.patch(f"/api/people/{p['id']}", json={"linkedin_url": "nope"}).status_code == 400
    d = c.patch(f"/api/people/{p['id']}", json={"linkedin_url": ""}).json()
    assert d["linkedin_url"] is None and d["linkedin_src"] == "user"      # cleared by hand: not refilled from mail
    assert any(r["linkedin_url"] is None for r in c.get("/api/people").json())


def test_found_in_signature(client):
    _, main = client
    con, uid = main.S.con, main.S.user_id
    p = con.execute("SELECT p.id, p.name FROM people p JOIN messages m ON m.person_id=p.id AND m.direction='in' "
                    "WHERE p.user_id=? AND p.linkedin_src IS NULL LIMIT 1", (uid,)).fetchone()
    slug = p["name"].split()[0].lower() + "-sig"
    mid = con.execute("SELECT id FROM messages WHERE person_id=? AND direction='in' LIMIT 1", (p["id"],)).fetchone()[0]
    old = con.execute("SELECT body_text FROM messages WHERE id=?", (mid,)).fetchone()[0]
    con.execute("UPDATE messages SET body_text=? WHERE id=?", ((old or "") + f"\n--\nhttps://www.linkedin.com/in/{slug}/", mid))
    try:
        assert profiles.find_linkedin(con, uid, p["id"]) == 1
        r = con.execute("SELECT linkedin_url, linkedin_src FROM people WHERE id=?", (p["id"],)).fetchone()
        assert r["linkedin_url"] == f"https://www.linkedin.com/in/{slug}" and r["linkedin_src"] == "mail"
    finally:
        con.execute("UPDATE messages SET body_text=? WHERE id=?", (old, mid))


def test_profile_run_saves_and_records(client):
    c, main = client
    con, uid = main.S.con, main.S.user_id
    p = _external(client)
    con.execute("UPDATE people SET linkedin_url=NULL, linkedin_src=NULL WHERE id=?", (p["id"],))
    stub = Stub("## Who they are\nQA lead [site](https://x.test)\n## LinkedIn\nhttps://www.linkedin.com/in/found-by-web")
    before = con.execute("SELECT COUNT(*) FROM ai_usage WHERE source='profile'").fetchone()[0]
    row = profiles.run(con, uid, p["id"], client=stub)
    assert "QA lead" in row["result_md"] and row["web_searches"] == 3
    kw = stub.calls[0]
    assert [t["name"] for t in kw["tools"]] == ["web_search"]
    assert "<contact>" in kw["messages"][0]["content"] and "<mail>" in kw["messages"][0]["content"]
    assert con.execute("SELECT COUNT(*) FROM ai_usage WHERE source='profile'").fetchone()[0] == before + 1
    r = con.execute("SELECT linkedin_url, linkedin_src FROM people WHERE id=?", (p["id"],)).fetchone()
    assert r["linkedin_src"] == "web" and r["linkedin_url"].endswith("/found-by-web")
    d = c.get(f"/api/people/{p['id']}").json()
    assert d["profile"]["id"] == row["id"]


def test_no_email_text_goes_to_claude_and_pieces_are_joined(client):
    _, main = client
    con, uid = main.S.con, main.S.user_id
    pid = con.execute("SELECT person_id FROM messages WHERE direction='in' AND person_id IS NOT NULL LIMIT 1").fetchone()[0]
    mid, old = con.execute("SELECT id, body_text FROM messages WHERE person_id=? AND direction='in' ORDER BY internal_ms DESC LIMIT 1", (pid,)).fetchone()
    con.execute("UPDATE messages SET body_text='The secret price is 777' WHERE id=?", (mid,))
    stub = Stub("")
    reply = stub.create()
    reply.content = [SimpleNamespace(type="text", text=t) for t in ("Let me search. ", "## Who they are\nQA ", "lead", " at X.")]
    seen = []
    stub.beta.messages.create = lambda **kw: (seen.append(kw), reply)[1]
    try:
        row = profiles.run(con, uid, pid, client=stub)
        assert "777" not in str(seen[0]["messages"])
        assert row["result_md"] == "## Who they are\nQA lead at X."
        reply.stop_reason = "max_tokens"                    # cut off: an error, nothing half-written is saved
        with pytest.raises(RuntimeError):
            profiles.run(con, uid, pid, client=stub)
        assert profiles.latest(con, pid)["id"] == row["id"]
    finally:
        con.execute("UPDATE messages SET body_text=? WHERE id=?", (old, mid))


def test_link_of_someone_else_is_not_taken_and_old_ones_are_dropped(client):
    _, main = client
    con, uid = main.S.con, main.S.user_id
    pid = con.execute("SELECT person_id FROM messages WHERE direction='in' AND person_id IS NOT NULL LIMIT 1").fetchone()[0]
    mid, old = con.execute("SELECT id, body_text FROM messages WHERE person_id=? AND direction='in' LIMIT 1", (pid,)).fetchone()
    con.execute("UPDATE messages SET body_text='see https://www.linkedin.com/in/zzqqxx' WHERE id=?", (mid,))
    con.execute("UPDATE people SET linkedin_url='https://www.linkedin.com/in/zzqqxx', linkedin_src='mail' WHERE id=?", (pid,))
    try:
        assert profiles.find_linkedin(con, uid, pid) == 0
        get = lambda: tuple(con.execute("SELECT linkedin_url, linkedin_src FROM people WHERE id=?", (pid,)).fetchone())
        assert get() == (None, None)
        con.execute("UPDATE people SET linkedin_url='https://www.linkedin.com/in/zzqqxx', linkedin_src='user' WHERE id=?", (pid,))
        profiles.find_linkedin(con, uid)
        assert get() == ("https://www.linkedin.com/in/zzqqxx", "user")      # typed by hand: kept
    finally:
        con.execute("UPDATE messages SET body_text=? WHERE id=?", (old, mid))


def test_merge_keeps_the_profile_and_cost_is_measured(client):
    c, main = client
    con, uid = main.S.con, main.S.user_id
    a = con.execute("INSERT INTO people(user_id,key,name) VALUES (?,'dup@x.test','Dup')", (uid,)).lastrowid
    b = con.execute("INSERT INTO people(user_id,key,name) VALUES (?,'main@x.test','Main')", (uid,)).lastrowid
    con.execute("INSERT INTO person_profiles(person_id,result_md) VALUES (?,'kept')", (a,))
    assert c.post(f"/api/people/{a}/merge", json={"into": b}).json()["profile"]["result_md"] == "kept"
    n = con.execute("SELECT COUNT(*) FROM person_profiles").fetchone()[0]
    usd = con.execute("SELECT SUM(cost_usd) FROM ai_usage WHERE source='profile'").fetchone()[0]
    assert c.get("/api/profiles/candidates").json()["avg_usd"] == pytest.approx(usd / n)


def test_candidates(client):
    c, main = client
    con, uid = main.S.con, main.S.user_id
    p = _external(client)
    con.execute("UPDATE people SET importance='vip' WHERE id=?", (p["id"],))
    r = c.get("/api/profiles/candidates?scope=vip").json()
    hit = next(x for x in r["people"] if x["id"] == p["id"])
    assert hit["fresh"] is True                      # profiled in the test above: skipped
    assert all(not x["email"].endswith("@" + d) for x in r["people"] for d in main.S.internal_domains)
    assert c.get("/api/profiles/candidates?scope=bogus").status_code == 400
