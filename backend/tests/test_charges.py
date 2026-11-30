"""Charges: amount + card found in receipts, shown on Review cards (💳 $4.99 · …4400). App state only, never Gmail."""
import datetime as dt

from app import charges, fixtures, home, reminders, review

from test_reminders import SENT, TZ, _add, _ms


def test_subscription_receipt_amount_and_card():
    c = charges.find_in("Your Browsec Premium monthly charge of $4.99 was paid with Visa card ending 4400. "
                        "It renews December 27, 2026 unless cancelled.", "Your receipt from Browsec")
    assert (c["amount"], c["currency"], c["card_last4"], c["card_brand"], c["kind"]) == (4.99, "USD", "4400", "Visa", "charge")


def test_order_total_beats_line_items():
    c = charges.find_in("Thanks for your order!\nLenovo LOQ 15.6\" laptop $1,299.00\nSubtotal $1,299.00\nShipping $0.00\n"
                        "Tax $87.11\nOrder total $1,386.11\nPaid with Mastercard ****1234", "Walmart order")
    assert (c["amount"], c["card_last4"], c["card_brand"]) == (1386.11, "1234", "Mastercard")


def test_other_currencies_and_refunds():
    assert charges.find_in("Invoice INV-7: amount due 1,200.00 EUR.")["currency"] == "EUR"
    r = charges.find_in("We have issued a refund of ₪120 to your card ending in 9911.")
    assert (r["kind"], r["amount"], r["currency"], r["card_last4"]) == ("refund", 120.0, "ILS", "9911")


def test_promotions_and_plain_mentions_are_skipped():
    assert charges.find_in("Black Friday! Save $200 on laptops, starting at $499.") is None   # no receipt words
    assert charges.find_in("Your order is ready. You saved $20 today!") is None                # savings are not paid
    assert charges.find_in("The budget for the project is $50,000, let's discuss.") is None
    assert charges.find_in("Receipt attached.\n\nOn Mon, Nov 24 John wrote:\n> total $40") is None   # quoted history


def test_found_on_the_review_card_and_first_pass_looks_back_60_days(raw_env):
    e = raw_env
    _add(e, "t-sub", "mc1", _ms(SENT, 9), "Browsec <billing@paddle.test>", "Your Browsec receipt",
         "Browsec Premium monthly charge of $4.99 on card ending 4400.")
    _add(e, "t-old", "mc2", _ms(SENT - dt.timedelta(days=90)), "Shop <orders@shop.test>", "Order receipt",
         "Order total $50.00 paid with Visa ending 1111.")
    e.sync()
    now = _ms(SENT, 23)
    got = charges.find(e.con, e.mid, e.uid, now_ms=now)
    assert got["added"] >= 1
    rows = {r["gmail_message_id"] for r in e.con.execute("SELECT gmail_message_id FROM charges")}
    assert "mc1" in rows and "mc2" not in rows                                   # older than 60 days: not read
    assert charges.find(e.con, e.mid, e.uid, now_ms=now) == {"read": 0, "added": 0}   # only new mail next time
    assert e.gm.write_log == []

    a, b = review.day_window(SENT, TZ)
    card = next(i for i in review.run_review(e.con, e.uid, e.mid, a, b, today=SENT)["items"] if i["gmail_thread_id"] == "t-sub")
    assert (card["charge"]["amount"], card["charge"]["card_last4"]) == (4.99, "4400")


def test_real_world_shapes():
    w = charges.find_in("Order total Includes all fees, taxes and discounts $1,386.11 Payment method Ending in 2654 $1,386.11",
                        "Thanks for your delivery order")
    assert (w["amount"], w["card_last4"]) == (1386.11, "2654")
    z = charges.find_in("Your receipt. Pro-rated refund for unused product Qty 1 -$97.43 Total $30.57 Amount paid $30.57")
    assert (z["amount"], z["kind"]) == (30.57, "charge")                      # the -$97.43 credit line is not the charge
    assert charges.find_in("Parking receipt. Payment Total $20.14 (Card ending *4835)")["card_last4"] == "4835"
    b = charges.find_in("Thanks! We received your payment. Payment amount: $102.90 Payment method: Bank account ending in 3607")
    assert (b["card_brand"], b["card_last4"]) == ("Bank", "3607")
    assert charges.find_in("Partnership: buy in bulk, ($652 total saved). Subscription from $9") is None
    # A person writing about a deal: no card number → not a charge
    assert charges.find_in("If so we will commit to the $21k and pay that asap. Price was $25,000 total.", "Re: Renewal",
                           conversation=True) is None


def test_bill_amount_beats_a_payment_plan_offer():
    assert charges.find_in("You have a new statement. Amount Due $48.84 Make a payment. Set up a payment plan for "
                           "$49/month for 1 month.")["amount"] == 48.84
    assert charges.find_in("Our $348 monthly Annual plan with a total cost of $4680 for 10 seats. Yes, a total of "
                           "$4667.26 was charged on the card.")["amount"] == 4667.26



def test_receipt_is_suggested_handled_unless_a_rule_or_bill_due_says_otherwise(raw_env):
    e = raw_env
    _add(e, "t-rcpt", "mr1", _ms(SENT, 9), "Browsec <help@paddle.test>", "Your Browsec receipt",
         "Could you confirm? Browsec Premium monthly charge of $4.99 on card ending 4400.")
    _add(e, "t-due", "mr2", _ms(SENT, 10), "Utility <bills@power.test>", "Your bill",
         "Can you pay soon? Amount due $80.00, balance due by Dec 10.")
    e.sync()
    charges.find(e.con, e.mid, e.uid, now_ms=_ms(SENT, 23))
    a, b = review.day_window(SENT, TZ)
    cards = lambda: {i["gmail_thread_id"]: i for i in review.run_review(e.con, e.uid, e.mid, a, b, today=SENT)["items"]}  # noqa: E731
    c = cards()
    assert c["t-rcpt"]["disposition"] == "handled" and "$4.99 on card …4400" in c["t-rcpt"]["reason"]
    assert c["t-due"]["disposition"] != "handled"                     # a bill with a balance due stays
    e.con.execute("INSERT INTO sender_rules(user_id,match_type,pattern,treatment,enabled) VALUES (?,?,?,?,1)",
                  (e.uid, "domain", "paddle.test", "keep"))
    assert cards()["t-rcpt"]["disposition"] != "handled"               # your keep rule wins
    assert e.gm.write_log == []


def test_bill_balance_is_due_scheduled_and_will_charge():
    c = charges.find_in("Paperless Billing Account Number: XXXXXXXX7400. Your bill is ready to view online: The current "
                        "balance of $190.00 is due on December 02, 2026 .", "Your new bill is ready to view")
    assert (c["amount"], c["card_last4"]) == (190.0, None)            # a utility account number is not a card
    assert review.DUE.search(c["note"])                               # so Review never suggests Handled for it
    r = charges.find_in("Your subscription will renew soon. Visa ending in 4400. We will charge you $4.99 automatically.")
    assert (r["amount"], r["card_last4"]) == (4.99, "4400")
    s = charges.find_in("Visa(...2654) Amount $3,403.44 Payment authorized", "Your credit card payment is scheduled")
    assert (s["amount"], s["card_last4"]) == (3403.44, "2654")
    assert charges.find_in("Your billing account: the current balance of $190.00 was updated.") is None


def test_coming_up_cards_carry_the_charge_and_new_words_read_saved_mail_again(raw_env):
    e = raw_env
    _add(e, "t-bill", "mb1", _ms(SENT, 9), "Utility <myaccount@power.test>", "Your new bill is ready",
         "Your bill is ready. The current balance of $190.00 is due on December 02, 2026. Card ending 4400.")
    _add(e, "t-meet", "mb2", _ms(SENT, 10), "Dana <dana@calder.test>", "Meeting", "Let's meet on December 3, 2026 at 2 PM.")
    e.sync()
    now = _ms(SENT, 23)
    charges.find(e.con, e.mid, e.uid, now_ms=now)
    e.con.execute("DELETE FROM charges")
    e.con.execute("UPDATE settings SET value='1' WHERE key='charges_rules'")           # saved by an older finder
    assert charges.find(e.con, e.mid, e.uid, now_ms=now)["added"] >= 1
    assert charges.find(e.con, e.mid, e.uid, now_ms=now) == {"read": 0, "added": 0}    # once only
    reminders.find(e.con, e.mid, e.uid, TZ)
    got = {i["gmail_thread_id"]: i for i in reminders.listing(e.con, e.uid, SENT)}
    assert (got["t-bill"]["charge"]["amount"], got["t-bill"]["charge"]["card_last4"]) == (190.0, "4400")
    assert got["t-meet"]["charge"] is None
    assert e.gm.write_log == []


def _cards(e):
    charges.find(e.con, e.mid, e.uid, now_ms=_ms(SENT, 23))
    a, b = review.day_window(SENT, TZ)
    return {i["gmail_thread_id"]: i for i in review.run_review(e.con, e.uid, e.mid, a, b, today=SENT)["items"]}


def test_failed_payment_and_a_due_date_further_down_are_not_receipts(raw_env):
    e = raw_env
    _add(e, "t-fail", "mf1", _ms(SENT, 9), "Shop <help@shop.test>", "Your subscription",
         "We could not charge your card ending 4400. Amount charged $20.00. Can you update it?")
    _add(e, "t-late", "mf2", _ms(SENT, 10), "Host <help@host.test>", "Your invoice",
         "Invoice total is $80.00. " + "Here is more about your account. " * 6 + "Due date: Dec 10. Can you pay?")
    _add(e, "t-zero", "mf3", _ms(SENT, 11), "Cloud <help@cloud.test>", "Your receipt",
         "Amount paid $12.00 with card ending 4400. Any questions? Balance due: $0.00")
    e.sync()
    c = _cards(e)
    for t in ("t-fail", "t-late"):
        assert c[t]["charge"] and c[t]["disposition"] != "handled", t     # a charge IS found; the wording keeps it
    assert c["t-zero"]["disposition"] == "handled"
    assert e.gm.write_log == []


def test_receipt_never_overrides_the_assistant_or_a_delivery(raw_env, monkeypatch):
    e = raw_env
    _add(e, "t-r", "mo1", _ms(SENT, 9), "Shop <help@shop.test>", "Your receipt",
         "Order total $50.00 paid with card ending 4400. Can you confirm?")
    e.sync()
    assert _cards(e)["t-r"]["disposition"] == "handled"
    tid = e.con.execute("SELECT id FROM threads WHERE gmail_thread_id='t-r'").fetchone()[0]
    with monkeypatch.context() as m:
        m.setattr(review.assistant, "review_suggestions",
                  lambda *a: {tid: {"id": 1, "action": "keep", "instruction": "Keep receipts"}})
        r = _cards(e)["t-r"]
        assert r["disposition"] == "keep" and "Keep receipts" in r["reason"]
    with monkeypatch.context() as m:
        m.setattr(review.reminders, "for_threads",
                  lambda *a: {tid: {"kind": "delivery", "start_date": "2026-12-01"}})
        assert _cards(e)["t-r"]["disposition"] == "keep"


def test_home_shows_a_failed_payment_but_not_a_receipt(raw_env):
    e = raw_env
    _add(e, "t-hf", "mh1", _ms(SENT, 9), "Shop <help@shop.test>", "Your subscription",
         "We could not charge your card ending 4400. Amount charged $20.00. Can you update it?")
    _add(e, "t-hr", "mh2", _ms(SENT, 10), "Cloud <help@cloud.test>", "Your receipt",
         "Amount paid $12.00 with card ending 4400. Any questions? Can you confirm?")
    for m in ("mh1", "mh2"):
        e.gm.messages[m]["labelIds"].append("STARRED")          # important enough for Home
    e.sync()
    charges.find(e.con, e.mid, e.uid, now_ms=_ms(SENT, 23))
    got = {x["gmail_thread_id"] for x in home.build(e.con, e.uid, e.mid, SENT, TZ)["emails"]}
    assert "t-hf" in got and "t-hr" not in got


def test_mail_added_by_scan_earlier_stays_within_60_days(raw_env):
    e = raw_env
    e.sync()
    now = _ms(SENT, 23)
    charges.find(e.con, e.mid, e.uid, now_ms=now)                  # the first pass is done: the cursor is set
    tid = e.con.execute("SELECT id FROM threads WHERE excluded IS NULL LIMIT 1").fetchone()[0]
    for gid, days in (("late-old", 90), ("late-new", 1)):
        e.con.execute("INSERT INTO messages(mailbox_id,thread_id,gmail_message_id,internal_ms,direction,from_email,body_text) "
                      "VALUES (?,?,?,?,'in','no-reply@shop.test','Receipt. Order total $50.00 card ending 1111')",
                      (e.mid, tid, gid, now - days * 86_400_000))
    charges.find(e.con, e.mid, e.uid, now_ms=now)
    got = {r[0] for r in e.con.execute("SELECT gmail_message_id FROM charges")}
    assert "late-new" in got and "late-old" not in got
