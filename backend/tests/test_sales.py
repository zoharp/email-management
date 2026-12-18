"""Sales finder (R165, D84): selling to new customers goes to the Sales topic; the user's word wins."""
import os

import pytest
from fastapi.testclient import TestClient

from app import sales

ME = "me@orcanos.test"


def m(direction, body, subject="Orcanos for Acme", frm=None, bulk=0):
    return {"direction": direction, "from_email": frm or (ME if direction == "out" else "ann@acme.test"),
            "subject": subject, "body_text": body, "snippet": "", "is_bulk": bulk}


def test_prospect_with_pricing_is_added():
    pts, why = sales.score("prospect", [m("in", "Thanks for the call."), m("out", "Here is our pricing: $14,625 / year.")],
                           "QMS pricing proposal", {"orcanos.test"})
    assert pts >= sales.ADD
    assert any("pricing" in w for w in why) and any("prospect" in w for w in why)


def test_they_ask_for_a_demo():
    pts, _ = sales.score("unknown", [m("in", "We are interested in a demo of your QMS.", subject="QMS")], "", {"orcanos.test"})
    assert sales.SUGGEST <= pts < sales.ADD                  # asked, nothing sent yet: suggested


def test_existing_customer_is_only_suggested():
    pts, why = sales.score("customer", [m("in", "Can you send a quote for 2027?"), m("out", "Attached the quote: $9,000 per year.")],
                           "Renewal quote", {"orcanos.test"})
    assert pts == sales.ADD - 1 and "Already a customer" in why[-1]


def test_not_sales():
    ins = {"orcanos.test"}
    # A supplier's quote to you is a purchase
    assert sales.score("vendor", [m("in", "Can you send a quote?"), m("out", "Our pricing is $5 per user")], "", ins)[0] == 0
    # Someone selling to you, asking nothing
    assert sales.score("unknown", [m("in", "Our pricing: $99/year. Book a call!")], "", ins)[0] == 0
    # You buying (a pool quote): never names Orcanos / QMS / ALM, signature address aside
    assert sales.score("unknown", [m("in", "Please send a quote for weekly cleaning", subject="Pool service"),
                                   m("out", "Quote OK, $120 per month.\nZohar\nwww.orcanos.test", subject="Pool service")], "", ins)[0] == 0
    # The summary alone is not evidence
    assert sales.score("unknown", [m("in", "Hello"), m("out", "Hi")], "pricing proposal", ins)[0] == 0


@pytest.fixture(scope="module")
def client():
    os.environ["GMAIL_MODE"] = "fake"
    from app import main
    with TestClient(main.app) as c:
        yield c


def test_add_and_not_sales(client):
    from app.main import S
    gid = S.con.execute("SELECT gmail_thread_id FROM threads WHERE excluded IS NULL LIMIT 1").fetchone()[0]
    r = client.post(f"/api/sales/{gid}", json={"add": True}).json()
    assert r["status"] == "added"
    assert any(t["title"] == "Sales" for t in client.get("/api/thread-topics").json()[gid])
    client.post(f"/api/sales/{gid}", json={"add": False})
    assert not any(t["title"] == "Sales" for t in client.get("/api/thread-topics").json().get(gid, []))
    # The finder never undoes Not sales, even when everything is read again
    sales.find(S.con, S.mailbox_id, S.user_id, S.internal_domains, again=True)
    assert not any(t["title"] == "Sales" for t in client.get("/api/thread-topics").json().get(gid, []))
    assert S.con.execute("SELECT status FROM sales_marks WHERE gmail_thread_id=?", (gid,)).fetchone()[0] == "no"
    assert client.post("/api/sales/nope", json={"add": True}).status_code == 404


def test_review_shows_sales_question(client):
    from app.main import S
    items = client.get("/api/review", params={"scope": "backlog"}).json()["items"]
    assert all("sales" in i for i in items)
    for i in items:
        if i["sales"]:
            assert i["sales"]["status"] == "suggested" and i["sales"]["reasons"]
    S.con.execute("DELETE FROM sales_marks")
