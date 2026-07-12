"""Tests for the flights_nlp date resolver."""

from datetime import date

from flights_nlp.date_resolver import resolve_date, resolve_dates


# Use a fixed reference date for deterministic tests.
REF = date(2026, 7, 11)  # Saturday


class TestRelativeDates:
    def test_today(self):
        assert resolve_date("today", REF) == date(2026, 7, 11)

    def test_tomorrow(self):
        assert resolve_date("tomorrow", REF) == date(2026, 7, 12)

    def test_next_week(self):
        # 7 days from today (REF is July 11) → July 18
        assert resolve_date("next week", REF) == date(2026, 7, 18)

    def test_next_weekday(self):
        # Next Wednesday from Saturday (July 11) → July 15
        assert resolve_date("next Wednesday", REF) == date(2026, 7, 15)

    def test_next_weekday_same_day(self):
        # "next Saturday" when ref is Saturday → should be next week's Saturday
        assert resolve_date("next Saturday", REF) == date(2026, 7, 18)

    def test_this_weekday(self):
        # "this Monday" from Saturday → next Monday (July 13)
        assert resolve_date("this Monday", REF) == date(2026, 7, 13)

    def test_in_n_days(self):
        assert resolve_date("in 3 days", REF) == date(2026, 7, 14)

    def test_in_n_weeks(self):
        assert resolve_date("in 2 weeks", REF) == date(2026, 7, 25)


class TestAbsoluteDates:
    def test_month_day(self):
        assert resolve_date("July 20", REF) == date(2026, 7, 20)

    def test_month_abbr_day(self):
        assert resolve_date("Dec 5", REF) == date(2026, 12, 5)

    def test_month_day_past_this_year(self):
        # "Jan 5" is in the past for 2026-07-11, so it should resolve to 2027
        assert resolve_date("Jan 5", REF) == date(2027, 1, 5)

    def test_slash_format(self):
        assert resolve_date("7/20", REF) == date(2026, 7, 20)

    def test_iso_format(self):
        assert resolve_date("2026-07-20", REF) == date(2026, 7, 20)


class TestReturnDates:
    def test_returning_date(self):
        dep, ret = resolve_dates("next week returning July 25", REF)
        assert dep == date(2026, 7, 18)
        assert ret == date(2026, 7, 25)

    def test_return_on_date(self):
        dep, ret = resolve_dates("tomorrow return on July 30", REF)
        assert dep == date(2026, 7, 12)
        assert ret == date(2026, 7, 30)

    def test_no_return_date(self):
        dep, ret = resolve_dates("next week", REF)
        assert dep == date(2026, 7, 18)
        assert ret is None

    def test_come_back_date(self):
        dep, ret = resolve_dates("July 20 come back July 27", REF)
        assert dep == date(2026, 7, 20)
        assert ret == date(2026, 7, 27)


class TestNoDate:
    def test_no_date_expression(self):
        assert resolve_date("fly somewhere", REF) is None

    def test_empty_string(self):
        assert resolve_date("", REF) is None


class TestCaseInsensitive:
    def test_uppercase_tomorrow(self):
        assert resolve_date("TOMORROW", REF) == date(2026, 7, 12)

    def test_mixed_case_month(self):
        assert resolve_date("JULY 20", REF) == date(2026, 7, 20)


class TestJapaneseDates:
    def test_ja_relative_days(self):
        assert resolve_date("今日", REF) == date(2026, 7, 11)
        assert resolve_date("本日", REF) == date(2026, 7, 11)
        assert resolve_date("明日", REF) == date(2026, 7, 12)
        assert resolve_date("明後日", REF) == date(2026, 7, 13)

    def test_ja_relative_weeks(self):
        assert resolve_date("来週", REF) == date(2026, 7, 18) # Saturday -> Next Saturday

    def test_ja_weekdays(self):
        assert resolve_date("来週の火曜日", REF) == date(2026, 7, 14)
        assert resolve_date("今週の日曜日", REF) == date(2026, 7, 12)
        assert resolve_date("月曜日", REF) == date(2026, 7, 13)

    def test_ja_offsets(self):
        assert resolve_date("3日後", REF) == date(2026, 7, 14)
        assert resolve_date("2週間後", REF) == date(2026, 7, 25)

    def test_ja_absolute(self):
        assert resolve_date("7月20日", REF) == date(2026, 7, 20)
        assert resolve_date("2026年7月20日", REF) == date(2026, 7, 20)

    def test_ja_returns(self):
        dep, ret = resolve_dates("来週の月曜発7月25日戻り", REF)
        assert dep == date(2026, 7, 13)
        assert ret == date(2026, 7, 25)

        dep, ret = resolve_dates("明日発 帰りは7月30日", REF)
        assert dep == date(2026, 7, 12)
        assert ret == date(2026, 7, 30)

    def test_duration_based_returns(self):
        dep, ret = resolve_dates("tomorrow for a week", REF)
        assert dep == date(2026, 7, 12)
        assert ret == date(2026, 7, 19)

        dep, ret = resolve_dates("7/20 for 3 days", REF)
        assert dep == date(2026, 7, 20)
        assert ret == date(2026, 7, 23)

        dep, ret = resolve_dates("明日から一週間の予定", REF)
        assert dep == date(2026, 7, 12)
        assert ret == date(2026, 7, 19)

        dep, ret = resolve_dates("来週月曜から3日間", REF)
        assert dep == date(2026, 7, 13)
        assert ret == date(2026, 7, 16)

