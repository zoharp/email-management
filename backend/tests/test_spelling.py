"""R232: search spelling fixes from the user's own mail."""
import sqlite3
from app import spelling


def _con(words):
    con = sqlite3.connect(":memory:")
    con.execute("CREATE TABLE messages(id INTEGER PRIMARY KEY)")
    con.execute("CREATE VIRTUAL TABLE messages_fts USING fts5(subject, body_text, from_name, tokenize='unicode61 remove_diacritics 2')")
    con.execute("CREATE VIRTUAL TABLE messages_fts_vocab USING fts5vocab(messages_fts, 'row')")
    for i, w in enumerate(words, 1):
        con.execute("INSERT INTO messages(id) VALUES (?)", (i,))
        con.execute("INSERT INTO messages_fts(rowid, subject, body_text, from_name) VALUES (?,?,?,?)", (i, w, "", ""))
    return con


def test_typo_fixed_to_common_word():
    con = _con(["Bedfont quote", "Bedfont renewal", "invoice due", "invoice paid", "verification plan", "verification report"])
    assert spelling.fix(con, "Bedfnot") == "bedfont"          # swapped letters
    assert spelling.fix(con, "invoce") == "invoice"            # missing letter
    assert spelling.fix(con, "verificaton") == "verification"
    assert spelling.fix(con, "invoice") is None                # right already
    assert spelling.fix(con, "inv") is None                    # too short to guess
    assert spelling.fix(con, "zebra") is None                  # nothing close


def test_prefix_of_known_word_is_not_fixed():
    con = _con(["Bedfont quote", "Bedfont renewal"])
    assert spelling.fix(con, "bedf") is None


def test_hebrew_prefix_and_expand():
    con = _con(["בדיקה ראשונה", "בדיקה שנייה"])
    extra, fixed = spelling.expand(con, ["ובדיקה", "בדיקא"])
    assert "בדיקה" in extra["ובדיקה"]
    assert fixed["בדיקא"] == "בדיקה"
