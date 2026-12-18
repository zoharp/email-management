---
name: document
description: Orcanos Mail "document" / "document internal" — brief → one Sonnet agent writes the docs → two scripts release. Use when the user says "document" in this project.
---

Small change (≤2 files of docs) → do it inline, no agent. Otherwise:

1. **Brief** (main chat, one line per change): what · why / user's words · files · R/D number · user-visible yes/no.
2. **One `Agent`, `model: "sonnet"`**, prompt = brief + this paragraph:
   > Repo c:\AI Projects\email-management. Read `git diff` of the files named. Grep, never read whole: REQUIREMENTS_LOG.md,
   > DECISIONS.md, user-manual/HELP.md. Edit tool only (no PowerShell Set-Content). Update: REQUIREMENTS_LOG (R row),
   > DECISIONS (only if decided), design/docs/CODE_MAP.md row, OPEN_WORK.md, HELP.md + screen `<Hint>` if users see it,
   > a backend test if behaviour changed, memory projects_index.md line. Don't touch CHANGELOG, release_notes, versions.
   > Return only: changed files list; one changelog bullet per change; release title + one plain line per user-visible
   > change + one-line summary.
3. **Scripts:** `python tools/add_changelog.py --body "…"` per bullet; then `python tools/release_doc.py --title "…"
   --notes-file <scratchpad>/n.txt --summary "…" --apply` (it bumps all four places and runs test_version).
4. Glance at the agent's file list vs the brief; report in 3–5 lines. No push.

**document internal:** step 1–2 without HELP / hints / release notes; step 3 = `add_changelog.py` only. Usually inline.
