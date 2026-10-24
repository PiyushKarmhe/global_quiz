
"""
Clean and transform the countries dataset.
"""

import logging
from typing import Any

import pandas as pd


logger = logging.getLogger(__name__)


def extract_country_name(
    country: dict[str, Any],
) -> str | None:
    """
    Extract the common country name.

    Parameters
    ----------
    country : dict
        Raw country record.

    Returns
    -------
    str or None
        Common country name.
    """
    name_data = country.get("name", {})

    if not isinstance(name_data, dict):
        return None

    return name_data.get("common")


def extract_official_name(
    country: dict[str, Any],
) -> str | None:
    """
    Extract the official country name.

    Parameters
    ----------
    country : dict
        Raw country record.

    Returns
    -------
    str or None
        Official country name.
    """
    name_data = country.get("name", {})

    if not isinstance(name_data, dict):
        return None

    return name_data.get("official")


def extract_iso2(
    country: dict[str, Any],
) -> str | None:
    """
    Extract the ISO alpha-2 country code.
    """
    return country.get("cca2")


def extract_iso3(
    country: dict[str, Any],
) -> str | None:
    """
    Extract the ISO alpha-3 country code.
    """
    return country.get("cca3")


def extract_continent(
    country: dict[str, Any],
) -> str | None:
    """
    Extract the continent name.
    """
    continents = country.get("continents", [])

    if not continents:
        return None

    return continents[0]


def extract_region(
    country: dict[str, Any],
) -> str | None:
    """
    Extract the geographical region.
    """
    return country.get("region")


def extract_capital(
    country: dict[str, Any],
) -> str | None:
    """
    Extract the first available capital city.

    Countries with multiple capitals may have more than
    one value in the source dataset.
    """
    capitals = country.get("capital", [])

    if not capitals:
        return None

    return capitals[0]


def extract_languages(
    country: dict[str, Any],
) -> str | None:
    """
    Extract official language names.

    Returns
    -------
    str or None
        Semicolon-separated language names.
    """
    languages = country.get("languages", {})

    if not isinstance(languages, dict):
        return None

    language_values = sorted(
        set(languages.values())
    )

    if not language_values:
        return None

    return ";".join(language_values)


def extract_currency_codes(
    country: dict[str, Any],
) -> str | None:
    """
    Extract currency codes.

    Returns
    -------
    str or None
        Semicolon-separated currency codes.
    """
    currencies = country.get("currencies", {})

    if not isinstance(currencies, dict):
        return None

    currency_codes = sorted(
        currencies.keys()
    )

    if not currency_codes:
        return None

    return ";".join(currency_codes)


def extract_borders(
    country: dict[str, Any],
) -> str | None:
    """
    Extract neighbouring country ISO3 codes.

    Returns
    -------
    str or None
        Semicolon-separated border codes.
    """
    borders = country.get("borders", [])

    if not borders:
        return None

    border_codes = sorted(
        set(borders)
    )

    return ";".join(border_codes)


def extract_flag_url(
    country: dict[str, Any],
) -> str | None:
    """
    Extract the flag image URL.
    """
    flags = country.get("flags", {})

    if not isinstance(flags, dict):
        return None

    return flags.get("png") or flags.get("svg")


def clean_country_data(
    countries: list[dict[str, Any]],
) -> pd.DataFrame:
    """
    Extract and clean country information.

    Parameters
    ----------
    countries : list[dict]
        Raw country records.

    Returns
    -------
    pd.DataFrame
        Cleaned country-level dataset.
    """
    records = []

    for country in countries:
        record = {
            "country_name": extract_country_name(
                country
            ),
            "official_name": extract_official_name(
                country
            ),
            "iso2": extract_iso2(country),
            "iso3": extract_iso3(country),
            "continent": extract_continent(
                country
            ),
            "region": extract_region(
                country
            ),
            "capital": extract_capital(
                country
            ),
            "flag_url": extract_flag_url(
                country
            ),
            "languages": extract_languages(
                country
            ),
            "currency_codes": extract_currency_codes(
                country
            ),
            "borders": extract_borders(
                country
            ),
        }

        records.append(record)

    df = pd.DataFrame(records)

    # Standardize country codes.
    df["iso2"] = df["iso2"].str.upper()

    df["iso3"] = df["iso3"].str.upper()

    # Remove records without a valid primary identifier.
    df = df.dropna(
        subset=["iso3"]
    )

    # Remove duplicate ISO3 identifiers.
    df = df.drop_duplicates(
        subset=["iso3"],
        keep="first",
    )

    # Normalize empty strings to missing values.
    df = df.replace(
        r"^\s*$",
        pd.NA,
        regex=True,
    )

    logger.info(
        "Cleaned %d country records",
        len(df),
    )

    return df.reset_index(drop=True)


def clean_world_bank_data(
    world_bank_df: pd.DataFrame,
) -> pd.DataFrame:
    """
    Clean World Bank indicator data.

    Parameters
    ----------
    world_bank_df : pd.DataFrame
        Raw combined indicator dataset.

    Returns
    -------
    pd.DataFrame
        Cleaned World Bank dataset.
    """
    df = world_bank_df.copy()

    df["iso3"] = df["iso3"].str.upper()

    df = df.dropna(
        subset=["iso3"]
    )

    df = df.drop_duplicates(
        subset=["iso3"],
        keep="first",
    )

    indicator_columns = [
        column
        for column in df.columns
        if column != "iso3"
        and not column.endswith("_year")
    ]

    for column in indicator_columns:
        df[column] = pd.to_numeric(
            df[column],
            errors="coerce",
        )

    year_columns = [
        column
        for column in df.columns
        if column.endswith("_year")
    ]

    for column in year_columns:
        df[column] = pd.to_numeric(
            df[column],
            errors="coerce",
        ).astype("Int64")

    return df.reset_index(drop=True)
