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


def seed(con, user_id):
    for key, title, kind, body in DEFAULT_PAGES:
        con.execute("INSERT OR IGNORE INTO playbook_pages(user_id,key,title,kind,body_md) VALUES (?,?,?,?,?)",
                    (user_id, key, title, kind, body))


class Rules:
    """Loaded once per sync / review run."""

    def __init__(self, con, user_id):
        rows = con.execute("SELECT match_type, pattern, treatment FROM sender_rules WHERE user_id=? AND enabled=1",
                           (user_id,)).fetchall()
        self.email = {r[1].lower(): r[2] for r in rows if r[0] == "email"}
        self.domain = {r[1].lower().lstrip("@"): r[2] for r in rows if r[0] == "domain"}
        self.subject = [(r[1].lower(), r[2]) for r in rows if r[0] == "subject"]
        self.vip_emails = {r[0] for r in con.execute(
            "SELECT pe.email FROM person_emails pe JOIN people p ON p.id=pe.person_id WHERE p.user_id=? AND p.importance='vip'",
            (user_id,))}

    def treatment(self, msg: dict) -> str | None:
        e = (msg.get("from_email") or "").lower()
        if e in self.vip_emails:
            return "important"
        if e in self.email:            # most specific first: email > domain > subject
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
        return None


# ---------- Markdown interchange ----------
RULE_LINE = re.compile(r"^\s*-\s*(email|domain|subject)\s*:\s*(.+?)\s*->\s*(junk|keep|important|handled|trash)\s*(?:#\s*(.*))?$")


def export_markdown(con, user_id) -> dict[str, str]:
    files = {}
    for r in con.execute("SELECT key, body_md FROM playbook_pages WHERE user_id=? ORDER BY id", (user_id,)):
        files[f"{r[0]}.md"] = r[1]
    lines = ["# Sender rules", "", "schema_version: 1", "", "Format: `- <email|domain|subject>: <pattern> -> <treatment>  # note`", ""]
    for r in con.execute("SELECT match_type, pattern, treatment, note, enabled FROM sender_rules WHERE user_id=? ORDER BY match_type, pattern", (user_id,)):
        lines.append(f"- {r[0]}: {r[1]} -> {r[2]}" + (f"  # {r[3]}" if r[3] else "") + ("" if r[4] else "  (disabled)"))
    files["sender-rules.md"] = "\n".join(lines) + "\n"
    vip = ["# Important people", "", "schema_version: 1", ""]
    for r in con.execute("SELECT name, key, notes FROM people WHERE user_id=? AND importance='vip' ORDER BY name", (user_id,)):
        vip.append(f"- {r[0]} <{r[1]}>" + (f" — {r[2]}" if r[2] else ""))
    files["vip-people.md"] = "\n".join(vip) + "\n"
    return files


def parse_sender_rules(md: str) -> list[tuple]:
    """Strict: returns [(match_type, pattern, treatment, note)]; raises ValueError on a malformed rule line."""
    out = []
    for n, line in enumerate(md.splitlines(), 1):
        if not line.strip().startswith("- "):
            continue
        m = RULE_LINE.match(line.replace("(disabled)", ""))
        if not m:
            raise ValueError(f"line {n}: not a sender rule: {line.strip()}")
        out.append((m[1], m[2].strip(), m[3], (m[4] or "").strip() or None))
    return out
