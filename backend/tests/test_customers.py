"""Customer tags on every conversation + the customer summary (R168, D86)."""
import base64
import copy
import time
from types import SimpleNamespace

from app import crm, customers
from app.sync import _Resolver, store_thread

NOW = int(time.time() * 1000)


def raw(mid, tid, body, ms, sender, subject, cc="", bulk=False):
    h = [{"name": "From", "value": sender}, {"name": "To", "value": "zohar@orcanos.test"},
         {"name": "Subject", "value": subject}, {"name": "Message-ID", "value": f"<{mid}@x>"}]
    if cc:
        h.append({"name": "Cc", "value": cc})
    if bulk:
        h += [{"name": "List-Unsubscribe", "value": "<mailto:u@x.test>"}, {"name": "Precedence", "value": "bulk"}]
    return {"id": mid, "threadId": tid, "internalDate": str(ms), "labelIds": ["INBOX"], "snippet": body[:50],
            "payload": {"mimeType": "text/plain", "body": {"data": base64.urlsafe_b64encode(body.encode()).decode()}, "headers": h}}


def put(env, tid, *msgs, kept=False):
    for m in msgs:
        env.gm.messages[m["id"]] = copy.deepcopy(m)
    r = store_thread(env.con, env.mid, _Resolver(env.con, env.uid, env.me), env.gm.get_thread(tid))
    if kept:                       # bulk mail kept by a sender rule (live: the sign-up notices)
        env.con.execute("UPDATE threads SET excluded=NULL WHERE gmail_thread_id=?", (tid,))
    else:
        assert r is None


def org_of(env, domain):
    return env.con.execute("SELECT o.id FROM organizations o JOIN org_domains d ON d.org_id=o.id WHERE d.domain=?", (domain,)).fetchone()[0]


def make_customer(env, domain, name=None):
    oid = org_of(env, domain)
    env.con.execute("UPDATE organizations SET kind='customer', name=COALESCE(?, name) WHERE id=?", (name, oid))
    crm.bump(env.con, env.uid)
    return oid


def setup(env):
    put(env, "c1", raw("c1a", "c1", "Can you send the renewal quote?", NOW - 86_400_000, "Ann <ann@brainco.test>", "Renewal 2027"))
    put(env, "c2", raw("c2a", "c2", "Meeting notes attached.", NOW - 3_600_000, "Raj <raj@reseller.test>", "QBR - Brain Co Diagnostics"))
    put(env, "c3", raw("c3a", "c3", "Looping in the customer.", NOW - 7_200_000, "Raj <raj@reseller.test>", "Training plan",
                       cc="Ann <ann@brainco.test>"))
    put(env, "c4", raw("c4a", "c4", "3 people signed up including Brain Co Diagnostics. Unsubscribe here.", NOW - 5_000,
                       "team@notify.test", "Brain Co Diagnostics signed up", bulk=True), kept=True)
    return make_customer(env, "brainco.test", "Brain Co Diagnostics Ltd.")


def test_conversations_are_tagged_by_company_address_and_name(env):
    oid = setup(env)
    m = customers.thread_map(env.con, env.uid, env.mid)
    tag = [{"id": oid, "name": "Brain Co Diagnostics", "kind": "customer"}]
    assert m["c1"] == tag          # its company
    assert m["c2"] == tag          # the name in the subject (sent by a partner)
    assert m["c3"] == tag          # the customer in Cc
    assert "c4" not in m           # bulk mail: never by a name in the subject
    assert customers.threads_of(env.con, env.uid, env.mid, oid)[0] == env.con.execute(
        "SELECT id FROM threads WHERE gmail_thread_id='c2'").fetchone()[0]    # newest first


def test_short_names_match_by_address_only(env):
    put(env, "r1", raw("r1a", "r1", "Hi", NOW - 1000, "Bo <bo@ramp.test>", "Invoice"))
    put(env, "r2", raw("r2a", "r2", "Hi", NOW - 1000, "Al <al@other.test>", "Ramp up the plan"))
    oid = make_customer(env, "ramp.test", "Ramp")
    m = customers.thread_map(env.con, env.uid, env.mid)
    assert m["r1"][0]["id"] == oid and "r2" not in m


def test_clean_name_and_stem():
    assert customers.clean_name("GE HealthCare Technologies Inc") == "GE HealthCare"
    assert customers.clean_name("DeRoyal� Industries, Inc.") == "DeRoyal"
    assert customers.stem("mail.zeenorobotics.com") == "zeenorobotics" and customers.stem("shamir.co.il") == "shamir"


class Fake:
    def __init__(self):
        self.prompts = []
        self.beta = SimpleNamespace(messages=SimpleNamespace(parse=self.parse))

    def parse(self, **kw):
        assert "tools" not in kw
        self.prompts.append(kw["messages"][0]["content"])
        out = customers.CustomerBrief(status=f"Status {len(self.prompts)}", for_me="", open_items=[], recent=[], facts=[], people=[])
        return SimpleNamespace(stop_reason="end_turn", parsed_output=out, model="claude-sonnet-5-5",
                               usage=SimpleNamespace(input_tokens=100, output_tokens=10))


def test_summary_waits_then_only_changed_conversations_are_sent(env, monkeypatch):
    monkeypatch.setattr("app.ai_usage.auto_ok", lambda *a, **k: True)
    oid = setup(env)
    fake = Fake()
    up = lambda **k: customers.update(env.con, env.uid, env.mid, oid, client=fake, **k)  # noqa: E731
    v = up()                                    # a Review card: no saved summary, nothing written by itself
    assert v["brief"] is None and v["can_ask"] and v["conversations"] == 3 and fake.prompts == []
    assert "Ann" in v["names"] and not any("@" in n for n in v["names"])   # R176: names highlighted in the summary
    v = up(first=True)                          # the customer's page writes the first one
    assert v["brief"]["status"] == "Status 1" and v["new"] == 0
    p = fake.prompts[0]
    assert "renewal quote" in p and "Training plan" in p and "<previous_summary>" not in p and "signed up" not in p
    assert up()["brief"]["status"] == "Status 1" and len(fake.prompts) == 1     # nothing changed: no call
    put(env, "c1", raw("c1b", "c1", "Quote approved, PO next week.", NOW - 1000, "Ann <ann@brainco.test>", "Re: Renewal 2027"))
    v = up()                                    # a saved summary is brought up to date by itself
    p = fake.prompts[1]
    assert "Quote approved" in p and "Training plan" not in p and "<previous_summary>" in p and "Status 1" in p
    assert v["brief"]["status"] == "Status 2"
    assert [r[0] for r in env.con.execute("SELECT source FROM ai_usage ORDER BY id")] == ["customer_brief"] * 2


def test_limit_reached_waits_for_a_click(env, monkeypatch):
    monkeypatch.setattr("app.ai_usage.auto_ok", lambda *a, **k: False)
    oid = setup(env)
    fake = Fake()
    v = customers.update(env.con, env.uid, env.mid, oid, client=fake, first=True)
    assert v["limit"] and v["brief"] is None and fake.prompts == []
    v = customers.update(env.con, env.uid, env.mid, oid, client=fake, click=True)
    assert v["brief"]["status"] == "Status 1"


def test_api_routes(env):
    from app import main  # noqa: F401  — routes exist
    paths = {r.path for r in main.app.routes}
    assert {"/api/thread-customers", "/api/orgs/{oid}/brief"} <= paths
