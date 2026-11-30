"""Live read-only adapter: pacing and Google's rate-limit answers, checked offline (no network, no waiting)."""
from types import SimpleNamespace

import pytest

from app.gmail import live


class R:
    def __init__(self, code, body=None, headers=None):
        self.status_code, self._b, self.headers, self.text = code, body or {}, headers or {}, str(body)

    def json(self):
        return self._b

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(self.status_code)


RATE_LIMIT = {"error": {"message": "User-rate limit exceeded.", "errors": [{"reason": "rateLimitExceeded"}]}}


@pytest.fixture
def g(monkeypatch):
    waits = []
    monkeypatch.setattr(live.time, "sleep", lambda s: waits.append(s))
    a = live.LiveGmailReadOnly(creds=SimpleNamespace(valid=True, token="t"), notify=lambda m: None)
    a.waits = waits
    return a


def test_refusal_halves_rate_waits_and_continues(g):
    seq = [R(403, RATE_LIMIT), R(429, RATE_LIMIT, {"retry-after": "7"}), R(200, {"ok": 1})]
    g.http = SimpleNamespace(get=lambda *a, **k: seq.pop(0))
    assert g._get("/threads/x") == {"ok": 1}
    assert g.rate == live.LiveGmailReadOnly.START_RATE / 4 and g.refusals == 2
    assert 30 in g.waits and 7.0 in g.waits                 # own backoff, then Google's Retry-After
    assert "rateLimitExceeded" in g.last_reason


def test_gives_up_with_googles_reason(g):
    g.max_retries = 3
    g.http = SimpleNamespace(get=lambda *a, **k: R(403, RATE_LIMIT))
    with pytest.raises(RuntimeError, match="User-rate limit exceeded"):
        g._get("/threads/x")
    assert g.rate >= live.LiveGmailReadOnly.MIN_RATE


def test_other_403_is_not_retried(g):
    g.http = SimpleNamespace(get=lambda *a, **k: R(403, {"error": {"message": "Insufficient Permission", "errors": [{"reason": "insufficientPermissions"}]}}))
    with pytest.raises(RuntimeError):
        g._get("/threads/x")
    assert g.calls == 1


def test_retry_after_timestamp_in_text():
    r = SimpleNamespace(headers={}, text="User-rate limit exceeded.  Retry after 2099-01-01T00:00:00.000Z")
    assert live.LiveGmailReadOnly._retry_after(r) > 3600
