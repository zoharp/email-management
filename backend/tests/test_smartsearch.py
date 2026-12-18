"""R238: search by question — local reading (CRM names, dates, filler) or AI reading (stub Claude), cost per search."""
import datetime as dt
import os
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app import smartsearch

TODAY = dt.date(2026, 11, 12)


@pytest.fixture(scope="module")
def client():
    os.environ["GMAIL_MODE"] = "fake"
    from app import main
    with TestClient(main.app) as c:
        yield c


def test_dates():
    a, b, rest, label = smartsearch.parse_dates("sandbox last month", TODAY)
    assert (a, b, rest) == (dt.date(2026, 10, 1), dt.date(2026, 11, 1), "sandbox")
    a, b, _, _ = smartsearch.parse_dates("pricing since october", TODAY)
    assert a == dt.date(2026, 10, 1) and b is None
    a, b, _, _ = smartsearch.parse_dates("invoices in december", TODAY)      # December not reached yet: last year
    assert (a, b) == (dt.date(2025, 12, 1), dt.date(2026, 1, 1))
    a, b, _, _ = smartsearch.parse_dates("audit q3", TODAY)
    assert (a, b) == (dt.date(2026, 7, 1), dt.date(2026, 10, 1))
    a, b, _, _ = smartsearch.parse_dates("x in the last 7 days", TODAY)
    assert a == TODAY - dt.timedelta(7) and b is None


def test_local_question_filters_to_the_customer(client):
    r = client.get("/api/search", params={"q": "find me emails from halden (customer) that talk about invoice",
                                          "ask": "local"}).json()
    p = r["plan"]
    assert [o["name"] for o in p["orgs"]] == ["Halden Surgical"] and p["about"] == "invoice"
    assert r["results"] and all(x["org"] == "Halden Surgical" for x in r["results"])
    assert any("invoice" in x["subject"].lower() for x in r["results"])
    assert r["cost"]["engine"] == "local" and r["cost"]["usd"] == 0 and "today" in r


def test_local_filters_only_lists_newest(client):
    r = client.get("/api/search", params={"q": "all mail from meridian", "ask": "local"}).json()
    assert r["results"] and {x["org"] for x in r["results"]} == {"Meridian Orthopedics"}
    assert {x["match"] for x in r["results"]} == {"filter"}
    ms = [x["internal_ms"] for x in r["results"]]
    assert ms == sorted(ms, reverse=True)


def test_type_word_without_a_name_filters_by_type(client):
    r = client.get("/api/search", params={"q": "customers that asked about renewal", "ask": "local"}).json()
    assert r["plan"]["kind"] == "customer" and r["plan"]["about"] == "asked renewal"


def test_off_is_the_old_search(client):
    r = client.get("/api/search", params={"q": "invoice"}).json()
    assert r["plan"] is None and r["cost"] == {"engine": "off", "usd": 0.0} and r["results"]


def test_to_filter(client):
    r = client.get("/api/search", params={"q": "to:haldensurgical.test invoice"}).json()
    assert r["results"]
    none = client.get("/api/search", params={"q": "to:nobody.test invoice"}).json()
    assert none["results"] == []


class StubClient:
    def __init__(self):
        self.calls = 0
        self.beta = SimpleNamespace(messages=SimpleNamespace(parse=self.parse))

    def parse(self, **kw):
        self.calls += 1
        assert "<question>" in kw["messages"][0]["content"] and "Halden" not in kw["system"][0]["text"]
        out = smartsearch.Reading(companies=["Halden"], people=[], company_type=None, after="2026-10-01", before=None,
                                  direction="any", about="invoice question", keywords=["invoice", "invoices", "billing"])
        return SimpleNamespace(parsed_output=out, stop_reason="end_turn", model="claude-haiku-5-5",
                               usage=SimpleNamespace(input_tokens=400, output_tokens=100, cache_read_input_tokens=0,
                                                     cache_creation_input_tokens=0, server_tool_use=None))


def test_ai_reading_costs_once_and_is_tracked(client, monkeypatch):
    stub = StubClient()
    monkeypatch.setattr(smartsearch, "CLIENT_FACTORY", lambda: stub)
    smartsearch._CACHE.clear()
    q = {"q": "anything halden wrote about invoices since october", "ask": "ai"}
    r = client.get("/api/search", params=q).json()
    assert r["cost"]["engine"] == "ai" and r["cost"]["usd"] == pytest.approx((400 * 0.10 + 100 * 0.50) / 1e6)
    assert r["plan"]["orgs"][0]["name"] == "Halden Surgical" and r["plan"]["after"] == "2026-10-01"
    assert r["results"] and all(x["org"] == "Halden Surgical" for x in r["results"])
    assert r["today"]["searches"] >= 1 and r["today"]["usd"] > 0
    again = client.get("/api/search", params={**q, "mode": "exact"}).json()        # same question: no second call
    assert stub.calls == 1 and again["cost"]["usd"] == 0 and again["cost"]["reused"]


def test_ai_without_key_falls_back_to_local(client, monkeypatch):
    monkeypatch.setattr(smartsearch, "CLIENT_FACTORY", None)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    smartsearch._CACHE.clear()
    r = client.get("/api/search", params={"q": "halden invoice", "ask": "ai"}).json()
    assert r["cost"]["engine"] == "local" and "AI not used" in r["cost"]["note"]


def test_customer_filter_by_name_or_domain(client):
    by_name = client.get("/api/search", params={"q": "customer:halden invoice"}).json()
    by_domain = client.get("/api/search", params={"q": "customer:haldensurgical.test invoice"}).json()
    assert by_name["results"] and {x["org"] for x in by_name["results"]} == {"Halden Surgical"}
    assert {x["gmail_thread_id"] for x in by_domain["results"]} == {x["gmail_thread_id"] for x in by_name["results"]}
    two = client.get("/api/search", params={"q": "Customer:Halden_Surgical invoice"}).json()    # a name with a space
    assert {x["org"] for x in two["results"]} == {"Halden Surgical"}


def test_suggest(client):
    c = client.get("/api/search/suggest", params={"field": "customer", "q": "hald"}).json()
    assert c[0]["label"] == "Halden Surgical" and c[0]["value"] == "haldensurgical.test"
    c2 = client.get("/api/search/suggest", params={"field": "customer", "q": "haldensurg"}).json()
    assert c2[0]["label"] == "Halden Surgical"
    p = client.get("/api/search/suggest", params={"field": "from", "q": "halden"}).json()   # by address
    assert p and all("@" in x["value"] for x in p)
    assert client.get("/api/search/suggest", params={"field": "subject", "q": "x"}).status_code == 400


def test_suggest_hides_tracking_addresses():
    from app.main import _machine_address
    for junk in ("1axc7q5rrbificv9e6gs82fwe9uoae8ejvvl1j-zoharp=orcanos.com@bf04.na2.hubspotemail.net",
                 "1axdo3fuuh50ffjp8y6o89y1sfg90t49tb2yqf-zoharp=orcanos.com@26740822m.e.bitly.com",
                 "bounce-123@mail.sendgrid.net"):
        assert _machine_address(junk), junk
    for real in ("zoharp@orcanos.com", "oprice@haldensurgical.test", "john.smith@acme.com", "dana2@x.io"):
        assert not _machine_address(real), real
