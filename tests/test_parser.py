"""Tests for the flights_nlp parser."""

from datetime import date

from flights_nlp.parser import parse


# Fixed reference date for deterministic tests (Saturday, July 11, 2026).
REF = date(2026, 7, 11)


class TestBasicRoutes:
    def test_simple_route(self):
        q = parse("Tokyo to Sapporo", reference_date=REF)
        assert q.origin == "Tokyo"
        assert q.destination == "Sapporo"

    def test_from_to_route(self):
        q = parse("from Osaka to Fukuoka", reference_date=REF)
        assert q.origin == "Osaka"
        assert q.destination == "Fukuoka"

    def test_iata_codes_resolved(self):
        q = parse("Tokyo to Sapporo", reference_date=REF)
        assert "HND" in q.origin_iata or "NRT" in q.origin_iata
        assert "CTS" in q.destination_iata
        assert q.origin_city_code == "TYO"
        assert q.destination_city_code == "SPK"


class TestJapaneseRoutes:
    def test_kanji_cities(self):
        q = parse("東京から札幌", reference_date=REF)
        assert q.origin == "Tokyo"
        assert q.destination == "Sapporo"

    def test_kanji_with_extras(self):
        q = parse("大阪から福岡 tomorrow", reference_date=REF)
        assert q.origin == "Osaka"
        assert q.destination == "Fukuoka"
        assert q.departure_date == date(2026, 7, 12)

    def test_ja_route_variations(self):
        q1 = parse("東京発札幌行き", reference_date=REF)
        assert q1.origin == "Tokyo"
        assert q1.destination == "Sapporo"

        q2 = parse("羽田発新千歳着", reference_date=REF)
        assert q2.origin == "Tokyo"
        assert q2.destination == "Sapporo"

        q3 = parse("東京 - 札幌", reference_date=REF)
        assert q3.origin == "Tokyo"
        assert q3.destination == "Sapporo"

    def test_ja_passengers(self):
        q1 = parse("東京から札幌 大人3人", reference_date=REF)
        assert q1.adults == 3
        assert q1.children == 0

        q2 = parse("東京から札幌 大人2名 子供1名 幼児1人", reference_date=REF)
        assert q2.adults == 2
        assert q2.children == 1
        assert q2.infants == 1

    def test_ja_trip_types(self):
        q1 = parse("東京から札幌 片道", reference_date=REF)
        assert q1.trip_type == "one_way"

        q2 = parse("東京から札幌 往復", reference_date=REF)
        assert q2.trip_type == "round_trip"

    def test_ja_spaceless_sentences(self):
        # Spaceless continuous Japanese sentences
        q = parse("東京発札幌行き明日往復大人2人子供1人7月25日戻り", reference_date=REF)
        assert q.origin == "Tokyo"
        assert q.destination == "Sapporo"
        assert q.departure_date == date(2026, 7, 12)
        assert q.return_date == date(2026, 7, 25)
        assert q.trip_type == "round_trip"
        assert q.adults == 2
        assert q.children == 1
        assert q.infants == 0

        q2 = parse("東京から札幌明日片道大人3名", reference_date=REF)
        assert q2.origin == "Tokyo"
        assert q2.destination == "Sapporo"
        assert q2.departure_date == date(2026, 7, 12)
        assert q2.trip_type == "one_way"
        assert q2.adults == 3
        assert q2.children == 0
        assert q2.infants == 0



class TestDirectIata:
    def test_direct_airport_iata(self):
        q = parse("HND to CTS tomorrow", reference_date=REF)
        assert q.origin == "Tokyo"
        assert q.origin_iata == ["HND"]
        assert q.origin_city_code == "TYO"
        assert q.destination == "Sapporo"
        assert q.destination_iata == ["CTS"]
        assert q.destination_city_code == "SPK"
        assert q.departure_date == date(2026, 7, 12)

    def test_direct_mac_code(self):
        q = parse("TYO to OSA next week", reference_date=REF)
        assert q.origin == "Tokyo"
        assert q.origin_iata == ["HND", "NRT"]
        assert q.origin_city_code == "TYO"
        assert q.destination == "Osaka"
        assert q.destination_iata == ["ITM", "KIX", "UKB"]
        assert q.destination_city_code == "OSA"
        assert q.departure_date == date(2026, 7, 18)


class TestPassengers:
    def test_adults_only(self):
        q = parse("Tokyo to Sapporo 3 adults", reference_date=REF)
        assert q.adults == 3
        assert q.children == 0
        assert q.infants == 0

    def test_mixed_passengers(self):
        q = parse("Tokyo to Osaka 2 adults 1 child 1 infant", reference_date=REF)
        assert q.adults == 2
        assert q.children == 1
        assert q.infants == 1

    def test_default_passengers(self):
        q = parse("Tokyo to Sapporo", reference_date=REF)
        assert q.adults == 1
        assert q.children == 0
        assert q.infants == 0


class TestTripType:
    def test_default_round_trip(self):
        q = parse("Tokyo to Sapporo", reference_date=REF)
        assert q.trip_type == "round_trip"

    def test_one_way(self):
        q = parse("Tokyo to Sapporo one way", reference_date=REF)
        assert q.trip_type == "one_way"

    def test_one_way_hyphenated(self):
        q = parse("Tokyo to Sapporo one-way", reference_date=REF)
        assert q.trip_type == "one_way"

    def test_round_trip_explicit(self):
        q = parse("Tokyo to Sapporo round trip", reference_date=REF)
        assert q.trip_type == "round_trip"


class TestDates:
    def test_next_week(self):
        q = parse("Tokyo to Sapporo next week", reference_date=REF)
        assert q.departure_date == date(2026, 7, 18)

    def test_tomorrow(self):
        q = parse("Tokyo to Sapporo tomorrow", reference_date=REF)
        assert q.departure_date == date(2026, 7, 12)

    def test_specific_date(self):
        q = parse("Tokyo to Sapporo July 20", reference_date=REF)
        assert q.departure_date == date(2026, 7, 20)

    def test_return_date(self):
        q = parse(
            "Tokyo to Sapporo July 20 returning July 25",
            reference_date=REF,
        )
        assert q.departure_date == date(2026, 7, 20)
        assert q.return_date == date(2026, 7, 25)
        assert q.trip_type == "round_trip"

    def test_no_date(self):
        q = parse("Tokyo to Sapporo 3 adults", reference_date=REF)
        assert q.departure_date is None


class TestFullQueries:
    def test_complete_query(self):
        q = parse(
            "Tokyo to Sapporo next week 3 adults",
            reference_date=REF,
        )
        assert q.origin == "Tokyo"
        assert q.destination == "Sapporo"
        assert q.departure_date == date(2026, 7, 18)
        assert q.adults == 3
        assert q.trip_type == "round_trip"

    def test_one_way_tomorrow(self):
        q = parse(
            "Osaka to Fukuoka tomorrow one way",
            reference_date=REF,
        )
        assert q.origin == "Osaka"
        assert q.destination == "Fukuoka"
        assert q.departure_date == date(2026, 7, 12)
        assert q.trip_type == "one_way"

    def test_round_trip_with_return(self):
        q = parse(
            "Sapporo to Okinawa July 20 returning July 25",
            reference_date=REF,
        )
        assert q.origin == "Sapporo"
        assert q.departure_date == date(2026, 7, 20)
        assert q.return_date == date(2026, 7, 25)


class TestSerialization:
    def test_to_dict(self):
        q = parse("Tokyo to Sapporo tomorrow", reference_date=REF)
        d = q.to_dict()
        assert isinstance(d, dict)
        assert d["origin"] == "Tokyo"
        assert d["departure_date"] == "2026-07-12"

    def test_to_json(self):
        q = parse("Tokyo to Sapporo tomorrow", reference_date=REF)
        j = q.to_json()
        assert isinstance(j, str)
        assert '"Tokyo"' in j


class TestErrors:
    def test_empty_query(self):
        import pytest
        from flights_nlp.exceptions import FlightsNLPError
        with pytest.raises(FlightsNLPError):
            parse("")

    def test_no_route(self):
        import pytest
        from flights_nlp.exceptions import RouteExtractionError
        with pytest.raises(RouteExtractionError):
            parse("3 adults tomorrow")


class TestPreloadModels:
    def test_preload_runs_without_error(self):
        from flights_nlp import preload_models
        # Warm up the cache for English and Japanese
        preload_models(["en", "ja"])
