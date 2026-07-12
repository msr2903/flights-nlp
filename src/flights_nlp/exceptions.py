class FlightsNLPError(ValueError):
    """Base exception class for all flights-nlp library errors."""
    pass


class RouteExtractionError(FlightsNLPError):
    """Raised when origin and/or destination cannot be extracted from the query."""
    pass


class DateResolutionError(FlightsNLPError):
    """Raised when query dates cannot be resolved or parsed."""
    pass


class PassengerParsingError(FlightsNLPError):
    """Raised when passenger counts are invalid or parsing fails."""
    pass
