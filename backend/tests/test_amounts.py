"""R208: short amounts next to a currency written in full in AI summaries; saved summaries fixed once at start."""
import json

from app import amounts, brief, customers, deals, person_brief, summaries, topics
from app.db import connect


def test_full_amounts():
    f = amounts.full
    assert f("40 Full Author 60K EUR/yr; 30 Limited 19K EUR/yr") == "40 Full Author 60,000 EUR/yr; 30 Limited 19,000 EUR/yr"
    assert f("€1.5M deal, $ 2k fee, EUR 19K") == "€1,500,000 deal, $ 2,000 fee, EUR 19,000"
    assert f("1.25 million USD") == "1,250,000 USD"
    assert f("2.5K EUR") == "2,500 EUR"
    # no currency next to it, or already full: left as it is
    for same in ("30K users", "19,000 EUR", "AE migration 15K one-time", "ISO 13485", "", None):
        assert f(same) == same


def test_rule_in_every_summary_prompt():
    for m in (brief, customers, deals, person_brief, summaries, topics):
        assert amounts.RULE in m.SYSTEM, m.__name__


def test_saved_summaries_fixed_once():
    con = connect(":memory:")
    con.execute("INSERT INTO users(id,email,name) VALUES (1,'me@x.test','Me')")
    con.execute("INSERT INTO organizations(id,user_id,key,name) VALUES (7,1,'ptw','PTW')")
    con.execute("INSERT INTO org_briefs(org_id,brief_json,engine) VALUES (7,?,'x')",
                (json.dumps({"facts": ["API 25K EUR/yr", "30K users"]}),))
    assert amounts.fix_saved(con, 1) == 1
    facts = json.loads(con.execute("SELECT brief_json FROM org_briefs WHERE org_id=7").fetchone()[0])["facts"]
    assert facts == ["API 25,000 EUR/yr", "30K users"]
    con.execute("UPDATE org_briefs SET brief_json=? WHERE org_id=7", (json.dumps({"facts": ["9K EUR"]}),))
    assert amounts.fix_saved(con, 1) == 0                   # runs once only
