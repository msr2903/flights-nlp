"""Core parser for natural-language flight search queries.

Uses a hybrid model-backed spaCy pipeline for route extraction, and regex-based engines
for date, passenger, and trip type resolution.
"""

from __future__ import annotations

import logging
import re
from datetime import date
from functools import lru_cache
from typing import Dict, Tuple

import spacy
from flights_nlp.city_lookup import get_all_city_names, lookup_city
from flights_nlp.date_resolver import resolve_dates
from flights_nlp.models import FlightQuery
from flights_nlp.exceptions import FlightsNLPError, RouteExtractionError, PassengerParsingError


logger = logging.getLogger("flights_nlp.parser")


# ---------------------------------------------------------------------------
# Language Model Cache
# ---------------------------------------------------------------------------
@lru_cache(maxsize=2)
def _get_nlp(lang: str):
    """Load and cache the appropriate language model.

    Models are downloaded automatically on first use when missing, so a plain
    ``pip install flights-nlp`` works without PyPI-unavailable spaCy wheels.
    """
    model = "ja_core_news_sm" if lang == "ja" else "en_core_web_sm"
    logger.debug("Loading spaCy model for language: %s (%s)", lang, model)
    try:
        return spacy.load(model)
    except OSError:
        logger.info("spaCy model %s not found; downloading...", model)
        from spacy.cli import download

        download(model)
        return spacy.load(model)



def preload_models(langs: list[str] = None):
    """Pre-load and cache the appropriate language models on startup."""
    langs = langs or ["en", "ja"]
    logger.info("Preloading spaCy models for languages: %s", langs)
    for lang in langs:
        _get_nlp(lang)


def _detect_language(text: str) -> str:
    """Detect if query text contains Japanese characters."""
    if re.search(r"[\u3040-\u30ff\u4e00-\u9faf]", text):
        return "ja"
    return "en"


# ---------------------------------------------------------------------------
# spaCy Route Extraction
# ---------------------------------------------------------------------------

def _extract_route_spacy(doc, lang: str) -> Tuple[str | None, str | None]:
    """Extract origin and destination raw substrings using token n-grams and proximity cues."""
    matches = []
    n = len(doc)

    # 1. Extract all token sequences resolving to valid city/airport aliases
    # Use length 4 for Japanese to capture parenthesized disambiguations like 大阪(伊丹)
    max_ngram = 4 if lang == "ja" else 3
    i = 0
    while i < n:
        matched = False
        for length in range(max_ngram, 0, -1):
            if i + length <= n:
                span = doc[i : i + length]
                if lang == "ja":
                    candidate = "".join([t.text + t.whitespace_ for t in span]).strip()
                else:
                    candidate = "".join([t.text + t.whitespace_ for t in span]).strip()
                
                res = lookup_city(candidate)
                if res:
                    matches.append((res, i, i + length))
                    i += length
                    matched = True
                    break
        if not matched:
            i += 1

    if not matches:
        return None, None

    # 2. Merge overlapping or adjacent matches
    merged = []
    for m in matches:
        if not merged:
            merged.append(m)
        else:
            last = merged[-1]
            if m[1] == last[2] and (
                m[0].canonical_name == last[0].canonical_name or
                (m[0].city_code is not None and m[0].city_code == last[0].city_code) or
                any(code in last[0].iata_codes for code in m[0].iata_codes)
            ):
                # Merge adjacent matches, keeping the more specific one (fewer IATAs)
                if len(m[0].iata_codes) < len(last[0].iata_codes):
                    chosen = m[0]
                else:
                    chosen = last[0]
                merged[-1] = (chosen, last[1], m[2])
            else:
                merged.append(m)

    if len(merged) < 2:
        return None, None

    # Context score calculation
    def get_role_scores(start, end):
        orig_score = 0
        dest_score = 0
        
        # Preceding context
        for offset in range(1, 4):
            idx = start - offset
            if idx >= 0:
                t = doc[idx].text.lower()
                if t in ["from", "leaving", "departing", "out", "から", "発", "出発", "出発して"]:
                    orig_score += 2
                if t in ["to", "for", "heading", "bound", "向かう", "向かい", "着", "行き", "へ"]:
                    dest_score += 2

        # Succeeding context
        for offset in range(0, 2):
            idx = end + offset
            if idx < len(doc):
                t = doc[idx].text.lower()
                if t in ["から", "発", "出発", "出発して"]:
                    orig_score += 2
                if t in ["へ", "行き", "着", "向かう", "向かい", "まで"]:
                    dest_score += 2
        return orig_score, dest_score

    # Store scores for all matches
    match_scores = []
    for m in merged:
        orig_s, dest_s = get_role_scores(m[1], m[2])
        match_scores.append((m, orig_s, dest_s))

    best_pair = None
    max_pair_score = -1
    
    n_merged = len(merged)
    for i in range(n_merged):
        for j in range(n_merged):
            if i == j:
                continue
            m_i, orig_i, _ = match_scores[i]
            m_j, _, dest_j = match_scores[j]
            
            # Base pair score
            pair_score = orig_i + dest_j
            
            # Prefer natural sequence order (origin before destination)
            if i < j:
                pair_score += 0.1
                
            # Prefer earlier origin slightly to break ties
            pair_score -= i * 0.01
            
            if pair_score > max_pair_score:
                max_pair_score = pair_score
                best_pair = (m_i[0], m_j[0])

    if best_pair:
        logger.debug("Resolved route pair: origin=%s, destination=%s", best_pair[0].canonical_name, best_pair[1].canonical_name)
        return best_pair[0], best_pair[1]
    logger.debug("Could not resolve route from matches")
    return None, None


# ---------------------------------------------------------------------------
# Passenger normalisation helper
# ---------------------------------------------------------------------------
def _normalize_japanese_numbers(text: str) -> str:
    """Normalize written Japanese kanji numbers to digits."""
    mapping = {
        "一人": "1人", "二人": "2人", "三人": "3人", "四人": "4人", "五人": "5人",
        "六人": "6人", "七人": "7人", "八人": "8人", "九人": "9人", "十人": "10人",
        "一名": "1名", "二名": "2名", "三名": "3名", "四名": "4名", "五名": "5名",
        "六名": "6名", "七名": "7名", "八名": "8名", "九名": "9名", "十名": "10名",
        "一週間": "1週間", "二週間": "2週間",
    }
    for k, v in mapping.items():
        text = text.replace(k, v)
    return text


def _extract_passengers(text: str) -> Tuple[int, int, int]:
    """Extract passenger counts from normalized text."""
    text = _normalize_japanese_numbers(text)
    
    adults = 1
    children = 0
    infants = 0

    # Look for children
    m_child = re.search(
        r"(?:(\d+)\s*(?:children|child|kids?|子供|子ども|小児)(?:名|人)?|(?:子供|子ども|小児)\s*(\d+)(?:名|人)?)",
        text,
        re.IGNORECASE,
    )
    if m_child:
        children = int(m_child.group(1) or m_child.group(2))

    # Look for infants
    m_infant = re.search(
        r"(?:(\d+)\s*(?:infants?|bab(?:y|ies)|幼児|乳幼児|赤ちゃん)(?:名|人)?|(?:幼児|乳幼児|赤ちゃん)\s*(\d+)(?:名|人)?)",
        text,
        re.IGNORECASE,
    )
    if m_infant:
        infants = int(m_infant.group(1) or m_infant.group(2))

    # Look for adults explicitly
    m_adult = re.search(
        r"(?:(\d+)\s*(?:adults?|大人)(?:名|人)?|(?:大人|adults?)\s*(\d+)(?:名|人)?)",
        text,
        re.IGNORECASE,
    )
    if m_adult:
        adults = int(m_adult.group(1) or m_adult.group(2))
    else:
        # Fallback to standalone count (e.g. "3名", "3人", "3 people")
        m_generic = re.search(r"(\d+)\s*(?:adults?|people|passengers?|person|名|人)", text, re.IGNORECASE)
        if m_generic:
            val = int(m_generic.group(1))
            if val != children and val != infants:
                adults = val

    return adults, children, infants


def _extract_trip_type(text: str) -> str:
    """Determine whether the query is one-way or round-trip."""
    if "片道" in text:
        return "one_way"
    one_way_patterns = re.compile(r"\b(?:one[- ]?way|single)\b", re.IGNORECASE)
    if one_way_patterns.search(text):
        return "one_way"
    return "round_trip"


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def parse(
    text: str,
    reference_date: date | None = None,
) -> FlightQuery:
    """Parse a natural-language flight search query into a :class:`FlightQuery`.

    Parameters
    ----------
    text:
        A freeform flight search string, e.g.
        ``"Tokyo to Sapporo next week 3 adults"``.
    reference_date:
        The date used as "today" for relative date calculations.
        Defaults to :func:`date.today` when *None*.

    Returns
    -------
    FlightQuery
        A structured representation of the parsed query.

    Raises
    ------
    FlightsNLPError
        If neither origin nor destination could be extracted or empty query is provided.
    """
    if not text or not text.strip():
        raise FlightsNLPError("Empty query text")

    text = text.strip()
    logger.info("Parsing query: %r (ref_date=%s)", text, reference_date)
    lang = _detect_language(text)
    nlp = _get_nlp(lang)
    
    # Process text using spaCy pipeline for route extraction
    doc = nlp(text)

    # 1. Route extraction via spaCy
    origin_result, dest_result = _extract_route_spacy(doc, lang)
    if not origin_result or not dest_result:
        raise RouteExtractionError(
            f"Could not extract origin and destination from: {text!r}"
        )

    origin_canonical = origin_result.canonical_name
    origin_iata = origin_result.iata_codes
    origin_city_code = origin_result.city_code
    
    dest_canonical = dest_result.canonical_name
    dest_iata = dest_result.iata_codes
    dest_city_code = dest_result.city_code

    # 2. Date resolution (Regex-based)
    departure_date, return_date = resolve_dates(text, reference_date)

    # 3. Passenger count parsing
    adults, children, infants = _extract_passengers(text)

    # 4. Trip type extraction
    trip_type = _extract_trip_type(text)
    if return_date:
        trip_type = "round_trip"

    return FlightQuery(
        origin=origin_canonical,
        origin_iata=origin_iata,
        origin_city_code=origin_city_code,
        destination=dest_canonical,
        destination_iata=dest_iata,
        destination_city_code=dest_city_code,
        departure_date=departure_date,
        return_date=return_date,
        trip_type=trip_type,
        adults=adults,
        children=children,
        infants=infants,
    )
