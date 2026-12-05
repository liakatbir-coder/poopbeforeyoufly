"""
flight_input.py
---------------
Parses what the passenger types into what Google TIM needs.

IATA airline designators are two characters and may contain one digit (U2, 4U, W6, 3K),
so the first two characters are the carrier and the rest is the flight number.
"""

from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass

CABINS = ("ECONOMY", "PREMIUM_ECONOMY", "BUSINESS", "FIRST")
CABIN_LABELS = {"ECONOMY": "Economy", "PREMIUM_ECONOMY": "Premium economy",
                "BUSINESS": "Business", "FIRST": "First"}


class FlightInputError(ValueError):
    """A message meant for the passenger."""


@dataclass(frozen=True)
class FlightNumber:
    carrier: str   # IATA designator of the operating airline, e.g. "LH"
    number: int    # e.g. 400

    def __str__(self) -> str:
        return f"{self.carrier} {self.number}"


def parse_flight_number(text: str) -> FlightNumber:
    raw = (text or "").strip().upper()
    s = re.sub(r"[\s\-]", "", raw)
    if not s:
        raise FlightInputError("Enter a flight number, for example LH400.")
    if re.fullmatch(r"[A-Z]{3}\d{1,4}", s):
        raise FlightInputError(
            f"'{raw}' looks like a three-letter ICAO airline code. Use the two-character "
            "IATA code printed on your boarding pass (for example DLH400 is LH400).")
    m = re.fullmatch(r"([A-Z0-9]{2})(\d{1,4})", s)
    if not m:
        if re.fullmatch(r"[A-Z0-9]{2}\d{1,4}[A-Z]", s):
            raise FlightInputError("Leave off the letter at the end of the flight number.")
        raise FlightInputError(
            f"'{raw}' isn't a flight number we can read. It should be a two-character "
            "airline code followed by up to four digits, for example LH400 or U2 1234.")
    carrier, digits = m.groups()
    if carrier.isdigit():
        raise FlightInputError("An airline code has at least one letter (for example 4U or U2).")
    number = int(digits)
    if number == 0:
        raise FlightInputError("A flight number can't be zero.")
    return FlightNumber(carrier, number)


def is_past(date: dt.date, today: dt.date | None = None) -> bool:
    """Past dates go to TIM's Scope 3 method, today and later to the forward-looking one."""
    return date < (today or dt.datetime.now(dt.timezone.utc).date())
