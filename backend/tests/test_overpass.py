from types import SimpleNamespace

import httpx
import pytest

from dronedash.common import http

MIRRORS = ("https://a.example/api", "https://b.example/api")
GOOD = {"elements": [{"type": "node", "id": 1, "lat": 42.7, "lon": 23.3}]}


@pytest.fixture
def mirrors(monkeypatch):
    def install(responses: dict[str, httpx.Response]):
        transport = httpx.MockTransport(lambda request: responses[f"{request.url.scheme}://{request.url.host}{request.url.path}"])
        monkeypatch.setattr(http, "client", lambda timeout: httpx.Client(transport=transport))
        monkeypatch.setattr(http, "settings", SimpleNamespace(overpass_urls=MIRRORS))
        monkeypatch.setattr(http.time, "sleep", lambda s: None)

    return install


@pytest.mark.parametrize(
    "bad",
    [
        httpx.Response(200, json={"elements": []}),
        httpx.Response(200, json={"elements": [], "remark": "runtime error: Query timed out"}),
        httpx.Response(200, text="<html>runtime error: open64</html>"),
        httpx.Response(429, text="Too Many Requests"),
    ],
    ids=["empty", "remark", "html", "rate-limited"],
)
def test_falls_back_to_next_mirror(mirrors, bad):
    mirrors({MIRRORS[0]: bad, MIRRORS[1]: httpx.Response(200, json=GOOD)})
    assert http.overpass("q", rounds=1) == GOOD


def test_raises_when_every_mirror_is_empty(mirrors):
    mirrors({url: httpx.Response(200, json={"elements": []}) for url in MIRRORS})
    with pytest.raises(http.SourceUnavailable, match="empty result"):
        http.overpass("q", rounds=2)
