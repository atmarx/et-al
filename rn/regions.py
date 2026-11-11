"""UN M49 regions over ISO 3166 alpha-2 country codes.

"Anyone in Europe?" is answered from the institution's country, grouped by
a public standard (researchnet-spec.md, "the region is a public standard
grouping of countries").  Region and sub-region names are M49's own.  The
table covers the countries a research record usually meets; a code that
isn't here answers as region "unlisted", never as a guess.

Countries belong to institutions only.  Nothing here is ever applied to a
person.
"""

AFRICA, AMERICAS, ASIA, EUROPE, OCEANIA = "Africa", "Americas", "Asia", "Europe", "Oceania"

# code -> (region, sub-region)
M49: dict[str, tuple[str, str]] = {
    # Africa
    "DZ": (AFRICA, "Northern Africa"), "EG": (AFRICA, "Northern Africa"),
    "MA": (AFRICA, "Northern Africa"), "TN": (AFRICA, "Northern Africa"),
    "ET": (AFRICA, "Sub-Saharan Africa"), "GH": (AFRICA, "Sub-Saharan Africa"),
    "KE": (AFRICA, "Sub-Saharan Africa"), "NG": (AFRICA, "Sub-Saharan Africa"),
    "RW": (AFRICA, "Sub-Saharan Africa"), "SN": (AFRICA, "Sub-Saharan Africa"),
    "TZ": (AFRICA, "Sub-Saharan Africa"), "UG": (AFRICA, "Sub-Saharan Africa"),
    "ZA": (AFRICA, "Sub-Saharan Africa"),
    # Americas
    "CA": (AMERICAS, "Northern America"), "US": (AMERICAS, "Northern America"),
    "AR": (AMERICAS, "Latin America and the Caribbean"),
    "BR": (AMERICAS, "Latin America and the Caribbean"),
    "CL": (AMERICAS, "Latin America and the Caribbean"),
    "CO": (AMERICAS, "Latin America and the Caribbean"),
    "CR": (AMERICAS, "Latin America and the Caribbean"),
    "MX": (AMERICAS, "Latin America and the Caribbean"),
    "PE": (AMERICAS, "Latin America and the Caribbean"),
    "UY": (AMERICAS, "Latin America and the Caribbean"),
    # Asia
    "CN": (ASIA, "Eastern Asia"), "HK": (ASIA, "Eastern Asia"),
    "JP": (ASIA, "Eastern Asia"), "KR": (ASIA, "Eastern Asia"),
    "MN": (ASIA, "Eastern Asia"), "TW": (ASIA, "Eastern Asia"),
    "ID": (ASIA, "South-eastern Asia"), "MY": (ASIA, "South-eastern Asia"),
    "PH": (ASIA, "South-eastern Asia"), "SG": (ASIA, "South-eastern Asia"),
    "TH": (ASIA, "South-eastern Asia"), "VN": (ASIA, "South-eastern Asia"),
    "BD": (ASIA, "Southern Asia"), "IN": (ASIA, "Southern Asia"),
    "IR": (ASIA, "Southern Asia"), "LK": (ASIA, "Southern Asia"),
    "NP": (ASIA, "Southern Asia"), "PK": (ASIA, "Southern Asia"),
    "KZ": (ASIA, "Central Asia"), "UZ": (ASIA, "Central Asia"),
    "AE": (ASIA, "Western Asia"), "IL": (ASIA, "Western Asia"),
    "JO": (ASIA, "Western Asia"), "QA": (ASIA, "Western Asia"),
    "SA": (ASIA, "Western Asia"), "TR": (ASIA, "Western Asia"),
    # Europe
    "BY": (EUROPE, "Eastern Europe"), "BG": (EUROPE, "Eastern Europe"),
    "CZ": (EUROPE, "Eastern Europe"), "HU": (EUROPE, "Eastern Europe"),
    "PL": (EUROPE, "Eastern Europe"), "RO": (EUROPE, "Eastern Europe"),
    "RU": (EUROPE, "Eastern Europe"), "SK": (EUROPE, "Eastern Europe"),
    "UA": (EUROPE, "Eastern Europe"),
    "DK": (EUROPE, "Northern Europe"), "EE": (EUROPE, "Northern Europe"),
    "FI": (EUROPE, "Northern Europe"), "GB": (EUROPE, "Northern Europe"),
    "IE": (EUROPE, "Northern Europe"), "IS": (EUROPE, "Northern Europe"),
    "LT": (EUROPE, "Northern Europe"), "LV": (EUROPE, "Northern Europe"),
    "NO": (EUROPE, "Northern Europe"), "SE": (EUROPE, "Northern Europe"),
    "ES": (EUROPE, "Southern Europe"), "GR": (EUROPE, "Southern Europe"),
    "HR": (EUROPE, "Southern Europe"), "IT": (EUROPE, "Southern Europe"),
    "PT": (EUROPE, "Southern Europe"), "RS": (EUROPE, "Southern Europe"),
    "SI": (EUROPE, "Southern Europe"),
    "AT": (EUROPE, "Western Europe"), "BE": (EUROPE, "Western Europe"),
    "CH": (EUROPE, "Western Europe"), "DE": (EUROPE, "Western Europe"),
    "FR": (EUROPE, "Western Europe"), "LU": (EUROPE, "Western Europe"),
    "NL": (EUROPE, "Western Europe"),
    # Oceania
    "AU": (OCEANIA, "Australia and New Zealand"),
    "NZ": (OCEANIA, "Australia and New Zealand"),
    "FJ": (OCEANIA, "Melanesia"), "PG": (OCEANIA, "Melanesia"),
}

REGIONS = (AFRICA, AMERICAS, ASIA, EUROPE, OCEANIA)


def region_of(country: str | None) -> tuple[str, str]:
    return M49.get((country or "").upper(), ("unlisted", "unlisted"))


def matches(country: str | None, place: str) -> bool:
    """Does an institution in `country` fall inside `place`?  `place` is a
    region, a sub-region, or a two-letter country code, matched without
    regard to case."""
    p = (place or "").strip().casefold()
    if not p:
        return True
    c = (country or "").upper()
    if len(p) == 2:
        return c.casefold() == p
    region, sub = region_of(c)
    return p in (region.casefold(), sub.casefold())
