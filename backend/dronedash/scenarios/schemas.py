from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from ..common.config import HISTORY_YEAR


class ParamsIn(BaseModel):
    drones_per_hub: int | None = Field(default=None, ge=0, le=20)
    wind_limit_ms: float | None = Field(default=None, ge=1, le=25)
    rain_limit_mmh: float | None = Field(default=None, ge=0, le=20)
    demand_level: Literal["normal", "peak", "night"] | None = None
    historical_date: date | None = None
    seed: int | None = Field(default=None, ge=0, le=2**31 - 1)

    @field_validator("historical_date")
    @classmethod
    def _in_history_year(cls, value: date | None) -> date | None:
        if value is not None and value.year != HISTORY_YEAR:
            raise ValueError(f"Историческите дни са само от {HISTORY_YEAR} г.")
        return value

    def changes(self) -> dict:
        data = self.model_dump(exclude_unset=True)
        if data.get("historical_date") is not None:
            data["historical_date"] = data["historical_date"].isoformat()
        return {k: v for k, v in data.items() if v is not None or k in ("drones_per_hub", "historical_date")}


class HubIn(BaseModel):
    code: str | None = Field(default=None, max_length=10)
    name: str | None = Field(default=None, max_length=80)
    drones: int = Field(ge=0, le=20)
    lon: float = Field(ge=-180, le=180)
    lat: float = Field(ge=-90, le=90)


class LockerIn(BaseModel):
    code: str | None = Field(default=None, max_length=10)
    name: str | None = Field(default=None, max_length=80)
    lon: float = Field(ge=-180, le=180)
    lat: float = Field(ge=-90, le=90)


class NetworkIn(BaseModel):
    hubs: list[HubIn] = Field(max_length=30)
    lockers: list[LockerIn] = Field(max_length=200)


class ScenarioCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=1000)
    base_id: int = 1
    params: ParamsIn | None = None
    network: NetworkIn | None = None


class ScenarioPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=1000)
    params: ParamsIn | None = None


class LiveSettings(BaseModel):
    wind_limit_ms: float = Field(ge=1, le=25)
    rain_limit_mmh: float = Field(ge=0, le=20)


class SuspendIn(BaseModel):
    until: str | None = None
    reason: str = Field(default="", max_length=300)
