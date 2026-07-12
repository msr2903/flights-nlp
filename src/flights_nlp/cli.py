"""CLI entry point for flights-nlp.

Provides a terminal interface to parse natural-language flight search queries
and output structured results in JSON or table format.
"""

from __future__ import annotations

import json
import sys

import click

from flights_nlp.parser import parse


@click.command(
    help="Parse a natural-language flight search query into structured data.",
)
@click.argument("query")
@click.option(
    "--format",
    "output_format",
    type=click.Choice(["json", "table"], case_sensitive=False),
    default="json",
    help="Output format (default: json).",
)
@click.option(
    "--pretty/--no-pretty",
    default=True,
    help="Pretty-print JSON output (default: on).",
)
def main(query: str, output_format: str, pretty: bool) -> None:
    """Parse QUERY and output the result.

    QUERY is a natural-language flight search string, e.g.:

      \b
      "Tokyo to Sapporo next week 3 adults"
      "大阪から福岡 tomorrow one way"
    """
    try:
        result = parse(query)
    except ValueError as exc:
        click.secho(f"Error: {exc}", fg="red", err=True)
        sys.exit(1)

    if output_format == "json":
        if pretty:
            click.echo(result.to_json(pretty=True))
        else:
            click.echo(result.to_json())

    elif output_format == "table":
        _print_table(result)


def _print_table(result) -> None:
    """Print the flight query as a formatted table."""
    origin_display = result.origin
    if result.origin_city_code:
        origin_display += f" [{result.origin_city_code}]"
    if result.origin_iata:
        origin_display += f" ({','.join(result.origin_iata)})"

    dest_display = result.destination
    if result.destination_city_code:
        dest_display += f" [{result.destination_city_code}]"
    if result.destination_iata:
        dest_display += f" ({','.join(result.destination_iata)})"

    rows = [
        ("Origin", origin_display),
        ("Destination", dest_display),
        ("Departure Date", str(result.departure_date) if result.departure_date else "—"),
        ("Return Date", str(result.return_date) if result.return_date else "—"),
        ("Trip Type", result.trip_type),
        ("Adults", str(result.adults)),
        ("Children", str(result.children)),
        ("Infants", str(result.infants)),
    ]

    # Calculate column widths
    label_width = max(len(r[0]) for r in rows) + 2
    value_width = max(len(r[1]) for r in rows) + 2

    # Top border
    click.echo(f"┌{'─' * label_width}┬{'─' * value_width}┐")
    # Header
    click.echo(f"│{'Field'.center(label_width)}│{'Value'.center(value_width)}│")
    # Separator
    click.echo(f"├{'─' * label_width}┼{'─' * value_width}┤")
    # Data rows
    for label, value in rows:
        click.echo(f"│ {label.ljust(label_width - 2)} │ {value.ljust(value_width - 2)} │")
    # Bottom border
    click.echo(f"└{'─' * label_width}┴{'─' * value_width}┘")


if __name__ == "__main__":
    main()
