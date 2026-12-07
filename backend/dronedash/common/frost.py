import logging
import re
import time
from datetime import datetime, timezone
from typing import Any, Iterable

import httpx

from .config import settings

log = logging.getLogger(__name__)

MEASUREMENT = "http://www.opengis.net/def/observationType/OGC-OM/2.0/OM_Measurement"
CATEGORY = "http://www.opengis.net/def/observationType/OGC-OM/2.0/OM_CategoryObservation"
OBSERVATION = "http://www.opengis.net/def/observationType/OGC-OM/2.0/OM_Observation"
BATCH = 1000


def iso(ts: datetime) -> str:
    return ts.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def _quote(value: str) -> str:
    return value.replace("'", "''")


class Frost:
    def __init__(self, base_url: str | None = None, timeout: float = 60.0):
        self.base = (base_url or settings.frost_url).rstrip("/")
        self.http = httpx.Client(timeout=timeout)

    def close(self) -> None:
        self.http.close()

    def wait_ready(self, timeout_s: float = 300) -> None:
        deadline = time.monotonic() + timeout_s
        while True:
            try:
                if self.http.get(f"{self.base}/Things", params={"$top": 1}).status_code == 200:
                    return
            except httpx.HTTPError:
                pass
            if time.monotonic() > deadline:
                raise RuntimeError("FROST-Server не отговаря")
            log.info("Waiting for FROST-Server…")
            time.sleep(3)

    def _internal(self, link: str | None) -> str | None:
        # FROST builds nextLinks from its public serviceRootUrl, which is not reachable inside Docker.
        if not link or "/v1.1/" not in link:
            return link
        return self.base + "/" + link.split("/v1.1/", 1)[1]

    def get(self, path: str, params: dict | None = None) -> dict:
        response = self.http.get(f"{self.base}/{path}", params=params)
        response.raise_for_status()
        return response.json()

    def create(self, collection: str, body: dict) -> int:
        response = self.http.post(f"{self.base}/{collection}", json=body)
        if response.status_code >= 400:
            raise RuntimeError(f"FROST {collection}: {response.status_code} {response.text[:300]}")
        match = re.search(r"\((\d+)\)\s*$", response.headers.get("location", ""))
        if not match:
            raise RuntimeError(f"FROST {collection}: missing Location header")
        return int(match.group(1))

    def first(self, collection: str, filter_: str, extra: dict | None = None) -> dict | None:
        params = {"$filter": filter_, "$top": 1, **(extra or {})}
        values = self.get(collection, params).get("value", [])
        return values[0] if values else None

    def ensure(self, collection: str, filter_: str, body: dict) -> int:
        found = self.first(collection, filter_)
        return found["@iot.id"] if found else self.create(collection, body)

    def ensure_thing(self, name: str, description: str, properties: dict, lonlat: tuple[float, float]) -> int:
        return self.ensure(
            "Things",
            f"name eq '{_quote(name)}'",
            {
                "name": name,
                "description": description,
                "properties": properties,
                "Locations": [
                    {
                        "name": f"{name} – местоположение",
                        "description": "Базово местоположение",
                        "encodingType": "application/geo+json",
                        "location": {"type": "Point", "coordinates": list(lonlat)},
                    }
                ],
            },
        )

    def ensure_sensor(self, name: str, description: str) -> int:
        return self.ensure(
            "Sensors",
            f"name eq '{_quote(name)}'",
            {"name": name, "description": description, "encodingType": "text/plain", "metadata": description},
        )

    def ensure_property(self, name: str, definition: str, description: str) -> int:
        return self.ensure(
            "ObservedProperties",
            f"name eq '{_quote(name)}'",
            {"name": name, "definition": definition, "description": description},
        )

    def ensure_datastream(
        self,
        thing_id: int,
        name: str,
        description: str,
        unit: dict,
        observation_type: str,
        sensor_id: int,
        property_id: int,
        properties: dict | None = None,
    ) -> int:
        found = self.first(f"Things({thing_id})/Datastreams", f"name eq '{_quote(name)}'")
        if found:
            return found["@iot.id"]
        return self.create(
            "Datastreams",
            {
                "name": name,
                "description": description,
                "unitOfMeasurement": unit,
                "observationType": observation_type,
                "properties": properties or {},
                "Thing": {"@iot.id": thing_id},
                "Sensor": {"@iot.id": sensor_id},
                "ObservedProperty": {"@iot.id": property_id},
            },
        )

    def datastreams(self, thing_id: int) -> dict[str, int]:
        values = self.get(f"Things({thing_id})/Datastreams", {"$select": "id,name", "$top": 200}).get("value", [])
        return {v["name"]: v["@iot.id"] for v in values}

    def post_observations(self, datastream_id: int, rows: Iterable[tuple[str, Any]]) -> int:
        rows = list(rows)
        for start in range(0, len(rows), BATCH):
            chunk = rows[start:start + BATCH]
            body = [
                {
                    "Datastream": {"@iot.id": datastream_id},
                    "components": ["phenomenonTime", "result"],
                    "dataArray@iot.count": len(chunk),
                    "dataArray": [list(r) for r in chunk],
                }
            ]
            response = self.http.post(f"{self.base}/CreateObservations", json=body)
            if response.status_code >= 400:
                raise RuntimeError(f"FROST CreateObservations: {response.status_code} {response.text[:300]}")
        return len(rows)

    def post_many(self, groups: dict[int, list[tuple[str, Any]]]) -> None:
        body = [
            {
                "Datastream": {"@iot.id": ds},
                "components": ["phenomenonTime", "result"],
                "dataArray@iot.count": len(rows),
                "dataArray": [list(r) for r in rows],
            }
            for ds, rows in groups.items()
            if rows
        ]
        if not body:
            return
        response = self.http.post(f"{self.base}/CreateObservations", json=body)
        if response.status_code >= 400:
            raise RuntimeError(f"FROST CreateObservations: {response.status_code} {response.text[:300]}")

    def latest(self, datastream_id: int, top: int = 1) -> list[dict]:
        return self.get(
            f"Datastreams({datastream_id})/Observations",
            {"$orderby": "phenomenonTime desc", "$top": top, "$select": "phenomenonTime,result"},
        ).get("value", [])

    def count(self, datastream_id: int) -> int:
        return int(self.get(f"Datastreams({datastream_id})/Observations", {"$count": "true", "$top": 0}).get("@iot.count", 0))

    def all_observations(self, datastream_id: int) -> list[dict]:
        out: list[dict] = []
        params = {"$orderby": "phenomenonTime asc", "$top": 10000, "$select": "phenomenonTime,result"}
        url = f"{self.base}/Datastreams({datastream_id})/Observations"
        while url:
            response = self.http.get(url, params=params)
            response.raise_for_status()
            data = response.json()
            out.extend(data.get("value", []))
            url, params = self._internal(data.get("@iot.nextLink")), None
        return out
