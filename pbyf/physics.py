"""
physics.py
----------
The live model: the Breguet range equation, used at the margin.

In steady cruise lift = weight, thrust = drag and fuel flow = TSFC x thrust, so
the fuel flow depends on mass. Linearised for a small extra mass dm, the extra
mass decays as the extra fuel it causes is burned:

    d(dm)/dt = -r * dm,      r = d(fuel flow)/d(mass)   ("marginal rate", 1/h)

so over an air time t the extra fuel burned is

    fixed fuel uplift   : dm * (1 - exp(-r t))   <- headline (assumption A2)
    uplift also trimmed : dm * (exp(r t) - 1)

r comes from OpenAP's drag polar and engine model at the type's cruise condition,
read at the flight's mid-flight mass (assumption A20). The take-off mass is built
up from OEW + passengers + trip fuel + reserves (A18, A19).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from . import constants as C
from .aircraft import AircraftType


def air_time_h(ac: AircraftType, distance_km: float) -> float:
    """Airborne time from a WRAP-profile kinematic fit, t = t0 + d / v_eff (A8)."""
    if distance_km <= 0:
        return 0.0
    return ac.t0_h + distance_km / ac.v_eff_kmh


@dataclass(frozen=True)
class FlightMass:
    """Masses in kg. Each field is a float, or an array when n_pax is an array."""
    zfw_kg: float        # zero-fuel mass: OEW + passengers
    trip_fuel_kg: float
    reserve_kg: float    # contingency + final reserve + alternate
    tow_kg: float        # take-off mass
    mid_kg: float        # take-off mass minus half the trip fuel
    mtow_limited: bool


def _plain(x):
    return x.item() if np.ndim(x) == 0 else x


def flight_mass(ac: AircraftType, t_air_h: float, n_pax) -> FlightMass:
    """Estimate take-off and mid-flight mass (A18, A19). n_pax may be an array.

    Trip fuel uses the same Breguet form with the *average* rate (fuel flow / mass),
    iterated because the trip fuel depends on the mass it helps make up.
    """
    zfw = ac.oew_kg + np.asarray(n_pax, dtype=float) * C.PAX_MASS_KG
    final_and_alt = C.RESERVE_HOURS * ac.average_rate(zfw) * zfw
    trip = np.zeros_like(zfw)
    tow = zfw + final_and_alt
    unconstrained = tow
    for _ in range(50):
        trip_new = tow * -np.expm1(-ac.average_rate(tow - trip / 2) * t_air_h)
        unconstrained = zfw + trip_new * (1 + C.CONTINGENCY_FRACTION) + final_and_alt
        tow_new = np.minimum(unconstrained, ac.mtow_kg)
        converged = bool(np.all(np.abs(tow_new - tow) < 1.0) and np.all(np.abs(trip_new - trip) < 1.0))
        tow, trip = tow_new, trip_new
        if converged:
            break
    # A19c: if the build-up exceeds MTOW, take-off mass is capped there (in reality the
    # airline would carry less payload or margin); the reserve shown is then what's left.
    reserve = np.maximum(tow - zfw - trip, 0.0)
    return FlightMass(_plain(zfw), _plain(trip), _plain(reserve), _plain(tow),
                      _plain(tow - trip / 2), _plain(unconstrained > ac.mtow_kg))


def extra_fuel_kg(dm_kg, rate_per_h, t_air_h, fixed_uplift: bool = True):
    """Fuel burned because dm_kg was on board for t_air_h hours (works on arrays)."""
    x = np.asarray(rate_per_h) * np.asarray(t_air_h)
    if fixed_uplift:
        return np.asarray(dm_kg) * -np.expm1(-x)
    return np.asarray(dm_kg) * np.expm1(x)


@dataclass(frozen=True)
class FlightPhysics:
    aircraft: AircraftType
    distance_km: float
    t_air_h: float
    n_pax: float
    mass: FlightMass
    marginal_rate_per_h: float   # r at mid-flight mass
    lift_to_drag: float          # at mid-flight mass (for display)
    tsfc_mg_per_Ns: float        # at mid-flight mass (for display)

    @property
    def tau_h(self) -> float:
        """Breguet time constant: hours for the extra mass to be 'taxed' by a factor e."""
        return 1.0 / self.marginal_rate_per_h

    @property
    def fuel_per_kg(self) -> float:
        """kg of fuel burned per kg removed before boarding (fixed uplift)."""
        return float(extra_fuel_kg(1.0, self.marginal_rate_per_h, self.t_air_h))

    @property
    def fuel_per_kg_trimmed(self) -> float:
        return float(extra_fuel_kg(1.0, self.marginal_rate_per_h, self.t_air_h, False))


def flight_physics(ac: AircraftType, distance_km: float, n_pax: float | None = None) -> FlightPhysics:
    if n_pax is None:
        n_pax = C.LOAD_FACTOR * ac.seats_mid
    t = air_time_h(ac, distance_km)
    m = flight_mass(ac, t, n_pax)
    return FlightPhysics(
        aircraft=ac,
        distance_km=distance_km,
        t_air_h=t,
        n_pax=n_pax,
        mass=m,
        marginal_rate_per_h=ac.marginal_rate(m.mid_kg),
        lift_to_drag=ac.lift_to_drag_at(m.mid_kg),
        tsfc_mg_per_Ns=ac.tsfc_at(m.mid_kg),
    )


def co2_kg(fuel_kg):
    return fuel_kg * C.CO2_PER_KG_FUEL
