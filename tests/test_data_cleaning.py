
"""
Tests for country data cleaning.
"""


import pandas as pd

from around_globe.data_cleaning import (
    clean_country_data,
    clean_world_bank_data,
    extract_capital,
    extract_languages,
    extract_borders,
    extract_continent,
    extract_flag_url,
    extract_independent,
    extract_un_member,
    extract_latitude,
    extract_longitude,
    extract_landlocked,
    extract_area,
)


def test_extract_capital():
    country = {
        "capital": ["Rome"]
    }

    assert extract_capital(country) == "Rome"


def test_extract_capital_without_capital():
    country = {
        "capital": []
    }

    assert extract_capital(country) is None


def test_extract_languages():
    country = {
        "languages": {
            "ita": "Italian",
            "deu": "German",
        }
    }

    result = extract_languages(country)

    assert result == "German;Italian"


def test_extract_borders():
    country = {
        "borders": [
            "CHE",
            "AUT",
            "FRA",
        ]
    }

    result = extract_borders(country)

    assert result == "AUT;CHE;FRA"


def test_extract_continent():
    country = {
        "region": "Americas",
        "subregion": "Caribbean",
    }

    assert extract_continent(country) == "Americas"


def test_extract_flag_url():
    country = {
        "cca2": "AW",
    }

    result = extract_flag_url(country)

    assert result == (
        "https://flagcdn.com/w320/aw.png"
    )


def test_extract_independent():
    country = {
        "independent": False,
    }

    assert extract_independent(country) is False


def test_extract_un_member():
    country = {
        "unMember": False,
    }

    assert extract_un_member(country) is False


def test_extract_latitude():
    country = {
        "latlng": [12.5, -69.96666666],
    }

    assert extract_latitude(country) == 12.5


def test_extract_longitude():
    country = {
        "latlng": [12.5, -69.96666666],
    }

    assert extract_longitude(country) == -69.96666666


def test_extract_landlocked():
    country = {
        "landlocked": False,
    }

    assert extract_landlocked(country) is False


def test_extract_area():
    country = {
        "area": 180,
    }

    assert extract_area(country) == 180.0


def test_extract_missing_geographical_data():
    country = {}

    assert extract_latitude(country) is None
    assert extract_longitude(country) is None
    assert extract_area(country) is None
    assert extract_landlocked(country) is None


def test_extract_missing_flag():
    country = {}

    assert extract_flag_url(country) is None


def test_clean_country_data():
    countries = [
        {
            "name": {
                "common": "Aruba",
                "official": "Aruba",
            },
            "cca2": "aw",
            "cca3": "abw",
            "region": "Americas",
            "subregion": "Caribbean",
            "capital": ["Oranjestad"],
            "languages": {
                "nld": "Dutch",
                "pap": "Papiamento",
            },
            "currencies": {
                "AWG": {
                    "name": "Aruban florin",
                },
            },
            "borders": [],
            "independent": False,
            "unMember": False,
            "latlng": [
                12.5,
                -69.96666666,
            ],
            "landlocked": False,
            "area": 180,
        }
    ]

    df = clean_country_data(countries)

    assert len(df) == 1

    row = df.iloc[0]

    assert row["country_name"] == "Aruba"
    assert row["iso2"] == "AW"
    assert row["iso3"] == "ABW"

    assert row["continent"] == "Americas"
    assert row["capital"] == "Oranjestad"

    assert row["flag_url"] == (
        "https://flagcdn.com/w320/aw.png"
    )

    assert bool(row["independent"]) is False
    assert bool(row["un_member"]) is False

    assert row["latitude"] == 12.5
    assert row["longitude"] == -69.96666666

    assert bool(row["landlocked"]) is False
    assert row["area"] == 180.0


def test_clean_world_bank_data():
    world_bank_df = pd.DataFrame(
        {
            "iso3": ["ITA", "FRA"],
            "population": [59000000, 68000000],
            "population_year": [2024, 2024],
        }
    )

    df = clean_world_bank_data(
        world_bank_df
    )

    assert len(df) == 2

    assert df["iso3"].is_unique

    assert df["population"].dtype.kind in "if"