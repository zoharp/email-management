"""Deal tab of a prospect: structure, terms and terms history from the deal lines of its mail (R207, D100)."""
from types import SimpleNamespace

from app import crm, deals
from test_customers import NOW, org_of, put, raw


class Fake:
    def __init__(self):
        self.prompts = []

    @property
    def beta(self):
        return SimpleNamespace(messages=self)

    def parse(self, **kw):
        assert "tools" not in kw
        self.prompts.append(kw["messages"][0]["content"])
        out = deals.DealBrief(stage=f"Stage {len(self.prompts)}", structure=["QMS, 10 users"], terms=["$24,000 / year"],
                              history=["Mar 4, 2026: Zohar - quote $24,000"], open_points=[], next_step="")
        return SimpleNamespace(stop_reason="end_turn", parsed_output=out, model="claude-sonnet-5-5",
                               usage=SimpleNamespace(input_tokens=100, output_tokens=10))


def setup(env):
    put(env, "d1", raw("d1a", "d1", "Hi Zohar,\nThanks for the demo.\nCould you send pricing for 10 users?\n\nOn Mon, Bob wrote:\n> old quote $1",
                       NOW - 5 * 86_400_000, "Dana <dana@vesco.test>", "Orcanos proposal"))
    put(env, "d2", raw("d2a", "d2", "See you at the conference booth.", NOW - 3 * 86_400_000, "Dana <dana@vesco.test>", "MedTech week"))
    put(env, "d3", raw("d3a", "d3", "Looping in the prospect.\nThey asked for a 15% discount on the annual licence.", NOW - 86_400_000,
                       "Raj <raj@reseller.test>", "Vesco deal", cc="Dana <dana@vesco.test>"))
    oid = org_of(env, "vesco.test")
    env.con.execute("UPDATE organizations SET kind='prospect' WHERE id=?", (oid,))
    crm.bump(env.con, env.uid)
    return oid


def test_deal_lines_keep_terms_and_cut_quoted_history():
    ls = deals.deal_lines("Hi Zohar,\nThanks for the demo.\nCould you send pricing for 10 users?\n\nOn Mon, Bob wrote:\n> old quote $1")
    assert ls == ["Thanks for the demo.", "Could you send pricing for 10 users?"]
    assert deals.deal_lines("See you at the booth.") == []


def test_deal_written_from_deal_lines_then_only_changes(env, monkeypatch):
    monkeypatch.setattr("app.ai_usage.auto_ok", lambda *a, **k: True)
    oid = setup(env)
    fake = Fake()
    up = lambda **k: deals.update(env.con, env.uid, env.mid, oid, client=fake, **k)  # noqa: E731
    v = up()                                     # not the Deal tab: nothing written by itself
    assert v["deal"] is None and v["is_deal"] and v["conversations"] == 3 and fake.prompts == []
    v = up(first=True)                           # the Deal tab writes the first one
    assert v["deal"]["stage"] == "Stage 1" and v["new"] == 0
    p = fake.prompts[0]
    assert "pricing for 10 users" in p and "15% discount" in p          # own + a partner's conversation with them copied
    assert "conference booth" not in p and "MedTech week" in p          # no deal lines: subject only
    assert "old quote" not in p and "<previous_deal>" not in p
    assert p.index("Orcanos proposal") < p.index("Vesco deal")          # oldest first
    assert up()["deal"]["stage"] == "Stage 1" and len(fake.prompts) == 1
    put(env, "d1", raw("d1b", "d1", "Agreed: $24,000 per year, net 30.", NOW - 1000, "Dana <dana@vesco.test>", "Re: Orcanos proposal"))
    v = up()                                     # a saved deal is brought up to date by itself
    p = fake.prompts[1]
    assert "$24,000 per year" in p and "15% discount" not in p and "<previous_deal>" in p and "Stage 1" in p
    assert v["deal"]["stage"] == "Stage 2"
    assert [r[0] for r in env.con.execute("SELECT source FROM ai_usage ORDER BY id")] == ["deal_brief"] * 2
    assert {"id": oid, "name": v["name"], "has_deal": True, "new": 0, "conversations": 3} in deals.prospects(env.con, env.uid, env.mid)


def test_limit_reached_waits_for_a_click(env, monkeypatch):
    monkeypatch.setattr("app.ai_usage.auto_ok", lambda *a, **k: False)
    oid = setup(env)
    fake = Fake()
    v = deals.update(env.con, env.uid, env.mid, oid, client=fake, first=True)
    assert v["limit"] and v["deal"] is None and fake.prompts == []
    assert deals.update(env.con, env.uid, env.mid, oid, client=fake, click=True)["deal"]["stage"] == "Stage 1"


def test_api_routes(env):
    from app import main  # noqa: F401
    paths = {r.path for r in main.app.routes}
    assert {"/api/orgs/{oid}/deal", "/api/deals"} <= paths
