
"""
Download and load external datasets for the geography quiz.
"""

import json
import logging
from pathlib import Path
from typing import Any

import pandas as pd
import requests

from around_globe.config import (
    COUNTRIES_DATA_URL,
    RAW_COUNTRIES_FILENAME,
    RAW_DATA_DIR,
    REQUEST_TIMEOUT,
    USER_AGENT,
    WORLD_BANK_API_URL,
    WORLD_BANK_INDICATORS,
    WORLD_BANK_PER_PAGE,
    RAW_WORLD_BANK_FILENAME,
)


logger = logging.getLogger(__name__)


def create_data_directories() -> None:
    """
    Create the directories required by the data pipeline.

    Returns
    -------
    None
    """
    RAW_DATA_DIR.mkdir(parents=True, exist_ok=True)

    from around_globe.config import PROCESSED_DATA_DIR

    PROCESSED_DATA_DIR.mkdir(parents=True, exist_ok=True)


def download_json(
    url: str,
    output_path: Path,
) -> Any:
    """
    Download a JSON resource and save it locally.

    Parameters
    ----------
    url : str
        URL of the JSON resource.
    output_path : Path
        Destination file path.

    Returns
    -------
    Any
        Parsed JSON content.

    Raises
    ------
    requests.RequestException
        If the HTTP request fails.
    ValueError
        If the response contains invalid JSON.
    """
    logger.info("Downloading JSON data from %s", url)

    headers = {
        "User-Agent": USER_AGENT,
    }

    response = requests.get(
        url,
        headers=headers,
        timeout=REQUEST_TIMEOUT,
    )

    response.raise_for_status()

    data = response.json()

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    with output_path.open("w", encoding="utf-8") as file:
        json.dump(
            data,
            file,
            ensure_ascii=False,
            indent=2,
        )

    logger.info("Saved JSON data to %s", output_path)

    return data


def load_countries_data(
    file_path: Path,
) -> list[dict[str, Any]]:
    """
    Load the raw countries JSON dataset.

    Parameters
    ----------
    file_path : Path
        Path to the local JSON file.

    Returns
    -------
    list[dict[str, Any]]
        Country records.

    Raises
    ------
    FileNotFoundError
        If the dataset does not exist.
    ValueError
        If the JSON structure is invalid.
    """
    if not file_path.exists():
        raise FileNotFoundError(
            f"Countries dataset not found: {file_path}"
        )

    with file_path.open("r", encoding="utf-8") as file:
        data = json.load(file)

    if not isinstance(data, list):
        raise ValueError(
            "Countries dataset must contain a JSON list."
        )

    logger.info(
        "Loaded %d country records",
        len(data),
    )

    return data


def fetch_world_bank_indicator(
    indicator_code: str,
    indicator_name: str,
) -> pd.DataFrame:
    """
    Fetch the latest available World Bank observations
    for one indicator.

    Parameters
    ----------
    indicator_code : str
        World Bank indicator code.
    indicator_name : str
        Name used for the resulting value column.

    Returns
    -------
    pd.DataFrame
        Country-level indicator data containing ISO3,
        indicator value, and observation year.
    """
    url = (
        f"{WORLD_BANK_API_URL}/country/all/"
        f"indicator/{indicator_code}"
    )

    params = {
        "format": "json",
        "per_page": WORLD_BANK_PER_PAGE,
        "page": 1,
    }

    headers = {
        "User-Agent": USER_AGENT,
    }

    logger.info(
        "Fetching World Bank indicator: %s",
        indicator_name,
    )

    response = requests.get(
        url,
        params=params,
        headers=headers,
        timeout=REQUEST_TIMEOUT,
    )

    response.raise_for_status()

    payload = response.json()

    if not isinstance(payload, list) or len(payload) < 2:
        raise ValueError(
            f"Unexpected World Bank response for "
            f"{indicator_code}"
        )

    metadata, observations = payload

    if not isinstance(observations, list):
        raise ValueError(
            "World Bank observations must be a list."
        )

    records = []

    for observation in observations:
        country = observation.get("countryiso3code")

        if not country:
            continue

        value = observation.get("value")

        year = observation.get("date")

        records.append(
            {
                "iso3": country,
                indicator_name: value,
                f"{indicator_name}_year": year,
            }
        )

    df = pd.DataFrame(records)

    if df.empty:
        raise ValueError(
            f"No observations returned for {indicator_code}"
        )

    df["iso3"] = df["iso3"].str.upper()

    df[f"{indicator_name}_year"] = pd.to_numeric(
        df[f"{indicator_name}_year"],
        errors="coerce",
    )

    df[indicator_name] = pd.to_numeric(
        df[indicator_name],
        errors="coerce",
    )

    # The API provides historical observations.
    # Select the latest non-missing observation for each
    # country rather than assuming every country has data
    # for the same year.

    df = df.dropna(
        subset=[
            "iso3",
            indicator_name,
            f"{indicator_name}_year",
        ]
    )

    df = df.sort_values(
        f"{indicator_name}_year",
        ascending=False,
    )

    df = df.drop_duplicates(
        subset=["iso3"],
        keep="first",
    )

    logger.info(
        "Retrieved %d country observations for %s",
        len(df),
        indicator_name,
    )

    return df.reset_index(drop=True)


def download_all_world_bank_indicators() -> pd.DataFrame:
    """
    Download and merge the configured World Bank indicators.

    Returns
    -------
    pd.DataFrame
        Combined country-level indicator dataset.
    """
    indicator_frames = []

    for indicator_name, indicator_code in (
        WORLD_BANK_INDICATORS.items()
    ):
        indicator_df = fetch_world_bank_indicator(
            indicator_code=indicator_code,
            indicator_name=indicator_name,
        )

        indicator_frames.append(indicator_df)

    world_bank_df = indicator_frames[0]

    for indicator_df in indicator_frames[1:]:
        world_bank_df = world_bank_df.merge(
            indicator_df,
            on="iso3",
            how="outer",
            validate="one_to_one",
        )

    output_path = RAW_DATA_DIR / RAW_WORLD_BANK_FILENAME

    world_bank_df.to_csv(
        output_path,
        index=False,
    )

    logger.info(
        "Saved World Bank dataset to %s",
        output_path,
    )

    return world_bank_df


def download_raw_datasets() -> None:
    """
    Download the countries dataset and World Bank indicators.

    Returns
    -------
    None
    """
    create_data_directories()

    countries_path = (
        RAW_DATA_DIR / RAW_COUNTRIES_FILENAME
    )

    download_json(
        url=COUNTRIES_DATA_URL,
        output_path=countries_path,
    )

    download_all_world_bank_indicators()

    logger.info("Raw data download completed.")
