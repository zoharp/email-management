"""Company name, website and logo, read from the company's own website (022, D56).

Only the company's own site is asked (no logo service, so nobody receives the customer list). Automatic for companies
that have a type (never Unsorted or Newsletter: those domains can be spam); any company on the user's click. Web content
is data: the page gives a name and an icon, nothing else. Private / local addresses are refused, also after a redirect.
"""
import ipaddress
import json
import re
import socket
import threading
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

MAX_PAGE, MAX_LOGO, RETRY_DAYS = 1_500_000, 300_000, 7
AUTO_SKIP = ("unknown", "newsletter", "internal")
GENERIC = {"home", "homepage", "home page", "welcome", "index", "login", "website", "my site", "error"}
BLOCKED = re.compile(r"for sale|parked|just a moment|access denied|forbidden|not found|attention required", re.I)
SECOND_LEVEL = {"co", "com", "org", "net", "ac", "gov", "edu", "muni"}
# No product name or contact here: outside sites must not learn who is asking.
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; SitePreview/1.0)", "Accept-Language": "en"}
PLAIN_UA = {"User-Agent": "SitePreview/1.0"}        # some servers hang up on the "Mozilla … compatible" form


class SiteError(ValueError):
    pass


# ---------- web ----------
def _check_public(url):
    try:
        u = urlsplit(url)
        port = u.port
    except ValueError:
        raise SiteError("Bad address")
    if u.scheme not in ("http", "https") or not u.hostname or port not in (None, 80, 443) or u.username:
        raise SiteError("Only public web addresses")
    try:
        infos = socket.getaddrinfo(u.hostname, None)
    except (OSError, UnicodeError):
        raise SiteError("No such website")
    if not infos or any(not ipaddress.ip_address(i[4][0].split("%")[0]).is_global for i in infos):
        raise SiteError("Only public web addresses")


def fetch(url, limit):
    """(final url, status, bytes). A server that hangs up without an answer is asked once more, with a plain name."""
    import httpx
    try:
        return _fetch(url, limit)
    except httpx.RemoteProtocolError:
        return _fetch(url, limit, PLAIN_UA)


def _fetch(url, limit, extra=None):
    """Follows at most 5 redirects, each one checked; stops at `limit` bytes."""
    import httpx
    with httpx.Client(timeout=httpx.Timeout(10, connect=6), headers={**HEADERS, **(extra or {})}, follow_redirects=False, trust_env=False) as c:
        for _ in range(6):
            _check_public(url)
            with c.stream("GET", url) as r:
                if r.is_redirect and r.headers.get("location"):
                    url = urljoin(url, r.headers["location"])
                    continue
                data = b""
                for chunk in r.iter_bytes(65536):
                    data += chunk
                    if len(data) > limit:
                        break
                return url, r.status_code, data[:limit + 1]
    raise SiteError("Too many redirects")


class _Head(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.meta, self.icons, self.ld, self.title, self._in = {}, [], [], "", None

    def handle_starttag(self, tag, attrs):
        a = {k: v or "" for k, v in attrs}
        if tag == "meta":
            k = (a.get("property") or a.get("name") or "").lower()
            if k and a.get("content"):
                self.meta.setdefault(k, a["content"].strip())
        elif tag == "link" and a.get("href"):
            rel = a.get("rel", "").lower().split()
            if "icon" in rel or any(x.startswith("apple-touch-icon") for x in rel):
                m = re.match(r"(\d+)x\d+", a.get("sizes", "").lower())
                size = int(m[1]) if m else (180 if "icon" not in rel else 0)
                if ".svg" in a["href"].lower():
                    size = max(size, 128)
                self.icons.append((size, a["href"]))
        elif tag == "script" and "ld+json" in a.get("type", ""):
            self._in = "ld"
            self.ld.append("")
        elif tag == "title" and not self.title:
            self._in = "title"

    def handle_endtag(self, tag):
        if tag in ("script", "title"):
            self._in = None

    def handle_data(self, data):
        if self._in == "ld":
            self.ld[-1] += data
        elif self._in == "title":
            self.title += data


def _ld_names(blocks):
    out = []

    def walk(x, depth=0):
        if depth > 6:
            return
        if isinstance(x, list):
            for i in x:
                walk(i, depth + 1)
        elif isinstance(x, dict):
            t = x.get("@type")
            types = t if isinstance(t, list) else [t]
            if any(str(y).endswith(("Organization", "Corporation", "Business")) for y in types) and isinstance(x.get("name"), str):
                out.append(x["name"])
            walk(x.get("@graph"), depth + 1)
    for b in blocks:
        try:
            walk(json.loads(b))
        except (ValueError, RecursionError):
            pass
    return out


def _squash(s):
    return re.sub(r"[^a-z0-9]+", "", s.lower())


def base_domain(d):
    """mail.acme.com -> acme.com, mail.acme.co.il -> acme.co.il"""
    p = d.lower().strip(".").split(".")
    n = 3 if len(p) > 2 and len(p[-1]) == 2 and p[-2] in SECOND_LEVEL else 2
    return ".".join(p[-n:])


def pick_name(head, domain, same_site=True):
    """The company's name as its site writes it. A name that looks like the domain wins; otherwise what the site
    declares (never a page title, which is often a slogan)."""
    label = _squash(base_domain(domain).split(".")[0])
    declared = _ld_names(head.ld) + [head.meta.get(k, "") for k in ("og:site_name", "application-name",
                                                                    "apple-mobile-web-app-title")]
    titles = re.split(r"\s+[|\-–—:·•]\s+|\s*\|\s*|:\s+", " ".join(head.title.split()))
    titles += re.split(r"\s+[|\-–—:·•]\s+", head.meta.get("og:title", ""))

    def clean(s):
        s = " ".join(s.replace("�", "").split()).strip(" |-–—")
        return s if 1 < len(s) <= 60 and s.lower() not in GENERIC and "_" not in s and not BLOCKED.search(s) else ""

    def looks_like(s):
        q = _squash(re.sub(r"\.(com|org|net|io|ai|co)\b", "", s.lower()))
        return len(q) >= 2 and (q == label or (len(label) >= 3 and label in q and len(q) <= 2.5 * len(label) + 6)
                                or (len(q) >= 4 and label.startswith(q)))
    declared = [c for c in map(clean, declared) if c]
    for c in declared + [c for c in map(clean, titles) if c]:
        if looks_like(c):
            return c
    return declared[0] if declared and same_site else None


def image_type(b):
    if b[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if b[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if b[:4] == b"GIF8":
        return "image/gif"
    if b[:4] == b"RIFF" and b[8:12] == b"WEBP":
        return "image/webp"
    if b[:4] == b"\x00\x00\x01\x00":
        return "image/x-icon"
    if re.match(rb"(\xef\xbb\xbf)?\s*(<\?xml|<!--|<!doctype svg|<svg)", b[:200], re.I) and b"<svg" in b[:4000]:
        return "image/svg+xml"
    return None


def look_up(domain, website=None, get=fetch):
    """{name, website, logo, logo_type, error} from the company's own site."""
    out = {"name": None, "website": None, "logo": None, "logo_type": None, "error": None}
    base = base_domain(domain)
    tries = [website] if website else [f"https://www.{base}/", f"https://{base}/", f"http://www.{base}/"]
    head, page = _Head(), None
    for u in tries:
        try:
            final, status, data = get(u, MAX_PAGE)
        except Exception as e:  # noqa: BLE001 — unreachable, bad certificate, refused: try the next address
            out["error"] = str(e)[:200] if isinstance(e, SiteError) else "The website did not answer"
            continue
        page, out["error"] = final, None
        s = urlsplit(u)
        out["website"] = website or f"{s.scheme}://{s.netloc}/"
        if status < 400:
            m = re.search(rb"charset=[\"']?([\w-]+)", data[:3000], re.I)
            try:
                text = data.decode(m[1].decode() if m else "utf-8", "replace")
            except LookupError:
                text = data.decode("utf-8", "replace")
            try:
                head.feed(text)
            except Exception:  # noqa: BLE001 — broken HTML: keep what was read
                pass
            same = base_domain(urlsplit(final).hostname or "") == base
            out["name"] = pick_name(head, domain, same or bool(website))
        else:
            out["error"] = f"The website refused to be read ({status})"
        break
    if not page:
        return out
    icons = [h for _, h in sorted(head.icons, key=lambda i: -i[0])[:4]]
    for h in icons + ["/apple-touch-icon.png", "/favicon.ico"]:
        try:
            _, status, b = get(urljoin(page, h), MAX_LOGO)
        except Exception:  # noqa: BLE001 — no such icon
            continue
        t = image_type(b) if status < 400 and 60 < len(b) <= MAX_LOGO else None
        if t:
            out["logo"], out["logo_type"] = b, t
            break
    return out


# ---------- saved ----------
def _domain(con, oid):
    r = con.execute("SELECT d.domain FROM org_domains d JOIN organizations o ON o.id=d.org_id WHERE o.id=? "
                    "ORDER BY d.domain=o.key DESC, length(d.domain), d.domain LIMIT 1", (oid,)).fetchone()
    return r[0] if r else None


def info(con, oid, name):
    """{display_name, website, website_src, site_error, logo (version or None)}. A name typed by the user always wins;
    the site's name only replaces a name that is still the email domain."""
    s = con.execute("SELECT name, website, website_src, logo IS NOT NULL has_logo, checked_at, error FROM org_sites "
                    "WHERE org_id=?", (oid,)).fetchone()
    auto = any(r[0] == name for r in con.execute("SELECT domain FROM org_domains WHERE org_id=?", (oid,)))
    return {"display_name": (s["name"] if s and auto else None) or name, "website": s["website"] if s else None,
            "website_src": s["website_src"] if s else None, "site_error": s["error"] if s else None,
            "logo": (s["checked_at"] or "0") if s and s["has_logo"] else None}


def set_website(con, oid, url):
    """The user typed a website (empty = find it again)."""
    url = (url or "").strip()
    if url and not re.match(r"^[a-z][a-z0-9+.-]*:", url, re.I):
        url = "https://" + url
    if url:
        try:
            u = urlsplit(url)
            ok = u.scheme in ("http", "https") and "." in (u.hostname or "") and not re.search(r"\s", url)
        except ValueError:
            ok = False
        if not ok:
            raise SiteError("Not a web address")
    con.execute("INSERT INTO org_sites(org_id,website,website_src) VALUES (?,?,?) ON CONFLICT(org_id) DO UPDATE SET "
                "website=excluded.website, website_src=excluded.website_src, checked_at=NULL",
                (oid, url or None, "user" if url else None))


def refresh(con, oid, get=fetch):
    """Read one company's site and save what it says. A failed read never removes what was found before."""
    d = _domain(con, oid)
    s = con.execute("SELECT website, website_src FROM org_sites WHERE org_id=?", (oid,)).fetchone()
    typed = s["website"] if s and s["website_src"] == "user" else None
    if not d and not typed:
        return
    r = look_up(d or urlsplit(typed).hostname, typed, get)
    con.execute("INSERT INTO org_sites(org_id,name,website,website_src,logo,logo_type,error,checked_at) "
                "VALUES (?,?,?,NULL,?,?,?,strftime('%Y-%m-%dT%H:%M:%SZ','now')) ON CONFLICT(org_id) DO UPDATE SET "
                "name=COALESCE(excluded.name,name), "
                "website=CASE WHEN website_src='user' THEN website ELSE COALESCE(excluded.website,website) END, "
                "logo_type=CASE WHEN excluded.logo IS NULL THEN logo_type ELSE excluded.logo_type END, "
                "logo=COALESCE(excluded.logo,logo), error=excluded.error, checked_at=excluded.checked_at",
                (oid, r["name"], r["website"], r["logo"], r["logo_type"], r["error"]))


def todo(con, user_id):
    """Companies with a type that were never looked up, or still have no logo after a week. A saved logo is never
    read from the web again on its own."""
    q = ",".join("?" * len(AUTO_SKIP))
    return [r[0] for r in con.execute(
        f"SELECT o.id FROM organizations o LEFT JOIN org_sites s ON s.org_id=o.id WHERE o.user_id=? AND o.kind NOT IN ({q}) "
        "AND EXISTS (SELECT 1 FROM org_domains d WHERE d.org_id=o.id) AND (s.checked_at IS NULL OR "
        f"(s.logo IS NULL AND s.checked_at < strftime('%Y-%m-%dT%H:%M:%SZ','now','-{RETRY_DAYS} days'))) "
        "ORDER BY o.kind='customer' DESC, o.id", (user_id, *AUTO_SKIP))]


class Job:
    """Looks companies up one by one in the background, on its own connection."""
    def __init__(self):
        self.lock, self.state = threading.Lock(), {"running": False, "done": 0, "total": 0}

    def start(self, make_con, user_id):
        with self.lock:
            if self.state["running"]:
                return
            self.state = {"running": True, "done": 0, "total": 0}
        threading.Thread(target=self._run, args=(make_con, user_id), daemon=True).start()

    def _run(self, make_con, user_id):
        con = None
        try:
            con = make_con()
            ids = todo(con, user_id)
            self.state["total"] = len(ids)
            for oid in ids:
                try:
                    refresh(con, oid)
                except Exception:  # noqa: BLE001 — one bad site must not stop the rest
                    pass
                self.state["done"] += 1
        finally:
            if con is not None:
                con.close()
            self.state["running"] = False
