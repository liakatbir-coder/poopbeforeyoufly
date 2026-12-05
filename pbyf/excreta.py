"""
excreta.py
----------
How much mass (kg) a passenger leaves at the airport: the dm in the physics.

Three levels of personalisation, all from published data (assumptions A9, A12, A21-A24):

  1. Population default: per-void urine and per-movement faeces from Rose et al. 2015
     medians (daily amount / daily frequency), with log-normal spreads.
  2. Physics of peeing: volume = average flow rate x seconds (uroflowmetry norms),
     capped at the 99th-percentile void; stool size buttons map to percentiles.
  3. Bathroom scale: mass before minus mass after, with the scale's rounding error.

Everything here returns kilograms. Monte Carlo draws take a numpy Generator.
"""

from __future__ import annotations

from dataclasses import dataclass
from statistics import NormalDist

import numpy as np

from . import constants as C

SEXES = ("unspecified", "female", "male")
STOOL_SIZES = ("small", "typical", "large")
_SIZE_BAND = 0.125  # +/- percentile band around each size button (A23)
_Z = NormalDist()


@dataclass(frozen=True)
class Personal:
    """What the passenger tells us. Defaults = one pee and one poo, population medians."""
    pees: int = 1
    poos: int = 1
    pee_seconds: float | None = None   # all pees together
    sex: str = "unspecified"           # used only for the urine flow rate
    stool_size: str | None = None      # small | typical | large | None (don't know)
    scale_before_kg: float | None = None
    scale_after_kg: float | None = None
    scale_step_kg: float = C.SCALE_STEP_KG

    @property
    def uses_scale(self) -> bool:
        return self.scale_before_kg is not None and self.scale_after_kg is not None

    @property
    def method(self) -> str:
        if self.uses_scale:
            return "bathroom scale"
        parts = []
        if self.pees:
            parts.append("pee timed" if self.pee_seconds else "pee: population median")
        if self.poos:
            parts.append(f"poo: {self.stool_size}" if self.stool_size else "poo: population median")
        return ", ".join(parts) if parts else "nothing"


# ---------------------------------------------------------------------------
# Central (typical) values: medians, no randomness
# ---------------------------------------------------------------------------
def flow_median_ml_s(sex: str) -> float:
    """Median of the flow-rate log-normal whose mean is the published Qave (A21)."""
    mean = C.URINE_FLOW_ML_S[sex]
    return mean * float(np.exp(-C.URINE_FLOW_SIGMA_LN ** 2 / 2))


def stool_kg_at_percentile(pct: float) -> float:
    z = _Z.inv_cdf(pct / 100.0)
    return C.STOOL_G_MEDIAN * float(np.exp(C.STOOL_SIGMA_LN * z)) / 1000.0


def urine_litres_typical(p: Personal) -> float:
    if p.pees <= 0:
        return 0.0
    if p.pee_seconds:
        return min(flow_median_ml_s(p.sex) * p.pee_seconds / 1000.0, p.pees * C.URINE_VOID_CAP_L)
    return p.pees * C.URINE_VOID_L_MEDIAN


def stool_kg_typical(p: Personal) -> float:
    if p.poos <= 0:
        return 0.0
    pct = C.STOOL_SIZE_PERCENTILES[p.stool_size] if p.stool_size else 50
    return p.poos * stool_kg_at_percentile(pct)


def typical_mass_kg(p: Personal) -> float:
    """Point estimate from medians (the Monte Carlo median is what the app headlines)."""
    if p.uses_scale:
        return max(p.scale_before_kg - p.scale_after_kg, 0.0)
    return urine_litres_typical(p) * C.URINE_SG_TYPICAL + stool_kg_typical(p)


POPULATION_DEFAULT_KG = typical_mass_kg(Personal())
POPULATION_PEE_ONLY_KG = typical_mass_kg(Personal(poos=0))


# ---------------------------------------------------------------------------
# Monte Carlo draws
# ---------------------------------------------------------------------------
def urine_void_litres(rng: np.random.Generator, shape, median_factor=1.0):
    """One void per element: log-normal around the (possibly shifted) population median."""
    z = rng.standard_normal(shape)
    return C.URINE_VOID_L_MEDIAN * median_factor * np.exp(C.URINE_VOID_SIGMA_LN * z)


def urine_sg(rng: np.random.Generator, shape):
    lo, hi = C.URINE_SG_RANGE
    return rng.uniform(lo, hi, shape)


def stool_kg(rng: np.random.Generator, shape, median_factor=1.0, size: str | None = None):
    """One bowel movement per element; a size button restricts the percentile band (A23)."""
    if size is None:
        z = rng.standard_normal(shape)
    else:
        centre = C.STOOL_SIZE_PERCENTILES[size] / 100.0
        u = rng.uniform(centre - _SIZE_BAND, centre + _SIZE_BAND, shape)
        z = np.vectorize(_Z.inv_cdf)(u)
    return C.STOOL_G_MEDIAN * median_factor * np.exp(C.STOOL_SIGMA_LN * z) / 1000.0


def timed_urine_litres(rng: np.random.Generator, n: int, seconds: float, sex: str, n_pees: int):
    """Flow rate drawn per person, times the seconds peed, capped per void (A21, A22)."""
    flow = flow_median_ml_s(sex) * np.exp(C.URINE_FLOW_SIGMA_LN * rng.standard_normal(n))
    return np.minimum(flow * seconds / 1000.0, n_pees * C.URINE_VOID_CAP_L)


def personal_mass_kg(p: Personal, rng: np.random.Generator, n: int,
                     urine_median_factor=1.0, stool_median_factor=1.0):
    """n draws of the passenger's own dm (kg).

    The median factors are the shared uncertainty of the population medians (A9i, A9j);
    they apply only to the parts that use population data.
    """
    if p.uses_scale:
        half = p.scale_step_kg / 2
        err = rng.uniform(-half, half, n) - rng.uniform(-half, half, n)
        return np.maximum(p.scale_before_kg - p.scale_after_kg + err, 0.0)

    def column(f):  # per-draw factor -> broadcastable over (draw, event)
        return np.reshape(f, (-1, 1)) if np.ndim(f) else f

    total = np.zeros(n)
    if p.pees > 0:
        if p.pee_seconds:
            litres = timed_urine_litres(rng, n, p.pee_seconds, p.sex, p.pees)
        else:
            litres = urine_void_litres(rng, (n, p.pees), column(urine_median_factor)).sum(axis=1)
        total += litres * urine_sg(rng, n)
    if p.poos > 0:
        total += stool_kg(rng, (n, p.poos), column(stool_median_factor), p.stool_size).sum(axis=1)
    return total


def crowd_mass_kg(rng: np.random.Generator, counts, urine_median_factor, stool_median_factor,
                  pee_only: bool = False):
    """Total dm (kg) of `counts[i]` other passengers for each draw i.

    Each passenger: one void (+ one movement unless pee_only) drawn individually from
    the population defaults (A17), with the draw's shared median factors (A25).
    """
    counts = np.asarray(counts, dtype=np.int64)
    n_people = int(counts.sum())
    if n_people == 0:
        return np.zeros(counts.shape[0])
    owner = np.repeat(np.arange(counts.shape[0]), counts)
    umf = np.broadcast_to(urine_median_factor, counts.shape)[owner]
    each = urine_void_litres(rng, n_people, umf) * urine_sg(rng, n_people)
    if not pee_only:
        smf = np.broadcast_to(stool_median_factor, counts.shape)[owner]
        each += stool_kg(rng, n_people, smf)
    return np.bincount(owner, weights=each, minlength=counts.shape[0])
