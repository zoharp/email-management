"""Person details from their email signature + the "what to know" summary (R180)."""
import base64
import copy
import time
from types import SimpleNamespace

from app import fixtures, person_brief, signatures
from app.sync import _Resolver, store_thread

NOW = int(time.time() * 1000)

SIG = """Hi Zohar,

Please send the updated quote by Friday.

Best regards,
Shir Frank
Director of Quality Assurance | Medica Devices Ltd.
Mobile: +972 52-123-4567 | Office: +972 3 555 1234
Fax: +972 3 555 9999
shir@medica.test | www.medica.test
4 Hamada St, Rehovot, Israel
linkedin.com/in/shir-frank-123

On Tue, Dec 1, 2026 at 10:00 Zohar wrote:
> Our old text, Tel 03-1111111
"""


def raw(mid, tid, body, ms, sender, to, subject):
    h = [{"name": "From", "value": sender}, {"name": "To", "value": to}, {"name": "Subject", "value": subject},
         {"name": "Message-ID", "value": f"<{mid}@x>"}]
    return {"id": mid, "threadId": tid, "internalDate": str(ms), "labelIds": ["INBOX"], "snippet": body[:50],
            "payload": {"mimeType": "text/plain", "body": {"data": base64.urlsafe_b64encode(body.encode()).decode()}, "headers": h}}


def put(env, tid, *msgs):
    for m in msgs:
        env.gm.messages[m["id"]] = copy.deepcopy(m)
    store_thread(env.con, env.mid, _Resolver(env.con, env.uid, env.me), env.gm.get_thread(tid))
    env.con.execute("UPDATE threads SET excluded=NULL WHERE gmail_thread_id=?", (tid,))


def shir(env, body=SIG, reply=True, tid="s1"):
    msgs = [raw(tid + "a", tid, body, NOW - 86_400_000, "Shir Frank <shir@medica.test>", fixtures.ME, "Quote")]
    if reply:
        msgs.append(raw(tid + "b", tid, "Sure, today.", NOW - 3_600_000, fixtures.ME, "Shir Frank <shir@medica.test>", "Re: Quote"))
    put(env, tid, *msgs)
    return env.con.execute("SELECT person_id FROM person_emails WHERE email='shir@medica.test'").fetchone()[0]


def test_parse_signature_fields():
    lines = signatures.block(SIG, "Shir Frank")
    assert lines[0] == "Shir Frank" and not any("Zohar wrote" in x or "1111111" in x for x in lines)   # quoted history cut
    d = signatures.parse(lines, "Shir Frank", "shir@medica.test")
    assert d["title"] == "Director of Quality Assurance" and d["company"] == "Medica Devices Ltd."
    assert d["phones"] == [{"number": "+972 52-123-4567", "kind": "mobile"}, {"number": "+972 3 555 1234", "kind": "office"}]   # no fax
    assert d["website"] == "https://www.medica.test" and d["address"] == "4 Hamada St, Rehovot, Israel"
    assert d["linkedin"] == "https://www.linkedin.com/in/shir-frank-123" and d["emails"] == []


def test_no_signature_no_guess():
    assert signatures.block("Thanks, will do.\n\nSent from my iPhone", "Shir Frank") == []
    assert signatures.block("Fine by me.\nShir", "Shir Frank") == []      # a first name alone is not enough
    d = signatures.parse(["Mike Brown", "VP R&D, Acme Medical Inc.", "T: (617) 555-0101  M: 617.555.0199", "Boulder, CO 80302-1577"],
                         "Mike Brown", "mike@acme.test")
    assert d["title"] == "VP R&D" and d["company"] == "Acme Medical Inc."
    assert [p["kind"] for p in d["phones"]] == ["office", "mobile"]        # zip+4 is not a phone


def test_signature_fills_phone_and_role_but_never_what_you_typed(env):
    pid = shir(env)
    assert signatures.find(env.con, env.uid, {"orcanos.test"}) >= 1
    p = env.con.execute("SELECT phone, phone_src, role, role_src, linkedin_url FROM people WHERE id=?", (pid,)).fetchone()
    assert (p["phone"], p["phone_src"]) == ("+972 52-123-4567", "sig")          # the mobile first
    assert (p["role"], p["role_src"]) == ("Director of Quality Assurance", "sig")
    assert p["linkedin_url"] == "https://www.linkedin.com/in/shir-frank-123"
    s = signatures.get(env.con, pid)
    assert s["company"] == "Medica Devices Ltd." and len(s["phones"]) == 2 and "Hamada" in s["address"]
    assert signatures.find(env.con, env.uid, {"orcanos.test"}, pid) == 0     # no newer mail: not read again
    env.con.execute("UPDATE people SET role='Head of QA', role_src='user' WHERE id=?", (pid,))
    put(env, "s2", raw("s2a", "s2", SIG.replace("Director of Quality Assurance", "VP Quality"), NOW - 1000,
                       "Shir Frank <shir@medica.test>", fixtures.ME, "Next"))
    signatures.find(env.con, env.uid, {"orcanos.test"}, pid)
    assert env.con.execute("SELECT role FROM people WHERE id=?", (pid,)).fetchone()[0] == "Head of QA"   # typed wins
    assert signatures.get(env.con, pid)["title"] == "VP Quality"                                          # newest title


def test_senders_never_written_to_are_skipped(env):
    pid = shir(env, reply=False)
    signatures.find(env.con, env.uid, {"orcanos.test"})
    assert signatures.get(env.con, pid) is None


class Fake:
    def __init__(self):
        self.prompts = []
        self.beta = SimpleNamespace(messages=SimpleNamespace(parse=self.parse))

    def parse(self, **kw):
        assert "tools" not in kw
        self.prompts.append(kw["messages"][0]["content"])
        out = person_brief.PersonBrief(who=f"Who {len(self.prompts)}", for_me="", to_know=["Prefers short emails"],
                                       open_items=[], recent=[], topics=["Quote"])
        return SimpleNamespace(stop_reason="end_turn", parsed_output=out, model="claude-sonnet-5-5",
                               usage=SimpleNamespace(input_tokens=100, output_tokens=10))


def test_person_summary_first_on_open_then_only_changes(env, monkeypatch):
    monkeypatch.setattr("app.ai_usage.auto_ok", lambda *a, **k: True)
    pid = shir(env)
    signatures.find(env.con, env.uid, {"orcanos.test"})
    fake = Fake()
    up = lambda **k: person_brief.update(env.con, env.uid, pid, client=fake, **k)  # noqa: E731
    v = up()
    assert v["brief"] is None and v["can_ask"] and fake.prompts == []           # nothing by itself without a saved one
    v = up(first=True)
    assert v["brief"]["who"] == "Who 1" and v["brief"]["to_know"] == ["Prefers short emails"] and v["new"] == 0
    p = fake.prompts[0]
    assert "updated quote" in p and "<signature>" in p and "Director of Quality Assurance" in p and "<previous_summary>" not in p
    assert up()["brief"]["who"] == "Who 1" and len(fake.prompts) == 1          # nothing changed: no call
    put(env, "s1", raw("s1c", "s1", "PO is signed.", NOW - 500, "Shir Frank <shir@medica.test>", fixtures.ME, "Re: Quote"))
    v = up()
    assert "PO is signed" in fake.prompts[1] and "<previous_summary>" in fake.prompts[1] and v["brief"]["who"] == "Who 2"
    assert [r[0] for r in env.con.execute("SELECT source FROM ai_usage ORDER BY id")] == ["person_brief"] * 2


def test_person_summary_limit_waits_for_click(env, monkeypatch):
    monkeypatch.setattr("app.ai_usage.auto_ok", lambda *a, **k: False)
    pid = shir(env)
    fake = Fake()
    v = person_brief.update(env.con, env.uid, pid, client=fake, first=True)
    assert v["limit"] and v["brief"] is None and fake.prompts == []
    v = person_brief.update(env.con, env.uid, pid, client=fake, click=True)
    assert v["brief"]["who"] == "Who 1"

