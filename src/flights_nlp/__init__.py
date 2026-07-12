"""flights-nlp — Natural Language Flight Search Parser.

Parse natural-language flight search queries into structured data::

    from flights_nlp import parse

    result = parse("Tokyo to Sapporo next week 3 adults")
    result.origin          # "Tokyo"
    result.origin_iata     # ["HND", "NRT"]
    result.departure_date  # datetime.date(2026, 7, 14)
    result.adults          # 3
"""

from flights_nlp.models import FlightQuery
from flights_nlp.parser import parse, preload_models
from flights_nlp.exceptions import (
    FlightsNLPError,
    RouteExtractionError,
    DateResolutionError,
    PassengerParsingError,
)

__all__ = [
    "parse",
    "FlightQuery",
    "preload_models",
    "FlightsNLPError",
    "RouteExtractionError",
    "DateResolutionError",
    "PassengerParsingError",
]
