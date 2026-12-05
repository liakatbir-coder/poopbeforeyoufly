"""
tim_client.py
-------------
Google Travel Impact Model (TIM) API: confirms the scheduled flight, returns the
distance TIM estimates for it and TIM's per-passenger CO2 (context only).
Data: Google Travel Impact Model, CC BY-SA 4.0. https://travelimpactmodel.org

  today or later : POST v1/flights:computeDetailedFlightEmissions
  past (2019+)   : POST v1/flights:computeScope3DetailedFlightEmissions

The API key travels in the X-goog-api-key header, never in the URL, so it can't end up
in a log line or an error message. Nothing here raises: every outcome is a TimResult.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass

import requests

from .flight_input import FlightNumber, is_past

BASE = "https://travelimpactmodel.googleapis.com/v1/flights:"
FUTURE_METHOD = "computeDetailedFlightEmissions"
SCOPE3_METHOD = "computeScope3DetailedFlightEmissions"
CABIN_JSON = {"ECONOMY": "economy", "PREMIUM_ECONOMY": "premiumEconomy",
              "BUSINESS": "business", "FIRST": "first"}
TIMEOUT_S = 10


@dataclass(frozen=True)
class TimResult:
    status: str                       # confirmed | not_found | error | no_key
    method: str = ""                  # future | scope3
    distance_km: float | None = None
    co2e_ttw_g_per_pax: int | None = None   # tank-to-wake, comparable to our 3.16 basis
    co2e_wtw_g_per_pax: int | None = None   # well-to-wake total
    contrails_bucket: str | None = None     # future method only
    source: str | None = None
    model_version: str | None = None
    calculator_url: str | None = None
    message: str = ""

    @property
    def confirmed(self) -> bool:
        return self.status == "confirmed"


def _date(d: dt.date) -> dict:
    return {"year": d.year, "month": d.month, "day": d.day}


def future_request(fn: FlightNumber, origin: str, destination: str, date: dt.date) -> dict:
    return {"flights": [{"origin": origin, "destination": destination,
                         "operatingCarrierCode": fn.carrier, "flightNumber": fn.number,
                         "departureDate": _date(date)}]}


def scope3_request(fn: FlightNumber, origin: str, destination: str, date: dt.date,
                   cabin: str) -> dict:
    # No distanceKm: we want TIM's own match, not a distance-based fallback.
    return {"flights": [{"origin": origin, "destination": destination,
                         "carrierCode": fn.carrier, "flightNumber": fn.number,
                         "departureDate": _date(date), "cabinClass": cabin}]}


def _int(x) -> int | None:
    try:
        return int(x)
    except (TypeError, ValueError):
        return None


def _distance(metadata: dict | None) -> float | None:
    entries = ((metadata or {}).get("emissionsProvenance") or {}).get("provenanceEntries") or []
    with_km = [e for e in entries if e.get("estimatedFlightDistanceKm") is not None]
    with_km.sort(key=lambda e: e.get("provenanceEntryType") != "DISTANCE_ADJUSTMENT")
    return float(with_km[0]["estimatedFlightDistanceKm"]) if with_km else None


def _version(mv: dict | None) -> str | None:
    if not mv:
        return None
    return mv.get("dated") or ".".join(str(mv.get(k, 0)) for k in ("major", "minor", "patch"))


def parse_future(body: dict, cabin: str = "ECONOMY") -> TimResult:
    items = body.get("flightsWithDetailedEmissions") or []
    if not items:
        return TimResult("not_found", "future", message="TIM returned no flight.")
    item = items[0]
    det = item.get("flightEmissionsDetails") or {}
    total = (det.get("emissionsGramsPerPax") or {}).get(CABIN_JSON[cabin])
    ttw = ((det.get("emissionsBreakdown") or {}).get("ttwEmissionsGramsPerPax") or {}).get(CABIN_JSON[cabin])
    meta = item.get("emissionsMetadata") or {}
    common = dict(method="future", model_version=_version(body.get("modelVersion")),
                  calculator_url=meta.get("timWebsiteEmissionsCalculatorUrl"))
    if total is None:
        errs = "; ".join(e.get("message", "") for e in item.get("errors") or [] if e.get("message"))
        return TimResult("not_found", message=errs or "TIM has no estimate for this flight.", **common)
    return TimResult("confirmed", distance_km=_distance(meta), co2e_ttw_g_per_pax=_int(ttw),
                     co2e_wtw_g_per_pax=_int(total), contrails_bucket=det.get("contrailsImpactBucket"),
                     source=det.get("source"), **common)


def parse_scope3(body: dict) -> TimResult:
    items = body.get("flightsDetailedEmissions") or []
    if not items:
        return TimResult("not_found", "scope3", message="TIM returned no flight.")
    item = items[0]
    fe = item.get("flightEmissions") or {}
    meta = item.get("emissionsMetadata") or {}
    common = dict(method="scope3", source=fe.get("source"),
                  model_version=_version(body.get("modelVersion") or fe.get("modelVersion")),
                  calculator_url=meta.get("timWebsiteEmissionsCalculatorUrl"))
    if fe.get("source") != "TIM_EMISSIONS" or _int(fe.get("wtwEmissionsGramsPerPax")) is None:
        return TimResult("not_found", message="TIM did not match this specific flight.", **common)
    return TimResult("confirmed", distance_km=_distance(meta),
                     co2e_ttw_g_per_pax=_int(fe.get("ttwEmissionsGramsPerPax")),
                     co2e_wtw_g_per_pax=_int(fe.get("wtwEmissionsGramsPerPax")), **common)


def _post(method: str, payload: dict, api_key: str, session=None) -> tuple[dict | None, str]:
    http = session or requests
    try:
        r = http.post(BASE + method, json=payload, timeout=TIMEOUT_S,
                      headers={"X-goog-api-key": api_key, "Content-Type": "application/json"})
    except requests.RequestException as e:
        return None, f"Couldn't reach Google TIM ({type(e).__name__})."
    if r.status_code != 200:
        try:
            msg = r.json().get("error", {}).get("message", "")
        except ValueError:
            msg = ""
        return None, f"Google TIM answered HTTP {r.status_code}. {msg}".strip()
    try:
        return r.json(), ""
    except ValueError:
        return None, "Google TIM sent a reply we couldn't read."


def lookup(fn: FlightNumber, origin: str, destination: str, date: dt.date,
           cabin: str = "ECONOMY", api_key: str | None = None, session=None,
           today: dt.date | None = None) -> TimResult:
    if not api_key:
        return TimResult("no_key", message="No Google TIM key configured.")
    today = today or dt.datetime.now(dt.timezone.utc).date()
    order = ["scope3", "future"] if is_past(date, today) else ["future", "scope3"]
    # The other method is only worth a try within a day of today (time-zone edge).
    if abs((date - today).days) > 1:
        order = order[:1]
    last = TimResult("not_found")
    for method in order:
        if method == "future":
            body, err = _post(FUTURE_METHOD, future_request(fn, origin, destination, date), api_key, session)
            res = parse_future(body, cabin) if body is not None else TimResult("error", "future", message=err)
        else:
            body, err = _post(SCOPE3_METHOD, scope3_request(fn, origin, destination, date, cabin), api_key, session)
            res = parse_scope3(body) if body is not None else TimResult("error", "scope3", message=err)
        if res.confirmed:
            return res
        last = res
    return last
