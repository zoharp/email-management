"""To / Cc shown under From, my address marked (R240)."""
import sqlite3

from app import recipients


def _db():
    con = sqlite3.connect(":memory:")
    con.executescript("CREATE TABLE people (id INTEGER PRIMARY KEY, name TEXT);"
                      "CREATE TABLE person_emails (person_id INTEGER, email TEXT);"
                      "INSERT INTO people VALUES (1, 'Dana Levi');"
                      "INSERT INTO person_emails VALUES (1, 'dana@acme.com');")
    return con


def test_listing_names_and_me():
    r = recipients.listing(_db(), '["Me@Mine.com", "dana@acme.com"]', '["x@y.com"]', {"me@mine.com"})
    assert r["to"] == [{"email": "me@mine.com", "name": None, "me": True},
                       {"email": "dana@acme.com", "name": "Dana Levi", "me": False}]
    assert r["cc"] == [{"email": "x@y.com", "name": None, "me": False}]


def test_listing_empty():
    assert recipients.listing(_db(), None, "[]", set()) == {"to": [], "cc": []}
