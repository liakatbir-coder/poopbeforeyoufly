"""
airports.py
-----------
Airport list (OurAirports, public domain; airports with an IATA code and scheduled
service) and the great-circle fallback distance used when Google TIM can't confirm the
flight (A7).
"""

from __future__ import annotations

import csv
import math
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from . import constants as C

DATA = Path(__file__).resolve().parent.parent / "data" / "airports.csv"
EARTH_RADIUS_KM = 6371.0088  # IUGG mean Earth radius


@dataclass(frozen=True)
class Airport:
    iata: str
    icao: str
    name: str
    city: str
    country: str
    lat: float
    lon: float

    @property
    def label(self) -> str:
        place = f"{self.city}, {self.country}" if self.city else self.country
        return f"{self.iata} · {self.name} ({place})"


@lru_cache(maxsize=1)
def load_airports() -> dict[str, Airport]:
    with open(DATA, newline="", encoding="utf-8") as f:
        lines = (line for line in f if not line.startswith("#"))
        return {
            r["iata"]: Airport(r["iata"], r["icao"], r["name"], r["city"], r["country"],
                               float(r["lat"]), float(r["lon"]))
            for r in csv.DictReader(lines)
        }


def get_airport(iata: str) -> Airport:
    key = (iata or "").strip().upper()
    airports = load_airports()
    if key not in airports:
        raise KeyError(f"No airport with scheduled service has the IATA code {key!r}")
    return airports[key]


def great_circle_km(a: Airport, b: Airport) -> float:
    """Haversine distance on a sphere of the IUGG mean radius."""
    p1, p2 = math.radians(a.lat), math.radians(b.lat)
    dp, dl = p2 - p1, math.radians(b.lon - a.lon)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(h))


def fallback_distance_km(a: Airport, b: Airport) -> float:
    """Great circle x the published flown-distance factor (A7)."""
    return great_circle_km(a, b) * C.DISTANCE_FALLBACK_FACTOR
