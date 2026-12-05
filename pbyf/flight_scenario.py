"""
flight_scenario.py
------------------
"CO2 saved if x % of the passengers on this flight had gone before boarding" (A14-A17, A25).

The effect is linear in mass, so the flight's saving is the same Breguet factor applied
to the total mass removed:

    dM = sum over the K = round(N * x / 100) people who go of their own dm
    fuel = dM * (1 - exp(-r t))

Shared per run: aircraft type, seats, load factor, model factor, population medians.
Individual per person: each one's dm. So the person-to-person spread averages out
(about sqrt(K)) while the shared uncertainty does not.
Baseline: nobody goes (A16), so this is the upper end of what a campaign could add.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from . import constants as C
from .excreta import crowd_mass_kg
from .uncertainty import Range, SharedDraws, candidate_types, draw_shared


@dataclass
class ScenarioResult:
    share_pct: float
    pee_only: bool
    n_pax: Range
    n_pax_given: bool
    seats_typical: tuple[int, int] | None    # (low, high) when one type is known
    goers: Range
    mass_kg: Range
    fuel_kg: Range
    co2_kg: Range
    shared: SharedDraws


def n_pax_typical(distance_km: float, aircraft_code: str | None,
                  n: int = C.MC_DRAWS, seed: int = C.MC_SEED) -> float:
    """Median people on board over the same draws the scenario uses (seats x load factor)."""
    rng = np.random.default_rng(seed + 1)
    return float(np.median(draw_shared(distance_km, aircraft_code, rng, n).n_pax))


def scenario(distance_km: float, share_pct: float = 50.0, aircraft_code: str | None = None,
             n_pax: float | None = None, pee_only: bool = False,
             n: int = C.MC_DRAWS, seed: int = C.MC_SEED) -> ScenarioResult:
    rng = np.random.default_rng(seed + 1)
    shared = draw_shared(distance_km, aircraft_code, rng, n, n_pax)
    goers = np.rint(shared.n_pax * share_pct / 100.0).astype(np.int64)
    mass = crowd_mass_kg(rng, goers, shared.urine_median_factor, shared.stool_median_factor, pee_only)
    fuel = mass * shared.fuel_per_kg
    types = candidate_types(distance_km, aircraft_code)
    return ScenarioResult(
        share_pct=share_pct,
        pee_only=pee_only,
        n_pax=Range.of(shared.n_pax),
        n_pax_given=n_pax is not None,
        seats_typical=(types[0].seats_low, types[0].seats_high) if len(types) == 1 else None,
        goers=Range.of(goers),
        mass_kg=Range.of(mass),
        fuel_kg=Range.of(fuel),
        co2_kg=Range.of(fuel * C.CO2_PER_KG_FUEL),
        shared=shared,
    )
