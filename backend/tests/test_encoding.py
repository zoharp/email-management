"""Source files stay clean UTF-8 (R181): no BOM, and no text garbled by reading UTF-8 as Windows-1252 (e.g. a file
rewritten through Windows PowerShell Get-Content / Set-Content turns ▾ into "â–¾" and 🗑 into "ðŸ—‘")."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DIRS = [ROOT / "frontend" / "src", ROOT / "backend" / "app", ROOT / "user-manual"]
EXT = {".js", ".jsx", ".css", ".py", ".sql", ".md", ".html", ".json"}
# UTF-8 lead bytes read as cp1252, followed by a continuation byte read the same way
CONT = "".join(bytes([b]).decode("cp1252", errors="ignore") for b in range(0x80, 0xC0))
GARBLED = re.compile(f"(?:[âÃ][{re.escape(CONT)}]|ðŸ|ï¼|ï»¿|Â[·©®°±])")


def files():
    for d in DIRS:
        for p in d.rglob("*"):
            if p.suffix in EXT and p.is_file() and "node_modules" not in p.parts and "__pycache__" not in p.parts:
                yield p


def test_no_bom_and_no_garbled_text():
    bad = []
    for p in files():
        raw = p.read_bytes()
        if raw.startswith(b"\xef\xbb\xbf"):
            bad.append(f"{p.relative_to(ROOT)}: UTF-8 BOM")
            continue
        text = raw.decode("utf-8")
        for n, line in enumerate(text.splitlines(), 1):
            m = GARBLED.search(line)
            if m:
                bad.append(f"{p.relative_to(ROOT)}:{n}: {m.group(0)!r}")
                break
    assert not bad, "Garbled or BOM files:\n" + "\n".join(bad)


def test_the_check_catches_garbled_text():
    assert GARBLED.search("▾".encode("utf-8").decode("cp1252"))
    assert GARBLED.search("·".encode("utf-8").decode("cp1252"))
    assert not GARBLED.search("Move to 0. Handled ▾ ＋ Rule → · ✓ 🗑")
