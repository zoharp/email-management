"""Playbook: the user's own rules for how to treat mail, what is spam, who matters, and how to write.
Editable in the app (Playbook screen) and as Markdown (export / import). Never authorizes a Gmail write by itself."""
import re

from .classify import domain

DEFAULT_PAGES = [
    ("tone", "Tone and style", "tone",
     "# Tone and style\n\n- Plain, simple English. Short and direct. No fluff.\n- Lead with the answer or the ask in the first two lines.\n"
     "- One email, one topic.\n- Sign off: Best, Zohar\n"),
    ("treatment", "How to treat emails", "treatment",
     "# How to treat emails\n\n- Customer question to me with no reply yet: Draft reply, P1 if the customer is blocked.\n"
     "- Someone on the team already answered after the customer: Move to 0. Handled.\n"
     "- Payment confirmations: Move to 0. Handled. Bills with a balance due: keep in Inbox.\n"
     "- Several notifications for one inquiry: keep the newest, handle the rest.\n"),
    ("spam", "Spam and noise", "spam",
     "# Spam and noise\n\nNewsletters I never open, vendor promotions, tool digests. Add exact senders or domains "
     "under Sender rules with treatment *junk*. Anything from a customer, prospect or lead is never junk.\n"),
    ("people", "Important people", "people",
     "# Important people\n\nPlaybook → VIP rules marks people VIP by itself (everyone at customer companies, one company, "
     "a domain, a role, people you write to often); you can also mark someone on the People screen. VIP mail is never "
     "treated as junk and ranks first in Overlooked and Review. Add a note on how to deal with each one.\n"),
]


GUIDE_KEY, GUIDE_TITLE = "guide", "Email writing guide"     # your standing drafting instructions (R198, D94)


def page(con, user_id, key):
    r = con.execute("SELECT * FROM playbook_pages WHERE user_id=? AND key=?", (user_id, key)).fetchone()
    return dict(r) if r else None


def save_page(con, user_id, key, body_md, title=None, kind="general"):
    """Save a page; the old text is kept in playbook_revisions (version + 1)."""
    p = con.execute("SELECT id, version, body_md FROM playbook_pages WHERE user_id=? AND key=?", (user_id, key)).fetchone()
    if p:
        con.execute("INSERT OR REPLACE INTO playbook_revisions(page_id,version,body_md) VALUES (?,?,?)", (p[0], p[1], p[2]))
        con.execute("UPDATE playbook_pages SET body_md=?, title=COALESCE(?,title), version=version+1, "
                    "updated_at=strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE id=?", (body_md or "", title, p[0]))
    else:
        con.execute("INSERT INTO playbook_pages(user_id,key,title,kind,body_md) VALUES (?,?,?,?,?)",
                    (user_id, key, title or key, kind, body_md or ""))
    return page(con, user_id, key)


def seed(con, user_id):
    for key, title, kind, body in DEFAULT_PAGES:
        con.execute("INSERT OR IGNORE INTO playbook_pages(user_id,key,title,kind,body_md) VALUES (?,?,?,?,?)",
                    (user_id, key, title, kind, body))


class Rules:
    """Loaded once per sync / review run."""

    def __init__(self, con, user_id):
        rows = con.execute("SELECT match_type, pattern, treatment, sender FROM sender_rules WHERE user_id=? AND enabled=1",
                           (user_id,)).fetchall()
        self.email = {r[1].lower(): r[2] for r in rows if r[0] == "email"}
        self.domain = {r[1].lower().lstrip("@"): r[2] for r in rows if r[0] == "domain"}
        self.subject = [(r[1].lower(), r[2]) for r in rows if r[0] == "subject"]
        # Text rules (R199, D95): words in the subject or text; one that names a sender beats the sender's own rules
        text = [(r[1].lower(), r[2], (r[3] or "").lower().lstrip("@")) for r in rows if r[0] == "text"]
        self.text_from = [t for t in text if t[2]]
        self.text_any = [(p, t) for p, t, s in text if not s]
        self.vip_emails = {r[0] for r in con.execute(
            "SELECT pe.email FROM person_emails pe JOIN people p ON p.id=pe.person_id WHERE p.user_id=? AND p.importance='vip'",
            (user_id,))}

    def treatment(self, msg: dict) -> str | None:
        e = (msg.get("from_email") or "").lower()
        if e in self.vip_emails:
            return "important"
        words = None
        if self.text_from or self.text_any:
            words = _words(msg)
        for pat, t, who in self.text_from:   # most specific first: sender + words > email > domain > subject > words
            if (e == who or e.endswith("@" + who) or e.endswith("." + who)) and pat in words:
                return t
        if e in self.email:
            return self.email[e]
        d = domain(e)
        while d:
            if d in self.domain:
                return self.domain[d]
            d = d.split(".", 1)[1] if "." in d else ""
        subj = (msg.get("subject") or "").lower()
        for pat, t in self.subject:
            if pat in subj:
                return t
        for pat, t in self.text_any:
            if pat in words:
                return t
        return None


def _words(msg: dict) -> str:
    """Subject + text, lower case. Junk is saved without its text, so the Gmail preview (snippet) stands in for it."""
    return " ".join(filter(None, (msg.get("subject"), msg.get("body_text") or msg.get("snippet")))).lower()


def clean_pattern(match_type: str, pattern: str) -> str:
    """What the user typed -> what a rule matches. A domain may be typed as a link or an address (https://x.co/a,
    name@x.co -> x.co); an email address loses mailto:. Words stay as typed, lower case."""
    p = (pattern or "").strip().lower()
    if match_type == "domain":
        p = re.sub(r"^[a-z]+://", "", p).split("/", 1)[0].split("?", 1)[0]
        p = p.rsplit("@", 1)[-1].removeprefix("www.")
    elif match_type == "email":
        p = p.removeprefix("mailto:")
    return p


def clean_sender(sender: str) -> str:
    """Optional sender of a text rule: an email address stays whole, anything else is a domain."""
    s = (sender or "").strip().lower().removeprefix("mailto:")
    return s if re.fullmatch(r"[^@\s]+@[^@\s]+", s) else clean_pattern("domain", s)


# ---------- Markdown interchange ----------
RULE_LINE = re.compile(r"^\s*-\s*(email|domain|subject|text)(?:\[([^\]]*)\])?\s*:\s*(.+?)\s*->\s*(junk|keep|important|handled|trash)\s*(?:#\s*(.*))?$")


def export_markdown(con, user_id) -> dict[str, str]:
    files = {}
    for r in con.execute("SELECT key, body_md FROM playbook_pages WHERE user_id=? ORDER BY id", (user_id,)):
        files[f"{r[0]}.md"] = r[1]
    lines = ["# Sender rules", "", "schema_version: 1", "", "Format: `- <email|domain|subject|text>: <pattern> -> <treatment>  # note`",
             "A text rule only from one sender: `- text[sender.com]: words -> trash`", ""]
    for r in con.execute("SELECT match_type, pattern, treatment, note, enabled, sender FROM sender_rules WHERE user_id=? "
                         "ORDER BY match_type, pattern", (user_id,)):
        lines.append(f"- {r[0]}" + (f"[{r[5]}]" if r[5] else "") + f": {r[1]} -> {r[2]}"
                     + (f"  # {r[3]}" if r[3] else "") + ("" if r[4] else "  (disabled)"))
    files["sender-rules.md"] = "\n".join(lines) + "\n"
    vip = ["# Important people", "", "schema_version: 1", ""]
    for r in con.execute("SELECT name, key, notes FROM people WHERE user_id=? AND importance='vip' ORDER BY name", (user_id,)):
        vip.append(f"- {r[0]} <{r[1]}>" + (f" — {r[2]}" if r[2] else ""))
    files["vip-people.md"] = "\n".join(vip) + "\n"
    return files


def parse_sender_rules(md: str) -> list[tuple]:
    """Strict: returns [(match_type, pattern, treatment, note, sender)]; raises ValueError on a malformed rule line."""
    out = []
    for n, line in enumerate(md.splitlines(), 1):
        if not line.strip().startswith("- "):
            continue
        m = RULE_LINE.match(line.replace("(disabled)", ""))
        if not m:
            raise ValueError(f"line {n}: not a sender rule: {line.strip()}")
        if m[2] and m[1] != "text":
            raise ValueError(f"line {n}: only a text rule can name a sender: {line.strip()}")
        out.append((m[1], clean_pattern(m[1], m[3]), m[4], (m[5] or "").strip() or None, clean_sender(m[2] or "")))
    return out
