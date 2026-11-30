"""One version everywhere: main.py VERSION, frontend/package.json, the newest release_notes.json entry, CLAUDE.md."""
import json
import re
from pathlib import Path

from app.main import VERSION

ROOT = Path(__file__).resolve().parents[2]


def test_version_is_the_same_everywhere():
    assert re.fullmatch(r"\d+\.\d+\.\d+", VERSION)
    pkg = json.loads((ROOT / "frontend" / "package.json").read_text(encoding="utf-8"))
    assert pkg["version"] == VERSION, "frontend/package.json version differs from main.py VERSION"
    notes = json.loads((ROOT / "release_notes.json").read_text(encoding="utf-8"))
    assert notes[0]["version"] == VERSION, "newest release_notes.json entry must be the current version"
    claude = (ROOT / "CLAUDE.md").read_text(encoding="utf-8")
    assert f"**App:** `{VERSION}`" in claude, "CLAUDE.md 'Current version' is out of date"


def test_release_notes_are_newest_first_and_unique():
    notes = json.loads((ROOT / "release_notes.json").read_text(encoding="utf-8"))
    key = lambda v: tuple(int(x) for x in v.split("."))
    versions = [n["version"] for n in notes]
    assert len(versions) == len(set(versions))
    assert versions == sorted(versions, key=key, reverse=True)
    for n in notes:
        assert n["date"] and n["title"] and n["notes"], n["version"]

