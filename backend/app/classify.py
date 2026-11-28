"""Junk / bulk / repeat detection. A thread is kept when anyone on it is a real counterpart:
I wrote in it, the sender belongs to a customer / prospect / lead / partner, or it carries a lead's Reply-To."""
import re

FREEMAIL = {"gmail.com", "yahoo.com", "outlook.com", "hotmail.com", "icloud.com", "aol.com", "live.com", "proton.me"}
PROMO_LABELS = {"CATEGORY_PROMOTIONS", "CATEGORY_SOCIAL", "CATEGORY_FORUMS"}
NOREPLY = re.compile(r"^(no-?reply|do-?not-?reply|notifications?|mailer-daemon|bounce|alerts?)[@+.]", re.I)
REAL_KINDS = {"customer", "prospect", "lead", "partner", "former"}
_MONTHS = r"(jan(uary)?|feb(ruary)?|mar(ch)?|apr(il)?|may|june?|july?|aug(ust)?|sep(tember)?|oct(ober)?|nov(ember)?|dec(ember)?)"


def domain(email: str) -> str:
    return email.rsplit("@", 1)[-1].lower() if email and "@" in email else ""


def subject_template(subject: str) -> str:
    s = (subject or "").lower()
    s = re.sub(r"^((re|fwd?|fw)\s*:\s*)+", "", s)
    s = re.sub(rf"\b{_MONTHS}\b", "<m>", s)
    s = re.sub(r"[#]?\d[\d,./:-]*", "<n>", s)
    return re.sub(r"\s+", " ", s).strip()


def sender_key(msgs: list[dict]) -> str:
    first_in = next((m for m in msgs if m["direction"] == "in"), msgs[0])
    return f"{first_in['from_email']}|{subject_template(first_in['subject'])}"


def is_bulk(m: dict) -> bool:
    return bool(m.get("list_unsubscribe") or m.get("list_id") or m.get("precedence") in ("bulk", "list", "junk"))


def classify_thread(msgs: list[dict], org_kind_of, rule_for=None) -> str | None:
    """msgs: parsed messages with 'direction'. org_kind_of(email) -> kind or None.
    rule_for(msg) -> Playbook sender-rule treatment or None; the user's rules win over the heuristics below.
    Returns exclusion reason or None."""
    labels = {l for m in msgs for l in m["label_ids"]}
    if "SPAM" in labels:
        return "spam"
    if all("TRASH" in m["label_ids"] for m in msgs):
        return "trash"
    if rule_for:
        treatments = {rule_for(m) for m in msgs if m["direction"] == "in"} - {None}
        if treatments & {"keep", "important"}:
            return None
        if "junk" in treatments and not any(m["direction"] == "out" for m in msgs):
            return "rule_junk"
    if any(m["direction"] == "out" for m in msgs):
        return None
    inbound = [m for m in msgs if m["direction"] == "in"]
    for m in inbound:
        if org_kind_of(m["from_email"]) in REAL_KINDS:
            return None
        rt = m.get("reply_to")
        if rt and domain(rt) != domain(m["from_email"]) and not NOREPLY.match(rt):
            return None  # e.g. website form carrying the lead's address
    if labels & PROMO_LABELS:
        return "promo"
    if any(is_bulk(m) for m in inbound):
        return "bulk"
    if any(m.get("auto_submitted", "no") != "no" or NOREPLY.match(m["from_email"] or "") for m in inbound):
        return "auto"
    return None
