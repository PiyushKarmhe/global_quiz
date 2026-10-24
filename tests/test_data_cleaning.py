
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


def test_clean_country_data():
    countries = [
        {
            "name": {
                "common": "Italy",
                "official": "Italian Republic",
            },
            "cca2": "it",
            "cca3": "ita",
            "continents": ["Europe"],
            "region": "Europe",
            "capital": ["Rome"],
            "flags": {
                "png": "https://example.com/italy.png"
            },
            "languages": {
                "ita": "Italian"
            },
            "currencies": {
                "EUR": {
                    "name": "Euro"
                }
            },
            "borders": [
                "FRA",
                "CHE",
            ],
        }
    ]

    df = clean_country_data(countries)

    assert len(df) == 1

    assert df.iloc[0]["country_name"] == "Italy"

    assert df.iloc[0]["iso3"] == "ITA"

    assert df.iloc[0]["capital"] == "Rome"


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
