"""Automatic VIP: rules the user writes (and the app suggests) mark people VIP; hand marks stay (013)."""
from app import vip
from app.playbook import Rules

from conftest import INTERNAL


def _imp(env, email):
    return env.con.execute("SELECT importance, vip_reason, vip_set FROM people WHERE key=?", (email,)).fetchone()


def _person_at(env, kind):
    return env.con.execute("SELECT p.key FROM people p JOIN organizations o ON o.id=p.org_id WHERE o.kind=? LIMIT 1",
                           (kind,)).fetchone()[0]


def test_customer_rule_makes_customer_contacts_vip(env):
    vip.seed(env.con, env.uid)
    ch = vip.apply(env.con, env.uid, INTERNAL)
    cust, prospect = _person_at(env, "customer"), _person_at(env, "prospect")
    assert ch["added"] > 0
    r = _imp(env, cust)
    assert r["importance"] == "vip" and r["vip_reason"].startswith("Customer company")
    assert _imp(env, prospect)["importance"] == "normal"
    assert cust in Rules(env.con, env.uid).vip_emails          # VIP mail is never junk, ranks first
    vip.seed(env.con, env.uid)                                 # seeded once only: a deleted rule does not come back
    rid = env.con.execute("SELECT id FROM vip_rules WHERE match_type='org_kind'").fetchone()[0]
    vip.delete_rule(env.con, env.uid, rid)
    vip.seed(env.con, env.uid)
    assert not vip.active_rules(env.con, env.uid)


def test_changing_company_type_or_rule_updates_vip(env):
    vip.add_rule(env.con, env.uid, "org_kind", "customer")
    vip.apply(env.con, env.uid, INTERNAL)
    p = _person_at(env, "prospect")
    oid = env.con.execute("SELECT org_id FROM people WHERE key=?", (p,)).fetchone()[0]
    env.con.execute("UPDATE organizations SET kind='customer' WHERE id=?", (oid,))     # the prospect bought
    vip.apply(env.con, env.uid, INTERNAL)
    assert _imp(env, p)["importance"] == "vip"
    rid = env.con.execute("SELECT id FROM vip_rules WHERE match_type='org_kind'").fetchone()[0]
    vip.update_rule(env.con, env.uid, rid, {"enabled": False})                          # rule off: VIP comes off
    assert vip.apply(env.con, env.uid, INTERNAL)["removed"] > 0
    assert _imp(env, p)["importance"] == "normal" and _imp(env, p)["vip_reason"] is None


def test_hand_mark_beats_rules(env):
    vip.add_rule(env.con, env.uid, "org_kind", "customer")
    c = _person_at(env, "customer")
    env.con.execute("UPDATE people SET importance='normal', vip_set='user' WHERE key=?", (c,))
    vip.apply(env.con, env.uid, INTERNAL)
    assert _imp(env, c)["importance"] == "normal"
    st = vip.state(env.con, env.uid, INTERNAL)
    assert any(k["email"] == c and k["would"] for k in st["kept_out"])                 # shown: a rule would mark them


def test_company_domain_role_and_writes_often_rules(env):
    org = env.con.execute("SELECT id FROM organizations WHERE kind='prospect' LIMIT 1").fetchone()[0]
    vip.add_rule(env.con, env.uid, "org", str(org))
    someone = env.con.execute("SELECT key FROM people WHERE org_id=?", (org,)).fetchone()[0]
    other = _person_at(env, "vendor")
    env.con.execute("UPDATE people SET role='Chief Executive, CEO' WHERE key=?", (other,))
    vip.add_rule(env.con, env.uid, "role", "ceo, vp")
    vip.apply(env.con, env.uid, INTERNAL)
    assert _imp(env, someone)["vip_reason"].startswith("Everyone at")
    assert _imp(env, other)["vip_reason"] == "Role says CEO"
    vip.add_rule(env.con, env.uid, "domain", "@" + other.split("@")[1])
    assert vip.preview(env.con, env.uid, "writes_often", "2", INTERNAL)["count"] >= 1
    # internal colleagues are never VIP because you write to them often
    vip.add_rule(env.con, env.uid, "writes_often", "2")
    vip.apply(env.con, env.uid, INTERNAL)
    assert not env.con.execute("SELECT 1 FROM people WHERE key LIKE '%@orcanos.test' AND importance='vip'").fetchone()


def test_bad_rules_are_refused(env):
    import pytest
    for t, v in [("org_kind", "internal"), ("domain", "gmail.com"), ("domain", "not a domain"), ("org", "99999"),
                 ("writes_often", "1"), ("role", " , "), ("nope", "x")]:
        with pytest.raises(vip.RuleError):
            vip.add_rule(env.con, env.uid, t, v)


def test_suggestions_and_dismiss(env):
    s = vip.suggestions(env.con, env.uid, INTERNAL)
    kinds = {(x["match_type"], x["value"]) for x in s}
    assert ("org_kind", "customer") in kinds and all(x["why"] and x["new"] > 0 for x in s)
    vip.dismiss(env.con, env.uid, "org_kind", "customer")
    assert ("org_kind", "customer") not in {(x["match_type"], x["value"]) for x in vip.suggestions(env.con, env.uid, INTERNAL)}
    assert not vip.active_rules(env.con, env.uid)                                       # a no is not a rule
    vip.add_rule(env.con, env.uid, "org_kind", "customer")                              # changed my mind: it is on
    assert vip.active_rules(env.con, env.uid)[0]["value"] == "customer"


def test_understand_plain_words(env):
    name = env.con.execute("SELECT name FROM organizations WHERE kind='prospect' LIMIT 1").fetchone()[0]
    first = name.split()[0]
    got = vip.understand(env.con, env.uid, f"Everyone at {first} and all customers, plus any CEO or VP, "
                                           "anyone @acme.example and people I write to often", INTERNAL)
    kinds = {(g["match_type"], g["value"]) for g in got}
    assert ("org_kind", "customer") in kinds and ("role", "ceo, vp") in kinds
    assert ("domain", "acme.example") in kinds and ("writes_often", "10") in kinds
    assert any(g["match_type"] == "org" for g in got)
    assert ("org_kind", "former") in {(g["match_type"], g["value"]) for g in vip.understand(env.con, env.uid, "former customers", INTERNAL)}
    assert not any(g["match_type"] == "org_kind" and g["value"] == "customer"
                   for g in vip.understand(env.con, env.uid, "former customers", INTERNAL))


def test_rules_pass_applies_vip_first(env):
    from app.sync import apply_rules
    vip.add_rule(env.con, env.uid, "org_kind", "customer")
    apply_rules(env.con, None, env.mid, env.uid, env.me)
    assert _imp(env, _person_at(env, "customer"))["importance"] == "vip"
