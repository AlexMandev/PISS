import logging
import time
from contextlib import contextmanager
from importlib import resources
from typing import Any, Iterator

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from .config import settings

log = logging.getLogger(__name__)


@contextmanager
def connect(autocommit: bool = False) -> Iterator[psycopg.Connection]:
    with psycopg.connect(settings.database_url, row_factory=dict_row, autocommit=autocommit) as conn:
        yield conn


def wait_for_db(timeout_s: float = 120) -> None:
    deadline = time.monotonic() + timeout_s
    while True:
        try:
            with connect() as conn:
                conn.execute("SELECT 1")
            return
        except psycopg.OperationalError:
            if time.monotonic() > deadline:
                raise
            log.info("Waiting for the database…")
            time.sleep(2)


def ensure_schema() -> None:
    sql = resources.files("dronedash.common").joinpath("schema.sql").read_text(encoding="utf-8")
    with connect() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(42)")
        conn.execute(sql)


def fetch_all(sql: str, params: Any = None) -> list[dict]:
    with connect() as conn:
        return conn.execute(sql, params).fetchall()


def fetch_one(sql: str, params: Any = None) -> dict | None:
    with connect() as conn:
        return conn.execute(sql, params).fetchone()


def execute(sql: str, params: Any = None) -> None:
    with connect() as conn:
        conn.execute(sql, params)


__all__ = ["Jsonb", "connect", "ensure_schema", "execute", "fetch_all", "fetch_one", "wait_for_db"]
