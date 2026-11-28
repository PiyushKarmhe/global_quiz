## Overview

`empirical_logging.py` is the empirical data-collection layer of the **Around the Globe Quiz**.

Its purpose is to record **one row per answered question**, combining information from two sources:

1. **Question-generation metadata**
   - question type
   - requested/generated difficulty
   - target country
   - distractor-similarity diagnostics
   - similarity calibration diagnostics
   - ranking diagnostics
   - raw generator metadata

2. **Player-response metadata**
   - session identifier
   - player name
   - quiz seed
   - timestamps
   - response time
   - selected answer
   - correctness
   - difficulty-weighted score

The resulting CSV is designed to be the primary empirical dataset for later analysis of **human quiz performance**.

The central design principle is that the empirical dataset remains at the **question level**: the three distractors do not become three separate observations. Instead, their diagnostics are stored as columns and JSON within the same answered-question record.

---

## File

```text
src/around_globe/empirical_logging.py
```

The empirical response dataset is written to the path configured by:

```python
EMPIRICAL_RESPONSES_PATH
```

and its parent directory is controlled by:

```python
EMPIRICAL_DATA_DIR
```

Both are imported from:

```python
around_globe.config
```

The logger also reads the processed country master dataset using:

```python
PROCESSED_DATA_DIR / MASTER_DATASET_FILENAME
```

---

## Role in the Project Architecture

`empirical_logging.py` sits between the interactive quiz layer and the later empirical/statistical analysis.

```mermaid
flowchart TD
    A[Country Master Dataset] --> B[Question Generator]
    B --> C[Generated Question]
    C --> D[Quiz Engine / QuizSession]
    D --> E[Player submits answer]
    E --> F[Empirical Logging]
    F --> G[quiz_responses.csv]
    G --> H[Empirical Analysis]
    H --> I[Statistical Evaluation]
```

The module does not generate questions and does not determine the player's score.

Instead:

- the **question generator** supplies question and generation metadata;
- the **quiz engine** supplies the player's response and scoring results;
- `empirical_logging.py` combines these into one empirical observation;
- the resulting CSV can then be analysed independently.

This separation is important because **question-generation properties** and **player-response properties** are conceptually different.

For example, `difficulty_weight` is a scoring property supplied by the application layer, whereas `target_similarity` and `candidate_pool_size` describe question generation.

---

# 1. Empirical Observation Unit

The fundamental observation is:

> **one answered question = one row**

For example, if one player answers 20 questions, the empirical CSV should contain 20 observations for that session.

A row contains both:

```text
question properties
+
player response
+
scoring outcome
+
diagnostic metadata
```

This makes the dataset suitable for analyses such as:

- accuracy by difficulty;
- response time by question type;
- response time versus distractor similarity;
- human performance versus generated difficulty;
- calibration success versus player accuracy;
- ranking-question performance;
- weighted-score analysis;
- question-type comparisons;
- repeated-session analysis.

The module deliberately avoids turning each distractor into a separate statistical observation.

---

# 2. Empirical Dataset Schema

The expected CSV schema is defined centrally by:

```python
EMPIRICAL_COLUMNS
```

The columns are organised into logical groups.

## 2.1 Session and Player Metadata

| Column | Purpose |
|---|---|
| `session_id` | Unique identifier for the quiz session |
| `player_name` | Player name |
| `quiz_seed` | Random seed associated with the quiz session |
| `question_number` | Position of the question within the session |
| `timestamp_question_shown` | Time at which the question was displayed |
| `timestamp_answer_submitted` | Time at which the answer was submitted |
| `response_time_seconds` | Calculated response time |

These fields allow the empirical data to retain the temporal and session structure of the quiz.

---

## 2.2 Question Identity and Presentation

| Column | Purpose |
|---|---|
| `question_id` | Question identifier |
| `generator_question_id` | Generator-level question identifier |
| `question_type` | Type/template of the question |
| `difficulty` | Difficulty associated with the question |
| `requested_difficulty` | Difficulty requested from the generator |
| `generated_difficulty` | Difficulty reported by the generator |
| `difficulty_label_match` | Whether requested and generated difficulty labels agree |
| `prompt` | Displayed question |
| `option_1` | First displayed answer option |
| `option_2` | Second displayed answer option |
| `option_3` | Third displayed answer option |
| `option_4` | Fourth displayed answer option |
| `correct_answer` | Correct answer |
| `correct_option_number` | 1-based position of the correct option |
| `selected_answer` | Answer selected by the player |
| `selected_option_number` | 1-based position selected by the player |
| `is_correct` | Whether the player's answer was correct |

The distinction between `requested_difficulty` and `generated_difficulty` is particularly useful for evaluating whether the generation system actually produced the requested difficulty label.

---

## 2.3 Scoring

| Column | Purpose |
|---|---|
| `difficulty_weight` | Weight assigned to the question difficulty |
| `weighted_points` | Points earned for the player's response |

These values are supplied by the application/scoring layer rather than inferred from the question-generation metadata.

This distinction is deliberate: scoring depends on the **player's submitted answer**.

---

## 2.4 Difficulty-Generation Configuration

| Column | Purpose |
|---|---|
| `difficulty_target_similarity` | Intended similarity target used for difficulty generation |
| `similarity_calibration_tolerance` | Tolerance associated with similarity calibration |
| `target_similarity` | Observed target similarity exposed by the generator |
| `target_country_resolution_status` | Status of target-country resolution |
| `candidate_pool_size` | Size of the candidate pool |
| `candidate_pool_size_source` | Source/method used to determine candidate-pool size |
| `calibration_method_exposed_by_generator` | Calibration method exposed by the generator |

These fields allow later analysis of how the generated question relates to the intended difficulty configuration.

---

## 2.5 Target Country Metadata

| Column | Purpose |
|---|---|
| `target_country` | Target country |
| `target_iso3` | ISO-3 country code |
| `target_continent` | Target continent |
| `target_region` | Target region |
| `target_capital` | Target capital |
| `target_languages` | Target-country language information |
| `target_currency_codes` | Target-country currency codes |
| `target_borders` | Target-country borders |

The target-country attributes are resolved from `countries_master.csv` when possible.

This provides a stable country-level context even when the original question metadata contains only a country name.

---

## 2.6 Core Option Similarity

| Column | Purpose |
|---|---|
| `option_1_similarity` | Similarity associated with option 1 |
| `option_2_similarity` | Similarity associated with option 2 |
| `option_3_similarity` | Similarity associated with option 3 |
| `option_4_similarity` | Similarity associated with option 4 |
| `mean_distractor_similarity` | Mean similarity of the distractors |
| `median_distractor_similarity` | Median distractor similarity |
| `sd_distractor_similarity` | Sample standard deviation of distractor similarity |
| `min_distractor_similarity` | Minimum distractor similarity |
| `max_distractor_similarity` | Maximum distractor similarity |
| `distractor_similarity_count` | Number of valid numeric distractor similarities |
| `distractor_similarities_json` | JSON representation of the similarity values |

The correct answer is explicitly excluded when calculating distractor similarity statistics.

This is important because the purpose of these variables is to describe **distractor plausibility**, not similarity of the correct answer to itself.

---

## 2.7 Similarity Calibration Outcome

| Column | Purpose |
|---|---|
| `similarity_target_absolute_error` | Absolute difference between observed and intended similarity |
| `similarity_target_achieved` | Whether the intended similarity target was achieved |
| `similarity_calibration_status` | Calibration status reported by the generator |
| `similarity_measure_note` | Note describing the similarity measure |

The intended and observed similarity concepts should not be confused.

Conceptually:

$$
\text{calibration error}
=
\left|
S_{\text{observed}}
-
S_{\text{intended}}
\right|
$$

The logger uses the generator's explicitly supplied values when available and can calculate the absolute error when the required values are available but the error was not supplied.

---

## 2.8 Ranking Diagnostics

Ranking questions require a different diagnostic representation because the options correspond to numerical values that have an ordering.

| Column | Purpose |
|---|---|
| `ranking_metric` | Ranking metric used |
| `ranking_direction` | Whether larger or smaller values are better |
| `correct_ranking_value` | Numerical value associated with the correct option |
| `valid_numeric_option_count` | Number of options with valid numeric values |
| `option_1_ranking_value` | Numeric value of option 1 |
| `option_2_ranking_value` | Numeric value of option 2 |
| `option_3_ranking_value` | Numeric value of option 3 |
| `option_4_ranking_value` | Numeric value of option 4 |
| `option_1_rank_among_four` | Rank of option 1 |
| `option_2_rank_among_four` | Rank of option 2 |
| `option_3_rank_among_four` | Rank of option 3 |
| `option_4_rank_among_four` | Rank of option 4 |
| `option_1_log_distance_from_correct` | Log-distance from the correct value |
| `option_2_log_distance_from_correct` | Log-distance from the correct value |
| `option_3_log_distance_from_correct` | Log-distance from the correct value |
| `option_4_log_distance_from_correct` | Log-distance from the correct value |
| `option_1_absolute_difference_from_correct` | Absolute difference from the correct value |
| `option_2_absolute_difference_from_correct` | Absolute difference from the correct value |
| `option_3_absolute_difference_from_correct` | Absolute difference from the correct value |
| `option_4_absolute_difference_from_correct` | Absolute difference from the correct value |
| `option_1_relative_difference_from_correct` | Relative difference from the correct value |
| `option_2_relative_difference_from_correct` | Relative difference from the correct value |
| `option_3_relative_difference_from_correct` | Relative difference from the correct value |
| `option_4_relative_difference_from_correct` | Relative difference from the correct value |

These diagnostics make it possible to distinguish questions where distractors are numerically close to the correct value from questions where distractors are far away.

---

## 2.9 Raw Generator Metadata

| Column | Purpose |
|---|---|
| `question_generation_metadata` | Complete question-generation metadata serialized as JSON |

This field acts as a preservation layer.

The explicitly extracted columns make common analyses easy, while the raw JSON metadata preserves additional generator information that may be useful later.

---

# 3. Session Identifiers

## `create_session_id()`

```python
def create_session_id() -> str:
```

This function creates a unique identifier for one quiz session.

Implementation:

```python
return str(uuid.uuid4())
```

Therefore, the identifier is based on a UUID4 value.

### Purpose

A session ID allows multiple questions from the same quiz attempt to be grouped together.

For example:

```text
session_id
    ├── question 1
    ├── question 2
    ├── question 3
    └── ...
```

This is important for session-level analysis and for distinguishing different attempts by the same player.

---

# 4. Quiz Seeds

## `create_quiz_seed()`

```python
def create_quiz_seed() -> int:
```

This function creates a reproducible random seed for a quiz session.

The seed is derived from UUID bytes and restricted to:

$$
0 \leq seed < 2^{32}-1
$$

The implementation uses:

```python
int.from_bytes(uuid.uuid4().bytes[:8], byteorder="big") % (2**32 - 1)
```

The purpose is to keep the seed within a range commonly accepted by Python random-number generators and NumPy.

The seed is then recorded in the empirical dataset through:

```text
quiz_seed
```

This gives the empirical record a connection to the randomised quiz session.

---

# 5. Dataset Creation

## `ensure_empirical_dataset_exists()`

```python
def ensure_empirical_dataset_exists() -> None:
```

This function guarantees that the empirical dataset has a valid storage location and schema before a record is appended.

It performs two operations.

### Step 1: Create the directory

```python
EMPIRICAL_DATA_DIR.mkdir(
    parents=True,
    exist_ok=True,
)
```

This means missing parent directories are created automatically.

### Step 2: Create the CSV if necessary

If:

```python
EMPIRICAL_RESPONSES_PATH
```

does not exist, an empty DataFrame with:

```python
EMPIRICAL_COLUMNS
```

is written to the CSV.

This ensures that the first empirical record does not require a separately created file.

---

# 6. Generic Metadata Extraction

## `_get_metadata_value()`

```python
def _get_metadata_value(
    metadata: dict[str, Any],
    *keys: str,
    default: Any = None,
) -> Any:
```

This helper makes the logging layer tolerant of slightly different metadata naming conventions.

It checks the supplied keys in order and returns the first value that:

1. exists; and
2. is not `None`.

For example:

```python
_get_metadata_value(
    metadata,
    "question_type",
    "type",
)
```

means:

1. use `question_type` if available;
2. otherwise use `type`;
3. otherwise return the default.

This is useful because the empirical logger may receive metadata from different question-generation representations.

---

# 7. JSON Serialization

## `_safe_json()`

```python
def _safe_json(value: Any) -> str:
```

This function serializes metadata into JSON without allowing uncommon Python objects to break empirical logging.

It uses:

```python
json.dumps(
    value,
    ensure_ascii=False,
    default=str,
    separators=(",", ":"),
)
```

If serialization still fails because of a `TypeError` or `ValueError`, the value is converted to a string and serialized.

### Why this matters

The empirical dataset is a CSV, but question metadata can contain:

- dictionaries;
- lists;
- tuples;
- sets;
- non-standard Python objects.

JSON provides a compact way to preserve these structures inside a single CSV cell.

---

# 8. CSV-Safe Serialization

## `_serialize_value()`

```python
def _serialize_value(value: Any) -> Any:
```

This helper converts complex structures into CSV-safe values.

The behaviour is:

```text
None
    → ""

dict/list/tuple/set
    → JSON string

other values
    → unchanged
```

The key design objective is preserving:

> one answered question = one CSV row

rather than expanding nested structures into additional rows.

---

# 9. Option Normalisation

## `_normalise_option_list()`

```python
def _normalise_option_list(value: Any) -> list[Any]:
```

This function converts different input representations into a list.

Examples:

```text
None
    → []

list
    → list unchanged

tuple
    → list

string
    → [string]

other scalar
    → [value]
```

This gives later similarity-processing functions a predictable list-based representation.

---

# 10. Cached Country Master Data

## `_load_countries_master()`

```python
@lru_cache(maxsize=1)
def _load_countries_master() -> pd.DataFrame:
```

This function loads:

```text
data/processed/countries_master.csv
```

through the configured project paths.

The function is cached with:

```python
@lru_cache(maxsize=1)
```

### Why caching is used

Empirical logging can happen once for every answered question.

Without caching, a 20-question quiz could repeatedly read the same master CSV from disk.

Caching changes the pattern from:

```text
question 1 → read CSV
question 2 → read CSV
question 3 → read CSV
...
```

to approximately:

```text
first request → read CSV
later requests → reuse cached DataFrame
```

This reduces unnecessary I/O.

If the master dataset does not exist, an empty DataFrame is returned rather than raising an error.

The CSV is loaded with:

```python
keep_default_na=False
```

so ordinary empty strings are not automatically converted into pandas missing values.

---

# 11. Conservative Text Normalisation

## `_normalise_lookup_text()`

```python
def _normalise_lookup_text(value: Any) -> str:
```

This helper normalises text for country and option lookup.

It:

1. converts the value to a string;
2. strips surrounding whitespace;
3. collapses repeated whitespace;
4. applies case folding.

Conceptually:

$$
x
\rightarrow
\operatorname{casefold}
\left(
\operatorname{collapse\_whitespace}
\left(
\operatorname{strip}(x)
\right)
\right)
$$

The function deliberately does **not** transform the underlying country name into another naming system.

Its purpose is only to make lookup robust to superficial formatting differences.

---

# 12. Country Lookup Maps

## `_build_country_lookup_maps()`

```python
@lru_cache(maxsize=1)
def _build_country_lookup_maps() -> dict[str, dict[str, str]]:
```

This function builds three lookup maps:

```text
country_name
official_name
capital
```

Each map resolves a normalised value to the standard `country_name`.

For example:

```text
country name
official country name
capital
        ↓
standard country_name
```

This is especially important for questions where the displayed answer is not itself a country.

For example:

```text
Question:
What is the capital of Madagascar?

Option:
Antananarivo
```

The generator may store similarity metadata under:

```text
Madagascar
```

while the player sees:

```text
Antananarivo
```

The lookup maps allow the logger to connect these representations.

---

# 13. Similarity Diagnostics

Similarity diagnostics are designed to describe the plausibility of the displayed answer options.

## `_extract_numeric_value()`

```python
def _extract_numeric_value(value: Any) -> float | None:
```

This helper attempts to convert a value to a finite floating-point number.

It returns:

```text
float
```

when conversion succeeds and the value is finite.

Otherwise it returns:

```text
None
```

This prevents invalid numeric metadata from contaminating empirical calculations.

---

# 14. Option-Level Similarity Resolution

## `_extract_similarity_for_option()`

```python
def _extract_similarity_for_option(
    option: Any,
    similarity_scores: dict[str, Any],
) -> float | None:
```

This function resolves the similarity score corresponding to a displayed option.

It uses two stages.

### Stage 1: Direct lookup

The displayed option is compared with metadata keys after conservative normalisation.

This handles cases where the metadata key is the displayed answer itself.

### Stage 2: Resolve option to country

If direct lookup fails, the displayed option is passed through:

```python
_resolve_option_to_country()
```

The resulting country name is then searched in the similarity metadata.

This is necessary for representations such as:

```text
displayed option:
Antananarivo

metadata key:
Madagascar
```

The result is the similarity score corresponding to that displayed option.

---

# 15. Extracting Four Option Similarities

## `_extract_option_similarities()`

```python
def _extract_option_similarities(
    options: list[Any],
    similarity_scores: Any,
) -> list[float | None]:
```

The function returns similarities in **displayed option order**:

```text
option_1
option_2
option_3
option_4
```

The correct option normally has no similarity entry because similarity metadata is designed around distractors.

If fewer than four values are available, the list is padded with:

```python
None
```

The resulting list always has four positions.

---

# 16. Similarity Descriptive Statistics

## `_calculate_similarity_statistics()`

```python
def _calculate_similarity_statistics(
    option_similarities: list[float | None],
    correct_option_number: int | None,
) -> dict[str, Any]:
```

This function calculates descriptive statistics from the distractor similarities.

The correct answer is explicitly excluded.

The resulting statistics are:

```text
mean
median
sd
min
max
count
json
```

### Mean

For distractor similarities:

$$
\bar S
=
\frac{1}{n}
\sum_{j=1}^{n}S_j
$$

### Median

The middle distractor similarity after ordering the valid values.

### Standard deviation

The implementation uses pandas:

```python
series.std(ddof=1)
```

Therefore, it is the **sample standard deviation**:

$$
s
=
\sqrt{
\frac{
\sum_{j=1}^{n}(S_j-\bar S)^2
}{
n-1
}
}
$$

when more than one numeric distractor value is available.

If exactly one valid value exists, the standard deviation is recorded as:

```text
0.0
```

### Minimum and maximum

These provide the range of distractor similarity.

### Count

```text
distractor_similarity_count
```

records the number of valid numeric distractor similarities.

### JSON representation

The original numeric similarity values are also stored as:

```text
distractor_similarities_json
```

---

# 17. Ranking Diagnostics

Ranking questions require numerical diagnostics rather than ordinary semantic similarity.

## `_extract_ranking_values()`

```python
def _extract_ranking_values(
    options: list[Any],
    values: Any,
) -> list[float | None]:
```

The generator's nested `values` dictionary is used to retrieve the numeric value corresponding to each displayed option.

The function first attempts direct lookup and then attempts country resolution.

As with similarity extraction, the returned list always follows:

```text
option_1
option_2
option_3
option_4
```

and is padded with `None` when necessary.

---

# 18. Ranking Order

## `_calculate_ranking_diagnostics()`

```python
def _calculate_ranking_diagnostics(
    ranking_values: list[float | None],
    correct_option_number: int | None,
    ranking_direction: Any,
) -> dict[str, Any]:
```

This function calculates ranking diagnostics from the four option values.

Two ranking directions are supported.

### Highest-is-better

Recognised values include:

```text
highest
high
descending
largest
max
maximum
```

The largest value receives the best rank.

### Lowest-is-better

Recognised values include:

```text
lowest
low
ascending
smallest
min
minimum
```

The smallest value receives the best rank.

If the ranking direction is not recognised, the function deliberately does **not** invent a ranking order.

Ranks are then returned as:

```text
1
2
3
4
```

where available.

---

# 19. Ranking Distance Measures

For each option, the logger can calculate three forms of distance from the correct ranking value.

## Absolute difference

$$
D_{\text{abs}}
=
|x-x_c|
$$

where:

- $x$ = option value;
- $x_c$ = correct-option value.

---

## Relative difference

$$
D_{\text{rel}}
=
\frac{|x-x_c|}{|x_c|}
$$

This is calculated only when the correct value is non-zero.

---

## Log distance

For positive values:

$$
D_{\log}
=
\left|
\log
\left(
\frac{x}{x_c}
\right)
\right|
$$

The implementation only calculates log-distance when both:

```text
x > 0
```

and:

```text
correct_value > 0
```

This avoids taking the logarithm of zero or a negative number.

---

# 20. Resolving Options to Countries

## `_resolve_option_to_country()`

```python
def _resolve_option_to_country(
    option: Any,
) -> str | None:
```

The resolution order is:

1. exact country name;
2. official country name;
3. capital city.

This is particularly important for question types where answer options are capitals rather than country names.

If no match is found:

```python
None
```

is returned.

The function uses the cached country lookup maps described earlier.

---

# 21. Finding a Country Row

## `_find_country_row()`

```python
def _find_country_row(
    country_name: Any,
) -> pd.Series | None:
```

This function resolves a supplied country-like value and then searches the master DataFrame for the corresponding country row.

It supports:

- country names;
- official names;
- capitals.

If the country cannot be resolved or the dataset is unavailable, the function returns:

```text
None
```

Otherwise, the first matching row is returned.

---

# 22. Cleaning Master-Data Values

## `_clean_master_value()`

```python
def _clean_master_value(value: Any) -> Any:
```

This helper converts pandas missing values into CSV-safe empty values.

For example:

```text
None
NaN
```

become:

```text
""
```

Other values are returned unchanged.

---

# 23. Target Country Attributes

## `_extract_target_country_attributes()`

```python
def _extract_target_country_attributes(
    target_country: Any,
) -> dict[str, Any]:
```

This function resolves the target country and extracts its available master-data attributes.

The attributes include:

```text
target_country
target_iso3
target_continent
target_region
target_capital
target_languages
target_currency_codes
target_borders
```

The resolution status is also recorded:

```text
resolved
```

or:

```text
not_found
```

If the country cannot be found, the logger still preserves the supplied target-country text and records empty values for unavailable attributes.

This is preferable to silently dropping the empirical observation.

---

# 24. Extracting Generation Metadata

## `_extract_generation_metadata()`

```python
def _extract_generation_metadata(
    question: dict[str, Any],
) -> dict[str, Any]:
```

The function first checks:

```python
question["question_generation_metadata"]
```

If unavailable, it checks:

```python
question["metadata"]
```

If neither is a dictionary, it returns:

```python
{}
```

This provides a single consistent metadata interface to the record-building logic.

---

# 25. Extracting Options

## `_extract_options()`

```python
def _extract_options(
    question: dict[str, Any],
) -> list[Any]:
```

The function reads:

```python
question["options"]
```

and returns at most four options.

If `options` is not a list, it returns an empty list.

This ensures that the empirical schema remains fixed at four option columns.

---

# 26. Option Labels

## `_option_label()`

```python
def _option_label(option: Any) -> str:
```

Options may be represented as:

```python
{"label": "..."}
```

or:

```python
{"value": "..."}
```

The helper checks:

1. `label`;
2. `value`.

For ordinary scalar options, it simply converts the option to a string.

This provides a consistent human-readable representation for the CSV.

---

# 27. Extracting the Correct Answer

## `_extract_correct_answer()`

```python
def _extract_correct_answer(
    question: dict[str, Any],
) -> str:
```

The function supports several common question representations.

It checks:

1. `correct_answer`;
2. `answer`;
3. first item of `correct_answers`.

If none exists, it returns:

```text
""
```

This allows the empirical logger to work with slightly different question representations without changing the final CSV schema.

---

# 28. Finding Option Numbers

## `_find_option_number()`

```python
def _find_option_number(
    options: list[Any],
    answer: Any,
) -> int | None:
```

The function returns the **1-based** position of an answer.

For example:

```text
options:
1. France
2. Germany
3. Italy
4. Spain

answer:
Italy

result:
3
```

If the answer cannot be matched, it returns:

```text
None
```

Both the correct answer and the player's selected answer are resolved this way.

---

# 29. Building the Empirical Record

## `build_empirical_record()`

```python
def build_empirical_record(
    *,
    session_id: str,
    player_name: str,
    quiz_seed: int | str | None,
    question: dict[str, Any],
    question_number: int,
    timestamp_question_shown: datetime | str,
    timestamp_answer_submitted: datetime | str,
    selected_answer: str,
    is_correct: bool,
    difficulty_weight: float,
    weighted_points: float,
) -> dict[str, Any]:
```

This is the central function of the module.

Its purpose is to construct **one complete empirical observation** for one answered question.

The function combines:

```text
question-generation metadata
+
country master data
+
similarity diagnostics
+
ranking diagnostics
+
player response
+
scoring information
+
timestamps
```

and returns a dictionary matching the empirical CSV schema.

---

# 30. Important Separation of Responsibilities

The function receives:

```python
difficulty_weight
weighted_points
```

as explicit parameters.

It does **not** derive them from question-generation metadata.

This is intentional.

The scoring values depend on the player's submitted answer and therefore belong to the application/scoring layer.

Conceptually:

```text
Question generation
        ↓
question metadata

Player interaction
        ↓
selected answer
        ↓
correctness
        ↓
scoring
        ↓
difficulty_weight
weighted_points
```

This prevents the logger from accidentally treating a question-generation property as a player-performance property.

---

# 31. Difficulty Metadata

The record stores:

```text
difficulty
requested_difficulty
generated_difficulty
difficulty_label_match
```

The default logic distinguishes between:

- what the generator was asked to produce;
- what the generator reports it produced.

The label-match field can therefore be used to check whether the requested and generated difficulty labels agree.

---

# 32. Similarity Target Semantics

The implementation explicitly distinguishes two concepts:

### Observed target similarity

Stored in:

```text
target_similarity
```

This is the similarity value exposed by the generator.

### Intended difficulty target

Stored in:

```text
difficulty_target_similarity
```

This comes from:

```text
fixed_target
```

when available.

Therefore:

$$
\text{absolute calibration error}
=
|S_{\text{observed}}-S_{\text{intended}}|
$$

If the generator has not supplied the error explicitly, the logger calculates it when both quantities are numeric.

This distinction is important for later statistical validation of the difficulty-generation system.

---

# 33. Response-Time Calculation

## `_calculate_response_time()`

```python
def _calculate_response_time(
    timestamp_question_shown: datetime | str,
    timestamp_answer_submitted: datetime | str,
) -> float | None:
```

This helper accepts either:

```text
timezone-aware datetime objects
```

or:

```text
ISO-formatted timestamp strings
```

ISO timestamps ending in:

```text
Z
```

are converted to:

```text
+00:00
```

so that they can be parsed as UTC-aware timestamps.

---

## Timezone handling

If a timestamp is timezone-naive, it is treated as UTC:

```python
timestamp.replace(tzinfo=timezone.utc)
```

The response time is then:

$$
T
=
t_{\text{submitted}}
-
t_{\text{shown}}
$$

measured in seconds.

The result is protected against negative values:

$$
T_{\text{stored}}
=
\max(0,T)
$$

Therefore, a clock inconsistency cannot produce a negative response time.

If parsing fails, the function returns:

```text
None
```

rather than crashing the empirical logging process.

---

# 34. Appending to the CSV

## `append_empirical_record()`

```python
def append_empirical_record(
    record: dict[str, Any],
) -> None:
```

This function persists one empirical observation.

### Step 1: Ensure storage exists

It calls:

```python
ensure_empirical_dataset_exists()
```

### Step 2: Normalise the schema

A new dictionary is constructed using:

```python
EMPIRICAL_COLUMNS
```

in the exact expected order.

Missing fields are replaced by:

```text
""
```

### Step 3: Create a one-row DataFrame

```python
pd.DataFrame(
    [normalised_record],
    columns=EMPIRICAL_COLUMNS,
)
```

### Step 4: Append

The row is written using:

```python
mode="a"
header=False
index=False
```

This means:

- existing observations are preserved;
- a new row is appended;
- the header is not repeated;
- the DataFrame index is not written.

---

# 35. End-to-End Data Flow

The complete empirical logging flow is:

```mermaid
flowchart TD
    A[Generated Question] --> B[Extract Generation Metadata]
    A --> C[Extract Options]
    A --> D[Extract Correct Answer]

    B --> E[Similarity Diagnostics]
    B --> F[Ranking Diagnostics]
    B --> G[Difficulty / Calibration Metadata]

    C --> E
    C --> F
    C --> H[Option Number Resolution]

    D --> H

    I[Player Answer] --> H
    I --> J[Correctness]
    I --> K[Scoring Values]

    L[Session Metadata] --> M[Record Builder]
    G --> M
    E --> M
    F --> M
    H --> M
    J --> M
    K --> M

    N[Countries Master CSV] --> O[Target Country Resolution]
    O --> M

    M --> P[Empirical Record]
    P --> Q[Append to CSV]
```

---

# 36. Data Lineage

Each empirical row can be understood as the combination of several sources.

```text
                         ┌─────────────────────────┐
                         │ Question Generator      │
                         │                         │
                         │ type                    │
                         │ difficulty              │
                         │ similarities            │
                         │ ranking metadata        │
                         │ calibration metadata   │
                         └────────────┬────────────┘
                                      │
                                      ▼
┌─────────────────────┐       ┌─────────────────────────┐
│ Country Master Data │──────►│ Empirical Record        │
│                     │       │                         │
│ ISO3                │       │ One row per question    │
│ continent           │       │                         │
│ region              │       │ generation + response   │
│ capital             │       │ + scoring + diagnostics │
│ languages           │       └────────────┬────────────┘
│ currencies          │                    │
│ borders             │                    ▼
└─────────────────────┘             quiz_responses.csv

┌─────────────────────┐
│ Quiz / Player Layer │
│                     │
│ session             │
│ player              │
│ timestamps          │
│ selected answer     │
│ correctness          │
│ weighted points     │
└────────────┬────────┘
             │
             └──────────────────────────────►
```

---

# 37. Why the Question Is the Observation Unit

The logger stores distractor-level information inside the question-level observation.

For example:

```text
Question Q001
    ├── option 1 similarity
    ├── option 2 similarity
    ├── option 3 similarity
    └── option 4 similarity
```

rather than:

```text
Q001 + distractor 1 → row
Q001 + distractor 2 → row
Q001 + distractor 3 → row
```

This is statistically important.

If a later analysis uses mean distractor similarity:

$$
\bar S_q
=
\frac{1}{3}
\sum_{j=1}^{3}S_{qj}
$$

then the question remains the primary observation.

Treating the three distractors as independent human-response observations would artificially inflate the apparent sample size.

---

# 38. Statistical Analysis Enabled by the Dataset

The empirical CSV is designed to support analyses such as:

## Accuracy by difficulty

$$
\hat p_d
=
\frac{\sum_i Y_i I(D_i=d)}
{\sum_i I(D_i=d)}
$$

where:

$$
Y_i =
\begin{cases}
1 & \text{correct}\\
0 & \text{incorrect}
\end{cases}
$$

---

## Response time by difficulty

The `response_time_seconds` variable can be compared across:

```text
easy
medium
hard
```

---

## Accuracy versus distractor similarity

The logger provides:

```text
mean_distractor_similarity
```

and:

```text
is_correct
```

which can be used to investigate whether more similar distractors are associated with lower accuracy.

---

## Response time versus similarity

The combination:

```text
mean_distractor_similarity
response_time_seconds
```

can be used to investigate whether more plausible distractors require more decision time.

---

## Ranking-question analysis

Ranking-specific fields allow analyses based on:

```text
rank among four
absolute difference
relative difference
log distance
```

rather than forcing ranking questions into a generic similarity framework.

---

## Calibration analysis

The fields:

```text
difficulty_target_similarity
target_similarity
similarity_target_absolute_error
similarity_target_achieved
```

support validation of whether the generator actually achieves its intended similarity targets.

---

# 39. Important Statistical Interpretation

The empirical logger records **observed human performance**.

It does not establish that the generated difficulty labels are psychologically valid.

For example:

```text
generated difficulty = hard
```

does not automatically imply:

```text
humans find the question hard
```

The empirical dataset makes it possible to investigate that relationship.

A useful conceptual distinction is:

$$
\text{algorithmic difficulty}
\neq
\text{human-perceived difficulty}
$$

The logger therefore provides the data needed to test the relationship empirically rather than assuming it.

---

# 40. Missing-Value Strategy

The module generally prefers safe missing values over exceptions for diagnostic metadata.

Examples include:

```text
None
""
```

depending on the field.

This is useful because one incomplete diagnostic should not necessarily prevent the entire player response from being recorded.

For example:

```text
similarity unavailable
```

does not mean:

```text
player response unavailable
```

The empirical observation can still be preserved.

---

# 41. Robustness to Multiple Metadata Representations

Several helper functions deliberately support alternative metadata names.

Examples include:

```text
question_type / type

difficulty / generated_difficulty

requested_difficulty / difficulty

target_country / country_name

ranking_metric / metric

similarity_calibration_status / calibration_status
```

This makes the logger less tightly coupled to one exact metadata naming convention.

The logger therefore acts as a normalisation layer between the question generator's internal representation and the stable empirical CSV schema.

---

# 42. Performance Considerations

The module uses two important caches:

```python
@lru_cache(maxsize=1)
```

for:

```text
_load_countries_master()
_build_country_lookup_maps()
```

This is appropriate because empirical logging can happen repeatedly during one quiz session while the master dataset remains unchanged.

Without caching, repeated country resolution would repeatedly perform CSV I/O.

The main persistence operation is a one-row append, so the logger is intentionally simple and suitable for interactive quiz use.

---

# 43. Complexity

For a normal question:

- option extraction is $O(1)$ because there are at most four options;
- similarity processing is effectively $O(1)$ with respect to option count;
- ranking processing is $O(1)$ because there are at most four options;
- country lookup uses cached maps after initial construction.

Therefore, the per-question logging workload is small.

The more important performance consideration is avoiding repeated disk reads of `countries_master.csv`, which is why caching is used.

---

# 44. Reproducibility

The empirical dataset stores:

```text
session_id
quiz_seed
question_number
```

The quiz seed is particularly useful because the quiz-generation process is randomised.

Recording the seed creates a reproducibility link between:

```text
quiz session
```

and:

```text
random-generation state
```

The logger itself does not recreate the question from the seed; it records the seed as part of the empirical provenance.

---

# 45. Data Integrity Principles

The module follows several important integrity rules.

### Stable schema

All records are normalised against:

```python
EMPIRICAL_COLUMNS
```

### One row per answered question

The empirical observation unit is kept stable.

### Explicit scoring inputs

Scoring is supplied by the application layer.

### Correct-answer exclusion from distractor statistics

Similarity summaries describe distractors rather than the correct answer.

### Safe numerical conversion

Invalid numerical values become missing rather than silently becoming arbitrary values.

### Safe country resolution

Country lookup failure is represented through a resolution status rather than causing unnecessary loss of the observation.

### Raw metadata preservation

The complete generation metadata is retained in JSON.

---

# 46. Relationship with Other Modules

## `question_generator.py`

Provides:

- prompt;
- options;
- correct answer;
- question type;
- difficulty;
- generation metadata;
- similarity diagnostics;
- ranking metadata.

`empirical_logging.py` extracts and normalises these values.

---

## `difficulty.py`

Defines the project's difficulty-generation logic and difficulty targets.

The empirical logger records relevant generated difficulty and calibration information so that later analysis can compare intended generation behaviour with actual human performance.

---

## `distractors.py`

Produces distractor candidates and similarity information.

The empirical logger preserves the resulting similarity diagnostics for later analysis.

---

## `quiz_engine.py`

Provides the player-response context.

In particular, the scoring values are passed into:

```python
build_empirical_record()
```

because they depend on the player's actual response.

---

## `scoring.py`

Provides the conceptual scoring framework used by the application.

The empirical logger stores the resulting:

```text
difficulty_weight
weighted_points
```

rather than independently recalculating the player's score.

---

## `config.py`

Provides paths such as:

```python
EMPIRICAL_DATA_DIR
EMPIRICAL_RESPONSES_PATH
MASTER_DATASET_FILENAME
PROCESSED_DATA_DIR
```

This keeps filesystem configuration outside the logging module.

---

# 47. Typical Lifecycle

A typical empirical record lifecycle is:

```text
1. Start quiz session
        ↓
2. create_session_id()
        ↓
3. create_quiz_seed()
        ↓
4. Generate question
        ↓
5. Display question
        ↓
6. Record timestamp_question_shown
        ↓
7. Player selects answer
        ↓
8. Quiz engine determines correctness
        ↓
9. Scoring layer calculates weighted points
        ↓
10. build_empirical_record()
        ↓
11. Resolve country metadata
        ↓
12. Extract similarity diagnostics
        ↓
13. Extract ranking diagnostics
        ↓
14. Calculate response time
        ↓
15. append_empirical_record()
        ↓
16. One row written to empirical CSV
```

---

# 48. Example Record Concept

A simplified empirical record can be conceptually represented as:

```python
{
    "session_id": "...",
    "player_name": "Player",
    "quiz_seed": 123456,
    "question_number": 7,

    "question_type": "country_to_capital",
    "difficulty": "hard",

    "prompt": "What is the capital of Madagascar?",
    "option_1": "Montevideo",
    "option_2": "Kuwait City",
    "option_3": "Antananarivo",
    "option_4": "Santo Domingo",

    "correct_answer": "Antananarivo",
    "correct_option_number": 3,

    "selected_answer": "Kuwait City",
    "selected_option_number": 2,
    "is_correct": False,

    "difficulty_weight": 0.85,
    "weighted_points": 0.0,

    "mean_distractor_similarity": "...",
    "similarity_target_absolute_error": "...",

    "target_country": "Madagascar",
    "target_iso3": "...",

    "response_time_seconds": "..."
}
```

The exact values depend on the generated question and player response.

---

# 49. Testing Strategy

The module should be tested at several levels.

## Session utilities

Test that:

- `create_session_id()` returns a string;
- repeated calls normally produce different UUID values;
- `create_quiz_seed()` returns an integer in the expected range.

## Dataset creation

Test that:

- the empirical directory is created;
- the CSV is created when absent;
- the CSV header follows `EMPIRICAL_COLUMNS`.

## Metadata helpers

Test:

- first non-null key selection;
- default fallback;
- JSON serialisation;
- list/dictionary serialisation;
- option normalisation.

## Country resolution

Test:

- country-name lookup;
- official-name lookup;
- capital lookup;
- whitespace/case normalisation;
- unresolved country handling.

## Similarity diagnostics

Test:

- direct similarity lookup;
- capital-to-country resolution;
- exclusion of the correct option;
- mean/median/min/max;
- sample standard deviation;
- empty similarity input.

## Ranking diagnostics

Test:

- highest-is-better ranking;
- lowest-is-better ranking;
- invalid ranking direction;
- correct-option extraction;
- absolute differences;
- relative differences;
- positive log distances;
- zero-value handling.

## Response time

Test:

- aware datetime objects;
- naive timestamps;
- ISO strings;
- `Z` timestamps;
- invalid timestamps;
- negative differences.

## Record construction

Test:

- complete question metadata;
- missing optional metadata;
- correct/incorrect responses;
- correct option number;
- selected option number;
- country attributes;
- similarity fields;
- ranking fields;
- scoring fields;
- raw metadata JSON.

## CSV persistence

Test:

- first append creates the file;
- subsequent append adds exactly one row;
- headers are not duplicated;
- column order remains stable.

---

# 50. Important Edge Cases

The implementation explicitly handles several edge cases.

### Missing master dataset

`_load_countries_master()` returns an empty DataFrame.

### Missing country

Country attributes are returned with a `not_found` resolution status.

### Missing similarity metadata

Similarity values become unavailable rather than causing an exception.

### Non-numeric similarity

Invalid values are ignored when constructing numeric similarity statistics.

### Missing ranking values

Unavailable ranking values are represented by `None`.

### Invalid ranking direction

No ranking order is invented.

### Correct ranking value equal to zero

Relative/log distance calculations are restricted appropriately.

### Invalid timestamps

Response time becomes `None`.

### Negative response time

The stored value is bounded below by zero.

### Missing CSV

The empirical dataset is created automatically.

### Missing record fields

`append_empirical_record()` fills missing schema fields with empty values.

---

# 51. Design Decisions

## Question-level storage

The question is the empirical unit because player correctness and response time belong to the question-response event.

## JSON for nested metadata

Nested structures such as lists and dictionaries are retained as JSON so that the CSV remains one row per question.

## Cached country data

Country data is cached to avoid repeated I/O.

## Conservative text normalisation

Country lookup ignores superficial case and whitespace differences without changing the underlying names.

## Explicit ranking direction

The logger never guesses whether high or low values should receive better ranks.

## Separation of generation and scoring

Generation metadata is not used as a substitute for actual player scoring.

## Raw metadata retention

The raw generator metadata is preserved in addition to extracted analytical fields.

This supports future analysis without requiring the generator to be rerun.

---

# 52. Empirical Dataset as an Analysis Interface

The module effectively converts a live interactive quiz event into a structured statistical observation.

```text
Interactive event
       ↓
Question + metadata
       +
Player response
       +
Scoring
       +
Timing
       +
Diagnostics
       ↓
Structured empirical observation
       ↓
CSV dataset
       ↓
Statistical analysis
```

This makes the empirical logging layer an important bridge between the software-engineering component of the project and the statistical-analysis component.

---

# 53. Limitations

The module records empirical observations, but it does not itself establish causal or psychological conclusions.

In particular:

1. generated difficulty is not automatically human difficulty;
2. similarity metrics are computational diagnostics rather than direct measurements of human perception;
3. response time can be influenced by factors other than question difficulty;
4. player-level repeated observations are not independent across questions;
5. question-level observations can share generation mechanisms and target countries;
6. missing diagnostic metadata can reduce the usable sample for specific analyses.

Therefore, downstream statistical analysis should account for the structure of the empirical data.

For example, repeated answers from the same player may require methods that recognise within-player dependence if the analysis calls for inferential conclusions about the broader player population.

---

# 54. Recommended Downstream Analysis

The resulting empirical dataset can be used to investigate questions such as:

### Difficulty validation

> Do questions labelled easy, medium, and hard actually produce different human accuracy or response-time patterns?

### Similarity validation

> Does greater distractor similarity correspond to lower accuracy?

### Response-time effects

> Do more difficult or more similar questions require more time?

### Calibration validation

> How accurately does the generator achieve its intended similarity targets?

### Ranking-question difficulty

> Does numerical proximity of distractors to the correct value affect human performance?

### Weighted scoring

> How does difficulty-weighted performance differ from ordinary percentage accuracy?

### Question-type effects

> Are some question types systematically easier or harder for players?

These are empirical questions that the logger enables but does not answer by itself.

---

# 55. Summary

`empirical_logging.py` provides the project's structured empirical data-collection layer.

Its main responsibilities are:

```text
Create session identifiers
        +
Create reproducible quiz seeds
        +
Ensure empirical CSV storage exists
        +
Extract question-generation metadata
        +
Resolve target-country information
        +
Extract distractor similarities
        +
Calculate similarity statistics
        +
Extract ranking diagnostics
        +
Calculate response time
        +
Combine player response and scoring
        +
Preserve raw generation metadata
        +
Append one observation to the CSV
```

The most important architectural property is:

> **one answered question produces one empirical row containing both the question-generation characteristics and the player's observed response.**

This structure provides a clean foundation for the project's later empirical and statistical analyses while preserving enough diagnostic information to investigate how generated difficulty, distractor similarity, ranking structure, and human quiz performance are related.