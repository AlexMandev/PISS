from functools import lru_cache

import numpy as np
from pyproj import Transformer
from shapely.geometry.base import BaseGeometry
from shapely.ops import transform

from .config import CRS_EUROSTAT, CRS_METRIC, CRS_WGS84


@lru_cache(maxsize=None)
def transformer(src: str, dst: str) -> Transformer:
    return Transformer.from_crs(src, dst, always_xy=True)


def to_metric(lon, lat):
    return transformer(CRS_WGS84, CRS_METRIC).transform(lon, lat)


def to_wgs84(x, y):
    return transformer(CRS_METRIC, CRS_WGS84).transform(x, y)


def eurostat_to_wgs84(x, y):
    return transformer(CRS_EUROSTAT, CRS_WGS84).transform(x, y)


def geom_to_metric(geom: BaseGeometry) -> BaseGeometry:
    return transform(transformer(CRS_WGS84, CRS_METRIC).transform, geom)


def geom_to_wgs84(geom: BaseGeometry) -> BaseGeometry:
    return transform(transformer(CRS_METRIC, CRS_WGS84).transform, geom)


def lonlat_array_to_metric(lonlat: np.ndarray) -> np.ndarray:
    x, y = to_metric(lonlat[:, 0], lonlat[:, 1])
    return np.column_stack([x, y])
