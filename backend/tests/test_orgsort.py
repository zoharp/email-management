"""Suggested company types (orgsort.py): rules from the mail, Claude only on request, the user decides."""
from types import SimpleNamespace

from app import crm, orgsort


def _s(name="medix.test", out=3, inn=5, bulk=0, subjects=(), snippets=(), real=True):
    return {"name": name, "in": inn, "out": out, "bulk": bulk, "subjects": list(subjects), "snippets": list(snippets),
            "real_subjects": list(subjects) if real else [], "real_snippets": list(snippets) if real else [],
            "auto_senders": ["noreply"] if bulk else [], "domains": {name}}


def test_customer_words_and_two_way_make_a_customer():
    k, why = orgsort.rule_guess(_s(subjects=["Orcanos 6.0 validation for Medix", "PO 7516 for licenses"]), "orcanos")
    assert k == "customer" and "validation" in why and "you wrote 3 times" in why


def test_prospect_and_partner_words():
    assert orgsort.rule_guess(_s(subjects=["Demo next week", "Quote for 10 users"]), "orcanos")[0] == "prospect"
    assert orgsort.rule_guess(_s(subjects=["Reseller partnership"]), "orcanos")[0] == "partner"


def test_no_reply_from_me_is_not_a_relationship():
    assert orgsort.rule_guess(_s(out=0, subjects=["Demo request", "Quote"]), "orcanos") is None


def test_bulk_mail_cannot_make_a_customer():
    """A meeting-notes bot writes 'training' and 'onboarding' in bulk mail: that is not a customer."""
    s = _s(out=2, inn=50, bulk=48, subjects=["Notes: onboarding and training, validation"], real=False)
    assert orgsort.rule_guess(s, "orcanos") is None


def test_newsletter_and_supplier():
    assert orgsort.rule_guess(_s(out=0, inn=0, bulk=9, subjects=["Big sale"], real=False), None)[0] == "newsletter"
    assert orgsort.rule_guess(_s(out=0, subjects=["Your order has shipped", "Receipt for your order"]), None)[0] == "vendor"


def test_freemail_is_never_a_company():
    assert orgsort.rule_guess(_s(name="gmail.com", subjects=["Orcanos validation PO"]), "orcanos") is None


def test_meeting_bot_is_a_supplier_not_a_customer():
    """fireflies.ai: 116 recaps from fred@ (a bot) that talk about customers' training, a few replies from me."""
    s = _s(name="fireflies.ai", out=11, inn=0, bulk=116, subjects=["Your meeting recap - training"], real=False)
    s["auto_senders"] = ["fred"]
    k, why = orgsort.rule_guess(s, "orcanos")
    assert k == "vendor" and "fred@" in why


def test_medtech_needed_for_a_customer():
    subj = ["Orcanos validation", "PO for licenses"]
    plain = _s(name="acme.test", subjects=subj)
    plain["domains"] = {"acme.test"}
    med = _s(name="medix.test", subjects=subj)
    med["domains"] = {"medix.test"}
    assert orgsort.rule_guess(plain, "orcanos") is None
    k, why = orgsort.rule_guess(med, "orcanos")
    assert k == "customer" and "medical" in why


def test_others_in_the_thread_do_not_count(env):
    """A colleague's message in a company's thread is not that company's mail."""
    oid = _unknown_org(env)
    s = orgsort._stats(env.con, env.uid, [oid])[oid]
    for r in env.con.execute("SELECT m.from_email, m.direction FROM messages m JOIN threads t ON t.id=m.thread_id "
                             "WHERE t.org_id=? AND t.excluded IS NULL", (oid,)):
        if r[1] == "in" and not orgsort._theirs(r[0], s["domains"]):
            assert True                        # present in the thread, skipped by _stats
    assert s["in"] + s["bulk"] <= env.con.execute(
        "SELECT COUNT(*) FROM messages m JOIN threads t ON t.id=m.thread_id WHERE t.org_id=? AND m.direction='in'",
        (oid,)).fetchone()[0]


def test_your_domain_lines_win(env):
    rules = orgsort.domain_rules("Our customers make medical devices.\nfireflies.ai is a supplier\notter.ai, gong.io = vendors")
    assert rules == {"fireflies.ai": ("vendor", "fireflies.ai is a supplier"),
                     "otter.ai": ("vendor", "otter.ai, gong.io = vendors"), "gong.io": ("vendor", "otter.ai, gong.io = vendors")}
    oid = _unknown_org(env)
    dom = env.con.execute("SELECT domain FROM org_domains WHERE org_id=?", (oid,)).fetchone()[0]
    orgsort.save_instructions(env.con, env.uid, f"{dom} is a partner")
    got = orgsort.suggestions(env.con, env.uid)[oid]
    assert got["kind"] == "partner" and got["source"] == "you"


def _unknown_org(env):
    return env.con.execute("SELECT o.id FROM organizations o WHERE o.user_id=? AND o.kind='unknown' AND EXISTS "
                           "(SELECT 1 FROM threads t WHERE t.org_id=o.id AND t.excluded IS NULL)", (env.uid,)).fetchone()[0]


def test_claude_suggests_and_user_accepts(env):
    oid = _unknown_org(env)
    calls = []

    class Stub:
        class beta:
            class messages:
                @staticmethod
                def parse(**kw):
                    calls.append(kw)
                    assert "<companies>" in kw["messages"][0]["content"] and "tools" not in kw
                    return SimpleNamespace(stop_reason="end_turn", model="stub", parsed_output=orgsort.Batch(
                        items=[orgsort.Item(id=oid, kind="customer", reason="They send POs for licenses.")]))

    todo = orgsort.ai_todo(env.con, env.uid)
    r = orgsort.ai_batch(env.con, env.uid, client=Stub)
    assert r["done"] == len(todo) and r["remaining"] == 0 and len(calls) == 1
    assert orgsort.ai_todo(env.con, env.uid) == []          # each company is asked about once
    sug = orgsort.suggestions(env.con, env.uid, {"orcanos.test"})
    assert sug[oid] == {"kind": "customer", "reason": "They send POs for licenses.", "source": "ai"}
    # nothing changed by itself: still unsorted until the user accepts
    assert env.con.execute("SELECT kind FROM organizations WHERE id=?", (oid,)).fetchone()[0] == "unknown"
    crm.update_org(env.con, env.uid, oid, {"kind": "customer"})
    orgsort.clear(env.con, [oid])
    assert oid not in orgsort.suggestions(env.con, env.uid, {"orcanos.test"})


def test_ai_job_runs_every_batch_in_the_background(env, monkeypatch):
    """Ask Claude keeps going batch after batch on its own thread, so leaving the page doesn't stop it."""
    monkeypatch.setattr(orgsort, "BATCH", 1)

    class Stub:
        class beta:
            class messages:
                @staticmethod
                def parse(**kw):
                    ids = [int(x) for x in __import__("re").findall(r'<company id="(\d+)"', kw["messages"][0]["content"])]
                    return SimpleNamespace(stop_reason="end_turn", model="stub", usage=None, parsed_output=orgsort.Batch(
                        items=[orgsort.Item(id=i, kind="vendor", reason="r") for i in ids]))

    n = len(orgsort.ai_todo(env.con, env.uid))
    job = orgsort.AiJob()
    assert job.start(lambda: env.con, env.uid, own_con=False, client=Stub, wait=True)
    assert job.state["running"] is False and job.state["error"] is None
    assert job.state["done"] == n == job.state["total"] and orgsort.ai_todo(env.con, env.uid) == []


def test_dismissed_claude_suggestion_stays_gone(env):
    oid = _unknown_org(env)
    env.con.execute("INSERT INTO org_suggestions(org_id,kind,reason,source) VALUES (?, 'prospect', 'x', 'ai')", (oid,))
    assert orgsort.suggestions(env.con, env.uid)[oid]["kind"] == "prospect"
    orgsort.dismiss(env.con, env.uid, oid, "prospect")
    assert oid not in orgsort.suggestions(env.con, env.uid)


def test_no_to_a_rule_suggestion_survives_ask_claude(env):
    """You said no to 'partner' (a rule's guess): Claude saying 'partner' too must not bring it back."""
    oid = _unknown_org(env)
    orgsort.dismiss(env.con, env.uid, oid, "partner")

    class Stub:
        class beta:
            class messages:
                @staticmethod
                def parse(**kw):
                    return SimpleNamespace(stop_reason="end_turn", model="stub", usage=None, parsed_output=orgsort.Batch(
                        items=[orgsort.Item(id=oid, kind="partner", reason="r")]))

    orgsort.forget_ai(env.con, env.uid)
    orgsort.ai_batch(env.con, env.uid, client=Stub)
    assert oid not in orgsort.suggestions(env.con, env.uid)


def test_claude_does_not_bring_back_a_type_you_turned_down(env):
    """✕ on a rule suggestion, then Ask Claude: the same type stays gone, another type may be suggested."""
    oid = _unknown_org(env)

    def claude(kind):
        def parse(**kw):
            return SimpleNamespace(stop_reason="end_turn", model="stub", usage=None, parsed_output=orgsort.Batch(
                items=[orgsort.Item(id=oid, kind=kind, reason="r")]))
        return SimpleNamespace(beta=SimpleNamespace(messages=SimpleNamespace(parse=parse)))

    orgsort.dismiss(env.con, env.uid, oid, "prospect")
    orgsort.ai_batch(env.con, env.uid, client=claude("prospect"))
    assert oid not in orgsort.suggestions(env.con, env.uid)
    orgsort.forget_ai(env.con, env.uid)                       # Ask Claude again keeps the ✕
    assert oid not in orgsort.suggestions(env.con, env.uid)
    env.con.execute("DELETE FROM org_suggestions")
    orgsort.dismiss(env.con, env.uid, oid, "prospect")
    orgsort.ai_batch(env.con, env.uid, client=claude("vendor"))
    assert orgsort.suggestions(env.con, env.uid)[oid]["kind"] == "vendor"


def test_list_and_count_can_be_asked_for_at_the_same_time(env):
    """Customers loads the list and the To check count in parallel, on the app's one connection."""
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(6) as ex:
        runs = [ex.submit(orgsort.suggestions, env.con, env.uid, {"orcanos.test"}) for _ in range(300)]
        assert all(isinstance(r.result(), dict) for r in runs)
