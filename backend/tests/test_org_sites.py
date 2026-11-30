"""Company name, website and logo from the company's own site (022, D56). No network: pages are stubs."""
import pytest

from app import crm, orgsite

PNG = b"\x89PNG\r\n\x1a\n" + b"x" * 200
PAGE = b"""<html><head><title>Better care | GE HealthCare</title><meta property="og:site_name" content="Home">
<link rel="icon" sizes="32x32" href="/s.png"><link rel="apple-touch-icon" href="/big.png"></head></html>"""
D = "gehealthcare.test"
URL = f"https://www.{D}/"


def site(pages):
    def get(url, limit):
        if url not in pages:
            raise OSError("down")
        return url, 200, pages[url]
    return get


GOOD = site({URL: PAGE, URL + "big.png": PNG})


def head(html):
    h = orgsite._Head()
    h.feed(html)
    return h


def _org(env, dom, kind="customer"):
    oid = env.con.execute("INSERT INTO organizations(user_id,key,name,kind) VALUES (?,?,?,?)", (env.uid, dom, dom, kind)).lastrowid
    env.con.execute("INSERT INTO org_domains VALUES (?,?)", (oid, dom))
    return oid


@pytest.fixture
def ge(env):
    return _org(env, D)


def test_name_logo_and_website_from_the_site(env, ge):
    orgsite.refresh(env.con, ge, GOOD)
    i = orgsite.info(env.con, ge, D)
    assert (i["display_name"], i["website"]) == ("GE HealthCare", URL)
    assert i["logo"] and env.con.execute("SELECT logo_type FROM org_sites WHERE org_id=?", (ge,)).fetchone()[0] == "image/png"


def test_typed_name_and_website_win_and_a_failed_read_keeps_what_was_found(env, ge):
    orgsite.refresh(env.con, ge, GOOD)
    orgsite.set_website(env.con, ge, D + "/us")
    orgsite.refresh(env.con, ge, site({}))
    crm.update_org(env.con, env.uid, ge, {"name": "GE"})
    i = orgsite.info(env.con, ge, "GE")
    assert i["display_name"] == "GE" and i["website"] == f"https://{D}/us" and i["logo"] and i["site_error"]


@pytest.mark.parametrize("bad", ["javascript:alert(1)", "ftp://a.com", "nodot", "https://a b.com"])
def test_bad_website_refused(env, ge, bad):
    with pytest.raises(orgsite.SiteError):
        orgsite.set_website(env.con, ge, bad)


@pytest.mark.parametrize("url", ["http://127.0.0.1/", "http://10.0.0.5/", "http://169.254.169.254/", "http://[::1]/",
                                 "http://localhost/", "file:///c:/x", "http://8.8.8.8:8040/"])
def test_private_addresses_refused(url):
    with pytest.raises(orgsite.SiteError):
        orgsite.fetch(url, 1000)


def test_names():
    def p(html, d, **k):
        return orgsite.pick_name(head(html), d, **k)
    assert p("<title>Home - Scopio Labs</title>", "scopiolabs.com") == "Scopio Labs"
    assert p('<meta property="og:site_name" content="Shamir">', "shamir.co.il") == "Shamir"
    assert p('<script type="application/ld+json">{"@graph":[{"@type":"Organization","name":"Acme Ltd"}]}</script>', "xyz.com") == "Acme Ltd"
    assert p("<title>Great software for everyone</title>", "xyz.com") is None
    assert p('<meta property="og:site_name" content="SF_DeRoyalcom"><title>Home | DeRoyal</title>', "deroyal.com") == "DeRoyal"
    assert p("<title>ramp.com is for sale</title>", "ramp.com") is None
    assert p('<meta property="og:site_name" content="BigBuyer">', "xyz.com", same_site=False) is None
    assert orgsite.base_domain("mail.acme.co.il") == "acme.co.il" and orgsite.base_domain("a.b.com") == "b.com"


def test_not_an_image_is_not_a_logo(env, ge):
    orgsite.refresh(env.con, ge, site({URL: PAGE, URL + "big.png": b"<html>" * 50}))
    assert orgsite.info(env.con, ge, D)["logo"] is None


def test_automatic_only_for_companies_with_a_type(env, ge):
    for kind in ("unknown", "newsletter"):
        assert _org(env, kind + "-co.test", kind) not in orgsite.todo(env.con, env.uid)
    assert ge in orgsite.todo(env.con, env.uid)
    orgsite.refresh(env.con, ge, GOOD)
    assert ge not in orgsite.todo(env.con, env.uid)


def test_a_saved_logo_is_never_read_again_by_itself(env, ge):
    orgsite.refresh(env.con, ge, GOOD)
    env.con.execute("UPDATE org_sites SET error='down', checked_at='2020-01-01T00:00:00Z' WHERE org_id=?", (ge,))
    assert ge not in orgsite.todo(env.con, env.uid)
    env.con.execute("UPDATE org_sites SET logo=NULL WHERE org_id=?", (ge,))
    assert ge in orgsite.todo(env.con, env.uid)


def test_a_server_that_hangs_up_is_asked_once_more(monkeypatch):
    import httpx
    calls = []

    def once(url, limit, extra=None):
        calls.append(extra)
        if extra is None:
            raise httpx.RemoteProtocolError("Server disconnected")
        return url, 200, b"ok"
    monkeypatch.setattr(orgsite, "_fetch", once)
    assert orgsite.fetch(URL, 10)[2] == b"ok" and calls == [None, orgsite.PLAIN_UA]


def test_api_shows_the_company_and_serves_the_logo_safely():
    from fastapi.testclient import TestClient
    from app import main
    with TestClient(main.app) as c:
        o = c.get("/api/orgs").json()[0]
        assert o["display_name"] and o["website"] is None
        main.S.con.execute("INSERT INTO org_sites(org_id,logo,logo_type,checked_at) VALUES (?,?,'image/svg+xml','t')", (o["id"], b"<svg/>"))
        r = c.get(f"/api/orgs/{o['id']}/logo")
        assert r.status_code == 200 and "sandbox" in r.headers["content-security-policy"]
        assert "no-cache" in r.headers["cache-control"]
        assert "immutable" in c.get(f"/api/orgs/{o['id']}/logo?v=t").headers["cache-control"]
        assert r.headers["x-content-type-options"] == "nosniff"
        assert c.patch(f"/api/orgs/{o['id']}", json={"website": "acme.com"}).json()["website"] == "https://acme.com"
        assert c.patch(f"/api/orgs/{o['id']}", json={"website": "javascript:1"}).status_code == 400
        assert c.post("/api/orgs-info", json={}).json()["running"] is False      # the demo never goes to the web
