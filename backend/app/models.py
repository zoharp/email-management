"""Which Claude model each feature uses (D81). Chosen per feature in Settings → Claude models, kept in `settings`.

- Order: the user's choice (`settings.model_<feature>`) → the feature's env var → the default below.
- Defaults (D87, user 2026-12-06 "ok, allow me to replace in settings"): Review card summaries on Haiku 5.5 (a topic +
  one sentence, many per day), Conversation brief on Sonnet 5.5 (the biggest cost on Opus); other bulk work on Sonnet,
  Topic briefs keep Opus. Any feature can be switched in Settings (*All back to Opus*, *Defaults*).
- Haiku 5.5 has no server-side fallback, so its calls go without `fallbacks` (a decline is just a decline).
"""
from __future__ import annotations

import os

OPUS, SONNET, HAIKU = "claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5"
CHOICES = [
    {"id": OPUS, "name": "Opus 5.5", "note": "Writes best: careful reading of long, tangled conversations. The most expensive "
     "($4 in / $20 out per million tokens)."},
    {"id": SONNET, "name": "Sonnet 5.5", "note": "Very good for most work at half the price of Opus ($2 / $10)."},
    {"id": HAIKU, "name": "Haiku 5.5", "note": "Fast and about 1/20 of Sonnet's price ($0.10 / $0.50). Good for short, "
     "simple jobs; weaker on long or subtle mail. If it declines an email, nothing else tries it."},
]
# feature: (label, env var, default)
FEATURES = {
    "summaries":   ("Review card summaries", "SUMMARY_MODEL", HAIKU),
    "assistant":   ("My assistant", "ASSISTANT_MODEL", SONNET),
    "orgsort":     ("Suggested company types", "ORGSORT_MODEL", SONNET),
    "draft":       ("Reply drafts", "DRAFT_MODEL", SONNET),
    "brief":       ("Conversation brief", "BRIEF_MODEL", SONNET),
    "topic_brief": ("Topic briefs", "TOPIC_MODEL", OPUS),
    "customer_brief": ("Customer summary", "CUSTOMER_MODEL", SONNET),
    "person_brief": ("Person summary", "PERSON_MODEL", SONNET),
    "deal_brief":  ("Prospect deal summary", "DEAL_MODEL", SONNET),
    "coach":       ("Writing guide suggestions", "COACH_MODEL", SONNET),
    "topic_facts": ("Key facts from an analysis", "TOPIC_FACTS_MODEL", SONNET),
    "source_describe": ("Data source descriptions", "SOURCE_MODEL", HAIKU),
    "search":      ("Search questions", "SEARCH_MODEL", HAIKU),
}
# What each feature does and which model fits it: shown under its menu in Settings
HINTS = {
    "summaries": "The topic and one line on each Review card. Runs by itself for many cards a day, so price matters most: "
                 "Haiku is enough. Try Sonnet if the lines miss the point.",
    "assistant": "Reads new mail for the instructions in My assistant that need Claude. Runs after every scan, under its "
                 "own daily cap. Sonnet; Haiku if your instructions are simple.",
    "orgsort": "Suggests a type for each company (Ask Claude on Customers). Only when you click. Sonnet; Haiku is often enough.",
    "draft": "Writes a reply draft in your style. Only when you click. Sonnet; Opus for important customers if the "
             "drafts need fewer edits.",
    "brief": "The conversation summary (status, for you, facts, timeline) on an open card. Your biggest cost on Opus. "
             "Sonnet reads long threads well; Opus only if Sonnet misses things. Haiku can miss details in long threads.",
    "topic_brief": "A topic's cited brief over many conversations. Rare and long, so quality matters most: Opus.",
    "person_brief": "What to know about an outside person, on their page, from a year of your mail with them. Written "
                    "when you first open the person, then kept up to date under the daily limit. Sonnet; Haiku is often enough.",
    "coach": "Suggests changes to your writing guide from the comments you give AI drafts and the edits you make before "
             "sending. On click, or by itself after 5 new comments under the daily limit. Sonnet.",
    "topic_facts": "Picks short key-fact lines out of an AI wizard result for you to tick and keep (Topic → AI wizard → "
                   "Pick key facts). Only when you click; a short call. Sonnet; Haiku is often enough.",
    "source_describe": "A short search description + keywords for a link you keep as a data source, from its name, your "
                       "words and the email line it came from (the link is never opened). Right after you save one, or "
                       "on Describe. A tiny call: Haiku.",
    "search": "Reads a search question (Search → Read as a question → AI) into filters: customer, person, dates, "
              "and the words to look for. Only the question is sent, never your mail. A tiny call: Haiku.",
    "deal_brief": "The Deal tab of a prospect: what is sold, the terms on the table and how they changed, from the deal "
                  "lines of all their mail. Written when you open the tab, then kept up to date under the daily limit. Sonnet.",
    "customer_brief": "The summary on a customer's page, from a year of their conversations. Written when you open the "
                      "page, then kept up to date by itself under the daily limit. Sonnet.",
}
_IDS = {c["id"] for c in CHOICES}


def default(feature: str) -> str:
    _, env, dflt = FEATURES[feature]
    v = (os.getenv(env) or "").strip()
    return v or dflt


def model_for(con, user_id, feature: str) -> str:
    if con is not None and user_id is not None:
        r = con.execute("SELECT value FROM settings WHERE user_id=? AND key=?", (user_id, f"model_{feature}")).fetchone()
        if r and r[0] in _IDS:
            return r[0]
    return default(feature)


def call_kw(model: str) -> dict:
    """model + the fallback beta where the model has one (Opus, Sonnet); Haiku goes without."""
    if model == HAIKU:
        return {"model": model}
    return {"model": model, "betas": ["server-side-fallback-2026-07-01"], "fallbacks": "default"}


def kw(con, user_id, feature: str) -> dict:
    return call_kw(model_for(con, user_id, feature))


def status(con, user_id) -> dict:
    return {"choices": CHOICES, "features": [
        {"id": f, "name": lbl, "model": model_for(con, user_id, f), "default": default(f), "hint": HINTS.get(f, "")}
        for f, (lbl, _, _) in FEATURES.items()]}


def save(con, user_id, body: dict) -> dict:
    """body: {feature: model_id} for some features, or {"all": model_id}; "default" drops the user's choice."""
    pick = body.get("all")
    items = {f: pick for f in FEATURES} if pick else {k: v for k, v in body.items() if k in FEATURES}
    for f, m in items.items():
        if m == "default":
            con.execute("DELETE FROM settings WHERE user_id=? AND key=?", (user_id, f"model_{f}"))
        elif m in _IDS:
            con.execute("INSERT INTO settings(user_id,key,value) VALUES (?,?,?) ON CONFLICT(user_id,key) DO UPDATE SET value=excluded.value",
                        (user_id, f"model_{f}", m))
        else:
            raise ValueError(f"Unknown model: {m}")
    return status(con, user_id)
