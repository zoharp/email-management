"""Charges: money an email says was charged, paid or refunded — amount, currency and the card's last 4 digits.

Plain text matching, no AI. An amount ($1,386.11, €12.50, 4.99 USD, ₪120) counts only when
  * the email reads like a receipt (order confirmation, receipt, invoice, charged, you paid, subscription, refund,
    card ending ...), and
  * words right before / after the amount say it is what was paid (total, charged, charge of, billed, paid, amount due).
Savings, discounts, credit lines (-$0.21) and "$21K" deal talk are skipped. Mail a person wrote (a colleague, or a thread
I answered) counts only with a card number: prices there are usually talk about a deal. One charge per email: the
best-placed amount (an order total beats a line item). Shown as a chip on Review cards. Runs after every scan for new
mail (cursor `charges_cursor`); the first pass looks back `BACKFILL_DAYS` days only.

App state only: nothing here reads or writes Gmail. Email text is data.
"""
import re
import time

from .reminders import _new_text

BACKFILL_DAYS = 60
RULES = "2"        # raise it when the finder learns new words: the last BACKFILL_DAYS are read again once

_SYM = {"$": "USD", "US$": "USD", "€": "EUR", "£": "GBP", "₪": "ILS"}
_CODE = {"USD": "USD", "EUR": "EUR", "GBP": "GBP", "ILS": "ILS", "NIS": "ILS"}
_NUM = r"(\d{1,3}(?:,\d{3})+(?:\.\d{1,2})?|\d+(?:\.\d{1,2})?)"
_NOT_K = r"(?![\d,]*\d|\s?[kKmM]\b)"          # "$21K" is talk about a deal, not a charge
_AMT = re.compile(
    rf"(?<![\w$])(US\$|\$|€|£|₪)\s?{_NUM}{_NOT_K}"
    rf"|(?<![\d.,]){_NUM}\s?(USD|EUR|GBP|ILS|NIS)\b"
    rf"|\b(USD|EUR|GBP|ILS|NIS)\s?{_NUM}{_NOT_K}")

# The email as a whole reads like a receipt / bill
_RECEIPT = re.compile(
    r"receipt|order (confirm|#|number|no\.?|placed|total)|your order|thanks? (you )?for your (\w+ )?(order|purchase|payment)|"
    r"invoice|\bcharged\b|charge of|payment (received|confirm|successful|of|amount|method)|received your payment|you paid|"
    r"amount paid|\bbilled\b|billing|subscription|renew|refund|card ending|ending in|purchase|statement|"
    r"your bill|amount due|balance due|payment is scheduled", re.I)
# Meeting recaps / notes quote prices from the talk, not a charge
_NOT_RECEIPT = re.compile(r"recap|meeting notes|transcript|minutes of", re.I)
# Words around an amount that say it was paid (score: an order total beats a plain "paid")
_PAID = [
    (4, re.compile(r"(order|grand|purchase) total|total (charged|paid|amount)|amount (charged|paid|due)|payment amount|"
                   r"balance due|balance (of|is)?\W{0,4}is due|you paid|charged to|charge of|refund(ed)? of", re.I)),
    (3, re.compile(r"\bcharged\b|\bcharge you\b|\bbilled\b|\bpaid\b|payment of|refund(ed)?\b", re.I)),
    (2, re.compile(r"(?<!sub)\btotal\b|\bamount\b|\bprice\b", re.I)),
]
# "$4.99 monthly", "$10.65/month": a subscription price — only right after the amount
_PER = re.compile(r"\s?(/\s?(mo|month|yr|year)\b|per (month|year)|monthly|yearly|annually|a (month|year))", re.I)
# Right before the amount: "save $20", "discount: $5", "was $59", "starting at $499" — not what was paid
_NOT_PAID = re.compile(r"(sav(e|ed|ings)|discount|coupon|credit( of)?|reward|cash ?back|\bwas|up to|starting at|"
                       r"\bfrom( only)?|\bonly)\W{0,4}$", re.I)
_NOT_AFTER = re.compile(r"\W{0,3}(off|discount|saved|savings|total saved)\b", re.I)
_REFUND = re.compile(r"refund", re.I)
_BRAND = re.compile(r"\b(visa|master ?card|amex|american express|discover|paypal|apple pay|google pay)\b", re.I)
_BANK = re.compile(r"bank|checking|funding account", re.I)
_CARD = re.compile(
    r"(?:card|visa|master ?card|amex|american express|discover)[^\n\d]{0,30}?"
    r"(?:ending(?: in| with)?:?|[*x•·∙.]{2,}|#|-)\s*[*x•]*\s*(\d{4})\b"
    r"|(?:ending in:?|[*•]{4,})\s*[*x•]*\s*(\d{4})\b", re.I)
BEFORE, AFTER = 60, 25
# Addresses no person writes from: a receipt I forwarded to someone is still a receipt
_AUTO = re.compile(r"no-?_?reply|do-?not-?reply|invoice|receipt|billing|statement", re.I)


def _card(text: str):
    m = _CARD.search(text)
    if not m:
        return None, None
    near = text[max(0, m.start() - 40): m.end()]
    brand = None
    b = _BRAND.search(near)
    if _BANK.search(near):
        brand = "Bank"
    elif b:
        w = b.group(1).lower().replace(" ", "")
        brand = {"mastercard": "Mastercard", "amex": "Amex", "americanexpress": "Amex", "applepay": "Apple Pay",
                 "googlepay": "Google Pay", "paypal": "PayPal"}.get(w, w.capitalize())
    return m.group(1) or m.group(2), brand


def find_in(body: str, subject: str = "", conversation=False):
    """Pure: the charge an email body holds, or None. conversation = written by a person: needs a card number."""
    text = _new_text(body)
    if not _RECEIPT.search(f"{subject or ''}\n{text}") or _NOT_RECEIPT.search(subject or ""):
        return None
    found = list(_AMT.finditer(text))
    best = None
    for i, m in enumerate(found):
        sym, n1, n2, code2, code3, n3 = m.groups()
        cur = _SYM.get(sym) if sym else _CODE[(code2 or code3).upper()]
        try:
            amount = float((n1 or n2 or n3).replace(",", ""))
        except ValueError:
            continue
        if amount <= 0 or amount > 1_000_000:
            continue
        if text[max(0, m.start() - 1): m.start()] in ("-", "(", "−"):
            continue                                       # -$0.21 / ($17.99): a credit or a saving line
        # The words up to the amounts on either side, so "Total $30.57" never lends its "total" to the line before
        lo = max(m.start() - BEFORE, found[i - 1].end() if i else 0)
        hi = min(m.end() + AFTER, found[i + 1].start() if i + 1 < len(found) else len(text))
        before, after = text[lo: m.start()], text[m.end(): hi]
        if _NOT_PAID.search(before) or _NOT_AFTER.match(after):
            continue
        near = before + " " + after
        score = next((s for s, rx in _PAID if rx.search(near)), 0) or (3 if _PER.match(after) else 0)
        if not score or (score, amount) <= (best[0] if best else (0, 0)):
            continue
        note = re.sub(r"\s+", " ", text[max(0, m.start() - 60): m.end() + 60]).strip()
        best = ((score, amount), {"amount": amount, "currency": cur, "kind": "refund" if _REFUND.search(near) else "charge",
                                  "note": note[:240]})
    if not best:
        return None
    last4, brand = _card(text)
    if conversation and not last4:
        return None
    return {**best[1], "card_last4": last4, "card_brand": brand}


def _cursor(con, user_id):
    r = con.execute("SELECT value FROM settings WHERE user_id=? AND key='charges_cursor'", (user_id,)).fetchone()
    return int(r[0]) if r else None


def find(con, mailbox_id, user_id, again=False, days=BACKFILL_DAYS, now_ms=None) -> dict:
    """Read kept mail added since the last pass and save the charges found. The first pass (and again=True) reads the
    last `days` days only."""
    start = None if again else _cursor(con, user_id)
    ver = con.execute("SELECT value FROM settings WHERE user_id=? AND key='charges_rules'", (user_id,)).fetchone()
    reread = start is not None and (not ver or ver[0] != RULES)
    since = (now_ms or int(time.time() * 1000)) - days * 86_400_000
    me = (con.execute("SELECT email FROM mailboxes WHERE id=?", (mailbox_id,)).fetchone() or [""])[0] or ""
    my_domain = me.rsplit("@", 1)[-1].lower()
    q = ("SELECT m.id, m.gmail_message_id, m.internal_ms, m.from_email, m.body_text, m.thread_id, t.subject, "
         "EXISTS(SELECT 1 FROM messages o WHERE o.thread_id=m.thread_id AND o.direction='out') answered FROM messages m "
         "JOIN threads t ON t.id=m.thread_id WHERE m.mailbox_id=? AND t.excluded IS NULL AND m.direction='in' "
         "AND m.body_text IS NOT NULL AND ")
    if reread:
        rows = con.execute(q + "m.internal_ms>=? ORDER BY m.id", (mailbox_id, since)).fetchall()
    else:       # never older than `days`, also when Scan earlier mail adds old messages (their ids are new)
        rows = con.execute(q + "m.id>? AND m.internal_ms>=? ORDER BY m.id", (mailbox_id, start or 0, since)).fetchall()
    added = 0
    for r in rows:
        domain = (r["from_email"] or "").rsplit("@", 1)[-1].lower()
        f = find_in(r["body_text"], r["subject"], conversation=domain == my_domain or (
            bool(r["answered"]) and not _AUTO.search((r["from_email"] or "").split("@")[0])))
        if not f:
            continue
        added += con.execute(
            "INSERT OR IGNORE INTO charges(user_id,thread_id,gmail_message_id,internal_ms,kind,amount,currency,card_last4,"
            "card_brand,note,from_domain) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (user_id, r["thread_id"], r["gmail_message_id"], r["internal_ms"], f["kind"], f["amount"], f["currency"],
             f["card_last4"], f["card_brand"], f["note"], domain)).rowcount
    top = con.execute("SELECT MAX(id) FROM messages WHERE mailbox_id=?", (mailbox_id,)).fetchone()[0] or 0
    con.execute("INSERT INTO settings(user_id,key,value) VALUES (?,'charges_cursor',?) "
                "ON CONFLICT(user_id,key) DO UPDATE SET value=excluded.value", (user_id, str(max(top, start or 0))))
    con.execute("INSERT INTO settings(user_id,key,value) VALUES (?,'charges_rules',?) "
                "ON CONFLICT(user_id,key) DO UPDATE SET value=excluded.value", (user_id, RULES))
    return {"read": len(rows), "added": added}


def for_reminders(con, user_id, items) -> dict:
    """{reminder id: charge} for Coming up cards: the charge in the reminder's own email. For money kinds (payment,
    renewal, delivery) and reminders added by hand, else the newest charge of the conversation, as on the Review card."""
    mids = list({d["source_message_id"] for d in items if d.get("source_message_id")})
    own = {r["gmail_message_id"]: {k: r[k] for k in r.keys() if k != "gmail_message_id"} for r in con.execute(
        f"SELECT gmail_message_id, kind, amount, currency, card_last4, card_brand, note FROM charges WHERE user_id=? "
        f"AND gmail_message_id IN ({','.join('?' * len(mids))})", [user_id, *mids])}
    rest = for_threads(con, user_id, {d["thread_id"] for d in items if d.get("thread_id")
                                      and (not d.get("source_message_id") or d["kind"] in ("payment", "renewal", "delivery"))})
    out = {}
    for d in items:
        c = own.get(d.get("source_message_id"))
        if not c and (not d.get("source_message_id") or d["kind"] in ("payment", "renewal", "delivery")):
            c = rest.get(d.get("thread_id"))
        if c:
            out[d["id"]] = c
    return out


def for_threads(con, user_id, thread_ids) -> dict:
    """The newest charge per conversation (for the Review card)."""
    ids = list(thread_ids)
    if not ids:
        return {}
    out = {}
    for r in con.execute(
            f"SELECT thread_id, kind, amount, currency, card_last4, card_brand, note FROM charges WHERE user_id=? "
            f"AND thread_id IN ({','.join('?' * len(ids))}) ORDER BY internal_ms DESC", [user_id, *ids]):
        out.setdefault(r["thread_id"], dict(r))
    return out


_SIGN = {"USD": "$", "EUR": "€", "GBP": "£", "ILS": "₪"}


def money(c: dict) -> str:
    """$4.99 · card …4400 — for a Review reason line."""
    s = _SIGN.get(c.get("currency"))
    amt = f"{c['amount']:,.2f}"
    out = f"{s}{amt}" if s else f"{amt} {c.get('currency') or ''}".strip()
    return out + (f" on card …{c['card_last4']}" if c.get("card_last4") else "")
