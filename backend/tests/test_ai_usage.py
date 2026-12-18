"""Claude usage and cost (D49): one row per call, cost frozen at write time, read-outs for the tile and Usage screen."""
import datetime as dt
import os
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app import ai_usage, review, summaries

TODAY = dt.date.today()


def resp(model="claude-opus-5-5", i=1_000_000, o=100_000, cr=0, cw=0, web=0):
    u = SimpleNamespace(input_tokens=i, output_tokens=o, cache_read_input_tokens=cr, cache_creation_input_tokens=cw,
                        server_tool_use=SimpleNamespace(web_search_requests=web))
    return SimpleNamespace(model=model, usage=u)


def test_cost_formula_per_model():
    # Opus 5.5: $4 in, $20 out, $0.20 cache read, cache write 1.25 x input, web $10 / 1000
    assert ai_usage.cost_usd("claude-opus-5-5", ai_usage.extract(resp())) == 4.0 + 2.0
    u = ai_usage.extract(resp(i=0, o=0, cr=1_000_000, cw=1_000_000, web=3))
    assert round(ai_usage.cost_usd("claude-opus-5-5", u), 4) == round(0.20 + 5.0 + 0.03, 4)
    assert ai_usage.price_for("claude-sonnet-9") == ai_usage.PRICES["claude-sonnet-5"]      # family match
    assert ai_usage.price_for("mystery") == ai_usage.PRICES["claude-fable-5-2"]             # never under-count


def test_record_never_raises_and_skips_stubs(env):
    ai_usage.record(env.con, env.uid, "draft", SimpleNamespace(model="x"))   # stub without usage: nothing recorded
    ai_usage.record(None, env.uid, "draft", resp())                          # broken connection: swallowed
    assert env.con.execute("SELECT COUNT(*) FROM ai_usage").fetchone()[0] == 0


def test_tile_summary_and_credit(env):
    ai_usage.record(env.con, env.uid, "draft", resp(), "Re: renewal")
    ai_usage.record(env.con, env.uid, "summaries", resp(i=100_000, o=10_000), "8 conversations")
    t = ai_usage.tile(env.con, env.uid, TODAY)
    assert t["total"]["calls"] == 2 and t["total"]["cost"] == round(6.0 + 0.6, 4) and t["credit"] is None
    s = ai_usage.summary(env.con, env.uid, TODAY, days=7)
    assert [x["key"] for x in s["by_source"]] == ["draft", "summaries"]                     # most expensive first
    assert s["by_source"][0]["label"] == "Reply drafts" and len(s["by_day"]) == 7
    assert s["by_day"][-1]["by_source"]["draft"] == 6.0
    assert {p["key"]: p["cost"] for p in s["parts"]}["Output"] == 2.2
    only = ai_usage.summary(env.con, env.uid, TODAY, days=None, source="summaries")
    assert [c["source"] for c in only["calls"]] == ["summaries"] and only["calls"][0]["detail"] == "8 conversations"
    c = ai_usage.set_credit(env.con, env.uid, 50)
    assert c["amount"] == 50 and c["spent"] == 0                                             # counts from now
    ai_usage.record(env.con, env.uid, "wizard", resp(i=0, o=50_000))
    assert ai_usage.credit(env.con, env.uid)["left"] == 49.0
    assert ai_usage.set_credit(env.con, env.uid, None) is None and ai_usage.credit(env.con, env.uid) is None


def test_days_are_local_days(env):
    """An evening call belongs to that day, even when UTC is already on the next one (D60)."""
    for hour in (0, 23):
        ai_usage.record(env.con, env.uid, "draft", resp())
        at = dt.datetime.combine(TODAY, dt.time(hour, 30)).astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        env.con.execute("UPDATE ai_usage SET at=? WHERE id=(SELECT MAX(id) FROM ai_usage)", (at,))
    s = ai_usage.summary(env.con, env.uid, TODAY, days=7)
    assert [d["calls"] for d in s["by_day"]] == [0, 0, 0, 0, 0, 0, 2]
    assert s["today"]["calls"] == s["period"]["calls"] == 2
    assert ai_usage.tile(env.con, env.uid, TODAY + dt.timedelta(days=1))["today"]["calls"] == 0
    one = ai_usage.summary(env.con, env.uid, TODAY, days=1)                                  # the Today range
    assert len(one["by_day"]) == 1 and one["period"]["calls"] == 2 and len(one["calls"]) == 2
    assert ai_usage.summary(env.con, env.uid, TODAY + dt.timedelta(days=1), days=1)["period"]["calls"] == 0


class FakeClient:
    def __init__(self):
        self.beta = SimpleNamespace(messages=SimpleNamespace(parse=self.parse))

    def parse(self, **kw):
        ids = [int(x.split('"')[0]) for x in kw["messages"][0]["content"].split('thread_id="')[1:]]
        items = [summaries.Item(id=i, topic=f"T{i}", gist="G.") for i in ids]
        r = resp(i=20_000, o=2_000)
        return SimpleNamespace(stop_reason="end_turn", parsed_output=summaries.Batch(items=items), model=r.model, usage=r.usage)


def test_feature_call_is_recorded_for_the_mailbox_owner(env):
    r = review.run_review(env.con, env.uid, env.mid, 0, 2 ** 62, "backlog", env.me)
    summaries.summarize(env.con, [i["thread_id"] for i in r["items"]], client=FakeClient())
    rows = env.con.execute("SELECT user_id, source, model, cost_usd FROM ai_usage").fetchall()
    assert rows and all(x["user_id"] == env.uid and x["source"] == "summaries" and x["cost_usd"] > 0 for x in rows)


@pytest.fixture(scope="module")
def client():
    os.environ["GMAIL_MODE"] = "fake"
    from app import main
    with TestClient(main.app) as c:
        yield c


def test_usage_api(client):
    t = client.get("/api/usage/tile").json()
    assert "total" in t and "credit" in t
    s = client.get("/api/usage?days=30").json()
    assert len(s["by_day"]) == 30 and "Reply drafts" in s["sources"].values()
    assert client.post("/api/usage/credit", json={"amount": "abc"}).status_code == 400
    assert t["daily_limit"] == 1.0                                            # D85 default
    assert client.post("/api/usage/daily-limit", json={"amount": 0.5}).json()["daily_limit"] == 0.5
    assert client.get("/api/usage?days=1").json()["daily_limit"] == 0.5
    assert client.post("/api/usage/daily-limit", json={"amount": -1}).status_code == 400
    assert client.post("/api/usage/daily-limit", json={"amount": None}).json()["daily_limit"] == 1.0
    assert client.post("/api/usage/credit", json={"amount": 25}).json()["credit"]["amount"] == 25
    assert client.post("/api/usage/credit", json={"amount": None}).json()["credit"] is None
