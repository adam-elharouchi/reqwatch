"""Raw location text -> buckets (DESIGN.md §4.4). Pure functions."""

import re

BOSTON, NYC, SF_BAY, DC = "BOSTON", "NYC", "SF_BAY", "DC"
CHICAGO, SEATTLE = "CHICAGO", "SEATTLE"
OTHER_US, REMOTE_US, NON_US, UNKNOWN = "OTHER_US", "REMOTE_US", "NON_US", "UNKNOWN"
BUCKETS = (BOSTON, NYC, SF_BAY, DC, CHICAGO, SEATTLE, OTHER_US, REMOTE_US, NON_US, UNKNOWN)


def _any(words: str) -> str:
    return "|".join(re.escape(word.strip()) for word in words.split(","))


def _words(pattern: str) -> re.Pattern[str]:
    return re.compile(rf"(?<!\w)(?:{pattern})(?!\w)")


_STATE_NAMES = _any(
    "alabama,alaska,arizona,arkansas,california,colorado,connecticut,delaware,florida,georgia,"
    "hawaii,idaho,illinois,indiana,iowa,kansas,kentucky,louisiana,maine,maryland,massachusetts,"
    "michigan,minnesota,mississippi,missouri,montana,nebraska,nevada,new hampshire,new jersey,"
    "new mexico,new york,north carolina,north dakota,ohio,oklahoma,oregon,pennsylvania,"
    "rhode island,south carolina,south dakota,tennessee,texas,utah,vermont,virginia,washington,"
    "west virginia,wisconsin,wyoming"
)
_STATE_CODES = (
    "al|ak|az|ar|ca|co|ct|de|fl|ga|hi|id|il|in|ia|ks|ky|la|me|md|ma|mi|mn|ms|mo|mt|ne|nv|nh|nj|"
    "nm|ny|nc|nd|oh|ok|or|pa|ri|sc|sd|tn|tx|ut|vt|va|wa|wv|wi|wy"
)
_US = _words(r"u\.?s\.?a?\.?|united states(?: of america)?")
_STATE_NAME = _words(_STATE_NAMES)
# A state code counts only next to a separator: "Austin, TX", "US-TX-Austin", "UT - Provo".
_STATE_CODE = re.compile(
    rf"(?:, ?|us-)(?:{_STATE_CODES})(?!\w)|^(?:{_STATE_CODES}) - |^remote - (?:{_STATE_CODES})$"
)

_METROS: dict[str, str] = {
    BOSTON: _any("boston,cambridge,somerville,waltham,quincy")
    # These towns share a name with places elsewhere, so they need the state.
    + r"|(?:bedford|billerica|burlington|framingham|lexington|needham|newton|roxbury|watertown"
    r"|woburn)(?:, ?| ?- ?| )(?:ma|massachusetts)",
    NYC: _any("new york city,nyc,manhattan,brooklyn"),
    SF_BAY: r"san fran\w*|"  # boards misspell it: "San Francsico", "San Fransisco"
    + _any(
        "sf,ssf,bay area,palo alto,menlo park,mountain view,sunnyvale,santa clara,san jose,"
        "san mateo,foster city,redwood city,oakland,fremont,cupertino"
    ),
    DC: r"washington,? d\.?c\.?|district of columbia|dc",
    CHICAGO: r"chicago|chi(?! minh)",
    SEATTLE: _any("seattle,sea,bellevue,redmond,kirkland"),
}
_METRO = {bucket: _words(pattern) for bucket, pattern in _METROS.items()}
_METRO_WITH_STATE = re.compile(
    rf"(?<!\w)(?:{'|'.join(_METROS.values())}|new york)"
    rf"(?:,? (?:{_STATE_CODES}|{_STATE_NAMES}))?(?!\w)"
)

_OTHER_US_CITY = _words(
    _any(
        "atl,atlanta,austin,baltimore,boulder,charlotte,columbus,costa mesa,dallas,denver,detroit,"
        "houston,indianapolis,las vegas,los angeles,miami,minneapolis,nashville,orlando,"
        "philadelphia,phoenix,pittsburgh,portland,raleigh,sacramento,salt lake city,san diego,"
        "st. louis,tampa,tysons,west palm beach"
    )
)
_COUNTRY = _words(
    _any(
        "argentina,asia pacific,australia,austria,belgium,bermuda,brazil,bulgaria,cambodia,"
        "canada,chile,china,colombia,costa rica,croatia,czech republic,czechia,denmark,egypt,"
        "england,estonia,finland,france,germany,greece,hong kong,hungary,iceland,india,indonesia,"
        "ireland,israel,italy,japan,kenya,korea,kosovo,kuwait,lithuania,luxembourg,malaysia,"
        "netherlands,new zealand,nigeria,norway,pakistan,peru,philippines,poland,portugal,qatar,"
        "romania,saudi arabia,scotland,serbia,singapore,slovakia,slovenia,south africa,"
        "south korea,spain,sweden,switzerland,taiwan,thailand,turkey,türkiye,uae,uk,u.k.,ukraine,"
        "united arab emirates,united kingdom,uruguay,vietnam,wales,emea,apac,latam,europe"
    )
    + r"|(?<!new )mexico"
)
_FOREIGN_CITY = _words(
    _any(
        "abu dhabi,alberta,amsterdam,auckland,bangalore,bangkok,barcelona,beijing,belgrade,"
        "bengaluru,berlin,bogota,bogotá,brisbane,british columbia,brussels,bucharest,budapest,"
        "buenos aires,calgary,cdmx,chennai,copenhagen,cork,cracow,delhi,doha,dubai,dublin,"
        "edinburgh,frankfurt,geneva,gurgaon,gurugram,hamburg,helsinki,hyderabad,istanbul,jakarta,kitchener,"
        "krakow,kraków,kuala lumpur,lisbon,london,luxembourg,madrid,manila,melbourne,milan,"
        "montreal,montréal,mumbai,munich,noida,ontario,oslo,ottawa,paris,prague,pune,quebec,"
        "reykjavik,reykjavík,riyadh,sao paulo,são paulo,seoul,shanghai,shenzhen,stockholm,sydney,"
        "taipei,tallinn,tel aviv,tokyo,tor,toronto,vancouver,vienna,vilnius,warsaw,zagreb,zurich,"
        "zürich"
    )
)
_REMOTE = _words(r"remote|distributed")
_SEPARATORS = re.compile(r"\s*[|;/•\n]\s*")
_PART = re.compile(r"\s*(?:,|\(|\)|\s-\s|-)\s*")
_NOT_A_PLACE = re.compile(
    rf"(?:remote|hybrid|hq|office|u\.?s\.?a?\.?|united states|{_STATE_CODES}|)"
)


def location_key(raw: str) -> str:
    """Cleaned raw text, compared by the repost rule: lowercase words, single spaces."""
    return " ".join(re.findall(r"\w+", raw.lower()))


def location_buckets(raw: str) -> tuple[str, ...]:
    """Every bucket the text names, in BUCKETS order; UNKNOWN when nothing maps."""
    text = " ".join(raw.lower().split())
    found: set[str] = set()
    if text != "n/a":
        for place in _SEPARATORS.split(text):
            found |= _one_place(place)
    return tuple(b for b in BUCKETS if b in found) or (UNKNOWN,)


def _one_place(place: str) -> set[str]:
    country_abroad = bool(_COUNTRY.search(place))
    city_abroad = bool(_FOREIGN_CITY.search(place))
    says_us = bool(_US.search(place) or _STATE_NAME.search(place))
    metros = {bucket for bucket, pattern in _METRO.items() if pattern.search(place)}
    if _is_new_york_city(place, metros):
        metros.add(NYC)
    # Cambridge is also in the UK, so on its own it does not prove a US location.
    us_city = bool(metros and "cambridge" not in place) or bool(_OTHER_US_CITY.search(place))

    if (country_abroad or city_abroad) and not (says_us or us_city):
        return {NON_US}  # "Cambridge, UK", "Toronto, ON, CA"

    found = set(metros)
    in_us = says_us or us_city or bool(metros or _STATE_CODE.search(place))
    if in_us and _REMOTE.search(place):
        found.add(REMOTE_US)
    if in_us and (not found or _names_another_us_place(place)):
        found.add(OTHER_US)
    # "Dublin, California" is only in the US; "Toronto or Chicago" is in both.
    if country_abroad or (city_abroad and us_city):
        found.add(NON_US)
    return found


def _is_new_york_city(place: str, metros: set[str]) -> bool:
    """ "New York" is also a state: "Albany, New York" is not the city."""
    if metros and re.search(r"(?<!\w)ny(?!\w)", place):
        return True  # "SF, NY, Remote-US"
    if not re.search(r"(?<!\w)new york(?!\w)", place):
        return False
    if metros or re.search(r"new york,? ny(?!\w)", place):
        return True
    parts = [p for p in _PART.split(place) if not _NOT_A_PLACE.fullmatch(p)]
    return bool(parts) and parts[0] == "new york"


def _names_another_us_place(place: str) -> bool:
    """True when a US city or state is left after removing the metro areas."""
    rest = _METRO_WITH_STATE.sub(" ", place)
    return bool(_OTHER_US_CITY.search(rest) or re.search(rf"\w, (?:{_STATE_CODES})(?!\w)", rest))
