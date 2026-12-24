import pytest

from reqwatch.locations import location_buckets, location_key


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        # The four examples in DESIGN.md
        ("Boston, MA", {"BOSTON"}),
        ("Remote - US", {"REMOTE_US"}),
        ("NYC / SF", {"NYC", "SF_BAY"}),
        ("Hybrid (Cambridge)", {"BOSTON"}),
        # Cities that share a name with somewhere else
        ("Cambridge, UK", {"NON_US"}),
        ("Cambridge, United Kingdom", {"NON_US"}),
        ("Cambridge, US, Massachusetts", {"BOSTON"}),
        ("US-CA-Dublin", {"OTHER_US"}),
        ("Dublin, IE", {"NON_US"}),
        ("New York", {"NYC"}),
        ("US-NY-New York", {"NYC"}),
        ("Raleigh, US, North Carolina", {"OTHER_US"}),
        ("Albany, New York, United States", {"OTHER_US"}),
        ("Canandaigua, NY", {"OTHER_US"}),
        ("Washington, D.C.", {"DC"}),
        ("Seattle, Washington, United States", {"SEATTLE"}),
        ("Atlanta, Georgia, United States", {"OTHER_US"}),
        ("Mexico City", {"NON_US"}),
        ("Albuquerque, New Mexico", {"OTHER_US"}),
        ("Toronto, ON, CA", {"NON_US"}),
        # Several places in one string
        ("Toronto or Chicago", {"CHICAGO", "NON_US"}),
        ("US / Canada", {"OTHER_US", "NON_US"}),
        ("US-SF-HQ, US-NYC, US-CHI, US-SEA", {"SF_BAY", "NYC", "CHICAGO", "SEATTLE"}),
        ("SF, NY, Remote-US", {"SF_BAY", "NYC", "REMOTE_US"}),
        ("New York, NY or Stamford, CT", {"NYC", "OTHER_US"}),
        ("New York, NY (HQ) | Remote (Canada) | Remote (US)", {"NYC", "REMOTE_US", "NON_US"}),
        ("Remote - New York", {"NYC", "REMOTE_US"}),
        ("Remote - TX", {"REMOTE_US"}),
        ("San Francsico", {"SF_BAY"}),
        ("SF, NYC, CHI, ATL, SEA", {"SF_BAY", "NYC", "CHICAGO", "SEATTLE", "OTHER_US"}),
        ("Ho Chi Minh City, Vietnam", {"NON_US"}),
        ("DC", {"DC"}),
        ("DC Office | Seattle Office", {"DC", "SEATTLE"}),
        ("Needham- MA", {"BOSTON"}),
        ("Lexington, Massachusetts, United States", {"BOSTON"}),
        ("Lexington, KY", {"OTHER_US"}),
        # Cloudflare: the city with the way of working after it
        ("Austin, TX (Hybrid) | New York, NY (Hybrid)", {"OTHER_US", "NYC"}),
        ("US (Distributed)", {"REMOTE_US"}),
        ("London, UK (Hybrid)", {"NON_US"}),
        # Nothing to go on
        ("N/A", {"UNKNOWN"}),
        ("", {"UNKNOWN"}),
        ("Remote", {"UNKNOWN"}),
        ("Hybrid", {"UNKNOWN"}),
        ("Atlantis", {"UNKNOWN"}),
    ],
)
def test_buckets(raw, expected):
    assert set(location_buckets(raw)) == expected


def test_key_ignores_case_punctuation_and_spacing_but_keeps_cities_apart():
    assert location_key(" Boston,  MA ") == location_key("boston MA")
    assert location_key("Denver, CO") != location_key("Austin, TX")
