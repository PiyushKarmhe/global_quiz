# Dataset Builder

## 1. Overview

The **Dataset Builder** subsystem creates the master country dataset used by the Around the Globe Quiz.

Its purpose is to transform several external/raw data sources into one validated, structured CSV file that can be used consistently by the rest of the application.

The pipeline combines:

1. A country-level JSON dataset containing geographical, political, cultural and identification information.
2. World Bank indicator data downloaded through the World Bank API.
3. Cleaning and standardisation functions that convert heterogeneous raw data into a consistent tabular representation.
4. A one-to-one merge based on the ISO alpha-3 country code (`iso3`).
5. Validation rules that verify the resulting master dataset.
6. Persistence of the validated dataset to `data/processed/countries_master.csv`.

The main orchestration function is:

```python
build_master_dataset(download_data: bool = True) -> pd.DataFrame
```

It coordinates downloading, loading, cleaning, merging, validation and saving.

---

## 2. System Role

The Dataset Builder is the boundary between **external/raw data** and the **clean processed dataset** consumed by the quiz application.

```text
External Data Sources
        │
        ├── Countries JSON
        │
        └── World Bank API
                │
                ▼
        ┌───────────────────┐
        │   data_loader.py  │
        │ Download / Load   │
        └─────────┬─────────┘
                  │
                  ▼
        ┌───────────────────┐
        │ data_cleaning.py  │
        │ Extract / Clean   │
        │ / Standardise     │
        └─────────┬─────────┘
                  │
                  ▼
        ┌───────────────────┐
        │ dataset_builder.py│
        │ Merge / Validate  │
        │ / Save            │
        └─────────┬─────────┘
                  │
                  ▼
        data/processed/
        countries_master.csv
                  │
                  ▼
        Quiz / Question Generation
        / Analysis / Other Systems
```

The subsystem therefore provides a reproducible ETL-style pipeline:

**Extract → Transform → Load**

---

# 3. Files Covered

The Dataset Builder functionality spans three closely related modules.

| File | Responsibility |
|---|---|
| `src/around_globe/data_loader.py` | Downloads external data and loads raw local data |
| `src/around_globe/data_cleaning.py` | Extracts, normalises and cleans country and World Bank data |
| `src/around_globe/dataset_builder.py` | Orchestrates the complete pipeline, merges datasets, validates and saves the master dataset |

### Primary orchestration file

```text
src/around_globe/dataset_builder.py
```

### Supporting files

```text
src/around_globe/data_loader.py
src/around_globe/data_cleaning.py
```

---

# 4. Input and Output Data

## 4.1 Country JSON

The country dataset is downloaded from the configured `COUNTRIES_DATA_URL` and stored using:

```python
RAW_COUNTRIES_FILENAME
```

inside:

```text
data/raw/
```

The raw records contain nested structures such as:

```text
name
├── common
└── official

capital
languages
currencies
borders
flags
latlng
region
independent
unMember
landlocked
area
cca2
cca3
```

The cleaning layer converts these nested structures into flat DataFrame columns.

---

## 4.2 World Bank data

World Bank indicators are retrieved through the configured World Bank API endpoint.

Each indicator is requested separately using its configured indicator code.

The resulting records contain:

```text
iso3
indicator value
indicator year
```

Multiple indicators are then merged together using:

```python
on="iso3"
```

with:

```python
validate="one_to_one"
```

The combined World Bank dataset is saved as:

```text
data/raw/world_bank_data.csv
```

---

## 4.3 Master dataset

The final processed dataset is saved as:

```text
data/processed/countries_master.csv
```

The master dataset contains country information together with World Bank indicators.

The validation layer explicitly requires at least:

```text
country_name
iso3
capital
continent
flag_url
independent
un_member
latitude
longitude
landlocked
area
population
```

Additional columns can also be present.

---

# 5. End-to-End Architecture

```mermaid
flowchart TD

    A[External Countries JSON] --> B[download_json]
    C[World Bank API] --> D[fetch_world_bank_indicator]

    B --> E[Raw countries.json]
    D --> F[World Bank indicator DataFrames]

    F --> G[download_all_world_bank_indicators]
    G --> H[Raw world_bank_data.csv]

    E --> I[load_countries_data]
    I --> J[clean_country_data]

    H --> K[load_world_bank_csv]
    K --> L[clean_world_bank_data]

    J --> M[merge_country_data]
    L --> M

    M --> N[validate_master_dataset]
    N --> O[save_master_dataset]

    O --> P[countries_master.csv]
```

---

# 6. Main Execution Flow

The complete pipeline is controlled by:

```python
build_master_dataset(download_data=True)
```

The function executes the following sequence:

```text
1. Optionally download fresh raw datasets
2. Locate countries.json
3. Load raw country records
4. Clean country records
5. Locate world_bank_data.csv
6. Load World Bank data
7. Clean World Bank data
8. Merge country and World Bank data
9. Validate the merged master dataset
10. Save the master dataset
11. Return the validated DataFrame
```

### Function-call flow

```mermaid
flowchart TD

    A[build_master_dataset] --> B{download_data?}

    B -->|Yes| C[download_raw_datasets]
    B -->|No| D[Use existing raw files]

    C --> E[load_countries_data]
    D --> E

    E --> F[clean_country_data]

    F --> G[load_world_bank_csv]

    G --> H[clean_world_bank_data]

    H --> I[merge_country_data]

    F --> I

    I --> J[validate_master_dataset]

    J --> K[save_master_dataset]

    K --> L[Return master DataFrame]
```

---

# 7. `data_loader.py`

## 7.1 Purpose

`data_loader.py` is responsible for acquiring and loading raw datasets.

It does **not** perform the complete transformation into the final master dataset.

Its responsibilities are:

- create required data directories;
- download JSON resources;
- load the local countries JSON;
- retrieve World Bank indicators;
- select the latest available observation for each country;
- combine multiple World Bank indicators;
- save the raw World Bank dataset.

---

# 8. `create_data_directories()`

```python
create_data_directories() -> None
```

## Purpose

Creates the directories required by the data pipeline.

The function creates:

```text
data/raw/
data/processed/
```

using:

```python
mkdir(parents=True, exist_ok=True)
```

This makes the pipeline safe to run even when the directories do not already exist.

### Flow

```mermaid
flowchart TD
    A[create_data_directories] --> B[Create RAW_DATA_DIR]
    B --> C[Create PROCESSED_DATA_DIR]
    C --> D[Return None]
```

---

# 9. `download_json()`

```python
download_json(
    url: str,
    output_path: Path,
) -> Any
```

## Purpose

Downloads a JSON resource, parses it and stores a local copy.

### Inputs

| Parameter | Type | Description |
|---|---|---|
| `url` | `str` | URL of the JSON resource |
| `output_path` | `Path` | Local destination |

### Processing

The function:

1. Creates HTTP headers containing the configured user agent.
2. Sends a GET request.
3. Applies the configured request timeout.
4. Calls `raise_for_status()`.
5. Parses the response as JSON.
6. Creates the destination directory if necessary.
7. Writes formatted UTF-8 JSON to disk.
8. Returns the parsed JSON object.

### Flow

```mermaid
flowchart TD
    A[URL] --> B[Build HTTP headers]
    B --> C[requests.get]
    C --> D{HTTP success?}
    D -->|No| E[raise_for_status]
    D -->|Yes| F[response.json]
    F --> G[Create output directory]
    G --> H[Write JSON file]
    H --> I[Return parsed data]
```

---

# 10. `load_countries_data()`

```python
load_countries_data(
    file_path: Path,
) -> list[dict[str, Any]]
```

## Purpose

Loads the previously downloaded countries JSON file.

The function performs two important checks:

1. The file must exist.
2. The parsed JSON must be a list.

If the JSON is not a list, a `ValueError` is raised.

### Data contract

Expected structure:

```text
list
 ├── country record
 ├── country record
 ├── country record
 └── ...
```

Each record is expected to be a dictionary containing country attributes.

---

# 11. `fetch_world_bank_indicator()`

```python
fetch_world_bank_indicator(
    indicator_code: str,
    indicator_name: str,
) -> pd.DataFrame
```

## Purpose

Retrieves one World Bank indicator and converts the API response into a country-level DataFrame.

### Input

```text
indicator_code
```

identifies the World Bank indicator.

```text
indicator_name
```

determines the name of the resulting value column.

### API request

The function requests:

```text
/country/all/indicator/{indicator_code}
```

with:

```text
format=json
per_page=WORLD_BANK_PER_PAGE
page=1
```

### API response structure

The World Bank response is expected to contain:

```text
[
    metadata,
    observations
]
```

The function therefore checks that:

- the response is a list;
- it contains at least two elements;
- observations are themselves a list.

---

# 12. Latest-Observation Selection

A particularly important transformation occurs inside:

```python
fetch_world_bank_indicator()
```

The World Bank API contains historical observations.

The pipeline does **not** simply assume that every country has an observation from the same year.

Instead, the algorithm is:

```text
For each indicator:

    1. Remove observations without ISO3
    2. Convert year to numeric
    3. Convert indicator value to numeric
    4. Remove observations with missing value/year
    5. Sort by year descending
    6. Drop duplicate ISO3 values
    7. Keep the first observation
```

Because the data is sorted from newest to oldest before duplicates are removed, the retained observation is the latest available non-missing observation for each country.

### Algorithm

```mermaid
flowchart TD
    A[World Bank observations] --> B[Extract ISO3]
    B --> C[Extract value]
    C --> D[Extract year]
    D --> E[Convert ISO3 to uppercase]
    E --> F[Convert value/year to numeric]
    F --> G[Drop missing ISO3/value/year]
    G --> H[Sort year descending]
    H --> I[Drop duplicate ISO3]
    I --> J[Keep first]
    J --> K[Country-level latest observations]
```

### Important property

The latest observation is selected **per country**, rather than using one global year.

This is important because different countries may have different reporting years.

---

# 13. `download_all_world_bank_indicators()`

```python
download_all_world_bank_indicators() -> pd.DataFrame
```

## Purpose

Downloads every indicator configured in:

```python
WORLD_BANK_INDICATORS
```

and combines them into one DataFrame.

### Algorithm

```text
For each configured indicator:

    fetch indicator
    store resulting DataFrame

Take the first indicator DataFrame

For every remaining indicator:
    merge on ISO3
    require one-to-one relationship

Save final DataFrame
Return final DataFrame
```

### Flow

```mermaid
flowchart TD
    A[WORLD_BANK_INDICATORS] --> B[Loop over indicators]
    B --> C[fetch_world_bank_indicator]
    C --> D[Append DataFrame]
    D --> E{More indicators?}
    E -->|Yes| B
    E -->|No| F[Take first DataFrame]
    F --> G[Merge remaining DataFrames on iso3]
    G --> H[validate one-to-one]
    H --> I[Save world_bank_data.csv]
    I --> J[Return combined DataFrame]
```

---

# 14. One-to-One World Bank Merge

The World Bank indicator merge uses:

```python
validate="one_to_one"
```

This is an important data-integrity constraint.

It means the merge expects each `iso3` identifier to occur at most once in each input DataFrame.

Conceptually:

```text
ISO3  →  exactly one indicator record
```

rather than:

```text
ISO3  →  multiple indicator records
```

This helps prevent accidental many-to-many joins that could multiply rows.

---

# 15. `download_raw_datasets()`

```python
download_raw_datasets() -> None
```

This function provides the high-level raw-data acquisition operation.

It:

1. Creates the required directories.
2. Downloads the countries JSON.
3. Downloads all configured World Bank indicators.
4. Logs completion.

### Flow

```mermaid
flowchart TD
    A[download_raw_datasets] --> B[create_data_directories]
    B --> C[Build countries JSON path]
    C --> D[download_json]
    D --> E[download_all_world_bank_indicators]
    E --> F[Raw data available]
```

---

# 16. `data_cleaning.py`

## Purpose

`data_cleaning.py` converts raw nested data into normalized tabular data.

It has two principal transformations:

```python
clean_country_data()
clean_world_bank_data()
```

The module contains small extraction functions so that each field has a clearly defined transformation rule.

---

# 17. Country Field Extraction

The country-cleaning pipeline extracts fields such as:

```text
country_name
official_name
iso2
iso3
continent
region
capital
flag_url
languages
currency_codes
borders
independent
un_member
latitude
longitude
landlocked
area
```

### Extraction architecture

```mermaid
flowchart TD
    A[Raw country dictionary] --> B[Name extraction]
    A --> C[ISO extraction]
    A --> D[Geographic extraction]
    A --> E[Capital extraction]
    A --> F[Language extraction]
    A --> G[Currency extraction]
    A --> H[Border extraction]
    A --> I[Political extraction]
    A --> J[Coordinate extraction]
    A --> K[Area extraction]
    A --> L[Flag extraction]

    B --> M[Country record]
    C --> M
    D --> M
    E --> M
    F --> M
    G --> M
    H --> M
    I --> M
    J --> M
    K --> M
    L --> M
```

---

# 18. Important Country Transformations

## 18.1 Country names

`extract_country_name()` retrieves:

```python
country["name"]["common"]
```

when the expected nested dictionary structure is available.

`extract_official_name()` similarly retrieves the official name.

Missing or malformed name structures return `None`.

---

## 18.2 ISO codes

The country dataset provides:

```text
cca2 → ISO alpha-2
cca3 → ISO alpha-3
```

The cleaning stage converts these identifiers to uppercase.

For example:

```text
ita → ITA
deu → DEU
fra → FRA
```

The ISO3 code is the primary integration key used by the Dataset Builder.

---

## 18.3 Continent

The source dataset's `region` value is mapped into the project's continent representation.

The mapping includes:

```text
Africa     → Africa
Americas   → Americas
Asia       → Asia
Europe     → Europe
Oceania    → Oceania
Antarctic  → Antarctica
```

---

## 18.4 Capital

The source may provide multiple capital values.

The extraction function selects:

```python
capitals[0]
```

Therefore, the master dataset stores the first available capital.

---

## 18.5 Languages

Language values are:

1. extracted from the source dictionary;
2. converted to a set;
3. sorted;
4. joined using semicolons.

Example conceptual representation:

```text
English;French;German
```

This provides a deterministic string representation.

---

## 18.6 Currency codes

Currency dictionary keys are:

1. extracted;
2. sorted;
3. joined using semicolons.

---

## 18.7 Borders

Border ISO3 codes are:

1. extracted;
2. deduplicated with `set()`;
3. sorted;
4. joined using semicolons.

---

## 18.8 Political properties

Two Boolean fields are extracted:

```text
independent
un_member
```

The latter is sourced from:

```python
country.get("unMember")
```

Only Boolean values are retained; unexpected values become `None`.

---

## 18.9 Coordinates

The source `latlng` list is split into:

```text
latlng[0] → latitude
latlng[1] → longitude
```

The values are converted to `float`.

Malformed values return `None`.

---

## 18.10 Landlocked status

The `landlocked` field is retained only when it is Boolean.

---

## 18.11 Area

The country area is converted to `float`.

The documented unit is:

```text
km²
```

---

## 18.12 Flag URL

The flag URL is generated using the country's ISO2 code.

The extraction function validates that the ISO2 value:

- is a string;
- contains exactly two characters;
- contains alphabetic characters.

The code is converted to lowercase before constructing the URL.

The resulting URL follows the FlagCDN pattern:

```text
https://flagcdn.com/w320/{iso2}.png
```

---

# 19. `clean_country_data()`

```python
clean_country_data(
    countries: list[dict[str, Any]]
) -> pd.DataFrame
```

## Purpose

Converts a list of raw country dictionaries into a structured DataFrame.

### Processing stages

```text
Raw country records
        ↓
Extract fields
        ↓
Build flat records
        ↓
Create DataFrame
        ↓
Uppercase ISO2 / ISO3
        ↓
Remove records without ISO3
        ↓
Remove duplicate ISO3
        ↓
Convert empty strings to missing values
        ↓
Return cleaned DataFrame
```

### Flowchart

```mermaid
flowchart TD
    A[Raw country list] --> B[Loop through countries]
    B --> C[Extract fields]
    C --> D[Build flat record]
    D --> E[Append record]
    E --> F[Create DataFrame]
    F --> G[Uppercase ISO2 and ISO3]
    G --> H[Drop missing ISO3]
    H --> I[Drop duplicate ISO3]
    I --> J[Normalize empty strings to NA]
    J --> K[Return cleaned country DataFrame]
```

---

# 20. Country Deduplication

The country dataset uses:

```python
df.drop_duplicates(
    subset=["iso3"],
    keep="first",
)
```

Therefore:

```text
ISO3 = primary country identifier
```

and duplicate ISO3 records are reduced to one record.

This is important because the later country/World Bank merge explicitly requires a one-to-one relationship.

---

# 21. `clean_world_bank_data()`

```python
clean_world_bank_data(
    world_bank_df: pd.DataFrame
) -> pd.DataFrame
```

## Purpose

Standardizes the combined World Bank DataFrame before it is merged with the country dataset.

The function:

1. Copies the input DataFrame.
2. Converts ISO3 to uppercase.
3. Removes missing ISO3 values.
4. Removes duplicate ISO3 values.
5. Converts indicator columns to numeric.
6. Converts year columns to numeric nullable integers.
7. Returns a reset-index DataFrame.

### Flow

```mermaid
flowchart TD
    A[Raw World Bank DataFrame] --> B[Copy DataFrame]
    B --> C[Uppercase ISO3]
    C --> D[Drop missing ISO3]
    D --> E[Drop duplicate ISO3]
    E --> F[Identify indicator columns]
    F --> G[Convert indicators to numeric]
    G --> H[Identify year columns]
    H --> I[Convert years to Int64]
    I --> J[Return cleaned DataFrame]
```

---

# 22. `dataset_builder.py`

## Purpose

`dataset_builder.py` is the orchestration layer.

It does not perform every transformation itself.

Instead, it coordinates:

```text
data_loader
      ↓
data_cleaning
      ↓
dataset_builder
```

This separation keeps acquisition, transformation and orchestration responsibilities distinct.

---

# 23. `load_world_bank_csv()`

```python
load_world_bank_csv() -> pd.DataFrame
```

## Purpose

Loads the locally saved World Bank CSV.

Expected location:

```text
data/raw/world_bank_data.csv
```

The function checks that the file exists before loading it.

If the file does not exist:

```python
FileNotFoundError
```

is raised.

---

# 24. `merge_country_data()`

```python
merge_country_data(
    countries_df: pd.DataFrame,
    world_bank_df: pd.DataFrame,
) -> pd.DataFrame
```

## Purpose

Combines the cleaned country dataset and cleaned World Bank dataset.

The merge key is:

```text
iso3
```

The merge is:

```python
how="left"
```

with:

```python
validate="one_to_one"
```

### Why a left join?

The country dataset is the primary dataset.

Therefore, every cleaned country record remains part of the master dataset even when a World Bank indicator is unavailable.

Conceptually:

```text
Countries
    │
    ├── ISO3 = ITA → World Bank data
    ├── ISO3 = FRA → World Bank data
    ├── ISO3 = DEU → World Bank data
    └── ISO3 = XYZ → missing World Bank value
```

The country record is retained in the final output.

### Flow

```mermaid
flowchart TD
    A[Clean country DataFrame] --> C[Left merge on ISO3]
    B[Clean World Bank DataFrame] --> C
    C --> D[One-to-one validation]
    D --> E[Merged master DataFrame]
```

---

# 25. Merge Integrity

The merge uses:

```python
validate="one_to_one"
```

This provides an explicit relational integrity check.

The expected relationship is:

```text
Country ISO3
     │
     └──────────────► One World Bank record
```

A duplicated ISO3 on either side can therefore cause the merge validation to fail instead of silently producing duplicated rows.

This is especially important for downstream quiz generation because accidental row multiplication would distort the country dataset.

---

# 26. `validate_master_dataset()`

```python
validate_master_dataset(
    df: pd.DataFrame
) -> None
```

## Purpose

Ensures that the final master DataFrame satisfies the minimum structural and geographic constraints expected by the application.

It raises `ValueError` when a required condition is violated.

---

# 27. Required Columns

The validation requires:

```text
country_name
iso3
capital
continent
flag_url
independent
un_member
latitude
longitude
landlocked
area
population
```

The check is:

```python
missing_columns = [
    column
    for column in required_columns
    if column not in df.columns
]
```

If any required column is absent, validation fails.

---

# 28. Dataset-Level Validation Rules

The validation performs the following checks.

## Rule 1 — Required columns exist

```text
All required columns must be present.
```

---

## Rule 2 — Dataset is not empty

```python
if df.empty:
    raise ValueError(...)
```

The master dataset must contain at least one row.

---

## Rule 3 — ISO3 cannot be missing

```python
if df["iso3"].isna().any():
    raise ValueError(...)
```

ISO3 is the primary integration identifier.

---

## Rule 4 — ISO3 must be unique

```python
if df["iso3"].duplicated().any():
    raise ValueError(...)
```

This guarantees one master row per ISO3 identifier.

---

## Rule 5 — Country name cannot be missing

```python
if df["country_name"].isna().any():
    raise ValueError(...)
```

---

## Rule 6 — Latitude bounds

For non-missing latitude values:

\[
-90 \leq latitude \leq 90
\]

This follows the valid geographic range for latitude.

The implementation checks:

```python
latitude.between(-90, 90).all()
```

---

## Rule 7 — Longitude bounds

For non-missing longitude values:

\[
-180 \leq longitude \leq 180
\]

The implementation checks:

```python
longitude.between(-180, 180).all()
```

---

## Rule 8 — Area

The source code contains a commented-out check for negative country area:

```python
# area = df["area"].dropna()

# if (area < 0).any():
#     raise ValueError(
#         "Country area cannot be negative."
#     )
```

Therefore, **negative area is not currently an active validation rule**.

This README intentionally documents the implemented behaviour rather than treating the commented code as active validation.

---

# 29. Mathematical and Statistical Foundations

The Dataset Builder is primarily a **data engineering and data quality** subsystem rather than a statistical inference subsystem.

It does not currently perform:

- hypothesis testing;
- confidence intervals;
- ANOVA;
- regression;
- effect-size estimation;
- statistical significance testing.

However, several mathematical/data-integrity concepts are used.

---

## 29.1 Geographic coordinate constraints

Latitude and longitude have bounded domains.

Latitude:

\[
-90^\circ \leq \phi \leq 90^\circ
\]

Longitude:

\[
-180^\circ \leq \lambda \leq 180^\circ
\]

These bounds are used as validation rules.

---

## 29.2 Uniqueness constraint

ISO3 is treated as a unique identifier.

For a valid master dataset:

\[
\forall i \neq j,\quad ISO3_i \neq ISO3_j
\]

In other words, no two rows should represent the same ISO3 identifier.

---

## 29.3 One-to-one relational constraint

The World Bank merge expects:

\[
ISO3 \rightarrow \text{one country record}
\]

and:

\[
ISO3 \rightarrow \text{one World Bank record}
\]

Therefore the merge relationship is:

\[
1:1
\]

rather than:

\[
1:N
\]

or:

\[
N:M
\]

This protects against accidental row multiplication.

---

## 29.4 Latest observation selection

For each country and indicator, observations are ordered by year:

\[
y_1 > y_2 > y_3 > \cdots
\]

and the first valid observation is retained.

Therefore, for country \(c\):

\[
y_c^* =
\max
\left\{
y :
\text{indicator}(c,y)
\text{ is non-missing}
\right\}
\]

The stored indicator value corresponds to that latest available valid year.

---

# 30. Complete Function Inventory

## `data_loader.py`

| Function | Responsibility |
|---|---|
| `create_data_directories()` | Create raw and processed data directories |
| `download_json()` | Download and save JSON |
| `load_countries_data()` | Load and validate raw country JSON |
| `fetch_world_bank_indicator()` | Fetch and normalize one World Bank indicator |
| `download_all_world_bank_indicators()` | Fetch and merge all configured indicators |
| `download_raw_datasets()` | Execute the complete raw-data download stage |

## `data_cleaning.py`

| Function | Responsibility |
|---|---|
| `extract_country_name()` | Extract common country name |
| `extract_official_name()` | Extract official name |
| `extract_iso2()` | Extract ISO2 |
| `extract_iso3()` | Extract ISO3 |
| `extract_continent()` | Convert source region to continent |
| `extract_region()` | Extract region |
| `extract_capital()` | Extract first available capital |
| `extract_languages()` | Normalize language names |
| `extract_currency_codes()` | Normalize currency codes |
| `extract_borders()` | Normalize border ISO3 codes |
| `extract_flag_url()` | Extract/generate flag URL |
| `extract_independent()` | Extract independence status |
| `extract_un_member()` | Extract UN membership status |
| `extract_latitude()` | Extract latitude |
| `extract_longitude()` | Extract longitude |
| `extract_landlocked()` | Extract landlocked status |
| `extract_area()` | Extract country area |
| `clean_country_data()` | Build the cleaned country DataFrame |
| `clean_world_bank_data()` | Standardize World Bank data |

## `dataset_builder.py`

| Function | Responsibility |
|---|---|
| `load_world_bank_csv()` | Load raw World Bank CSV |
| `merge_country_data()` | Left-join country and World Bank data |
| `validate_master_dataset()` | Validate master dataset |
| `save_master_dataset()` | Save processed master CSV |
| `build_master_dataset()` | Orchestrate the entire pipeline |

---

# 31. Complete System Structure

```text
src/around_globe/
│
├── data_loader.py
│   │
│   ├── create_data_directories()
│   ├── download_json()
│   ├── load_countries_data()
│   ├── fetch_world_bank_indicator()
│   ├── download_all_world_bank_indicators()
│   └── download_raw_datasets()
│
├── data_cleaning.py
│   │
│   ├── Country extraction functions
│   ├── clean_country_data()
│   └── clean_world_bank_data()
│
└── dataset_builder.py
    │
    ├── load_world_bank_csv()
    ├── merge_country_data()
    ├── validate_master_dataset()
    ├── save_master_dataset()
    └── build_master_dataset()
```

---

# 32. Data Directory Structure

The pipeline works with the following data layout:

```text
data/
│
├── raw/
│   ├── countries.json
│   └── world_bank_data.csv
│
└── processed/
    └── countries_master.csv
```

### Data lifecycle

```text
External source
      ↓
data/raw/countries.json
      ↓
clean_country_data()
      ↓
clean country DataFrame
      │
      ├──────────────────┐
      │                  │
      │                  ▼
      │          merge_country_data()
      │                  ▲
      │                  │
data/raw/world_bank_data.csv
      ↓
clean_world_bank_data()
      │
      └──────────────────┘
                 ↓
       master DataFrame
                 ↓
       validate_master_dataset()
                 ↓
       save_master_dataset()
                 ↓
data/processed/countries_master.csv
```

---

# 33. Error Handling

The subsystem explicitly detects several failure conditions.

## File errors

`load_countries_data()` raises:

```python
FileNotFoundError
```

when the country JSON does not exist.

`load_world_bank_csv()` raises:

```python
FileNotFoundError
```

when the World Bank CSV does not exist.

---

## HTTP errors

`download_json()` and `fetch_world_bank_indicator()` use:

```python
response.raise_for_status()
```

so unsuccessful HTTP responses become request exceptions.

---

## Invalid JSON

`download_json()` documents invalid JSON as a possible `ValueError`.

`load_countries_data()` explicitly checks the JSON structure and raises `ValueError` if the parsed object is not a list.

---

## Invalid World Bank response

`fetch_world_bank_indicator()` rejects responses that do not have the expected structure.

It also raises an error if no valid observations remain.

---

## Dataset validation errors

`validate_master_dataset()` raises `ValueError` for:

- missing required columns;
- an empty DataFrame;
- missing ISO3;
- duplicate ISO3;
- missing country names;
- invalid latitude;
- invalid longitude.

---

# 34. Logging

The subsystem uses Python's standard:

```python
logging
```

module.

A module-level logger is created with:

```python
logger = logging.getLogger(__name__)
```

Important pipeline events are logged, including:

```text
Downloading JSON data
Saving raw data
Loading country records
Fetching World Bank indicators
Number of observations retrieved
Number of merged countries
Validation success
Saving master dataset
```

This makes the pipeline easier to diagnose without embedding debugging output directly into the transformation logic.

---

# 35. Reproducibility and Determinism

Several transformations are deliberately deterministic.

Examples include:

### Sorted language values

```python
sorted(set(languages.values()))
```

### Sorted currency codes

```python
sorted(currencies.keys())
```

### Sorted border codes

```python
sorted(set(borders))
```

### Latest World Bank observation

The data is sorted by observation year descending before duplicate ISO3 records are removed.

These choices help ensure that the same raw input produces a stable cleaned representation.

---

# 36. Design Decisions

## 36.1 Separate loading from cleaning

Downloading data and transforming data are separate responsibilities.

```text
data_loader.py
    ↓
acquisition

data_cleaning.py
    ↓
transformation

dataset_builder.py
    ↓
orchestration + validation + persistence
```

This makes the system easier to test and maintain.

---

## 36.2 ISO3 as the integration key

ISO3 is used because it provides a standardized country-level identifier shared between the country dataset and World Bank data.

It is therefore the central key for the data integration stage.

---

## 36.3 Left join for the master dataset

The country dataset defines the set of country records.

A left join ensures that missing World Bank observations do not remove countries from the master dataset.

---

## 36.4 Explicit merge validation

Using:

```python
validate="one_to_one"
```

makes assumptions about the data relationship executable rather than merely documented.

---

## 36.5 Validation after merging

Validation is performed after the two data sources have been combined.

This means the final artifact—not merely the individual source datasets—is checked before being persisted.

---

# 37. Complexity

Let:

- \(C\) = number of country records;
- \(W\) = number of World Bank observations;
- \(K\) = number of World Bank indicators.

The exact complexity depends on pandas' internal implementations, but conceptually:

### Country cleaning

The country records are processed once:

\[
O(C)
\]

apart from DataFrame operations.

### World Bank indicator processing

Each indicator requires processing its observations:

\[
O(W_k)
\]

for indicator \(k\).

Across \(K\) indicators:

\[
O\left(\sum_{k=1}^{K} W_k\right)
\]

### Latest-observation selection

The World Bank data is sorted by year before duplicate ISO3 records are removed.

For \(W\) observations, sorting is approximately:

\[
O(W\log W)
\]

### Dataset merging

Pandas performs the relational merge using its internal join algorithms. The practical cost depends on the number of rows, keys and implementation details.

### Overall

The dominant operation for the World Bank stage can be the sorting of historical observations:

\[
O(W\log W)
\]

---

# 38. Example Execution

Running:

```bash
python -m around_globe.dataset_builder
```

executes the module's `__main__` block.

The default operation is:

```python
dataset = build_master_dataset(
    download_data=True
)
```

The script then reports:

```text
Dataset created successfully.

Total countries: ...
Total columns: ...

First five records:
...

Missing values:
...
```

This provides a simple command-line verification of the generated dataset.

---

# 39. End-to-End Algorithm

The entire Dataset Builder can be summarized as:

```text
START
  │
  ▼
Create data directories
  │
  ▼
Download countries JSON
  │
  ▼
Download World Bank indicators
  │
  ▼
Load countries JSON
  │
  ▼
Extract and clean country attributes
  │
  ▼
Load World Bank CSV
  │
  ▼
Clean World Bank values and identifiers
  │
  ▼
Merge datasets on ISO3
  │
  ▼
Check required columns
  │
  ▼
Check dataset is non-empty
  │
  ▼
Check ISO3 completeness
  │
  ▼
Check ISO3 uniqueness
  │
  ▼
Check country-name completeness
  │
  ▼
Check latitude bounds
  │
  ▼
Check longitude bounds
  │
  ▼
Save countries_master.csv
  │
  ▼
Return validated DataFrame
  │
  ▼
END
```

---

# 40. Relationship with the Rest of the Project

The Dataset Builder creates one of the most important shared artifacts in the project:

```text
countries_master.csv
```

The resulting dataset can then support downstream components such as:

```text
countries_master.csv
        │
        ├── Question generation
        │
        ├── Distractor generation
        │
        ├── Difficulty calculation
        │
        ├── Quiz engine
        │
        ├── Statistical dataset generation
        │
        └── Analysis
```

Therefore, errors in the Dataset Builder can propagate into multiple parts of the application.

This is why the pipeline performs validation before saving the processed dataset.

---

# 41. Key Guarantees Provided by the Dataset Builder

After successful execution, the pipeline guarantees that the master DataFrame has:

- the required structural columns;
- at least one record;
- non-missing ISO3 identifiers;
- unique ISO3 identifiers;
- non-missing country names;
- latitude values within valid geographic bounds when present;
- longitude values within valid geographic bounds when present;
- country and World Bank information combined through ISO3;
- a saved processed CSV representation.

These guarantees form the data-quality contract for downstream components.

---

# 42. Summary

The Dataset Builder is the project's **data ingestion, transformation, integration and validation layer**.

Its architecture separates responsibilities into three stages:

```text
DATA LOADING
    data_loader.py
        ↓
DATA CLEANING
    data_cleaning.py
        ↓
DATASET BUILDING
    dataset_builder.py
```

The central workflow is:

```text
External datasets
      ↓
Download
      ↓
Raw local files
      ↓
Extraction and cleaning
      ↓
ISO3-based integration
      ↓
Validation
      ↓
countries_master.csv
```

The most important design principles are:

1. **External data is downloaded and retained locally.**
2. **Nested source data is transformed into tabular records.**
3. **ISO3 is used as the primary integration key.**
4. **World Bank historical observations are reduced to the latest valid observation per country and indicator.**
5. **Country data is preserved through a left join.**
6. **One-to-one merge constraints protect against accidental row multiplication.**
7. **The final dataset is validated before being saved.**
8. **Logging provides visibility into the pipeline execution.**
9. **The resulting `countries_master.csv` becomes a stable shared input for downstream quiz components.**
