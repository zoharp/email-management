"""Shared team addresses (support@, info@, sales@ ...) are used by many people, so the People name must not be the name
of whoever happened to send from it first ("Prashant from Orcanos" for support@orcanos.com, R242). Such an address is
named after the team: "Orcanos Support". A display name that already names the team ("SpotHero Support") is kept."""
import re

SHARED = {"support", "info", "sales", "help", "helpdesk", "service", "services", "contact", "office", "admin", "billing",
          "accounts", "accounting", "team", "hello", "marketing", "hr", "jobs", "careers", "security", "legal", "finance",
          "orders", "customerservice", "customercare", "care", "feedback", "inquiries", "enquiries", "rnd", "qa", "it",
          "operations", "ops", "invoices", "payments", "purchasing", "procurement", "partners", "press", "media"}


# "Prashant from Orcanos", "Wade at Zapier", "Marc - WeedPatrol", "Dana | Acme": one person speaking for the team
PERSON_FOR = re.compile(r"^\s*[A-Z][\w'.-]*(?: [A-Z][\w'.-]*)?\s+(?:from|at|@|-|\||–)\s+(.+?)\s*$")
TEAM_WORD = {"hr": "HR", "it": "IT", "qa": "QA", "rnd": "R&D", "hello": "Team", "team": "Team", "info": "Team",
             "contact": "Team", "office": "Office"}


def team_name(email: str, name: str | None) -> str | None:
    """The team name for this address, or None = keep the name as it is. Only a shared address whose sender name is
    one person speaking for the team is renamed ("Prashant from Orcanos" -> "Orcanos Support"); brand names stay."""
    local = (email or "").lower().partition("@")[0]
    m = PERSON_FOR.match(name or "")
    if local not in SHARED or not m:
        return None
    org = m.group(1).strip()
    return f"{org} {TEAM_WORD.get(local, local.capitalize())}"


def fix_people(con, user_id) -> int:
    """Rename people whose only address is a shared one and whose name is a single sender's. Returns how many."""
    n = 0
    for pid, name, email in con.execute(
            "SELECT p.id, p.name, min(pe.email) FROM people p JOIN person_emails pe ON pe.person_id=p.id "
            "WHERE p.user_id=? GROUP BY p.id HAVING count(*)=1", (user_id,)).fetchall():
        new = team_name(email, name)
        if new and new != name:
            con.execute("UPDATE people SET name=? WHERE id=?", (new, pid))
            n += 1
    return n
