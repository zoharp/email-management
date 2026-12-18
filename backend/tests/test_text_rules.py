"""R199 / D95: a sender rule can match words in the email text, optionally only from one sender. Made for SMS adverts
forwarded to email: every SMS comes from the same address, so only the words tell an advert from a real SMS."""
import os

import pytest
from fastapi.testclient import TestClient

from app import playbook
from app.playbook import Rules
from app.sync import apply_rules

SMS = "no-reply@smsbymail.test"
AD = {"from_email": SMS, "subject": "SMS from NoBibi to +972500000000",
      "body_text": "בעד מי תצביע השבוע? להסרה השב הסר 0500000000"}
REAL = {"from_email": SMS, "subject": "SMS from Bank to +972500000000", "body_text": "Your code is 123456"}


def _rule(env, mt, pat, tr, sender=""):
    env.con.execute("INSERT OR REPLACE INTO sender_rules(user_id,match_type,pattern,treatment,sender) VALUES (?,?,?,?,?)",
                    (env.uid, mt, pat, tr, sender))


def test_text_rule_from_one_sender_catches_the_advert_only(raw_env):
    _rule(raw_env, "text", "להסרה", "trash", "smsbymail.test")
    r = Rules(raw_env.con, raw_env.uid)
    assert r.treatment(AD) == "trash"
    assert r.treatment(REAL) is None
    assert r.treatment({**AD, "from_email": "someone@other.test"}) is None      # same words, other sender


def test_text_rule_reads_the_preview_when_the_text_was_not_saved(raw_env):
    _rule(raw_env, "text", "להסרה", "trash", SMS)                               # a whole address works too
    r = Rules(raw_env.con, raw_env.uid)
    assert r.treatment({"from_email": SMS, "subject": "SMS", "body_text": None, "snippet": "להסרה השב הסר"}) == "trash"


def test_text_rule_with_a_sender_beats_the_senders_keep_rule(raw_env):
    _rule(raw_env, "domain", "smsbymail.test", "keep")
    _rule(raw_env, "text", "להסרה", "trash", "smsbymail.test")
    r = Rules(raw_env.con, raw_env.uid)
    assert r.treatment(AD) == "trash" and r.treatment(REAL) == "keep"


def test_text_rule_for_anyone_comes_last(raw_env):
    _rule(raw_env, "text", "unsubscribe", "junk")
    _rule(raw_env, "domain", "smsbymail.test", "keep")
    r = Rules(raw_env.con, raw_env.uid)
    assert r.treatment({**REAL, "body_text": "unsubscribe here"}) == "keep"
    assert r.treatment({"from_email": "a@b.test", "subject": "x", "body_text": "Unsubscribe here"}) == "junk"


def test_text_rule_re_checks_saved_mail(env):
    _rule(env, "text", "data room", "junk", "northbeam-capital.test")
    s = apply_rules(env.con, env.gm, env.mid, env.uid, env.me)
    ex = env.con.execute("SELECT excluded FROM threads WHERE gmail_thread_id='t-opp-northbeam'").fetchone()[0]
    assert ex == "rule_junk" and s["to_junk"] == 1


def test_markdown_round_trip_keeps_the_sender(raw_env):
    _rule(raw_env, "text", "להסרה", "trash", "smsbymail.test")
    md = playbook.export_markdown(raw_env.con, raw_env.uid)["sender-rules.md"]
    assert "- text[smsbymail.test]: להסרה -> trash" in md
    assert ("text", "להסרה", "trash", None, "smsbymail.test") in playbook.parse_sender_rules(md)
    with pytest.raises(ValueError):
        playbook.parse_sender_rules("- domain[x.test]: y.test -> junk")


def test_typed_domain_is_cleaned():
    assert playbook.clean_pattern("domain", "https://abc.supabase.co/x") == "abc.supabase.co"
    assert playbook.clean_pattern("domain", "no-reply@smsbymail.com") == "smsbymail.com"
    assert playbook.clean_pattern("domain", "@www.Fireflies.ai") == "fireflies.ai"
    assert playbook.clean_sender("No-Reply@SMSbyMail.com") == "no-reply@smsbymail.com"
    assert playbook.clean_sender("https://smsbymail.com") == "smsbymail.com"


@pytest.fixture(scope="module")
def client():
    os.environ["GMAIL_MODE"] = "fake"
    from app import main
    with TestClient(main.app) as c:
        yield c


def test_api_adds_a_text_rule_with_a_sender(client):
    r = client.post("/api/playbook/rules", json={"match_type": "text", "pattern": " להסרה ", "treatment": "trash",
                                                 "sender": "@smsbymail.test"})
    assert r.status_code == 200
    rule = next(x for x in r.json()["rules"] if x["match_type"] == "text")
    assert rule["pattern"] == "להסרה" and rule["sender"] == "smsbymail.test"
    # a sender on any other kind of rule is ignored
    r = client.post("/api/playbook/rules", json={"match_type": "domain", "pattern": "https://x-ads.test/a",
                                                 "treatment": "junk", "sender": "y.test"})
    rule = next(x for x in r.json()["rules"] if x["pattern"] == "x-ads.test")
    assert rule["sender"] == ""
    client.delete(f"/api/playbook/rules/{rule['id']}")
