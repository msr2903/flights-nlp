"""City lookup module for flights-nlp.

Wraps the ``airportsdata`` library and adds a Japanese alias layer so that
both English and Japanese city / airport names can be resolved to IATA codes.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import airportsdata

# ---------------------------------------------------------------------------
# Airport database (keyed by IATA code)
# ---------------------------------------------------------------------------
_AIRPORTS: dict[str, dict] = airportsdata.load("IATA")

# ---------------------------------------------------------------------------
# Multi-Airport City (MAC) codes — e.g. TYO, OSA, SPK
# ---------------------------------------------------------------------------
_MACS: dict[str, dict] = airportsdata.load_iata_macs()

# Reverse index: lowercased city name → MAC code (e.g. "tokyo" → "TYO")
_CITY_TO_MAC: dict[str, str] = {}
# Reverse index: airport IATA code → MAC code (e.g. "CTS" → "SPK")
_AIRPORT_TO_MAC: dict[str, str] = {}
for _mac_code, _mac_info in _MACS.items():
    _mac_name = _mac_info.get("name", "")
    if _mac_name:
        _CITY_TO_MAC[_mac_name.lower()] = _mac_code
    for _ap_code in _mac_info.get("airports", {}).keys():
        _AIRPORT_TO_MAC[_ap_code] = _mac_code

# ---------------------------------------------------------------------------
# Reverse indexes: lowercased city name → list of IATA codes
# ---------------------------------------------------------------------------
_JP_CITY_INDEX: dict[str, list[str]] = {}
_GLOBAL_CITY_INDEX: dict[str, list[str]] = {}

# Store original‑case city names for Japan (used by get_all_city_names)
_JP_CITY_ORIGINAL_NAMES: dict[str, str] = {}  # lowercase → original case

for _code, _info in _AIRPORTS.items():
    _city: str = _info.get("city", "")
    if not _city:
        continue
    _key = _city.lower()

    # Global index (all countries)
    _GLOBAL_CITY_INDEX.setdefault(_key, []).append(_code)

    # Japan‑only index
    if _info.get("country") == "JP":
        _JP_CITY_INDEX.setdefault(_key, []).append(_code)
        _JP_CITY_ORIGINAL_NAMES.setdefault(_key, _city)

# ---------------------------------------------------------------------------
# Japanese alias dictionary
# ---------------------------------------------------------------------------
JA_ALIASES: dict[str, str] = {
    # City names in kanji
    "東京": "Tokyo",
    "札幌": "Sapporo",
    "大阪": "Osaka",
    "福岡": "Fukuoka",
    "沖縄": "Okinawa",
    "那覇": "Naha",
    "名古屋": "Nagoya",
    "仙台": "Sendai",
    "広島": "Hiroshima",
    "京都": "Kyoto",
    "神戸": "Kobe",
    "長崎": "Nagasaki",
    "鹿児島": "Kagoshima",
    "熊本": "Kumamoto",
    "宮崎": "Miyazaki",
    "大分": "Oita",
    "松山": "Matsuyama",
    "高松": "Takamatsu",
    "高知": "Kochi",
    "徳島": "Tokushima",
    "新潟": "Niigata",
    "富山": "Toyama",
    "小松": "Komatsu",
    "岡山": "Okayama",
    "北九州": "Kitakyushu",
    "石垣": "Ishigaki",
    "宮古": "Miyako",
    "函館": "Hakodate",
    "旭川": "Asahikawa",
    "帯広": "Obihiro",
    "釧路": "Kushiro",
    # Airport names in kanji
    "羽田": "HND",
    "成田": "NRT",
    "関西": "KIX",
    "伊丹": "ITM",
    "新千歳": "CTS",
    "中部": "NGO",
    "セントレア": "NGO",
}

# ---------------------------------------------------------------------------
# City → IATA overrides
# ---------------------------------------------------------------------------
# airportsdata sometimes lists airports under different city names than what
# users commonly say.  For example, CTS (New Chitose) is listed under
# "Chitose / Tomakomai" rather than "Sapporo".  These overrides ensure
# popular user-facing names resolve to the correct (primary) IATA codes.
CITY_IATA_OVERRIDES: dict[str, list[str]] = {
    "sapporo": ["CTS", "OKD"],   # New Chitose + Okadama
    "okinawa": ["OKA"],          # Naha airport
    "tokyo": ["NRT", "HND"],     # Ensure both are always present
    "osaka": ["KIX", "ITM"],     # Kansai + Itami
    "nagoya": ["NGO"],           # Chubu Centrair
    "kitakyushu": ["KKJ"],       # Kitakyushu
    "komatsu": ["KMQ"],          # Komatsu (Kanazawa area)
}

_IATA_TO_OVERRIDE_CANONICAL: dict[str, str] = {}
for _city_key, _codes in CITY_IATA_OVERRIDES.items():
    for _c in _codes:
        _IATA_TO_OVERRIDE_CANONICAL[_c] = _city_key.title()


# ---------------------------------------------------------------------------
# Result dataclass
# ---------------------------------------------------------------------------
@dataclass
class CityResult:
    """Represents a resolved city with its canonical name and IATA codes."""

    canonical_name: str  # e.g. "Tokyo"
    iata_codes: list[str] = field(default_factory=list)  # e.g. ["HND", "NRT"]
    city_code: str | None = None  # MAC code, e.g. "TYO" for Tokyo


# ---------------------------------------------------------------------------
# Lookup function
# ---------------------------------------------------------------------------
def lookup_city(name: str) -> CityResult | None:
    """Look up a city by English or Japanese name and return matching IATA codes.

    Lookup flow
    -----------
    1. Strip whitespace.
    2. Check if the input is a Japanese alias → resolve to English name.
    3. Normalize to lowercase.
    4. Search the Japan reverse index first.
    5. If not found, fall back to the global index (all countries).
    6. Return a :class:`CityResult` with the properly capitalised canonical
       name and IATA codes, or ``None`` if nothing matched.

    Parameters
    ----------
    name:
        A city or airport name (English or Japanese).

    Returns
    -------
    CityResult | None
        The resolved city, or ``None`` if no match was found.
    """
    import re

    # Extract parenthesized disambiguation hint before stripping (e.g., "大阪(伊丹)" → hint="伊丹")
    paren_hint = None
    m_paren = re.search(r"[(\（]([^)\）]+)[)\）]", name)
    if m_paren:
        paren_hint = m_paren.group(1).strip()

    # Clean parentheses, brackets, and Japanese airport suffixes
    name = re.sub(r"\(.*|\[.*|（.*", "", name).strip()
    name = re.sub(r"\).*|\].*|）.*", "", name).strip()
    name = re.sub(r"空港$|飛行場$", "", name).strip()
    if not name:
        return None

    # If there's a parenthesized hint, try resolving it as a specific airport first
    if paren_hint:
        paren_hint_clean = re.sub(r"空港$|飛行場$", "", paren_hint).strip()
        if paren_hint_clean:
            # Try Japanese alias lookup for the hint
            if paren_hint_clean in JA_ALIASES:
                hint_english = JA_ALIASES[paren_hint_clean]
                if len(hint_english) == 3 and hint_english.isalpha():
                    hint_upper = hint_english.upper()
                    if hint_upper in _AIRPORTS:
                        ap_info = _AIRPORTS[hint_upper]
                        city_name = ap_info.get("city", "")
                        # Use the outer name for canonical, but restrict IATA to the hint
                        ja_name = name
                        if ja_name in JA_ALIASES:
                            canonical = JA_ALIASES[ja_name]
                            if len(canonical) > 3 or not canonical.isalpha():
                                canonical_display = canonical
                            else:
                                canonical_display = ja_name
                        else:
                            canonical_display = city_name or ja_name
                        mac_code = _AIRPORT_TO_MAC.get(hint_upper) or _CITY_TO_MAC.get(canonical_display.lower())
                        return CityResult(
                            canonical_name=canonical_display,
                            iata_codes=[hint_upper],
                            city_code=mac_code,
                        )

    # Common 3-letter words that shouldn't be matched as direct IATA/MAC codes
    common_words = {
        "any", "for", "fly", "the", "get", "out", "new", "one", "day", "off", "and", "are", "bad",
        "map", "yes", "not", "but", "him", "her", "his", "its", "our", "who", "how", "why", "now",
        "did", "was", "has", "had", "can", "run", "via", "all", "big", "low", "top", "end", "try",
        "use", "set", "add", "del", "put", "ask", "say", "see", "saw", "let", "buy", "pay", "tax",
        "fee", "air", "car", "bus", "cab", "sub", "way", "few", "own", "old", "boy", "men", "man",
        "kid", "son", "sun", "sea", "sky", "dog", "cat", "cow", "box", "bag", "hat", "cap", "bed",
        "cup", "pen", "ink", "key", "toy", "ice", "hot", "dry", "wet", "red", "raw", "oil", "gas",
        "row", "tip", "law", "war", "art", "job", "pay", "fun", "hop", "cry", "win", "lose", "cut",
        "fit", "hit", "bit", "dig", "eat", "drink", "sit", "lie", "lay"
    }

    # Helper function to resolve direct 3-letter codes
    def resolve_3letter_code(code: str, airport_first: bool = False) -> CityResult | None:
        code_upper = code.upper()

        # When airport_first is True, resolve as a specific airport before trying MAC
        if airport_first and code_upper in _AIRPORTS:
            ap_info = _AIRPORTS[code_upper]
            city_name = ap_info.get("city", "")
            mac_code = _AIRPORT_TO_MAC.get(code_upper) or _CITY_TO_MAC.get(city_name.lower())
            canonical = _IATA_TO_OVERRIDE_CANONICAL.get(code_upper, city_name or code_upper)
            return CityResult(
                canonical_name=canonical,
                iata_codes=[code_upper],
                city_code=mac_code,
            )

        # 1. Check if it's a MAC code
        if code_upper in _MACS:
            mac_info = _MACS[code_upper]
            canonical = mac_info.get("name", code_upper)
            iata_list = list(mac_info.get("airports", {}).keys())
            return CityResult(
                canonical_name=canonical,
                iata_codes=iata_list,
                city_code=code_upper,
            )
        # 2. Check if it's a standard airport IATA code
        if code_upper in _AIRPORTS:
            ap_info = _AIRPORTS[code_upper]
            city_name = ap_info.get("city", "")
            mac_code = _AIRPORT_TO_MAC.get(code_upper) or _CITY_TO_MAC.get(city_name.lower())
            canonical = _IATA_TO_OVERRIDE_CANONICAL.get(code_upper, city_name or code_upper)
            return CityResult(
                canonical_name=canonical,
                iata_codes=[code_upper],
                city_code=mac_code,
            )
        return None

    # Handle direct IATA or MAC code lookup (3 letters)
    if len(name) == 3 and name.isalpha() and name.lower() not in common_words:
        res = resolve_3letter_code(name)
        if res:
            return res

    # Resolve Japanese alias to English canonical name
    english_name = name
    if name in JA_ALIASES:
        english_name = JA_ALIASES[name]
    else:
        # Check if any known Japanese alias is a substring of the name (handles compound names like "東京羽田")
        # Only run substring check if the string consists purely of Japanese characters (no dashes, spaces, symbols)
        if re.match(r"^[\u3040-\u30ff\u4e00-\u9faf\u4e00-\u9fff]+$", name):
            # Exclude names containing route particles to avoid matching entire route phrases
            if not any(p in name for p in ["から", "発", "着", "へ", "行き", "まで"]):
                _SPECIFIC_JA_AIRPORTS = {"羽田", "成田", "伊丹", "関西", "新千歳", "中部", "セントレア"}
                matched_priority = False
                # 1. Check specific airports first to give them higher precedence over general cities
                for ja_key in sorted(_SPECIFIC_JA_AIRPORTS, key=len, reverse=True):
                    if ja_key in name:
                        english_name = JA_ALIASES[ja_key]
                        matched_priority = True
                        break
                # 2. Fall back to general cities
                if not matched_priority:
                    for ja_key in sorted(JA_ALIASES.keys(), key=len, reverse=True):
                        if ja_key in name:
                            english_name = JA_ALIASES[ja_key]
                            break

    # If the resolved alias maps to a 3-letter IATA code (e.g. 羽田 -> HND), resolve it directly
    # Use airport_first=True because JA aliases point to specific airports, not city groups
    if len(english_name) == 3 and english_name.isalpha() and english_name.lower() not in common_words:
        res = resolve_3letter_code(english_name, airport_first=True)
        if res:
            return res

    key = english_name.lower()

    # Resolve MAC (Multi-Airport City) code if available
    mac_code = _CITY_TO_MAC.get(key)

    # Check overrides first (handles Sapporo→CTS, Okinawa→OKA, etc.)
    if key in CITY_IATA_OVERRIDES:
        return CityResult(
            canonical_name=english_name.title(),
            iata_codes=CITY_IATA_OVERRIDES[key],
            city_code=mac_code,
        )

    # Try Japan index
    if key in _JP_CITY_INDEX:
        canonical = _JP_CITY_ORIGINAL_NAMES.get(key, english_name.title())
        return CityResult(canonical_name=canonical, iata_codes=_JP_CITY_INDEX[key], city_code=mac_code)

    # Fall back to global index
    if key in _GLOBAL_CITY_INDEX:
        # Derive canonical name from the first airport entry's city field
        first_code = _GLOBAL_CITY_INDEX[key][0]
        canonical = _AIRPORTS[first_code].get("city", english_name.title())
        return CityResult(
            canonical_name=canonical, iata_codes=_GLOBAL_CITY_INDEX[key], city_code=mac_code,
        )

    # Fall back to airport name substring search (English/Global)
    common_excludes = {
        "airport", "terminal", "international", "domestic", "field", "municipal", "regional", "heliport", "base", "station",
        "want", "need", "fly", "flying", "flight", "flights", "ticket", "tickets", "book", "booking", "date", "dates",
        "day", "days", "week", "weeks", "month", "months", "year", "years", "today", "tomorrow", "yesterday", "get", "go",
        "going", "leave", "leaving", "arrive", "arriving", "depart", "departing", "travel", "traveling", "trip", "trips",
        "return", "returning", "back", "come", "coming", "one", "two", "three", "four", "five", "six", "seven", "eight",
        "nine", "ten", "people", "person", "adult", "adults", "child", "children", "kid", "kids", "infant", "infants",
        "baby", "babies", "single", "round", "way", "to", "from", "for", "any", "the", "and", "are", "but", "not", "with",
        "without", "via"
    }
    if len(key) >= 4 and key not in common_excludes:
        for code in sorted(_AIRPORTS.keys()):
            ap = _AIRPORTS[code]
            if key in ap["name"].lower():
                city_name = ap.get("city", "")
                canonical = _IATA_TO_OVERRIDE_CANONICAL.get(code, city_name or code)
                mac_code = _AIRPORT_TO_MAC.get(code) or _CITY_TO_MAC.get(city_name.lower())
                return CityResult(
                    canonical_name=canonical,
                    iata_codes=[code],
                    city_code=mac_code,
                )

    return None


# ---------------------------------------------------------------------------
# Utility – all known city names
# ---------------------------------------------------------------------------
def get_all_city_names() -> list[str]:
    """Return all known city names (both English and Japanese) for route extraction.

    The returned list contains:
    * All keys from :data:`JA_ALIASES` (Japanese names).
    * All city names from the Japan reverse index in their original
      capitalisation (English names).

    This is intended for use by a parser to identify city names in freeform
    text.

    Returns
    -------
    list[str]
        A deduplicated list of city name strings.
    """
    names: set[str] = set()

    # Japanese alias keys
    names.update(JA_ALIASES.keys())

    # English city names from the Japan index (original case)
    names.update(_JP_CITY_ORIGINAL_NAMES.values())

    # Override keys (title-cased) — e.g. "Okinawa", "Sapporo"
    names.update(k.title() for k in CITY_IATA_OVERRIDES)

    return sorted(names)
