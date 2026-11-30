"""Help (user-manual/HELP.md) is split into pages by Help.jsx; every in-app link must open a page that exists."""
import re
from pathlib import Path

HELP = (Path(__file__).resolve().parents[2] / "user-manual" / "HELP.md").read_text(encoding="utf-8")


def slug(title):
    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")


def test_help_pages_are_unique_and_links_resolve():
    slugs = [slug(t) for t in re.findall(r"^## (.*)", HELP, re.M)]
    assert len(slugs) == len(set(slugs))
    links = re.findall(r"\]\(#/help/([\w-]+)\)", HELP)
    assert links and not [x for x in links if x not in slugs]


def test_help_does_not_claim_google_blocks_sending():
    # gmail.modify can send; the guarantee is that the app has no send code (test_safety.py).
    assert "cannot\n  send" not in HELP and "cannot send or write drafts" not in HELP
