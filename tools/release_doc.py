"""The mechanical part of a release ("document" = always a release, D47) — no AI file reading needed.

    python tools/release_doc.py --title "Search reads your question" --notes-file C:/tmp/notes.txt \
        --summary "Search by question: Off / Local / AI (R238)."            # dry run: prints what it would do
    python tools/release_doc.py ... --apply                                    # writes the files

--notes-file: one customer-facing note per line (plain English, product only). --summary: the one-line
CLAUDE.md / VERSION_HISTORY text. --version: default = next patch after release_notes.json's newest entry.

With --apply it:
1. adds the release_notes.json entry (newest first),
2. sets the version in backend/app/main.py, frontend/package.json (+ package-lock.json top),
3. renames `## Unreleased` in CHANGELOG.md to `## <version> (<date>)` and opens a new empty `## Unreleased`,
4. replaces the CLAUDE.md *Current version* line and adds that line to design/docs/VERSION_HISTORY.md,
5. runs tests/test_version.py.
Written 2026-12-17 after traceability-matrix/tools/release_doc.py (token saving: the AI writes only the text).
"""
import argparse
import datetime
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NOTES = ROOT / "release_notes.json"
MAIN = ROOT / "backend/app/main.py"
PKG = ROOT / "frontend/package.json"
LOCK = ROOT / "frontend/package-lock.json"
CHANGELOG = ROOT / "CHANGELOG.md"
CLAUDE = ROOT / "CLAUDE.md"
HISTORY = ROOT / "design/docs/VERSION_HISTORY.md"
VLINE = re.compile(r"^- \*\*App:\*\* `[\d.]+`.*$", re.M)


def rd(p):
    return p.read_text(encoding="utf-8")


def wr(p, t):
    p.write_text(t, encoding="utf-8", newline="\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--title", required=True)
    ap.add_argument("--notes-file", required=True)
    ap.add_argument("--summary", required=True)
    ap.add_argument("--version")
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()

    notes = json.loads(rd(NOTES))
    old = notes[0]["version"]
    if a.version:
        new = a.version
    else:
        x, y, z = (int(n) for n in old.split("."))
        new = f"{x}.{y}.{z + 1}"
    if any(n["version"] == new for n in notes):
        sys.exit(f"FAIL: {new} is already in release_notes.json (another session took it?)")
    today = datetime.date.today().isoformat()
    lines = [l.strip() for l in rd(Path(a.notes_file)).splitlines() if l.strip()]
    if not lines:
        sys.exit("FAIL: no notes in --notes-file")

    cl = rd(CHANGELOG)
    if "## Unreleased\n" not in cl:
        sys.exit("FAIL: CHANGELOG.md has no '## Unreleased' section")
    claude = rd(CLAUDE)
    m = VLINE.search(claude)
    if not m:
        sys.exit("FAIL: CLAUDE.md Current version line not found")

    print(f"Release {old} -> {new} ({today}): {a.title}")
    for l in lines:
        print("  note:", l[:110])
    if not a.apply:
        print("Dry run. Add --apply to write.")
        return

    notes.insert(0, {"version": new, "date": today, "title": a.title, "notes": lines})
    wr(NOTES, json.dumps(notes, ensure_ascii=False, indent=2) + "\n")

    wr(MAIN, re.sub(r'^VERSION = "[\d.]+"', f'VERSION = "{new}"', rd(MAIN), count=1, flags=re.M))
    for p in (PKG, LOCK):
        if p.exists():
            wr(p, re.sub(r'"version": "[\d.]+"', f'"version": "{new}"', rd(p), count=2 if p == LOCK else 1))

    cl = cl.replace("## Unreleased\n", f"## Unreleased\n\n## {new} ({today})\n", 1)
    wr(CHANGELOG, cl)

    old_line = m.group(0)
    wr(CLAUDE, claude.replace(old_line, f"- **App:** `{new}` ({today}). {a.summary}", 1))
    hist = rd(HISTORY)
    entry = f"- {new} ({today}): {a.summary}\n"
    hist = hist.replace("### Current version\n", "### Current version\n" + entry, 1) if "### Current version\n" in hist else hist + entry
    wr(HISTORY, hist)
    print("[OK] release_notes.json, main.py, package.json, CHANGELOG.md, CLAUDE.md, VERSION_HISTORY.md")

    py = ROOT / "backend/.venv/Scripts/python.exe"
    if not py.exists():
        print("[SKIP] backend/.venv not found: run tests/test_version.py yourself")
        return
    r = subprocess.run([str(py), "-m", "pytest", "-q", "tests/test_version.py"],
                       cwd=ROOT / "backend", capture_output=True, text=True)
    print(r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr[-500:])
    sys.exit(r.returncode)


if __name__ == "__main__":
    main()
