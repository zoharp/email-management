"""Add one change to CHANGELOG.md under `## Unreleased` — no AI file reading needed.

    python tools/add_changelog.py --body "Search: X now does Y (R240). `smartsearch.py`, `test_smartsearch.py`."
    python tools/add_changelog.py --body-file C:/tmp/entry.md

- Inserts the text as the newest bullet right under `## Unreleased` (a leading "- " is added if missing;
  continuation lines are indented two spaces).
- The release itself (release note, version bump in the four places, Unreleased → version heading) is
  `tools/release_doc.py`.
Part of the "document" flow (global ~/.claude/CLAUDE.md): the Sonnet helper writes the text, this script places it.
Copied from traceability-matrix/tools/add_changelog.py (2026-12-17) and adapted to this repo's changelog.
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHANGELOG = ROOT / "CHANGELOG.md"
HEAD = "## Unreleased\n"


def bullet(body: str) -> str:
    lines = [l.rstrip() for l in body.strip().splitlines() if l.strip()]
    if not lines:
        sys.exit("FAIL: empty entry")
    first = lines[0] if lines[0].startswith("- ") else "- " + lines[0]
    rest = [l if l.startswith("  ") else "  " + l.lstrip() for l in lines[1:]]
    return "\n".join([first, *rest]) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--body")
    ap.add_argument("--body-file")
    a = ap.parse_args()
    body = Path(a.body_file).read_text(encoding="utf-8") if a.body_file else (a.body or "")

    text = CHANGELOG.read_text(encoding="utf-8")
    at = text.find(HEAD)
    if at < 0:  # no open section: add one above the newest version heading
        first = text.find("\n## ")
        if first < 0:
            sys.exit("FAIL: no '## ' heading in CHANGELOG.md")
        text = text[: first + 1] + HEAD + "\n" + text[first + 1 :]
        at = text.find(HEAD)
    at += len(HEAD)
    entry = bullet(body)
    if entry.strip() in text:
        print("[SKIP] entry already there")
        return
    CHANGELOG.write_text(text[:at] + entry + text[at:], encoding="utf-8", newline="\n")
    print("[OK] CHANGELOG.md: entry added under ## Unreleased")


if __name__ == "__main__":
    main()
