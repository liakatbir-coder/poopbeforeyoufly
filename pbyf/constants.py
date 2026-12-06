"""
constants.py
------------
Single source of truth for every number and assumption the app uses.

Each entry records its value, unit, basis and source. The app's
"Assumptions & sources" tab lists them all.

Basis labels
    law/standard      a regulatory or standards value (not a modelling choice)
    published         taken directly from a cited, publicly readable source
    derived           computed from published values by a stated formula
    physics           follows from first principles, no tunable number
    modelling choice  a judgement we made; stated so it can be challenged
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Entry:
    id: str
    title: str
    value: object
    unit: str
    basis: str
    source: str
    url: str = ""
    note: str = ""


REGISTRY: dict[str, Entry] = {}


def _reg(entry: Entry):
    if entry.id in REGISTRY:
        raise ValueError(f"duplicate registry id {entry.id}")
    REGISTRY[entry.id] = entry
    return entry.value


# ---------------------------------------------------------------------------
# Physical constants
# ---------------------------------------------------------------------------
G0 = 9.80665  # m/s^2, standard gravity (ISO 80000-3); used only as a unit constant

# ---------------------------------------------------------------------------
# The counterfactual (no numeric value; recorded so they are visible)
# ---------------------------------------------------------------------------
_reg(Entry(
    "A1", "Lavatory waste stays on board until the arrival gate", None, "",
    "published",
    "D. Scholz, HAW Hamburg, Aircraft Systems lecture notes, ch. 14 'Water / Waste "
    "(ATA 38)': 'toilet waste is never drained overboard'; the A321 vacuum system "
    "stores it in a 170 l under-floor tank that is emptied during ground service",
    "https://www.fzt.haw-hamburg.de/pers/Scholz/materialFS/FS-Notes-ATA38.pdf",
    "So the mass in your bladder and bowel at the gate flies the whole route, in you "
    "or in the tank. Only going before boarding removes it.",
))
SINK_WATER_L_PER_PAX_H = _reg(Entry(
    "A1b", "Wash-basin water drained overboard in flight (not modelled)", 0.11,
    "L per passenger-hour", "published",
    "Scholz, HAW Hamburg, ATA 38 notes: in-service average 0.2 l/pax/h with vacuum "
    "toilets = 0.11 basin + 0.07 toilet rinse + 0.02 galley; basin water exits via "
    "heated drain masts, rinse water ends up in the waste tank",
    "https://www.fzt.haw-hamburg.de/pers/Scholz/materialFS/FS-Notes-ATA38.pdf",
    "If you would otherwise have used the on-board toilet AND washed your hands, a "
    "little potable water leaves mid-flight in that case, trimming the saving. It "
    "depends on behaviour, so it is stated, not modelled.",
))
_reg(Entry(
    "A2", "Fuel uplift is planned on standard passenger masses, so it is fixed", 84,
    "kg per adult incl. hand baggage", "law/standard",
    "EASA standard passenger masses (all-adult 84 kg incl. hand baggage); EASA 2022 "
    "review found no significant change",
    "https://www.easa.europa.eu/en/newsroom-and-events/news/easa-review-standard-passenger-weights-2022-shows-no-significant-change",
    "Your bathroom visit does not change the fuel loaded; it changes the fuel burned. "
    "Headline uses the fixed-uplift formula dm*(1-exp(-t/tau)).",
))
_reg(Entry(
    "A3", "Same trajectory with or without the extra mass", None, "", "physics",
    "Under 1 kg on a 40-400 t aircraft cannot change ATC routing, altitude or speed.",
))

# ---------------------------------------------------------------------------
# Excreted mass
# ---------------------------------------------------------------------------
URINE_L_PER_DAY = _reg(Entry(
    "A9a", "Urine produced per day (median)", 1.42, "L/day", "published",
    "Rose et al. 2015, Crit Rev Environ Sci Technol 45(17):1827-1879, abstract & Table 'key design criteria'",
    "https://pmc.ncbi.nlm.nih.gov/articles/PMC4500995/",
    "Mean values across studies ranged 0.6-2.6 L/day (n = 14).",
))
URINATIONS_PER_DAY = _reg(Entry(
    "A9b", "Urinations per day (median)", 6.0, "per day", "published",
    "Rose et al. 2015, Table 'key design criteria'",
    "https://pmc.ncbi.nlm.nih.gov/articles/PMC4500995/",
))
URINE_VOID_L_MEDIAN = _reg(Entry(
    "A9c", "Urine per void (median)", round(1.42 / 6.0, 4), "L", "derived",
    "A9a / A9b", "",
    "Cross-check: healthy-adult uroflow studies report mean voided volumes of "
    "230 mL (men) and 338 mL (women).",
))
URINE_VOID_SIGMA_LN = _reg(Entry(
    "A9d", "Spread of urine per void (log-normal sigma)",
    round(math.log(2.6 / 0.6) / (2 * 1.645), 3), "-", "derived",
    "Chosen so the 5-95 % range of a log-normal spans the 0.6-2.6 L/day range of "
    "study means in Rose et al. 2015 (frequency held at its median).",
    "https://pmc.ncbi.nlm.nih.gov/articles/PMC4500995/",
))
URINE_SG_RANGE = _reg(Entry(
    "A12", "Urine specific gravity (density / water)", (1.002, 1.037), "-", "published",
    "Rose et al. 2015 citing Carrieri et al. 2000 (spot samples, 534 adults)",
    "https://pmc.ncbi.nlm.nih.gov/articles/PMC4500995/",
    "Drawn uniformly in the Monte Carlo; 1.015 used for single estimates.",
))
URINE_SG_TYPICAL = 1.015

FECES_G_PER_DAY = _reg(Entry(
    "A9e", "Faeces (wet mass) per day (median)", 128.0, "g/day", "published",
    "Rose et al. 2015, abstract & Table 'key design criteria' (high-income countries: 126)",
    "https://pmc.ncbi.nlm.nih.gov/articles/PMC4500995/",
))
STOOLS_PER_DAY = _reg(Entry(
    "A9f", "Bowel movements per day (median)", 1.1, "per day", "published",
    "Rose et al. 2015, Table 'key design criteria' (study means 0.74-1.97)",
    "https://pmc.ncbi.nlm.nih.gov/articles/PMC4500995/",
))
STOOL_G_MEDIAN = _reg(Entry(
    "A9g", "Faeces per bowel movement (median)", round(128.0 / 1.1, 1), "g", "derived",
    "A9e / A9f", "",
))
STOOL_SIGMA_LN = _reg(Entry(
    "A9h", "Spread of faeces per movement (log-normal sigma)",
    round(math.sqrt(2 * math.log(149.0 / 126.0)), 3), "-", "derived",
    "Log-normal whose mean/median ratio equals Rose et al. 2015 Table 3 "
    "(high-income: mean 149, median 126 g/day): sigma = sqrt(2 ln(mean/median)).",
    "https://pmc.ncbi.nlm.nih.gov/articles/PMC4500995/",
    "The data are strongly right-skewed (skewness 4.2).",
))
STOOL_SIZE_PERCENTILES = _reg(Entry(
    "A23", "Stool size buttons map to percentiles", {"small": 25, "typical": 50, "large": 75},
    "percentile", "modelling choice",
    "Percentiles of the A9g/A9h distribution; avoids inventing a Bristol-to-mass mapping "
    "that no public source provides.",
    note="In the Monte Carlo each button draws within +/-12.5 percentile points of its value.",
))

URINE_FLOW_ML_S = _reg(Entry(
    "A21", "Average urine flow rate (Qave), healthy adults",
    {"male": 11.71, "female": 13.0, "unspecified": 12.4}, "mL/s", "published",
    "Men: Chengai nomogram, 500 tests (mean Qavg 11.71 mL/s, voided 229.9 mL); "
    "Women: ICS abstract 2016 (Qave 13 mL/s, SD 6; voided 338 mL); unspecified = mean",
    "https://www.ncbi.nlm.nih.gov/pmc/articles/PMC10696164/",
    "Women: https://www.ics.org/Abstracts/Publish/241/000479.pdf. Published values are means; "
    "the log-normal median is set to mean x exp(-sigma^2/2) so the drawn mean matches.",
))
URINE_FLOW_SIGMA_LN = _reg(Entry(
    "A21b", "Spread of flow rate (log-normal sigma)", round(6.0 / 13.0, 2), "-", "derived",
    "Coefficient of variation from the women's study (SD 6 / mean 13) used for both sexes.",
))
URINATION_DURATION_S = _reg(Entry(
    "A21c", "'Law of Urination': typical voiding duration of mammals > 3 kg", (21, 13),
    "s (mean, SD)", "published",
    "Yang, Pham, Choo & Hu 2014, PNAS 111:11932",
    "https://ui.adsabs.harvard.edu/abs/2014PNAS..11111932Y",
    "Sanity anchor only: 230 mL / 11.7 mL/s = 20 s; 338 mL / 13 mL/s = 26 s.",
))
URINE_VOID_CAP_L = _reg(Entry(
    "A22", "Cap on a single void from the pee-duration input",
    round((1.42 / 6.0) * math.exp(2.326 * math.log(2.6 / 0.6) / (2 * 1.645)), 3), "L", "derived",
    "99th percentile of the A9c/A9d distribution.",
))
URINE_MEDIAN_SIGMA_LN = _reg(Entry(
    "A9i", "Uncertainty of the urine-per-void median itself (log-normal sigma)",
    round(math.sqrt(math.pi / 2) * math.log(2.6 / 0.6) / (2 * 1.645) / math.sqrt(14), 3),
    "-", "derived",
    "Standard error of a median, sqrt(pi/2) x A9d / sqrt(n), with n = 14 study means "
    "(Rose et al. 2015). Shared by everyone on a flight; does not average out.",
    "https://pmc.ncbi.nlm.nih.gov/articles/PMC4500995/",
))
STOOL_MEDIAN_SIGMA_LN = _reg(Entry(
    "A9j", "Uncertainty of the faeces-per-movement median itself (log-normal sigma)",
    round(math.sqrt(math.pi / 2) * math.sqrt(2 * math.log(149.0 / 126.0)) / math.sqrt(116), 3),
    "-", "derived",
    "Standard error of a median, sqrt(pi/2) x A9h / sqrt(n), with n = 116 study means "
    "(Rose et al. 2015). Shared by everyone on a flight; does not average out.",
    "https://pmc.ncbi.nlm.nih.gov/articles/PMC4500995/",
))
SCALE_STEP_KG = _reg(Entry(
    "A24", "Bathroom-scale display step (default)", 0.1, "kg", "modelling choice",
    "Common digital-scale resolution; the passenger can change it. Each reading is drawn "
    "uniformly within +/- half a step, so the difference has a triangular error.",
))
_reg(Entry(
    "A25", "What is shared on a flight and what is individual", None, "", "modelling choice",
    "Shared by everyone on one flight (drawn once per Monte Carlo run): aircraft type, "
    "seats, load factor, model-uncertainty factor (A4), the population medians (A9i, A9j). "
    "Individual (drawn per passenger): urine per void, faeces per movement, urine density.",
))

# ---------------------------------------------------------------------------
# Aircraft, payload and flight
# ---------------------------------------------------------------------------
_reg(Entry(
    "A4", "Breguet marginal model stands in for the full flight", None, "", "derived",
    "Gap to OpenAP full-flight integration and to Ryerson et al. 2015, measured offline and "
    "carried into the range as a symmetric model-uncertainty factor "
    "(data/model_uncertainty.json). The central value is not adjusted.",
))
_reg(Entry(
    "A5", "Per-type aerodynamics and engines", None, "", "published",
    "OpenAP (TU Delft) drag polars, engine fuel-flow models, WRAP cruise altitude/Mach; "
    "built offline into data/aircraft_params.json",
    "https://github.com/TUDelft-CNS-ATM/openap",
))
_reg(Entry(
    "A6", "Aircraft type when the passenger doesn't know it", None, "", "modelling choice",
    "Equal weights over airliner types whose typical range covers the distance; "
    "narrow-bodies only below 2,500 km, wide-bodies only above 6,000 km.",
))
DISTANCE_FALLBACK_FACTOR = _reg(Entry(
    "A7", "Flown distance / great-circle distance (fallback)", 1.052, "-", "published",
    "Google TIM global fallback (Teoh et al. 2019 mean lateral inefficiency, GAIA ADS-B); "
    "used only when TIM does not return its own distance",
    "https://github.com/google/travel-impact-model",
))
_reg(Entry(
    "A8", "Time in the air", None, "h", "derived",
    "t = t0 + d / V per type, fitted to OpenAP WRAP climb-cruise-descent profiles at two "
    "distances (a kinematic fit, not a fuel fit).",
    "",
    "Varies in the Monte Carlo only through the aircraft type; winds and holding are not "
    "modelled.",
))
CO2_PER_KG_FUEL = _reg(Entry(
    "A10", "CO2 per kg of jet fuel burned", 3.16, "kg CO2 / kg fuel", "law/standard",
    "ICAO; Commission Implementing Regulation (EU) 2018/2066 (MRR), Annex VI",
    "",
    "Tank-to-wake. Google TIM uses 3.1894 kg CO2e TTW and 3.8359 well-to-wake.",
))
CO2_WTW_PER_KG_FUEL = 3.8359
_reg(Entry(
    "A11", "Taxi and take-off roll fuel do not depend on the extra mass", None, "",
    "physics",
    "Engines are at idle (taxi) or rated thrust (roll); a few hundred grams change "
    "neither. Excluded from both models.",
))
_reg(Entry(
    "A13", "Cabin class changes only Google's context figure, not the physics", None, "",
    "physics", "A kilogram is a kilogram in any seat.",
))
_reg(Entry(
    "A14", "Seats on board", None, "seats", "published",
    "OpenAP typical seat range (pax low-high) per type",
    "https://github.com/TUDelft-CNS-ATM/openap",
))
LOAD_FACTOR = _reg(Entry(
    "A15", "Passenger load factor (share of seats filled)", 0.845, "-", "published",
    "Google TIM global default (US 2019 data); IATA reports 83.6 % for 2025",
    "https://github.com/google/travel-impact-model",
))
LOAD_FACTOR_SD = _reg(Entry(
    "A15b", "Load factor spread (normal SD, clipped 0.5-1.0)", 0.05, "-", "modelling choice",
    "Covers month-to-month and route variation around the global average.",
))
_reg(Entry(
    "A16", "Flight scenario baseline: nobody goes before boarding", None, "",
    "modelling choice",
    "Some passengers already go, so the flight scenario is the upper end of what a "
    "'go before you board' campaign could add.",
))
_reg(Entry(
    "A17", "Other passengers' mass", None, "", "modelling choice",
    "Drawn from the population defaults (A9), not from your personal inputs. "
    "A toggle limits it to urine only.",
))
PAX_MASS_KG = _reg(Entry(
    "A18", "Mass per passenger incl. checked baggage (for take-off mass)", 100.0, "kg",
    "law/standard", "ISO 14083 A.4.2, as used by Google TIM; belly cargo not modelled",
    "https://github.com/google/travel-impact-model",
    "Cargo would raise mid-flight mass and slightly raise the marginal rate (covered by A4).",
))
CONTINGENCY_FRACTION = _reg(Entry(
    "A19a", "Contingency fuel", 0.05, "of trip fuel", "modelling choice",
    "Typical EASA fuel scheme value, simplified.",
))
RESERVE_HOURS = _reg(Entry(
    "A19b", "Final reserve + alternate fuel", 1.0, "h of cruise fuel at zero-fuel mass",
    "modelling choice", "30 min final reserve + ~30 min alternate, simplified.",
))
_reg(Entry(
    "A19c", "Take-off mass capped at maximum take-off mass (MTOW)", None, "", "physics",
    "Near a type's published range, standard passengers + trip fuel + reserves can exceed "
    "MTOW (6 of 35 types at 80 % of range). The take-off mass is then capped at MTOW, as an "
    "airline would offload payload or margin; mid-flight mass = MTOW - half the trip fuel.",
))
_reg(Entry(
    "A20", "Marginal rate evaluated at mid-flight mass", None, "", "physics",
    "Extra drag per extra kg grows with the lift coefficient, so the rate is read at "
    "take-off mass minus half the trip fuel.",
))

# ---------------------------------------------------------------------------
# Everyday comparisons
# ---------------------------------------------------------------------------
PHONE_MODEL = _reg(Entry(
    "E1", "Phone used for the comparison: iPhone 16, the world's best-selling smartphone in 2025",
    "iPhone 16", "", "published",
    "Counterpoint Research, Global Handset Model Sales Tracker: 'iPhone 16 World's "
    "Best-selling Smartphone in 2025'",
    "https://counterpointresearch.com/en/insights/iphone-16-worlds-best-selling-smartphone-in-2025-apple-takes-7-spots-in-top-10-models",
    "Best-selling in 2025, the latest full year, is a proxy for 'most common in use', which "
    "no public source counts by model. In Q2 2026 the iPhone 17 led sales.",
))
PASSENGERS_PER_YEAR = _reg(Entry(
    "E2", "Airline passengers worldwide per year (2025)", 5.0e9, "passengers", "published",
    "IATA Annual Review 2026: 'nearly five billion travellers' in 2025",
    "https://www.iata.org/en/publications/annual-review",
))
PHONE_CHARGE_WH = _reg(Entry(
    "E3", "Electricity from the socket for one full charge of an iPhone 16 (wired)", 19.4, "Wh",
    "derived",
    "US EPA Greenhouse Gas Equivalencies Calculator, 'Number of smartphones charged' (US DOE "
    "data; iPhone 16 per EPA's October 2024 revision note): 28.446 Wh per 24 h minus "
    "22 h x 0.411 W maintenance mode = 19.4 Wh. US government work, public domain",
    "https://www.epa.gov/energy/greenhouse-gas-equivalencies-calculator-calculations-and-references",
    "Sanity check: the iPhone 16 battery stores 13.84 Wh (Wikipedia, iPhone 16 specifications), "
    "so about 71 % of the socket energy reaches the battery; the rest is charger and charging "
    "loss.",
))
GRID_G_CO2E_PER_KWH = _reg(Entry(
    "E4", "Average EU-27 electricity, GHG intensity of generation (2025, early estimate)", 178.5,
    "g CO2e/kWh", "published",
    "European Environment Agency indicator 'Greenhouse gas emission intensity of electricity "
    "generation in Europe', Figure 1 (EU level), published 9 Nov 2026: 178.4743 g CO2e/kWh "
    "for 2025 (183.4 for 2024)",
    "https://www.eea.europa.eu/en/analysis/indicators/greenhouse-gas-emission-intensity-of-1",
    "Per kWh generated: grid losses between power station and socket are not included, so the "
    "phone-charge count is slightly high. The EU average is a choice: on a coal-heavy national "
    "grid the count is lower, on a mostly hydro or nuclear grid much higher.",
))

# ---------------------------------------------------------------------------
# Monte Carlo
# ---------------------------------------------------------------------------
MC_DRAWS = 5000
MC_SEED = 20261205


def registry_rows() -> list[Entry]:
    """Entries sorted by id (A1, A2, ..., A9a, ..., E1)."""
    def key(e: Entry):
        head = e.id[0]
        num = "".join(ch for ch in e.id[1:] if ch.isdigit())
        tail = "".join(ch for ch in e.id[1:] if not ch.isdigit())
        return (head, int(num or 0), tail)
    return sorted(REGISTRY.values(), key=key)


# How the app's "Assumptions & sources" tab groups the entries. Every entry is in
# exactly one group.
GROUPS: dict[str, tuple[str, ...]] = {
    "Toilet & fuel": ("A1", "A1b", "A2", "A3", "A10", "A11", "A13"),
    "What you leave": ("A9a", "A9b", "A9c", "A9d", "A9e", "A9f", "A9g", "A9h", "A9i", "A9j",
                       "A12", "A21", "A21b", "A21c", "A22", "A23", "A24"),
    "Flight": ("A5", "A6", "A7", "A8", "A14", "A15", "A15b", "A18", "A19a", "A19b", "A19c",
               "A20"),
    "Ranges & scenario": ("A4", "A16", "A17", "A25"),
    "Comparisons": ("E1", "E2", "E3", "E4"),
}
