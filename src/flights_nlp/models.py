"""Pydantic models for structured flight search queries."""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field


class FlightQuery(BaseModel):
    """Structured representation of a parsed flight search query."""

    origin: str
    """Origin city or airport name, e.g. "Tokyo"."""

    origin_iata: list[str] = Field(default_factory=list)
    """IATA codes for origin airports, e.g. ["HND", "NRT"]."""

    origin_city_code: str | None = None
    """Multi-Airport City code for origin, e.g. "TYO" for Tokyo (all airports)."""

    destination: str
    """Destination city or airport name, e.g. "Sapporo"."""

    destination_iata: list[str] = Field(default_factory=list)
    """IATA codes for destination airports, e.g. ["CTS"]."""

    destination_city_code: str | None = None
    """Multi-Airport City code for destination, e.g. "SPK" for Sapporo (all airports)."""

    departure_date: date | None = None
    """Resolved absolute departure date."""

    return_date: date | None = None
    """Resolved absolute return date (for round-trip queries)."""

    trip_type: Literal["round_trip", "one_way"] = "round_trip"
    """Whether the trip is round-trip or one-way."""

    adults: int = 1
    """Number of adult passengers."""

    children: int = 0
    """Number of child passengers."""

    infants: int = 0
    """Number of infant passengers."""

    def to_dict(self) -> dict:
        """Serialize the query to a plain dictionary.

        Uses ``mode='json'`` so that :class:`~datetime.date` values are
        converted to ISO-format strings rather than kept as Python objects.
        """
        return self.model_dump(mode="json")

    def to_json(self, pretty: bool = False) -> str:
        """Serialize the query to a JSON string.

        Parameters
        ----------
        pretty:
            If *True*, the output is indented for readability.
        """
        if pretty:
            return self.model_dump_json(indent=2)
        return self.model_dump_json()
