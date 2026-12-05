"""
aircraft.py
-----------
Per-type aircraft data, read from data/aircraft_params.json (built offline from
OpenAP). No OpenAP import at run time.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np

DATA = Path(__file__).resolve().parent.parent / "data" / "aircraft_params.json"

# Distance thresholds for the "don't know my aircraft" candidate set (assumption A6).
NARROW_ONLY_BELOW_KM = 2500.0
WIDE_ONLY_ABOVE_KM = 6000.0


@dataclass(frozen=True)
class AircraftType:
    code: str
    name: str
    body: str  # regional | narrow | wide
    oew_kg: float
    mtow_kg: float
    seats_low: int
    seats_high: int
    range_km: float
    engine: str
    cruise_alt_m: float
    cruise_mach: float
    cruise_tas_kmh: float
    t0_h: float
    v_eff_kmh: float
    time_source: str
    mass_grid_kg: tuple
    marginal_rate_per_h: tuple
    average_rate_per_h: tuple
    lift_to_drag: tuple
    tsfc_mg_per_Ns: tuple

    @property
    def label(self) -> str:
        return f"{self.name} ({self.code})"

    # All lookups accept a float or a numpy array and return the same kind.
    def _at(self, mass_kg, values):
        out = np.interp(mass_kg, self.mass_grid_kg, values)
        return float(out) if np.ndim(out) == 0 else out

    def marginal_rate(self, mass_kg):
        """Extra fuel burned per extra kg per hour of cruise, at this mass (1/h)."""
        return self._at(mass_kg, self.marginal_rate_per_h)

    def average_rate(self, mass_kg):
        """Fuel flow / mass at cruise (1/h); used only to estimate trip fuel."""
        return self._at(mass_kg, self.average_rate_per_h)

    def lift_to_drag_at(self, mass_kg):
        return self._at(mass_kg, self.lift_to_drag)

    def tsfc_at(self, mass_kg):
        return self._at(mass_kg, self.tsfc_mg_per_Ns)

    @property
    def seats_mid(self) -> float:
        return (self.seats_low + self.seats_high) / 2


@lru_cache(maxsize=1)
def load_types() -> dict[str, AircraftType]:
    raw = json.loads(DATA.read_text(encoding="utf-8"))["types"]
    out = {}
    for key, t in raw.items():
        out[t["code"]] = AircraftType(
            code=t["code"], name=t["name"], body=t["body"],
            oew_kg=t["oew_kg"], mtow_kg=t["mtow_kg"],
            seats_low=t["seats_low"], seats_high=t["seats_high"],
            range_km=t["range_km"], engine=t["engine"],
            cruise_alt_m=t["cruise_alt_m"], cruise_mach=t["cruise_mach"],
            cruise_tas_kmh=t["cruise_tas_kmh"],
            t0_h=t["t0_h"], v_eff_kmh=t["v_eff_kmh"], time_source=t["time_source"],
            mass_grid_kg=tuple(t["mass_grid_kg"]),
            marginal_rate_per_h=tuple(t["marginal_rate_per_h"]),
            average_rate_per_h=tuple(t["average_rate_per_h"]),
            lift_to_drag=tuple(t["lift_to_drag"]),
            tsfc_mg_per_Ns=tuple(t["tsfc_mg_per_Ns"]),
        )
    return out


def get_type(code: str) -> AircraftType:
    types = load_types()
    key = code.strip().upper()
    if key not in types:
        raise KeyError(f"Aircraft type {code!r} is not in the OpenAP-derived table")
    return types[key]


def plausible_types(distance_km: float) -> list[AircraftType]:
    """Candidate types when the passenger doesn't know the aircraft (assumption A6).

    Equal weights over airliners whose typical range covers the distance;
    narrow-bodies and regional jets only below 2,500 km, wide-bodies only above 6,000 km.
    """
    types = list(load_types().values())
    fits = [t for t in types if t.range_km >= distance_km]
    if distance_km < NARROW_ONLY_BELOW_KM:
        fits = [t for t in fits if t.body in ("regional", "narrow")]
    elif distance_km > WIDE_ONLY_ABOVE_KM:
        fits = [t for t in fits if t.body == "wide"]
    if not fits:  # beyond every typical range: the longest-range types
        longest = max(t.range_km for t in types)
        fits = [t for t in types if t.range_km >= 0.8 * longest]
    return sorted(fits, key=lambda t: t.code)
