"""Resolve natural-language date expressions to :class:`datetime.date` objects.

Only standard-library modules (``datetime``, ``re``, ``calendar``) are used —
no external date-parsing libraries.
"""

from __future__ import annotations

import calendar
import logging
import re
from datetime import date, timedelta
from typing import Dict

from flights_nlp.exceptions import DateResolutionError

logger = logging.getLogger("flights_nlp.date_resolver")

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

_WEEKDAY_MAP: Dict[str, int] = {
    name.lower(): idx for idx, name in enumerate(calendar.day_name)
}
# Also accept 3-letter abbreviations (mon, tue, …)
_WEEKDAY_MAP.update(
    {name[:3].lower(): idx for idx, name in enumerate(calendar.day_name)}
)

_MONTH_MAP: Dict[str, int] = {}
for _i in range(1, 13):
    _MONTH_MAP[calendar.month_name[_i].lower()] = _i
    _MONTH_MAP[calendar.month_abbr[_i].lower()] = _i

_WEEKDAY_NAMES = "|".join(
    sorted(_WEEKDAY_MAP.keys(), key=len, reverse=True)
)
_MONTH_NAMES = "|".join(
    sorted(_MONTH_MAP.keys(), key=len, reverse=True)
)

# Japanese Weekday Mapping
_JA_WEEKDAY_MAP: Dict[str, int] = {
    "月": 0, "火": 1, "水": 2, "木": 3, "金": 4, "土": 5, "日": 6
}

# Individual date-expression patterns (order matters – most specific first)
# ---------------------------------------------------------------------------

# ISO format: 2026-07-20
_RE_ISO = re.compile(
    r"(?P<year>\d{4})-(?P<month>\d{1,2})-(?P<day>\d{1,2})", re.IGNORECASE
)

# Month day: "July 20", "Dec 5"
_RE_MONTH_DAY = re.compile(
    rf"(?P<month>{_MONTH_NAMES})\.?\s+(?P<day>\d{{1,2}})(?:st|nd|rd|th)?", re.IGNORECASE
)

# Slash with year: 2026/07/20
_RE_SLASH_YEAR = re.compile(
    r"(?P<year>\d{4})\s*/\s*(?P<month>\d{1,2})\s*/\s*(?P<day>\d{1,2})", re.IGNORECASE
)

# Numeric month/day: 7/20
_RE_SLASH = re.compile(
    r"(?P<month>\d{1,2})\s*/\s*(?P<day>\d{1,2})", re.IGNORECASE
)

# "in N days"
_RE_IN_DAYS = re.compile(
    r"in\s+(?P<n>\d+)\s+days?", re.IGNORECASE
)

# "in N weeks"
_RE_IN_WEEKS = re.compile(
    r"in\s+(?P<n>\d+)\s+weeks?", re.IGNORECASE
)

# "next {weekday}"
_RE_NEXT_WEEKDAY = re.compile(
    rf"next\s+(?P<weekday>{_WEEKDAY_NAMES})", re.IGNORECASE
)

# "this {weekday}"
_RE_THIS_WEEKDAY = re.compile(
    rf"this\s+(?P<weekday>{_WEEKDAY_NAMES})", re.IGNORECASE
)

# "next week"
_RE_NEXT_WEEK = re.compile(r"next\s+week", re.IGNORECASE)

# "tomorrow"
_RE_TOMORROW = re.compile(r"\btomorrow\b", re.IGNORECASE)

# "today"
_RE_TODAY = re.compile(r"\btoday\b", re.IGNORECASE)

# "N weeks later" / "N weeks after"
_RE_WEEKS_LATER = re.compile(
    r"\b(?P<n>\d+|one|two|three|four|five|six|seven|eight|nine|ten)\s+weeks?(?:\s+later|\s+after)?\b",
    re.IGNORECASE
)

# "N days later" / "N days after"
_RE_DAYS_LATER = re.compile(
    r"\b(?P<n>\d+|one|two|three|four|five|six|seven|eight|nine|ten)\s+days?(?:\s+later|\s+after)?\b",
    re.IGNORECASE
)

_ENG_NUM_MAP = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
}

# Japanese patterns
_RE_JA_FULL_DATE = re.compile(
    r"(?P<year>\d{4})\s*年\s*(?P<month>\d{1,2})\s*月\s*(?P<day>\d{1,2})\s*日"
)
_RE_JA_MONTH_DAY = re.compile(
    r"(?P<month>\d{1,2})\s*月\s*(?P<day>\d{1,2})\s*日"
)
_RE_JA_IN_DAYS = re.compile(
    r"(?P<n>\d+)\s*日\s*後"
)
_RE_JA_IN_WEEKS = re.compile(
    r"(?P<n>\d+)\s*週\s*間\s*後"
)
_RE_JA_WEEK_AFTER_NEXT_WEEKDAY = re.compile(
    r"(?:再来週の?|再来週\s*の?\s*)\s*(?P<weekday>[月火水木金土日])\s*(?:曜|曜日)?"
)
_RE_JA_NEXT_WEEKDAY = re.compile(
    r"(?:来週の?|次の?|来週\s*の?\s*|次\s*の?\s*)\s*(?P<weekday>[月火水木金土日])\s*(?:曜|曜日)?"
)
_RE_JA_THIS_WEEKDAY = re.compile(
    r"(?:今週の?|今週\s*の?\s*)\s*(?P<weekday>[月火水木金土日])\s*(?:曜|曜日)?"
)
_RE_JA_WEEKDAY = re.compile(
    r"\b(?P<weekday>[月火水木金土日])\s*(?:曜日|曜)\b"
)
_RE_JA_TODAY = re.compile(r"(?:今日|本日)")
_RE_JA_TOMORROW = re.compile(r"明日")
_RE_JA_DAY_AFTER_TOMORROW = re.compile(r"明後日")
_RE_JA_WEEK_AFTER_NEXT = re.compile(r"再来週")
_RE_JA_NEXT_WEEK = re.compile(r"来週")

# ---------------------------------------------------------------------------
# Return-date keyword prefixes
# ---------------------------------------------------------------------------

_RETURN_KEYWORDS = (
    r"return\s+date\s+is\s+on",
    r"return\s+date\s+is",
    r"return\s+date\s+on",
    r"return\s+date",
    r"return\s+is",
    r"return\s+on",
    r"return:",
    r"returning",
    r"return",
    r"come\s+back",
    r"back\s+on",
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _nearest_future_date(month: int, day: int, ref: date) -> date:
    """Return the nearest future occurrence of *month*/*day* from *ref*.

    If the date this year is today or in the future it is used; otherwise
    the same date next year is returned.
    """
    try:
        candidate = date(ref.year, month, day)
    except ValueError:
        # Handle impossible dates (e.g. Feb 30) gracefully
        return ref
    if candidate >= ref:
        return candidate
    return date(ref.year + 1, month, day)


def _parse_single_date(text: str, ref: date) -> date | None:
    """Try every known pattern against *text* and return the first match."""

    # ISO ------------------------------------------------------------------
    m = _RE_ISO.search(text)
    if m:
        try:
            return date(int(m.group("year")), int(m.group("month")), int(m.group("day")))
        except ValueError:
            pass

    # Month day ------------------------------------------------------------
    m = _RE_MONTH_DAY.search(text)
    if m:
        month_num = _MONTH_MAP.get(m.group("month").lower())
        if month_num is not None:
            return _nearest_future_date(month_num, int(m.group("day")), ref)

    # Slash with year ------------------------------------------------------
    m = _RE_SLASH_YEAR.search(text)
    if m:
        try:
            return date(int(m.group("year")), int(m.group("month")), int(m.group("day")))
        except ValueError:
            pass

    # Numeric slash --------------------------------------------------------
    m = _RE_SLASH.search(text)
    if m:
        return _nearest_future_date(int(m.group("month")), int(m.group("day")), ref)

    # "in N weeks" ---------------------------------------------------------
    m = _RE_IN_WEEKS.search(text)
    if m:
        return ref + timedelta(weeks=int(m.group("n")))

    # "in N days" ----------------------------------------------------------
    m = _RE_IN_DAYS.search(text)
    if m:
        return ref + timedelta(days=int(m.group("n")))

    # "N weeks later" / "N weeks after" ------------------------------------
    m = _RE_WEEKS_LATER.search(text)
    if m:
        n_str = m.group("n")
        n_val = int(n_str) if n_str.isdigit() else _ENG_NUM_MAP.get(n_str.lower(), 1)
        return ref + timedelta(weeks=n_val)

    # "N days later" / "N days after" --------------------------------------
    m = _RE_DAYS_LATER.search(text)
    if m:
        n_str = m.group("n")
        n_val = int(n_str) if n_str.isdigit() else _ENG_NUM_MAP.get(n_str.lower(), 1)
        return ref + timedelta(days=n_val)

    # "next {weekday}" -----------------------------------------------------
    m = _RE_NEXT_WEEKDAY.search(text)
    if m:
        target_wd = _WEEKDAY_MAP[m.group("weekday").lower()]
        days_ahead = (target_wd - ref.weekday()) % 7
        # "next X" is always in the future – at least 1 day ahead
        if days_ahead == 0:
            days_ahead = 7
        return ref + timedelta(days=days_ahead)

    # "this {weekday}" -----------------------------------------------------
    m = _RE_THIS_WEEKDAY.search(text)
    if m:
        target_wd = _WEEKDAY_MAP[m.group("weekday").lower()]
        days_ahead = (target_wd - ref.weekday()) % 7
        if days_ahead == 0:
            days_ahead = 7
        return ref + timedelta(days=days_ahead)

    # "next week" ----------------------------------------------------------
    m = _RE_NEXT_WEEK.search(text)
    if m:
        return ref + timedelta(days=7)

    # "tomorrow" -----------------------------------------------------------
    m = _RE_TOMORROW.search(text)
    if m:
        return ref + timedelta(days=1)

    # "today" --------------------------------------------------------------
    m = _RE_TODAY.search(text)
    if m:
        return ref

    # Japanese full date (e.g. 2026年7月20日) --------------------------------
    m = _RE_JA_FULL_DATE.search(text)
    if m:
        try:
            return date(int(m.group("year")), int(m.group("month")), int(m.group("day")))
        except ValueError:
            pass

    # Japanese month day (e.g. 7月20日) --------------------------------------
    m = _RE_JA_MONTH_DAY.search(text)
    if m:
        try:
            return _nearest_future_date(int(m.group("month")), int(m.group("day")), ref)
        except ValueError:
            pass

    # Japanese relative offset days (e.g. 3日後) ----------------------------
    m = _RE_JA_IN_DAYS.search(text)
    if m:
        return ref + timedelta(days=int(m.group("n")))

    # Japanese relative offset weeks (e.g. 2週間後) --------------------------
    m = _RE_JA_IN_WEEKS.search(text)
    if m:
        return ref + timedelta(weeks=int(m.group("n")))

    # Japanese week after next weekday (e.g. 再来週の月曜日) ----------------------
    m = _RE_JA_WEEK_AFTER_NEXT_WEEKDAY.search(text)
    if m:
        target_wd = _JA_WEEKDAY_MAP[m.group("weekday")]
        days_ahead = (target_wd - ref.weekday()) % 7
        if days_ahead == 0:
            days_ahead = 7
        return ref + timedelta(days=days_ahead + 7)

    # Japanese next weekday (e.g. 来週の月曜日) -----------------------------
    m = _RE_JA_NEXT_WEEKDAY.search(text)
    if m:
        target_wd = _JA_WEEKDAY_MAP[m.group("weekday")]
        days_ahead = (target_wd - ref.weekday()) % 7
        if days_ahead == 0:
            days_ahead = 7
        return ref + timedelta(days=days_ahead)

    # Japanese this weekday (e.g. 今週の金曜日) -----------------------------
    m = _RE_JA_THIS_WEEKDAY.search(text)
    if m:
        target_wd = _JA_WEEKDAY_MAP[m.group("weekday")]
        days_ahead = (target_wd - ref.weekday()) % 7
        if days_ahead == 0:
            days_ahead = 7
        return ref + timedelta(days=days_ahead)

    # Japanese raw weekday (e.g. 月曜日) -------------------------------------
    m = _RE_JA_WEEKDAY.search(text)
    if m:
        target_wd = _JA_WEEKDAY_MAP[m.group("weekday")]
        days_ahead = (target_wd - ref.weekday()) % 7
        if days_ahead == 0:
            days_ahead = 7
        return ref + timedelta(days=days_ahead)

    # Japanese week after next (再来週) --------------------------------------
    m = _RE_JA_WEEK_AFTER_NEXT.search(text)
    if m:
        return ref + timedelta(days=14)

    # Japanese next week (来週) ----------------------------------------------
    m = _RE_JA_NEXT_WEEK.search(text)
    if m:
        return ref + timedelta(days=7)

    # Japanese day after tomorrow (明後日) -----------------------------------
    m = _RE_JA_DAY_AFTER_TOMORROW.search(text)
    if m:
        return ref + timedelta(days=2)

    # Japanese tomorrow (明日) -----------------------------------------------
    m = _RE_JA_TOMORROW.search(text)
    if m:
        return ref + timedelta(days=1)

    # Japanese today (今日 / 本日) -------------------------------------------
    m = _RE_JA_TODAY.search(text)
    if m:
        return ref

    return None


# ---------------------------------------------------------------------------
# Build a combined pattern that matches any return-keyword + date expression
# ---------------------------------------------------------------------------

# Date expression sub-patterns used in the return-date regex.  They don't
# need named groups here — we only use them to *locate* the return clause
# so we can feed the date part back into ``_parse_single_date``.
_DATE_EXPR_PATTERN = (
    r"(?:"
    r"\d{4}/\d{1,2}/\d{1,2}"           # slash with year
    r"|\d{4}-\d{1,2}-\d{1,2}"           # ISO
    rf"|(?:{_MONTH_NAMES})\.?\s+\d{{1,2}}(?:st|nd|rd|th)?"  # Month day with ordinal
    r"|\d{1,2}/\d{1,2}"                # slash
    r"|in\s+\d+\s+(?:days?|weeks?)"    # in N days/weeks
    rf"|next\s+(?:{_WEEKDAY_NAMES})"    # next weekday
    rf"|this\s+(?:{_WEEKDAY_NAMES})"    # this weekday
    r"|next\s+week"
    r"|tomorrow"
    r"|today"
    r"|(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten)\s+weeks?(?:\s+later|\s+after)?"
    r"|(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten)\s+days?(?:\s+later|\s+after)?"
    r"|\d{4}\s*年\s*\d{1,2}\s*月\s*\d{1,2}\s*日"       # JA full date
    r"|\d{1,2}\s*月\s*\d{1,2}\s*日"              # JA month day
    r"|\d+\s*日\s*後"                         # JA in N days
    r"|\d+\s*週\s*間\s*後"                       # JA in N weeks
    r"|(?:再来週の?|再来週\s*の?\s*)[月火水木金土日]\s*(?:曜|曜日)?"           # JA week after next weekday
    r"|(?:来週の?|次の?|来週\s*の?\s*|次\s*の?\s*)[月火水木金土日]\s*(?:曜|曜日)?"  # JA next weekday
    r"|(?:今週の?|今週\s*の?\s*)[月火水木金土日]\s*(?:曜|曜日)?"           # JA this weekday
    r"|[月火水木金土日]\s*(?:曜日|曜)"             # JA weekday
    r"|今日|本日|明日|明後日|再来週|来週"       # JA relative
    r")"
)

_RETURN_RE = re.compile(
    rf"\b(?:{'|'.join(_RETURN_KEYWORDS)})\s*(?:about|exactly|approx|around)?\s*(?P<date_expr>{_DATE_EXPR_PATTERN})",
    re.IGNORECASE,
)

_RE_JA_RETURN_PREFIX = re.compile(
    rf"(?:帰りは|戻りは|復路は|復路：|復路:|帰り：|帰り:|戻り：|戻り:)\s*(?:その|出発の|出発から|およそ|約)?\s*(?P<date_expr>{_DATE_EXPR_PATTERN})",
    re.IGNORECASE,
)

_RE_JA_RETURN_SUFFIX = re.compile(
    rf"(?P<date_expr>{_DATE_EXPR_PATTERN})\s*(?:に戻ります|に戻る|に帰る|に帰ります|戻ります|戻る|帰る|帰ります|戻り|帰り|帰着|着)",
    re.IGNORECASE,
)


# Duration-based patterns (e.g. "for a week", "for 3 days", "1週間", "3日間")
_RE_EN_DURATION_WEEK = re.compile(
    r"\bfor\s+(?P<val>a|an|one|two|three|four|five|six|seven|eight|nine|ten|\d+)\s+weeks?\b",
    re.IGNORECASE
)
_RE_EN_DURATION_DAY = re.compile(
    r"\bfor\s+(?P<val>a|an|one|two|three|four|five|six|seven|eight|nine|ten|\d+)\s+days?\b",
    re.IGNORECASE
)
_RE_JA_DURATION_WEEK = re.compile(r"(?P<val>\d+)\s*週間(?!後)", re.IGNORECASE)
_RE_JA_DURATION_DAY = re.compile(
    r"(?<!\d)(?<!月)(?P<val>\d+)\s*(?:日間(?!後)|日\s*(?:の予定(?:です)?|で(?!後)))(?!後)",
    re.IGNORECASE
)

def _parse_duration_val(val_str: str) -> int:
    val_str = val_str.lower().strip()
    mapping = {
        "a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
        "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10
    }
    if val_str in mapping:
        return mapping[val_str]
    try:
        return int(val_str)
    except ValueError:
        return 1


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def resolve_dates(
    text: str,
    reference_date: date | None = None,
) -> tuple[date | None, date | None]:
    """Resolve natural-language date expressions in *text*.

    Parameters
    ----------
    text:
        Free-form English/Japanese text that may contain departure and/or
        return date expressions.
    reference_date:
        The date used as "today" for relative calculations.  Defaults to
        :func:`date.today` when *None*.

    Returns
    -------
    tuple[date | None, date | None]
        ``(departure_date, return_date)``.  Either element is *None* when
        the corresponding date could not be determined.
    """
    from flights_nlp.parser import _normalize_japanese_numbers
    text = _normalize_japanese_numbers(text)

    ref = reference_date if reference_date is not None else date.today()

    # 1. Locate return date expression and its bounds ----------------------
    return_expr_raw = None
    start_pos = -1
    end_pos = -1
    duration_days = None

    # Try English return regex first
    m = _RETURN_RE.search(text)
    if m:
        return_expr_raw = m.group("date_expr")
        start_pos = m.start()
        end_pos = m.end()
    else:
        # Try Japanese prefix return
        m = _RE_JA_RETURN_PREFIX.search(text)
        if m:
            return_expr_raw = m.group("date_expr")
            start_pos = m.start()
            end_pos = m.end()
        else:
            # Try Japanese suffix return
            m = _RE_JA_RETURN_SUFFIX.search(text)
            if m:
                return_expr_raw = m.group("date_expr")
                start_pos = m.start()
                end_pos = m.end()
            else:
                # Try duration patterns!
                m_dur_w = _RE_EN_DURATION_WEEK.search(text)
                if m_dur_w:
                    val = _parse_duration_val(m_dur_w.group("val"))
                    duration_days = val * 7
                    start_pos = m_dur_w.start()
                    end_pos = m_dur_w.end()
                else:
                    m_dur_d = _RE_EN_DURATION_DAY.search(text)
                    if m_dur_d:
                        val = _parse_duration_val(m_dur_d.group("val"))
                        duration_days = val
                        start_pos = m_dur_d.start()
                        end_pos = m_dur_d.end()
                    else:
                        m_dur_ja_w = _RE_JA_DURATION_WEEK.search(text)
                        if m_dur_ja_w:
                            val = _parse_duration_val(m_dur_ja_w.group("val"))
                            duration_days = val * 7
                            start_pos = m_dur_ja_w.start()
                            end_idx = m_dur_ja_w.end()
                            m_sfx = re.match(r"\s*(?:の予定(?:です)?|で)?", text[end_idx:])
                            end_pos = end_idx + (m_sfx.end() if m_sfx else 0)
                        else:
                            m_dur_ja_d = _RE_JA_DURATION_DAY.search(text)
                            if m_dur_ja_d:
                                val = _parse_duration_val(m_dur_ja_d.group("val"))
                                duration_days = val
                                start_pos = m_dur_ja_d.start()
                                end_idx = m_dur_ja_d.end()
                                m_sfx = re.match(r"\s*(?:の予定(?:です)?|で)?", text[end_idx:])
                                end_pos = end_idx + (m_sfx.end() if m_sfx else 0)

    # 2. Extract departure date from the remaining text --------------------
    departure_date: date | None = None
    remaining_text = text
    if start_pos != -1:
        remaining_text = text[:start_pos] + text[end_pos:]

    m_dep = re.search(_DATE_EXPR_PATTERN, remaining_text, re.IGNORECASE)
    remaining_text_after_dep = remaining_text
    if m_dep:
        departure_date = _parse_single_date(m_dep.group(0), ref)
        remaining_text_after_dep = remaining_text[:m_dep.start()] + remaining_text[m_dep.end():]
    else:
        # Fallback to direct parse if pattern check misses
        departure_date = _parse_single_date(remaining_text, ref)

    # 3. Resolve return date
    return_date: date | None = None
    if return_expr_raw:
        ref_for_return = departure_date if departure_date is not None else ref
        return_date = _parse_single_date(return_expr_raw, ref_for_return)
    elif duration_days is not None and departure_date is not None:
        from datetime import timedelta
        return_date = departure_date + timedelta(days=duration_days)
    elif duration_days is not None and departure_date is None:
        # Duration specified but no explicit departure date; anchor from reference date
        from datetime import timedelta
        return_date = ref + timedelta(days=duration_days)
    elif departure_date is not None:
        # Fallback: check if there is a second date in remaining_text_after_dep
        m_ret = re.search(_DATE_EXPR_PATTERN, remaining_text_after_dep, re.IGNORECASE)
        if m_ret:
            return_date = _parse_single_date(m_ret.group(0), departure_date)

    logger.debug("Resolved dates: departure=%s, return=%s", departure_date, return_date)
    return departure_date, return_date


def resolve_date(
    text: str,
    reference_date: date | None = None,
) -> date | None:
    """Convenience wrapper that returns only the first (departure) date.

    Parameters
    ----------
    text:
        Free-form English text containing a date expression.
    reference_date:
        The date used as "today".  Defaults to :func:`date.today`.

    Returns
    -------
    date | None
        The resolved date, or *None* if no date expression was found.
    """
    departure, _ = resolve_dates(text, reference_date)
    return departure
