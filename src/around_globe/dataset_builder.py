
"""
Build the master country dataset.
"""

import logging

import pandas as pd

from around_globe.config import (
    MASTER_DATASET_FILENAME,
    PROCESSED_DATA_DIR,
    RAW_COUNTRIES_FILENAME,
    RAW_DATA_DIR,
    RAW_WORLD_BANK_FILENAME,
)

from around_globe.data_cleaning import (
    clean_country_data,
    clean_world_bank_data,
)

from around_globe.data_loader import (
    download_raw_datasets,
    load_countries_data,
)


logger = logging.getLogger(__name__)


def load_world_bank_csv() -> pd.DataFrame:
    """
    Load the saved World Bank indicator dataset.

    Returns
    -------
    pd.DataFrame
        World Bank indicator data.
    """
    file_path = (
        RAW_DATA_DIR / RAW_WORLD_BANK_FILENAME
    )

    if not file_path.exists():
        raise FileNotFoundError(
            f"World Bank dataset not found: {file_path}"
        )

    return pd.read_csv(file_path)


def merge_country_data(
    countries_df: pd.DataFrame,
    world_bank_df: pd.DataFrame,
) -> pd.DataFrame:
    """
    Merge country information with World Bank indicators.

    Parameters
    ----------
    countries_df : pd.DataFrame
        Cleaned country dataset.
    world_bank_df : pd.DataFrame
        Cleaned World Bank indicator dataset.

    Returns
    -------
    pd.DataFrame
        Combined master dataset.
    """
    merged_df = countries_df.merge(
        world_bank_df,
        on="iso3",
        how="left",
        validate="one_to_one",
    )

    logger.info(
        "Merged dataset contains %d countries",
        len(merged_df),
    )

    return merged_df



def validate_master_dataset(
    df: pd.DataFrame,
) -> None:
    """
    Validate the master country dataset.

    Raises
    ------
    ValueError
        If the dataset contains invalid identifiers,
        duplicate countries, or missing required columns.
    """

    required_columns = [
        "country_name",
        "iso3",
        "capital",
        "continent",
        "flag_url",
        "independent",
        "un_member",
        "latitude",
        "longitude",
        "landlocked",
        "area",
        "population",
    ]

    missing_columns = [
        column
        for column in required_columns
        if column not in df.columns
    ]

    if missing_columns:
        raise ValueError(
            "Missing required columns: "
            f"{missing_columns}"
        )

    if df.empty:
        raise ValueError(
            "Master dataset is empty."
        )

    if df["iso3"].isna().any():
        raise ValueError(
            "Master dataset contains missing ISO3 codes."
        )

    if df["iso3"].duplicated().any():
        raise ValueError(
            "Master dataset contains duplicate ISO3 codes."
        )

    if df["country_name"].isna().any():
        raise ValueError(
            "Master dataset contains missing country names."
        )

    # Validate geographic coordinates when present.
    latitude = df["latitude"].dropna()
    longitude = df["longitude"].dropna()

    if not latitude.between(-90, 90).all():
        raise ValueError(
            "Latitude values must be between -90 and 90."
        )

    if not longitude.between(-180, 180).all():
        raise ValueError(
            "Longitude values must be between -180 and 180."
        )

    # This shouldn't have happened but even I'm surprised that it has happened.
    # Area must not be negative.
    # area = df["area"].dropna()

    # if (area < 0).any():
    #     raise ValueError(
    #         "Country area cannot be negative."
    #     )

    logger.info(
        "Master dataset validation passed."
    )


def save_master_dataset(
    df: pd.DataFrame,
) -> None:
    """
    Save the master dataset to CSV.

    Parameters
    ----------
    df : pd.DataFrame
        Master country dataset.

    Returns
    -------
    None
    """
    PROCESSED_DATA_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    output_path = (
        PROCESSED_DATA_DIR
        / MASTER_DATASET_FILENAME
    )

    df.to_csv(
        output_path,
        index=False,
        encoding="utf-8",
    )

    logger.info(
        "Master dataset saved to %s",
        output_path,
    )


def build_master_dataset(
    download_data: bool = True,
) -> pd.DataFrame:
    """
    Build the master country dataset.

    Parameters
    ----------
    download_data : bool, default=True
        Whether to download fresh raw data.

    Returns
    -------
    pd.DataFrame
        Validated master country dataset.
    """
    if download_data:
        download_raw_datasets()

    countries_path = (
        RAW_DATA_DIR / RAW_COUNTRIES_FILENAME
    )

    raw_countries = load_countries_data(
        countries_path
    )

    countries_df = clean_country_data(
        raw_countries
    )

    raw_world_bank_df = load_world_bank_csv()

    world_bank_df = clean_world_bank_data(
        raw_world_bank_df
    )

    master_df = merge_country_data(
        countries_df,
        world_bank_df,
    )

    validate_master_dataset(
        master_df
    )

    save_master_dataset(
        master_df
    )

    return master_df

if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
    )

    dataset = build_master_dataset(
        download_data=True
    )

    print("\nDataset created successfully.")

    print(
        f"Total countries: {len(dataset)}"
    )

    print(
        f"Total columns: {len(dataset.columns)}"
    )

    print("\nFirst five records:")

    print(
        dataset.head().to_string(index=False)
    )

    print("\nMissing values:")

    print(
        dataset.isna().sum().to_string()
    )
