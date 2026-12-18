"""Links found in mail (R213): conversation, company and person links, plain (no Claude)."""
from app import links
from test_customers import NOW, org_of, put, raw

DAY = 86_400_000


def test_find_cleans_unwraps_and_skips_noise():
    text = ("See the portal <https://portal.vesco.test/login>. Docs: https://docs.vesco.test/a(b).\n"
            "Again https://portal.vesco.test/login/ and "
            "https://eur01.safelinks.protection.outlook.com/?url=https%3A%2F%2Fshare.vesco.test%2Ff%3Fid%3D1&data=x\n"
            "https://news.vesco.test/unsubscribe?u=1 https://cdn.vesco.test/logo.png https://x")
    got = links.find(text)
    assert [x["url"] for x in got] == ["https://portal.vesco.test/login", "https://docs.vesco.test/a(b)",
                                       "https://share.vesco.test/f?id=1"]
    assert got[0]["label"] == "See the portal"
    assert links.host("https://www.vesco.test/x") == "vesco.test"
    assert links.unwrap("https://secure-web.cisco.com/1abc/https%3A%2F%2Fshare.vesco.test%2Fd") == "https://share.vesco.test/d"


def test_signature_links_are_footer(env):
    sig = "\n--\nDana | https://www.vesco.test | https://facebook.com/vesco"
    put(env, "L9", *[raw(f"L9{i}", "L9", f"Note {i}: https://docs.vesco.test/n{i}{sig}", NOW - (5 - i) * DAY,
                         "Dana <dana@vesco.test>", "Notes") for i in range(3)])
    v = {x["url"]: x["footer"] for x in links.for_thread(env.con, env.mid, "L9")["links"]}
    assert v == {"https://docs.vesco.test/n0": False, "https://docs.vesco.test/n1": False, "https://docs.vesco.test/n2": False,
                 "https://www.vesco.test": True, "https://facebook.com/vesco": True}


def test_thread_links_credit_the_writer_and_keep_quoted_ones(env):
    put(env, "L1",
        raw("L1a", "L1", "Hi, the spec is at https://docs.vesco.test/spec", NOW - 3 * DAY, "Dana <dana@vesco.test>", "Spec"),
        raw("L1b", "L1", "Thanks, the test plan: https://docs.vesco.test/plan\n\nOn Mon, Dana wrote:\n> the spec is at "
            "https://docs.vesco.test/spec\n> older link https://old.vesco.test/x", NOW - DAY, "Raj <raj@vesco.test>", "Re: Spec"))
    v = links.for_thread(env.con, env.mid, "L1")
    ls = {x["url"]: x for x in v["links"]}
    assert [x["url"] for x in v["links"]] == ["https://docs.vesco.test/spec", "https://docs.vesco.test/plan",
                                              "https://old.vesco.test/x"]
    assert ls["https://docs.vesco.test/spec"]["who"] == "Dana" and ls["https://docs.vesco.test/spec"]["count"] == 1
    assert ls["https://old.vesco.test/x"]["quoted"] and ls["https://old.vesco.test/x"]["who"] is None
    assert links.for_thread(env.con, env.mid, "nope") is None


def test_org_and_person_links_last_30_days_or_all_time(env):
    put(env, "L2", raw("L2a", "L2", "Dashboard: https://app.vesco.test/dash", NOW - 2 * DAY, "Dana <dana@vesco.test>", "Dash"))
    put(env, "L3", raw("L3a", "L3", "Old contract https://legal.vesco.test/c", NOW - 90 * DAY, "Dana <dana@vesco.test>", "Contract"))
    put(env, "L4", raw("L4a", "L4", "Partner link https://partner.test/p", NOW - DAY, "Raj <raj@reseller.test>", "Vesco deal",
                       cc="Dana <dana@vesco.test>"))
    oid = org_of(env, "vesco.test")
    recent = [x["url"] for x in links.for_org(env.con, env.uid, env.mid, oid)["links"]]
    assert recent == ["https://partner.test/p", "https://app.vesco.test/dash"]          # newest first, Cc'd counts
    every = links.for_org(env.con, env.uid, env.mid, oid, days=0)
    assert "https://legal.vesco.test/c" in [x["url"] for x in every["links"]] and every["days"] == 0
    assert every["links"][0]["gmail_thread_id"] == "L4" and every["links"][0]["subject"] == "Vesco deal"
    pid = env.con.execute("SELECT person_id FROM person_emails WHERE email='dana@vesco.test'").fetchone()[0]
    mine = [x["url"] for x in links.for_person(env.con, env.uid, pid)["links"]]
    assert mine == ["https://app.vesco.test/dash"]                                      # only what Dana wrote
    assert len(links.for_person(env.con, env.uid, pid, days=0)["links"]) == 2
    assert links.for_org(env.con, env.uid, env.mid, 999999) is None and links.for_person(env.con, env.uid, 999999) is None




def test_my_own_signature_links_are_left_out(env):
    """User, 2026-12-09: links from my own signature make no sense in the list (Calendly, company site)."""
    sig = "\n\nZohar Peretz\nSchedule 30 min <https://calendly.com/zohar/30min>\nhttps://www.orcanos.test"

    def sent(mid, tid, body, ms):
        m = raw(mid, tid, body, ms, "Zohar <zohar@orcanos.test>", "Re: Plan")
        m["labelIds"] = ["SENT"]
        return m

    for i in range(links.MY_SIG_MIN - 1):
        put(env, f"L5{i}", sent(f"L5{i}a", f"L5{i}", f"Report: https://docs.vesco.test/r{i % 2}" + sig, NOW - (9 - i) * DAY))
    put(env, "L6", raw("L6a", "L6", "Question about the plan", NOW - 2 * DAY, "Dana <dana@vesco.test>", "Plan"),
        sent("L6b", "L6", "Here: https://docs.vesco.test/plan" + sig + "\n\nOn Mon, Dana wrote:\n> Question", NOW - DAY))
    mine = links.my_links(env.con)
    assert "https://calendly.com/zohar/30min" in mine and "https://www.orcanos.test" in mine
    assert not any("docs.vesco.test" in k for k in mine)                              # a link sent twice is not a signature
    assert [x["url"] for x in links.for_thread(env.con, env.mid, "L6")["links"]] == ["https://docs.vesco.test/plan"]
    put(env, "L7", raw("L7a", "L7", "Thanks!\n\nOn Tue, Zohar wrote:\n> see https://www.orcanos.test", NOW, "Dana <dana@vesco.test>", "Re: Plan"))
    assert links.for_thread(env.con, env.mid, "L7")["links"] == []                      # quoted signature too
