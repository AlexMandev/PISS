import logging
import time

import httpx

from .config import settings

log = logging.getLogger(__name__)


class SourceUnavailable(RuntimeError):
    pass


def client(timeout: float = 120.0) -> httpx.Client:
    return httpx.Client(
        timeout=httpx.Timeout(timeout, connect=20.0),
        headers={"User-Agent": settings.user_agent},
        follow_redirects=True,
    )


def get_json(url: str, params: dict | None = None, attempts: int = 4, timeout: float = 120.0) -> dict:
    last: Exception | None = None
    with client(timeout) as http:
        for attempt in range(attempts):
            try:
                response = http.get(url, params=params)
                response.raise_for_status()
                return response.json()
            except (httpx.HTTPError, ValueError) as exc:
                last = exc
                log.warning("GET %s failed (%s), attempt %d/%d", url, exc, attempt + 1, attempts)
                time.sleep(min(2 ** attempt * 3, 30))
    raise SourceUnavailable(f"{url}: {last}")


def overpass(query: str, rounds: int = 4, timeout: float = 600.0) -> dict:
    """Runs an Overpass QL query, rotating mirrors.

    Public mirrors often answer HTTP 200 with an HTML error page, a JSON "remark"
    about a runtime error, or an empty element list. Every query we send expects data,
    so only a non-empty JSON body without such a remark counts as success.
    """
    errors: list[str] = []
    with client(timeout) as http:
        for round_no in range(rounds):
            errors = []
            for url in settings.overpass_urls:
                for method in ("POST", "GET"):
                    outcome = _overpass_attempt(http, url, method, query)
                    if isinstance(outcome, dict):
                        return outcome
                    errors.append(f"{url} {method}: {outcome}")
            log.warning("Overpass round %d/%d failed: %s", round_no + 1, rounds, "; ".join(errors))
            time.sleep(10 * (round_no + 1))
    raise SourceUnavailable(f"Overpass: {errors[-1] if errors else 'no mirror configured'}")


def _overpass_attempt(http: httpx.Client, url: str, method: str, query: str) -> dict | str:
    try:
        if method == "POST":
            response = http.post(url, data={"data": query})
        else:
            response = http.get(url, params={"data": query})
    except httpx.HTTPError as exc:
        return f"{type(exc).__name__} {exc}"
    if response.status_code != 200:
        return f"HTTP {response.status_code}"
    if not response.text.lstrip().startswith("{"):
        return "HTML error page"
    try:
        data = response.json()
    except ValueError:
        return "invalid JSON"
    remark = data.get("remark", "").lower()
    if "error" in remark or "runtime" in remark:
        return remark[:200]
    if not data.get("elements"):
        return "empty result"
    return data
