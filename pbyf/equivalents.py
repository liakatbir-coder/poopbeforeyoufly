"""
equivalents.py
--------------
Everyday comparisons for a CO2 figure (E1-E4) and the average-vs-marginal context
against Google TIM's per-passenger figure.
"""

from __future__ import annotations

from math import floor, log10

from . import constants as C


def phone_charges(co2_g: float) -> float:
    """Full charges of the comparison phone (E1) on average EU electricity for the same CO2.

    One charge = socket energy per charge (E3) x grid intensity (E4).
    """
    return co2_g / (C.PHONE_CHARGE_WH / 1000.0 * C.GRID_G_CO2E_PER_KWH)


def fmt_phone_charges(co2_g: float) -> str:
    """'55 times', 'once', or, below one charge, 'from empty to 40 %'."""
    n = phone_charges(co2_g)
    if n < 0.95:
        return f"from empty to {max(1, round(n * 100)):.0f} %"
    if n < 1.05:
        return "once"
    n = round_sig(n, 2)
    return f"{n:,.0f} times" if n >= 10 else f"{n:g} times"


def world_tonnes_per_year(co2_g_per_journey: float) -> float:
    """If each of the world's passenger journeys in a year saved this much (IATA 2025)."""
    return co2_g_per_journey * C.PASSENGERS_PER_YEAR / 1e6


def share_of_seat_pct(co2_g: float, tim_ttw_g_per_pax: float | None) -> float | None:
    """Your saving as a % of TIM's tank-to-wake CO2e for your seat (same fuel basis)."""
    if not tim_ttw_g_per_pax:
        return None
    return 100.0 * co2_g / tim_ttw_g_per_pax


def average_g_per_kg(tim_ttw_g_per_pax: float | None) -> float | None:
    """TIM's seat share spread over the 100 kg standard passenger + bags (A18).

    This is an *average*: it includes your share of the aircraft's own mass. The extra
    fuel caused by one more kg (the marginal cost) is several times smaller.
    """
    if not tim_ttw_g_per_pax:
        return None
    return tim_ttw_g_per_pax / C.PAX_MASS_KG


def fmt_mass_g(g: float) -> str:
    if g >= 1e6:
        return f"{g / 1e6:,.1f} t"
    if g >= 1000:
        return f"{g / 1000:,.1f} kg"
    if g >= 10:
        return f"{g:,.0f} g"
    return f"{g:,.1f} g"


def round_sig(x: float, sig: int = 2) -> float:
    """Round to `sig` significant figures, so big derived numbers don't claim false precision."""
    if x == 0:
        return 0.0
    return round(x, sig - 1 - floor(log10(abs(x))))
