# Leaderboard

## Overview

The `leaderboard` subsystem provides the persistence and retrieval layer
for the player-facing global leaderboard of the Around the Globe Quiz.

It is intentionally separate from the empirical question-response
dataset:

-   `data/empirical/quiz_responses.csv` contains one row per answered
    question and is used for statistical analysis.
-   `data/leaderboard/leaderboard.csv` contains one row per completed
    quiz session and is used only for player-facing rankings.

This distinction is fundamental: the empirical dataset is
question-level, while the leaderboard is session-level.

The core module is `src/around_globe/leaderboard.py`. The Streamlit
presentation layer is `src/around_globe/ui/pages/leaderboard.py`.

## Architecture

``` mermaid
flowchart TD
    A[QuizSession completes] --> B[QuizSession.get_results]
    B --> C[build_leaderboard_record]
    C --> D[append_leaderboard_record]
    D --> E[data/leaderboard/leaderboard.csv]
    E --> F[load_leaderboard]
    F --> G[Normalize and sort]
    G --> H[Assign rank]
    H --> I[get_player_ranking]
    H --> J[get_display_leaderboard]
    J --> K[Streamlit Leaderboard Page]
    K --> L[Podium]
    K --> M[Summary Tiles]
    K --> N[Ranking Table]
```

The system separates data management from presentation:

1.  create a completed-session record;
2.  persist it safely;
3.  load, sort, and rank sessions;
4.  prepare a compact dataframe for the UI.

`leaderboard.py` does not contain Streamlit rendering logic.

# `leaderboard.py`

## Module responsibility

The module manages completed quiz sessions and exposes reusable
functions for storage, persistence, ranking, individual-session lookup,
and display preparation.

Its central design principle is:

> Store one leaderboard record per completed quiz session and derive
> rankings from the stored records.

## Canonical schema

`LEADERBOARD_COLUMNS` defines:

``` python
[
    "session_id",
    "player_name",
    "quiz_seed",
    "completed_at",
    "total_questions",
    "correct_answers",
    "accuracy_percentage",
    "weighted_points",
    "maximum_weight",
    "weighted_percentage",
]
```

  Column                  Meaning
  ----------------------- ----------------------------------------
  `session_id`            Unique identifier for the quiz session
  `player_name`           Player display name
  `quiz_seed`             Seed associated with quiz generation
  `completed_at`          UTC completion timestamp
  `total_questions`       Number of quiz questions
  `correct_answers`       Number answered correctly
  `accuracy_percentage`   Conventional accuracy percentage
  `weighted_points`       Points obtained under weighted scoring
  `maximum_weight`        Maximum possible weighted score
  `weighted_percentage`   Weighted score as a percentage

The weighted percentage is the primary ranking metric.

## `ensure_leaderboard_exists()`

``` python
def ensure_leaderboard_exists() -> None
```

Creates the configured leaderboard directory and CSV file if necessary.
If the CSV does not exist, it creates an empty dataframe using the
canonical schema.

This lets the remaining functions safely assume that the storage
location exists.

## `build_leaderboard_record()`

``` python
def build_leaderboard_record(*, player_name: str, results: dict) -> dict
```

Converts the completed result dictionary returned by
`QuizSession.get_results()` into one leaderboard row.

Expected result fields are:

``` text
session_id
quiz_seed
total_questions
correct_answers
accuracy_percentage
weighted_points
maximum_weight
weighted_percentage
```

The player name is stripped with `player_name.strip()`. The completion
timestamp is generated with `datetime.now(timezone.utc).isoformat()`, so
stored completion times are UTC.

The function does not recalculate scores; it records values already
produced by the quiz/session scoring layer.

## `append_leaderboard_record()`

``` python
def append_leaderboard_record(record: dict) -> None
```

Appends one completed session to the CSV.

Before writing, it checks whether the same `session_id` already exists.
If it does, the function returns without appending.

This is important for Streamlit because reruns can otherwise cause
duplicate writes.

``` mermaid
flowchart TD
    A[New record] --> B[Read leaderboard]
    B --> C[Check session_id]
    C --> D{Already exists?}
    D -->|Yes| E[Do not append]
    D -->|No| F[Append row]
```

New records are written with append mode, without repeating the CSV
header.

# Loading and ranking

## `load_leaderboard()`

``` python
def load_leaderboard() -> pd.DataFrame
```

Loads the complete leaderboard, normalizes types, sorts records, and
inserts a one-based `rank` column.

### Numeric normalization

The following fields are converted with
`pd.to_numeric(..., errors="coerce")`:

``` text
quiz_seed
total_questions
correct_answers
accuracy_percentage
weighted_points
maximum_weight
weighted_percentage
```

Invalid values become `NaN`.

### Timestamp normalization

`completed_at` is converted with:

``` python
pd.to_datetime(
    dataframe["completed_at"],
    errors="coerce",
    utc=True,
)
```

Invalid timestamps become missing datetime values.

## Ranking order

Records are sorted by:

1.  `weighted_percentage` descending;
2.  `weighted_points` descending;
3.  `accuracy_percentage` descending;
4.  `completed_at` ascending.

The primary score is:

$$ `\text{Weighted Percentage}`{=tex} =
`\frac{\text{Weighted Points}}{\text{Maximum Weight}}`{=tex}`\times100`{=tex}
$$

Thus higher weighted percentage ranks first. Ties are resolved by
weighted points, then accuracy, then earlier completion time.

The implementation uses a stable sort.

### Ranking hierarchy

``` text
Weighted percentage
        ↓
Weighted points
        ↓
Accuracy
        ↓
Earlier completion time
```

## Rank assignment

After sorting, `load_leaderboard()` inserts ranks `1, 2, 3, ...`.

Rank is derived rather than stored permanently, preventing stale rank
values when the leaderboard changes.

# Player ranking

## `get_player_ranking()`

``` python
def get_player_ranking(session_id: str) -> dict | None
```

Looks up a completed session in the ranked leaderboard.

If found, it returns:

``` python
{
    "rank": ...,
    "total_players": ...,
    "weighted_percentage": ...,
}
```

If the session is not found, it returns `None`.

`total_players` is the number of leaderboard records, while `rank` is
the position of the requested session.

# Display preparation

## `get_display_leaderboard()`

``` python
def get_display_leaderboard(limit: int = 10) -> pd.DataFrame
```

Creates a compact, player-facing dataframe.

It selects:

``` text
rank
player_name
weighted_percentage
accuracy_percentage
correct_answers
total_questions
completed_at
```

and renames them to:

  Internal                UI
  ----------------------- ------------------
  `rank`                  `Rank`
  `player_name`           `Player`
  `weighted_percentage`   `Weighted Score`
  `accuracy_percentage`   `Accuracy`
  `correct_answers`       `Correct`
  `total_questions`       `Questions`
  `completed_at`          `Completed`

The function returns at most `limit` rows. The supplied leaderboard page
requests `limit=20`, so the page shows the top 20 entries.

### Formatting

Completion timestamps use `%d %b %Y, %H:%M` when datetime conversion is
available.

Weighted score and accuracy are formatted to one decimal place, for
example:

``` text
83.5%
91.7%
```

Missing percentage values are displayed as `—`.

# `ui/pages/leaderboard.py`

## Responsibility

The Streamlit page is the presentation layer. It displays:

-   the global leaderboard header;
-   summary tiles;
-   a top-three podium;
-   a themed ranking table;
-   an empty state when there are no results;
-   navigation controls.

It imports `load_leaderboard()` and `get_display_leaderboard()` instead
of implementing persistence or ranking itself.

## Medal configuration

``` python
MEDALS = {1: "🥇", 2: "🥈", 3: "🥉"}
```

Medals are presentation-only and are not stored in the CSV.

## `_rank_value()`

Safely converts a rank to an integer. Invalid values return `0`.

## `_format_rank()`

Adds medals to ranks 1--3 and HTML-escapes other rank values.

## `_stat_tile()`

Builds an HTML statistics tile containing an icon, value, and label.

## `_display_summary()`

Displays three headline metrics:

-   completed quizzes;
-   unique player names;
-   highest weighted score.

The highest score is obtained from the numeric `weighted_percentage`
column.

## `_podium_html()`

Creates the top-three podium from the already-ranked display dataframe.
It can show medal, player, weighted score, and accuracy. It returns an
empty string when the required `Player` or `Rank` columns are
unavailable.

## `_table_html()`

Creates the themed HTML ranking table. Ranks 1--3 receive CSS classes
`top-1`, `top-2`, and `top-3`. Cell values are escaped before insertion
into HTML.

## `_display_leaderboard_table()`

Coordinates the leaderboard section: title, caption, empty handling,
podium, table, and the optional "Showing the top X of Y" message.

## `_display_empty_state()`

Shows a friendly message when no completed quizzes exist:

``` text
🏆
No rankings yet
Complete your first quiz to appear on the global leaderboard.
```

## `_display_navigation()`

Always provides `Back to Home`. When `ENABLE_ANALYSIS` is true, it also
provides `View Analysis`. Buttons update Streamlit session state and
call `st.rerun()`.

## `render()`

The page entry point:

1.  displays the page header;
2.  loads the complete leaderboard;
3.  displays the empty state if necessary;
4.  otherwise calculates summary metrics;
5.  requests the top 20 display records;
6.  renders the podium and ranking table;
7.  renders navigation.

``` mermaid
flowchart TD
    A[render] --> B[Display header]
    B --> C[load_leaderboard]
    C --> D{Empty?}
    D -->|Yes| E[Empty state]
    D -->|No| F[Calculate summary]
    F --> G[Display summary]
    G --> H[get_display_leaderboard limit 20]
    H --> I[Podium]
    H --> J[Ranking table]
    E --> K[Navigation]
    I --> K
    J --> K
```

# Data separation

The project intentionally maintains two datasets with different
observation units.

  -------------------------------------------------------------------------------------
  Dataset                               Unit                    Purpose
  ------------------------------------- ----------------------- -----------------------
  `data/empirical/quiz_responses.csv`   Answered question       Statistical and
                                                                empirical analysis

  `data/leaderboard/leaderboard.csv`    Completed quiz session  Player-facing ranking
  -------------------------------------------------------------------------------------

``` mermaid
flowchart TD
    A[Quiz Session] --> B[Question responses]
    B --> C[data/empirical/quiz_responses.csv]
    C --> D[Statistical analysis]
    A --> E[Completed session result]
    E --> F[data/leaderboard/leaderboard.csv]
    F --> G[Global ranking]
```

This prevents session-level leaderboard records from being mistaken for
question-level empirical observations.

# Relationship with scoring

The leaderboard does not independently calculate the weighted score:

``` text
QuizSession
    ↓
get_results()
    ↓
weighted_points + maximum_weight + weighted_percentage
    ↓
build_leaderboard_record()
    ↓
leaderboard.csv
```

Scoring remains centralized in the scoring/session layer. The
leaderboard records and ranks the resulting values.

# Robustness and edge cases

The implementation explicitly handles:

-   missing leaderboard storage through `ensure_leaderboard_exists()`;
-   an empty leaderboard through both the core loader and UI empty
    state;
-   duplicate completed sessions through `session_id` checks;
-   invalid numeric CSV values through `errors="coerce"`;
-   invalid timestamps through `errors="coerce"` and UTC conversion;
-   missing session rankings through `None`;
-   missing podium columns through `_podium_html()` checks;
-   missing weighted scores through conditional display logic.

# HTML escaping

The UI uses `st.markdown(..., unsafe_allow_html=True)` for its custom
layout. Values inserted into HTML are escaped using `html.escape()`.

Escaping is used for player-facing values in `_format_rank()`,
`_stat_tile()`, `_podium_html()`, and `_table_html()`. This is
especially important for player names because they originate from
entered display names.

# Testing strategy

Recommended tests include:

## Storage

Verify that `ensure_leaderboard_exists()` creates the directory, CSV,
and expected schema.

## Record construction

Verify that `build_leaderboard_record()` transfers all expected result
fields, strips player-name whitespace, and creates a UTC completion
timestamp.

## Duplicate protection

Append the same `session_id` twice and verify that only one row is
stored.

## Ranking

Test different and tied weighted percentages, weighted points,
accuracies, and completion times to verify the complete tie-breaking
order.

## Type normalization

Verify numeric conversion and UTC timestamp conversion.

## Player ranking

Verify that an existing session returns `rank`, `total_players`, and
`weighted_percentage`, while an unknown session returns `None`.

## Display formatting

Verify one-based ranks, medals for the first three positions,
one-decimal percentages, timestamp formatting, renamed columns, and
`limit` behavior.

## UI states

Verify empty and populated leaderboard states, podium rendering, summary
tiles, and conditional Analysis navigation.

# Design decisions

### Session-level observation unit

One leaderboard row represents one completed quiz session.

### Derived rank

Rank is recalculated from the current sorted data rather than persisted.

### Weighted score as primary criterion

The leaderboard uses weighted percentage rather than conventional
accuracy as the main ranking metric.

### Deterministic tie-breaking

Ranking priority is explicitly defined as:

``` text
weighted_percentage
weighted_points
accuracy_percentage
completed_at
```

### Duplicate protection

`session_id` prevents duplicate writes caused by Streamlit reruns.

### UI/data separation

Persistence and ranking remain in `leaderboard.py`; presentation remains
in `ui/pages/leaderboard.py`.

### CSV persistence

CSV keeps the project lightweight and inspectable, which is appropriate
for the project context.

# Limitations

## CSV concurrency

CSV append/read operations do not provide the transactional concurrency
guarantees of a database. Concurrent writes could therefore require
stronger storage infrastructure in a multi-process deployment.

## Application-level uniqueness

The CSV itself does not enforce a database-level unique constraint on
`session_id`; duplicate protection is implemented by application logic.

## Player identity

`player_name` is a display name, not an authenticated identity.
Therefore `nunique()` counts unique display names rather than guaranteed
unique people.

## Global scope

The current implementation provides a global leaderboard and does not
implement separate country, period, question-type, or authenticated-user
rankings.

## No statistical inference

The leaderboard should not be used as the primary dataset for
question-level statistical inference. Use
`data/empirical/quiz_responses.csv` for empirical analysis.

# End-to-end lifecycle

``` mermaid
sequenceDiagram
    participant P as Player
    participant Q as QuizSession
    participant L as leaderboard.py
    participant C as leaderboard.csv
    participant U as Leaderboard UI

    P->>Q: Complete quiz
    Q->>Q: Calculate results
    Q-->>L: player_name + results
    L->>L: build_leaderboard_record()
    L->>C: append_leaderboard_record()

    P->>U: Open leaderboard
    U->>L: load_leaderboard()
    L->>C: Read sessions
    C-->>L: Completed sessions
    L->>L: Normalize + sort + rank
    L-->>U: Ranked dataframe
    U->>L: get_display_leaderboard(limit=20)
    L-->>U: Display-ready dataframe
    U-->>P: Podium + summary + ranking table
```

# Function reference

## Core functions

  -----------------------------------------------------------------------
  Function                            Responsibility
  ----------------------------------- -----------------------------------
  `ensure_leaderboard_exists()`       Create leaderboard directory and
                                      CSV

  `build_leaderboard_record()`        Build one completed-session record

  `append_leaderboard_record()`       Persist a record and prevent
                                      duplicate session writes

  `load_leaderboard()`                Load, normalize, sort, and rank the
                                      full leaderboard

  `get_player_ranking()`              Find the rank of one completed
                                      session

  `get_display_leaderboard()`         Return a compact, formatted
                                      dataframe for the UI
  -----------------------------------------------------------------------

## UI functions

  -----------------------------------------------------------------------
  Function                            Responsibility
  ----------------------------------- -----------------------------------
  `_rank_value()`                     Safely convert rank to integer

  `_format_rank()`                    Add medals to positions 1--3

  `_stat_tile()`                      Build one summary tile

  `_display_summary()`                Display headline leaderboard
                                      statistics

  `_podium_html()`                    Build the top-three podium

  `_table_html()`                     Build the themed ranking table

  `_display_leaderboard_table()`      Coordinate podium and table
                                      rendering

  `_display_empty_state()`            Display the no-rankings state

  `_display_navigation()`             Display Home/Analysis navigation

  `render()`                          Main Streamlit page entry point
  -----------------------------------------------------------------------

# Summary

The leaderboard subsystem provides a modular workflow for completed quiz
sessions:

``` text
QuizSession results
        ↓
build_leaderboard_record()
        ↓
append_leaderboard_record()
        ↓
leaderboard.csv
        ↓
load_leaderboard()
        ↓
normalize + sort + rank
        ↓
get_display_leaderboard()
        ↓
Streamlit Leaderboard Page
```

The six core operations are:

1.  `ensure_leaderboard_exists()` --- initialize storage.
2.  `build_leaderboard_record()` --- construct a completed-session
    record.
3.  `append_leaderboard_record()` --- persist the record safely.
4.  `load_leaderboard()` --- load and rank all sessions.
5.  `get_player_ranking()` --- retrieve one session's ranking.
6.  `get_display_leaderboard()` --- prepare player-facing data.

The Streamlit layer adds the visual presentation: summary tiles,
top-three podium, themed ranking table, medals, empty state, and
navigation.

The most important architectural property is the strict separation
between **question-level empirical data used for statistical analysis**
and **session-level leaderboard data used for player-facing rankings**.
