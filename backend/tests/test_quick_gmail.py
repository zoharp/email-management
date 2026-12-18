"""The user's clicks use a quick Gmail connection: no pacing, never a long "too fast" pause (Send took over a minute)."""
import time

import httpx
import pytest

from app.gmail.base import GmailBusy
from app.gmail.live import LiveGmailReadOnly


class Creds:
    valid, token = True, "t"


def adapter(handler, quick):
    a = LiveGmailReadOnly(Creds(), notify=lambda t: None, quick=quick)
    a.http = httpx.Client(transport=httpx.MockTransport(handler))
    return a


def limited(request):
    return httpx.Response(429, json={"error": {"errors": [{"reason": "rateLimitExceeded"}], "message": "slow down"}},
                          headers={"retry-after": "60"})


def test_quick_says_busy_at_once_instead_of_waiting():
    a = adapter(limited, quick=True)
    t = time.monotonic()
    with pytest.raises(GmailBusy, match="busy"):
        a.get_thread("abc")
    assert time.monotonic() - t < 3


def test_quick_retries_one_short_blip():
    calls = []

    def handler(request):
        calls.append(1)
        return httpx.Response(503) if len(calls) == 1 else httpx.Response(200, json={"id": "abc", "messages": []})
    assert adapter(handler, quick=True).get_thread("abc")["id"] == "abc"
    assert len(calls) == 2


def test_quick_does_not_pace():
    a = adapter(lambda r: httpx.Response(200, json={"id": "x", "messages": []}), quick=True)
    a._next_t = time.monotonic() + 30          # the scan's pacing would wait here
    t = time.monotonic()
    a.get_thread("x")
    assert time.monotonic() - t < 1


def test_scan_connection_still_waits(monkeypatch):
    waits = []
    monkeypatch.setattr("app.gmail.live.time.sleep", lambda s: waits.append(s))
    a = adapter(limited, quick=False)
    a.max_retries = 2
    with pytest.raises(RuntimeError, match="kept refusing"):
        a.get_thread("abc")
    assert 60 in waits
