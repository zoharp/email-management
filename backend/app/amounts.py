"""Full amounts in AI summaries (R208): "19K EUR" → "19,000 EUR", "€1.5M" → "€1,500,000", so money is never missed.

`RULE` goes into every summary prompt (conversation brief, Review summary, customer / person summary, deal, topic
brief, key facts from an analysis). `full()` fixes what the model still writes short, on save; only an amount next
to a currency (symbol or code) is changed: "30K users" stays. `fix_saved()` runs once at start over saved summaries.
"""
import re

RULE = ("Write amounts in full with their currency, never with K or M: 19,000 EUR (not 19K EUR), "
        "$1,500,000 (not $1.5M). Write dates in full, with the year when it is known.")

CUR = r"(?:US\$|\$|€|£|₪)"
CODE = r"(?:USD|EUR|GBP|ILS|NIS|euros?|dollars?)"
NUM = r"(\d{1,3}(?:,\d{3})*(?:\.\d+)?|\d+(?:\.\d+)?)"
SUF = r"([KkMm]|[Mm]illion|[Tt]housand)"
# €19K · $ 1.5M · EUR 19K · 19K EUR · 19 K EUR · 1.5 million USD
BEFORE = re.compile(rf"(?<![\w.])((?:{CUR}|{CODE}\s)\s?){NUM}\s?{SUF}(?![\w])")
AFTER = re.compile(rf"(?<![\w.,$€£₪]){NUM}\s?{SUF}(\s?{CODE})(?![\w])")
FIX_KEY = "amounts_fix_v1"


def _value(num: str, suf: str) -> str:
    n = float(num.replace(",", "")) * (1_000 if suf[0] in "Kkt" or suf.lower() == "thousand" else 1_000_000)
    if abs(n - round(n)) > 1e-6:
        return f"{n:,.2f}"
    return f"{int(round(n)):,}"


def full(text):
    """The text with short amounts next to a currency written in full. Anything else is left as it is."""
    if not text or not isinstance(text, str):
        return text
    text = BEFORE.sub(lambda m: m.group(1) + _value(m.group(2), m.group(3)), text)
    return AFTER.sub(lambda m: _value(m.group(1), m.group(2)) + m.group(3), text)


# Saved summaries: (table, key column, text columns)
SAVED = [("thread_briefs", "thread_id", ["brief_json"]), ("org_briefs", "org_id", ["brief_json"]),
         ("org_deals", "org_id", ["deal_json"]), ("person_briefs", "person_id", ["brief_json"]),
         ("thread_summaries", "thread_id", ["gist"]), ("topics", "id", ["brief_md", "brief_json"])]


def fix_saved(con, user_id) -> int:
    """Once (settings `amounts_fix_v1`): short amounts in every saved summary written in full. Plain text only, no AI.
    Returns the rows changed."""
    from .db import Tx
    try:
        if con.execute("SELECT 1 FROM settings WHERE user_id=? AND key=?", (user_id, FIX_KEY)).fetchone():
            return 0
    except Exception:
        return 0
    changed = 0
    with Tx(con):
        for table, key, cols in SAVED:
            try:
                rows = con.execute(f"SELECT {key}, {', '.join(cols)} FROM {table}").fetchall()
            except Exception:
                continue                                  # table not there in an old database
            for r in rows:
                new = [full(r[c]) for c in cols]
                if any(n != r[c] for n, c in zip(new, cols)):
                    con.execute(f"UPDATE {table} SET {', '.join(c + '=?' for c in cols)} WHERE {key}=?", (*new, r[key]))
                    changed += 1
        con.execute("INSERT OR REPLACE INTO settings(user_id, key, value) VALUES (?, ?, ?)", (user_id, FIX_KEY, str(changed)))
    return changed
