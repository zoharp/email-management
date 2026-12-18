# Token saving — Claude Code sessions on this project (2026-12-17)

Copied from traceability-matrix. Full guide with the reasons and measurements:
`c:\AI Projects\traceability-matrix\design\docs\TOKEN_SAVING.html`.

## Already on for every project (global, nothing to do here)
- `~/.claude/hooks/token_guard.py`: "Chat size: N k tokens" on every message (warn 150k, stop 300k), blocks reading a
  text file over 250 KB whole, warns on pastes over 40,000 characters; CLI status line = model + chat size.
- Auto-compact at 300k (`~/.claude/settings.json` `modelSettings`).
- Unused claude.ai connectors (Apollo, Lusha, Vibe Prospecting, Google Drive, Claude Docs) are off in this project
  (`disabledMcpServers` in `~/.claude.json`). Gmail / Calendar stay (dev-session use only with consent).
- `gmail-api` skill lives in this project's `.claude/skills/`, not globally.
- "Document" = checklist brief → ONE Sonnet helper agent → scripts → check (global `~/.claude/CLAUDE.md`).
  Measured in traceability-matrix: 0.4–1.2M token-equivalents per inline run; ~10× cheaper this way.

## This project
| What | Where |
|---|---|
| Small files that load every chat | `CLAUDE.md` 8.6 KB, `MEMORY.md` 1.8 KB (feature memories in `projects_index.md`, opened on need) |
| Changelog line without reading CHANGELOG.md (125 KB) | `python tools/add_changelog.py --body "…"` |
| Release without reading the files | `python tools/release_doc.py --title … --notes-file … --summary …` then `--apply` (release_notes.json, main.py, package.json/lock, CHANGELOG heading, CLAUDE.md line, VERSION_HISTORY, runs `test_version.py`) |
| "document" / "document internal" | project skill `.claude/skills/document/SKILL.md`: brief → ONE Sonnet agent (ready prompt for this repo) → the two scripts → check |
| Area prefix | a message starting `Search:` / `Review:` / `@CRM` → Grep that area in `CODE_MAP.md` + `OPEN_WORK.md` only |
| Big docs (70–125 KB) | CHANGELOG, REQUIREMENTS_LOG, HELP, DECISIONS, release_notes: Grep the R/D number or area, never read whole |
| Tests | `run_tests.bat`; pytest already runs `-q --tb=short`. Paste back only the failures |

## Habits (user)
- Model by task: Haiku = scripts, deploy, git, small text/CSS fixes · Sonnet = normal features and fixes · Opus = design,
  hard bugs, security. `/effort low` for simple tasks.
- One task per chat; at ~150k say "document internal" and open a new chat. Name the file ("fix X in Review.jsx").
- Paste errors and logs as text; crop screenshots to the part that matters.
- Quick mockups = plain HTML artifact; design rounds → a helper agent.
- Few parallel agents: each one loads CLAUDE.md again.
