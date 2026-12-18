"""R161: an email whose text/plain part is only a stub (Stripe / Supabase invoices put just the subject there) is read
from its HTML part, so the charge ($119.27 · card …4242) is found. Mail saved before the fix is read again."""
import base64

from app import charges
from app.gmail.parse import parse_message
from app.sync import apply_rules

SUBJ = "Payment received for Supabase Pte. Ltd. invoice (#RLIHUS-00012)"
HTML = ("<html><body><p>Your invoice has been paid.</p><p>$119.27 has been charged to your payment method.</p>"
        "<table><tr><td>Invoice No.</td><td>RLIHUS-00012</td></tr><tr><td>Payment method</td>"
        "<td>Visa ending in 4242</td></tr><tr><td>Amount paid</td><td>$119.27</td></tr></table></body></html>")


def _b(s):
    return base64.urlsafe_b64encode(s.encode()).decode()


def _raw(plain=SUBJ, html=HTML):
    return {"id": "m-supa", "threadId": "t-supa", "labelIds": ["INBOX"], "internalDate": "1764640000000",
            "snippet": "Your invoice has been paid. $119.27 has been charged to your payment method.",
            "payload": {"mimeType": "multipart/alternative", "headers": [
                {"name": "From", "value": "Supabase <invoice+statements@supabase.com>"}, {"name": "Subject", "value": SUBJ}],
                "parts": [{"mimeType": "text/plain", "body": {"data": _b(plain)}},
                          {"mimeType": "text/html", "body": {"data": _b(html)}}]}}


def test_stub_plain_part_reads_the_html():
    m = parse_message(_raw())
    assert "$119.27 has been charged" in m["body_text"] and "4242" in m["body_text"]
    c = charges.find_in(m["body_text"], SUBJ)
    assert c["amount"] == 119.27 and c["currency"] == "USD" and c["card_last4"] == "4242" and c["card_brand"] == "Visa"


def test_real_plain_part_still_wins():
    plain = "Hi Zohar,\n\nThe plan for next week is attached. " * 10
    assert parse_message(_raw(plain=plain))["body_text"].startswith("Hi Zohar")


def test_snippet_text_alone_finds_the_amount():
    c = charges.find_in("Your invoice has been paid. $119.27 has been charged to your payment method.", SUBJ)
    assert c["amount"] == 119.27 and c["card_last4"] is None


def test_saved_stub_is_read_again_and_its_charge_found_again(env):
    con = env.con
    tid, gid = con.execute("SELECT t.id, t.gmail_thread_id FROM threads t WHERE t.excluded IS NULL LIMIT 1").fetchone()
    con.execute("INSERT INTO reread_threads VALUES (?)", (tid,))
    con.execute("INSERT INTO charges(user_id,thread_id,gmail_message_id,internal_ms,kind,amount,currency) "
                "VALUES (?,?,?,?,?,?,?)", (env.uid, tid, "x-old", 1, "charge", 1.0, "USD"))
    gets = []
    real = env.gm.get_thread
    env.gm.get_thread = lambda t: gets.append(t) or real(t)
    apply_rules(con, env.gm, env.mid, env.uid, env.me)
    assert gid in gets
    assert con.execute("SELECT COUNT(*) FROM reread_threads").fetchone()[0] == 0
    assert con.execute("SELECT COUNT(*) FROM charges WHERE gmail_message_id='x-old'").fetchone()[0] == 0
    gets.clear()
    apply_rules(con, env.gm, env.mid, env.uid, env.me)
    assert gid not in gets                                  # read once only
