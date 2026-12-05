"""
uncertainty.py
--------------
Monte Carlo: turns uncertain inputs into "about X (likely A-B)".

Each of the MC_DRAWS runs draws the *shared* factors once (A25):
  aircraft type (if not given), seats, load factor, the model-uncertainty factor (A4)
  and the shift of the population medians (A9i, A9j);
then the passenger's own dm. The headline is the median; the range is 5-95 %.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np

from . import constants as C
from .aircraft import AircraftType, get_type, plausible_types
from .excreta import Personal, personal_mass_kg
from .physics import air_time_h, extra_fuel_kg, flight_mass

UNCERTAINTY_FILE = Path(__file__).resolve().parent.parent / "data" / "model_uncertainty.json"


@dataclass(frozen=True)
class Range:
    median: float
    p5: float
    p95: float

    @classmethod
    def of(cls, x) -> "Range":
        p5, p50, p95 = np.percentile(np.asarray(x, dtype=float), [5, 50, 95])
        return cls(float(p50), float(p5), float(p95))

    def scaled(self, k: float) -> "Range":
        return Range(self.median * k, self.p5 * k, self.p95 * k)


@lru_cache(maxsize=1)
def _bins():
    return json.loads(UNCERTAINTY_FILE.read_text(encoding="utf-8"))["bins"]


def model_half_width_ln(distance_km: float) -> float:
    """Half-width (in ln) of the symmetric model-uncertainty factor for this distance (A4)."""
    for b in _bins():
        if distance_km >= b["min_km"] and (b["max_km"] is None or distance_km < b["max_km"]):
            return float(b["half_width_ln"])
    return float(_bins()[-1]["half_width_ln"])


@dataclass
class SharedDraws:
    """Everything shared by the people on one flight, one value per Monte Carlo run."""
    type_codes: np.ndarray       # aircraft type per run
    n_pax: np.ndarray            # people on board per run
    t_air_h: np.ndarray
    rate_per_h: np.ndarray       # marginal rate at mid-flight mass
    model_factor: np.ndarray     # exp(U(-w, w)), A4
    urine_median_factor: np.ndarray
    stool_median_factor: np.ndarray
    n_pax_given: bool

    @property
    def fuel_per_kg(self) -> np.ndarray:
        """kg fuel per kg removed, fixed uplift, including the model factor."""
        return extra_fuel_kg(1.0, self.rate_per_h, self.t_air_h) * self.model_factor

    @property
    def fuel_per_kg_trimmed(self) -> np.ndarray:
        return extra_fuel_kg(1.0, self.rate_per_h, self.t_air_h, fixed_uplift=False) * self.model_factor


def candidate_types(distance_km: float, aircraft_code: str | None) -> list[AircraftType]:
    if aircraft_code:
        return [get_type(aircraft_code)]
    return plausible_types(distance_km)


def draw_shared(distance_km: float, aircraft_code: str | None, rng: np.random.Generator,
                n: int = C.MC_DRAWS, n_pax: float | None = None) -> SharedDraws:
    types = candidate_types(distance_km, aircraft_code)
    pick = rng.integers(0, len(types), n)
    codes = np.array([t.code for t in types])[pick]

    if n_pax is None:
        load = np.clip(rng.normal(C.LOAD_FACTOR, C.LOAD_FACTOR_SD, n), 0.5, 1.0)
        lo = np.array([t.seats_low for t in types])[pick]
        hi = np.array([t.seats_high for t in types])[pick]
        seats = rng.integers(lo, hi + 1)
        people = np.maximum(np.rint(seats * load), 1.0)
    else:
        people = np.full(n, float(n_pax))

    t_air = np.empty(n)
    rate = np.empty(n)
    for i, ac in enumerate(types):
        idx = pick == i
        if not idx.any():
            continue
        t = air_time_h(ac, distance_km)
        t_air[idx] = t
        rate[idx] = ac.marginal_rate(flight_mass(ac, t, people[idx]).mid_kg)

    w = model_half_width_ln(distance_km)
    return SharedDraws(
        type_codes=codes,
        n_pax=people,
        t_air_h=t_air,
        rate_per_h=rate,
        model_factor=np.exp(rng.uniform(-w, w, n)),
        urine_median_factor=np.exp(C.URINE_MEDIAN_SIGMA_LN * rng.standard_normal(n)),
        stool_median_factor=np.exp(C.STOOL_MEDIAN_SIGMA_LN * rng.standard_normal(n)),
        n_pax_given=n_pax is not None,
    )


@dataclass
class PersonalResult:
    distance_km: float
    types: list[AircraftType]
    shared: SharedDraws
    dm_kg: np.ndarray
    fuel_kg: np.ndarray
    co2_g: Range
    co2_g_trimmed: Range
    fuel_g: Range
    mass_kg: Range
    fuel_per_kg: Range
    budget: dict  # factor -> p95/p5 ratio of that factor alone

    @property
    def co2_samples_g(self) -> np.ndarray:
        return self.fuel_kg * C.CO2_PER_KG_FUEL * 1000.0


def spread_ratio(x) -> float:
    p5, p95 = np.percentile(np.asarray(x, dtype=float), [5, 95])
    return float(p95 / p5) if p5 > 0 else float("inf")


def personal(distance_km: float, person: Personal = Personal(), aircraft_code: str | None = None,
             n: int = C.MC_DRAWS, seed: int = C.MC_SEED) -> PersonalResult:
    """CO2 one passenger saved by going before boarding (fixed fuel uplift, A2)."""
    rng = np.random.default_rng(seed)
    shared = draw_shared(distance_km, aircraft_code, rng, n)
    dm = personal_mass_kg(person, rng, n, shared.urine_median_factor, shared.stool_median_factor)
    fpk = shared.fuel_per_kg
    fuel = dm * fpk
    fuel_trim = dm * shared.fuel_per_kg_trimmed
    physics_only = extra_fuel_kg(1.0, shared.rate_per_h, shared.t_air_h)
    return PersonalResult(
        distance_km=distance_km,
        types=candidate_types(distance_km, aircraft_code),
        shared=shared,
        dm_kg=dm,
        fuel_kg=fuel,
        co2_g=Range.of(fuel * C.CO2_PER_KG_FUEL * 1000.0),
        co2_g_trimmed=Range.of(fuel_trim * C.CO2_PER_KG_FUEL * 1000.0),
        fuel_g=Range.of(fuel * 1000.0),
        mass_kg=Range.of(dm),
        fuel_per_kg=Range.of(fpk),
        budget={
            "What you left behind": spread_ratio(dm),
            "Aircraft and load": spread_ratio(physics_only),
            "Model error": spread_ratio(shared.model_factor),
        },
    )
