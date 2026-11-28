## Overview

The `play.py` page is the presentation and lifecycle layer for an active **Around the Globe Quiz** session.

It connects the Streamlit interface with the project's core quiz components:

```text
                    ┌──────────────────────────────┐
                    │        Play Page             │
                    │ ui/pages/play.py             │
                    └──────────────┬───────────────┘
                                   │
             ┌─────────────────────┼─────────────────────┐
             │                     │                     │
             ▼                     ▼                     ▼
   question_generator.py      quiz_engine.py         scoring.py
   generates questions        manages answers        calculates points
             │                     │
             └──────────────┬──────┘
                            │
                            ▼
                 empirical_logging.py
                 records player responses
                            │
                            ▼
                    leaderboard.py
                    stores completed quiz
```

The page is responsible for:

- initializing and maintaining Streamlit session state;
- loading the processed country master dataset;
- creating a randomized quiz seed;
- generating the requested number of questions;
- creating a `QuizSession`;
- displaying questions and answer options;
- measuring response time;
- submitting answers to the quiz engine;
- displaying immediate answer feedback;
- writing empirical response records;
- calculating and displaying final results;
- saving completed quizzes to the leaderboard;
- displaying the player's leaderboard rank;
- exposing optional analysis and leaderboard navigation;
- providing a configuration-controlled developer diagnostics panel.

The separation is intentional. The play page controls **application flow and presentation**, while question generation, quiz logic, scoring, empirical logging, and leaderboard persistence remain separate modules.

The module itself explicitly describes these boundaries:

```text
Question generation   -> question_generator.py
Quiz logic            -> quiz_engine.py
Scoring               -> scoring.py
Empirical logging     -> empirical_logging.py
Leaderboard storage   -> leaderboard.py
```

---

## Files covered

This README documents the following components:

| File | Responsibility |
|---|---|
| `src/around_globe/ui/pages/play.py` | Streamlit quiz-play page, lifecycle, presentation, feedback, results, diagnostics |
| `src/around_globe/question_generator.py` | Generates the questions consumed by the play page |
| `src/around_globe/quiz_engine.py` | Manages quiz state, answer validation, correctness, per-question scoring, and final results |

The play page additionally integrates:

- `src/around_globe/scoring.py`
- `src/around_globe/empirical_logging.py`
- `src/around_globe/leaderboard.py`
- `src/around_globe/config.py`
- `src/around_globe/ui/layout.py`

---

# 1. Architecture

The play layer follows a clear pipeline:

```mermaid
flowchart TD
    A[Player starts quiz] --> B[initialize_session]
    B --> C[load_master_dataset]
    C --> D[create_quiz_seed]
    D --> E[NumPy RNG]
    E --> F[generate_questions]
    F --> G[QuizSession]
    G --> H[display_question]

    H --> I[Player selects option]
    I --> J[Submit Answer]
    J --> K[QuizSession.submit_answer]
    K --> L[Calculate difficulty-weighted points]
    L --> M[Build empirical record]
    M --> N[Append empirical record]
    K --> O[Answer feedback]

    O --> P{More questions?}
    P -->|Yes| H
    P -->|No| Q[Final results]

    Q --> R[Build leaderboard record]
    R --> S[Append leaderboard]
    S --> T[Get player ranking]
    T --> U[Results / navigation]
```

The three central layers have different responsibilities.

### `question_generator.py`

The generator decides **what the player is asked**.

It supplies:

- question identity;
- question type;
- difficulty;
- prompt;
- correct answer;
- four answer options;
- generator metadata.

The generator remains the source of truth for question content, difficulty, and generation metadata.

### `quiz_engine.py`

The quiz engine decides **what happens when the player answers**.

It manages:

- current question position;
- answer validation;
- correctness;
- answer records;
- difficulty-weighted question points;
- ordinary accuracy;
- final weighted results.

### `play.py`

The play page decides **how the quiz is presented and how the application progresses**.

It manages:

- Streamlit state;
- page transitions;
- UI;
- timing;
- empirical logging;
- leaderboard integration;
- feedback;
- results.

This separation prevents the Streamlit layer from becoming the source of truth for quiz correctness or scoring.

---

# 2. Quiz lifecycle

A complete quiz follows this lifecycle:

```mermaid
stateDiagram-v2
    [*] --> Home
    Home --> Quiz: start_quiz()
    Quiz --> Feedback: answer submitted
    Feedback --> Quiz: next question
    Feedback --> Results: final question
    Results --> Leaderboard: optional
    Results --> Analysis: optional
    Results --> Home: play again
    Home --> [*]
```

The active quiz has three primary UI states:

1. **Question**
2. **Answer feedback**
3. **Final results**

The router in `render()` selects the appropriate state.

Conceptually:

```text
if quiz_finished:
    display_results()
elif answer_submitted:
    display_answer_feedback()
else:
    display_question()
```

This ordering is important because the application must not simultaneously display a new question and the feedback for the previous one.

---

# 3. Streamlit session state

## `initialize_session()`

```python
initialize_session() -> None
```

Initializes the Streamlit session-state variables required by the quiz.

The defaults include:

| Key | Purpose |
|---|---|
| `quiz_started` | Whether a quiz has started |
| `quiz_finished` | Whether all questions have been answered |
| `player_name` | Current player's name |
| `quiz_seed` | Random seed used for generation |
| `session_id` | Unique identifier for the quiz attempt |
| `quiz_session` | `QuizSession` object |
| `question_shown_at` | UTC timestamp when the current question was shown |
| `question_logging_snapshot` | Snapshot used for empirical logging |
| `answer_submitted` | Whether the current question has been submitted |
| `last_answer_result` | Result returned by `QuizSession.submit_answer()` |
| `last_question` | Stored question state |
| `last_answer_question` | Question shown in feedback |
| `last_response_time` | Response time in seconds |
| `leaderboard_saved` | Prevents repeated leaderboard writes |
| `current_page` | Current application page |
| `show_leaderboard` | Navigation state |
| `show_analysis` | Navigation state |

Existing values are preserved. A default is inserted only when a key does not already exist.

This matters because Streamlit reruns the script after interaction. Session state is therefore the mechanism that preserves quiz progress across reruns.

---

# 4. Loading the master dataset

## `load_master_dataset()`

```python
load_master_dataset() -> pd.DataFrame
```

Loads the processed country master dataset from:

```text
PROCESSED_DATA_DIR / MASTER_DATASET_FILENAME
```

Before reading the file, the function checks that the path exists.

If it does not exist:

```python
FileNotFoundError
```

is raised with the expected dataset path.

The function then returns:

```python
pd.read_csv(MASTER_DATASET_PATH)
```

The play page therefore does not construct country data itself. It relies on the project's processed master dataset.

---

# 5. Starting a quiz

## `start_quiz(player_name, question_count)`

```python
start_quiz(
    player_name: str,
    question_count: int,
) -> None
```

This function creates a complete new quiz session.

The sequence is:

```mermaid
flowchart TD
    A[start_quiz] --> B[Load master dataset]
    B --> C[Create quiz seed]
    C --> D[Create NumPy RNG]
    D --> E[generate_questions]
    E --> F[Create session ID]
    F --> G[Create QuizSession]
    G --> H[Store player/session data]
    H --> I[Reset transient state]
    I --> J[Set current page to quiz]
```

### Step 1 — Load data

```python
df = load_master_dataset()
```

### Step 2 — Create reproducible randomness

```python
quiz_seed = create_quiz_seed()
rng = np.random.default_rng(quiz_seed)
```

The seed is stored in session state.

The same seed can therefore identify the random generation context of the quiz.

### Step 3 — Generate questions

```python
questions = generate_questions(
    df=df,
    n_questions=question_count,
    rng=rng,
)
```

The play layer does not construct individual question content. It delegates this responsibility to `question_generator.py`.

### Step 4 — Create session identity

```python
session_id = create_session_id()
```

### Step 5 — Create quiz engine

```python
quiz_session = QuizSession(
    questions=questions,
    session_id=session_id,
    quiz_seed=quiz_seed,
)
```

### Step 6 — Store state

The player name, seed, session ID, and `QuizSession` are stored in Streamlit session state.

Transient answer and feedback state is reset.

The page is then changed to:

```text
quiz
```

---

# 6. Resetting the quiz

## `reset_quiz()`

```python
reset_quiz() -> None
```

Deletes all current Streamlit session-state keys and calls:

```python
st.rerun()
```

This provides a clean restart rather than attempting to reuse the previous `QuizSession`.

The function is used by **Play Again** on the results screen.

---

# 7. Question generation

The play page delegates question creation to:

```python
generate_questions()
```

from:

```text
around_globe.question_generator
```

The generator supports the project's configured question types, including:

- `country_to_capital`
- `capital_to_country`
- `country_to_continent`
- `continent_to_country`
- `country_to_currency`
- `country_to_languages`
- `flag_to_country`
- `country_to_borders`
- `population_ranking`
- `area_ranking`
- `gdp_ranking`
- `gdp_per_capita_ranking`
- `life_expectancy_ranking`

The generator uses the difficulty and distractor systems to create the question content.

For each generated question, the quiz engine expects the core structure:

```text
question_id
question_type
difficulty
prompt
correct_answer
options
metadata
```

The generator also preserves generation metadata, which is later useful to empirical logging and the developer diagnostics panel.

---

# 8. `question_generator.py` responsibilities

The question generator is substantially more than a random MCQ builder.

It provides:

## General normalization

Functions such as:

```python
normalize_value()
is_valid_value()
split_multi_value()
get_country_row()
get_unique_values()
```

support consistent comparison and candidate handling.

Normalization uses stripping and case-folding so that textual comparisons are robust to superficial differences.

## Option construction

`sample_unique_options()` ensures that:

- the correct answer is included exactly once;
- distractors are unique;
- the correct answer is excluded from the distractor pool;
- exactly four options are returned by default.

## Structural validation

`validate_question()` verifies that generated questions contain:

```text
question_id
question_type
difficulty
prompt
correct_answer
options
metadata
```

It also verifies that:

- there are exactly four options;
- options are unique after normalization;
- the correct answer appears among the options.

---

# 9. Similarity-based question generation

Several question types use country-context similarity to control distractor difficulty.

Examples include:

```text
country_to_capital
capital_to_country
country_to_currency
country_to_languages
flag_to_country
country_to_borders
continent_to_country
```

The generator uses the distractor-selection system to select plausible alternatives.

For similarity-based questions, metadata may include:

```text
target_similarity
fixed_target
similarity_scores
selection_probabilities
candidate_count
difficulty_method
```

The developer panel can expose these values for diagnostics.

---

# 10. Numeric ranking questions

The generator also supports ranking-based questions.

The configured numeric variables include:

| Question type | Dataset column | Direction |
|---|---|---|
| `population_ranking` | `population` | highest |
| `area_ranking` | `area` | largest |
| `gdp_ranking` | `gdp_usd` | highest |
| `gdp_per_capita_ranking` | `gdp_per_capita_usd` | highest |
| `life_expectancy_ranking` | `life_expectancy` | highest |

The generator first constructs the option set and then determines which option actually has the highest/largest value.

This is important because the correct answer is determined from the generated option set rather than assuming that the reference country must be the correct option.

Numeric difficulty is controlled using similarity of the numeric values.

---

# 11. Question display

## `display_question()`

```python
display_question() -> None
```

This function is responsible for the active question screen.

The first operation is:

```python
quiz_session.get_current_question_full()
```

If no question remains, the page transitions to final results.

Otherwise, the question is displayed.

---

# 12. Question timing

When a question is first displayed, the page stores:

```python
datetime.now(timezone.utc)
```

in:

```text
question_shown_at
```

It also stores:

```text
question_logging_snapshot
```

The timestamp is deliberately captured before answer submission.

When the player submits:

```python
timestamp_answer_submitted = datetime.now(timezone.utc)
```

and response time is calculated as:

$$
T =
t_{\text{submitted}}
-
t_{\text{shown}}
$$

in seconds.

The resulting value is stored as:

```text
last_response_time
```

and passed into empirical logging.

Using UTC timestamps avoids dependence on the player's local timezone.

---

# 13. Question presentation

The page displays:

- question number;
- total number of questions;
- player name;
- question type;
- difficulty;
- progress bar;
- prompt;
- optional flag image;
- answer options.

The progress fraction is:

$$
\text{progress}
=
\frac{\text{current question number}}
{\text{total questions}}
$$

and is constrained to the interval:

$$
0 \leq \text{progress} \leq 1.
$$

The progress bar therefore cannot exceed 100%.

---

# 14. Answer options

Options are displayed in a two-column layout.

Each option is presented as a real Streamlit button.

The selected answer is stored under a question-specific session-state key:

```text
selected_answer_<question_id>
```

This prevents answer selection from being lost during Streamlit reruns.

The player cannot submit until an option has been selected:

```python
disabled=selected_answer is None
```

---

# 15. Answer submission

When **Submit Answer** is clicked, the play layer performs the following sequence:

```mermaid
sequenceDiagram
    participant P as Player
    participant UI as play.py
    participant QE as QuizSession
    participant EL as empirical_logging.py
    participant LB as leaderboard.py

    P->>UI: Select answer
    P->>UI: Submit Answer
    UI->>UI: Record submission timestamp
    UI->>UI: Calculate response time
    UI->>QE: submit_answer(selected_answer)
    QE->>QE: Validate option
    QE->>QE: Compare with correct answer
    QE->>QE: Calculate weighted points
    QE->>QE: Store answer record
    QE-->>UI: Answer result
    UI->>EL: build_empirical_record(...)
    UI->>EL: append_empirical_record(...)
    UI->>UI: Store feedback state
    UI->>LB: Save leaderboard if quiz finished
    UI->>UI: rerun()
```

The actual correctness and scoring decision is made by `QuizSession.submit_answer()`.

---

# 16. Quiz engine

## `QuizSession`

`quiz_engine.py` provides the stateful core of one quiz attempt.

Its responsibilities are explicitly limited to:

- question progression;
- answer validation;
- correctness;
- basic performance statistics;
- difficulty-weighted scoring.

It does **not** handle:

- Streamlit UI;
- timestamps;
- persistence;
- empirical dataset writing.

This separation is important.

---

# 17. Creating `QuizSession`

## `QuizSession.__init__()`

```python
QuizSession(
    questions,
    session_id=None,
    quiz_seed=None,
)
```

The constructor requires a non-empty question list.

If no questions are supplied:

```python
ValueError("A quiz must contain at least one question.")
```

is raised.

The initial state is:

```text
current_index = 0
answers = []
total_questions = len(questions)
session_id = supplied session ID
quiz_seed = supplied seed
```

The `QuizSession` therefore owns the progress state of the active quiz.

---

# 18. Session state properties

## `is_finished`

```python
@property
def is_finished(self) -> bool
```

Returns:

```text
current_index >= total_questions
```

Therefore, once every question has been answered, the session is finished.

## `current_question_number`

```python
@property
def current_question_number(self) -> int
```

Returns a one-based question number.

For an active question:

$$
Q = current\_index + 1
$$

If the quiz is finished, it returns the total number of questions.

---

# 19. Question access methods

The engine provides three related methods.

## `get_current_question()`

Returns a safe presentation-oriented version.

It includes:

- question ID;
- question number;
- total questions;
- question type;
- difficulty;
- prompt;
- options;
- safe metadata.

Only `flag_url` is exposed from metadata by this method.

This protects internal generation metadata from being unnecessarily exposed to the presentation layer.

---

## `get_current_question_full()`

Returns the complete generated question.

It preserves:

- question fields;
- options;
- complete metadata.

This is used by trusted application code and the play page's diagnostics/logging flow.

---

## `get_current_question_for_logging()`

Returns the complete internal question information needed by the empirical logging layer, including:

```text
question_id
question_type
difficulty
prompt
options
correct_answer
metadata
```

The distinction between presentation and logging access is deliberate.

```text
Normal UI
   │
   ▼
get_current_question()
   │
   └── safe presentation metadata

Trusted logging/application code
   │
   ▼
get_current_question_for_logging()
   │
   └── includes correct answer + generation metadata
```

---

# 20. Answer validation

## `submit_answer(selected_answer)`

This is the core answer-processing method.

It performs four major tasks:

1. validates the selected option;
2. determines correctness;
3. calculates difficulty-weighted points;
4. records the answer and advances the quiz.

### Finished-session protection

If the quiz has already finished:

```python
RuntimeError
```

is raised.

### Option validation

The displayed options are normalized using:

```python
str(option).strip().casefold()
```

The player's answer is normalized using the same operation.

Therefore, validation is case-insensitive and whitespace-tolerant.

If the selected answer is not among the displayed options:

```python
ValueError(
    "Please select one of the available options."
)
```

is raised.

This prevents arbitrary values from being submitted to the scoring system.

---

# 21. Correctness calculation

The correct answer is taken from the generated question:

```python
correct_answer = question["correct_answer"]
```

Correctness is then determined by comparing normalized strings:

$$
\text{correct}
=
\operatorname{casefold}(\operatorname{strip}(selected))
=
\operatorname{casefold}(\operatorname{strip}(correct))
$$

The resulting boolean is stored as:

```text
is_correct
```

The quiz engine therefore does not infer correctness from option position.

It compares the player's selected value against the generator's authoritative `correct_answer`.

---

# 22. Difficulty-weighted scoring

After correctness is established, the engine calls:

```python
calculate_question_points(
    difficulty=difficulty,
    is_correct=is_correct,
)
```

from `scoring.py`.

The corresponding difficulty weight is obtained through:

```python
get_difficulty_weight(difficulty)
```

The score is therefore based on both:

```text
difficulty
+
correctness
```

rather than ordinary accuracy alone.

The engine stores:

```text
difficulty_weight
weighted_points
```

for every answered question.

The exact scoring rules are intentionally centralized in `scoring.py`, rather than duplicated inside `quiz_engine.py`.

---

# 23. Answer record

For every submitted question, `QuizSession` creates an answer record containing:

```text
question_id
question_number
question_type
difficulty
selected_answer
correct_answer
is_correct
difficulty_weight
weighted_points
```

The record is appended to:

```python
self.answers
```

Only after recording the answer does the engine advance:

```python
self.current_index += 1
```

This ensures that the answer record corresponds to the question that was actually displayed.

---

# 24. Submission result

`submit_answer()` returns a dictionary containing:

```text
is_correct
selected_answer
correct_answer
question_number
quiz_finished
difficulty
difficulty_weight
weighted_points
```

The play page uses this result to construct feedback.

For example:

```text
Correctness
    ↓
difficulty
    ↓
difficulty weight
    ↓
weighted points
    ↓
feedback
```

---

# 25. Performance properties

The quiz engine provides several derived statistics.

## `correct_count`

Number of correct answers:

$$
C = \sum_{i=1}^{n} I_i
$$

where:

$$
I_i =
\begin{cases}
1 & \text{if answer } i \text{ is correct}\\
0 & \text{otherwise}
\end{cases}
$$

---

## `incorrect_count`

$$
I = A - C
$$

where $A$ is the number of answered questions.

---

## `answered_count`

```python
len(self.answers)
```

This represents the number of questions actually submitted.

---

## `accuracy`

Ordinary percentage accuracy is:

$$
\text{Accuracy}
=
\frac{C}{A}\times100
$$

If no questions have been answered:

$$
\text{Accuracy}=0
$$

This is deliberately different from the difficulty-weighted score.

---

# 26. Final results

## `get_results()`

Final results can only be requested after the quiz is complete.

If the session is incomplete:

```python
RuntimeError
```

is raised:

```text
Complete all questions before requesting final results.
```

This prevents partial quizzes from being treated as completed attempts.

---

# 27. Final result structure

The returned dictionary contains:

```text
session_id
quiz_seed
total_questions
answered_questions
correct_answers
incorrect_answers
accuracy_percentage
weighted_points
maximum_weight
weighted_percentage
answers
```

The weighted score is calculated by:

```python
calculate_weighted_score(self.answers)
```

The resulting fields are then combined with the basic quiz statistics.

---

# 28. Ordinary accuracy vs weighted score

The play page displays both concepts because they measure different things.

### Ordinary accuracy

Answers only:

$$
\text{Accuracy}
=
\frac{\text{Correct answers}}
{\text{Answered questions}}
\times100
$$

### Weighted percentage

Uses the difficulty-weighted scoring system from `scoring.py`:

$$
\text{Weighted Percentage}
=
\frac{\text{Weighted Points}}
{\text{Maximum Weight}}
\times100
$$

Therefore, two players can have identical ordinary accuracy but different weighted scores if their correct answers occurred at different difficulty levels.

---

# 29. Answer feedback

## `display_answer_feedback()`

After submission, the player does not immediately receive the next question.

Instead, the application displays a dedicated feedback state.

For a correct answer:

```text
Correct! 🎉
Nicely done. Points have been added.
```

For an incorrect answer:

```text
Not quite
The correct answer is highlighted below.
```

The review grid distinguishes:

- the player's answer;
- the correct answer;
- a correct player answer;
- an incorrect player answer.

The feedback also displays:

- difficulty;
- points earned;
- response time, when available.

This gives the player immediate information about the result of the submitted question.

---

# 30. Feedback navigation

If more questions remain:

```text
Next Question
```

is displayed.

Pressing it clears the transient feedback state and resets the question timer:

```text
answer_submitted = False
last_answer_result = None
last_answer_question = None
last_response_time = None
question_shown_at = None
question_logging_snapshot = None
```

The page then reruns.

If the submitted question was the final question, the player instead receives:

```text
View Final Results
```

The final-question feedback is therefore still visible before the final score screen is shown.

---

# 31. Empirical logging

Every submitted answer is passed to:

```python
build_empirical_record(...)
```

and then:

```python
append_empirical_record(...)
```

The play page supplies:

```text
session_id
player_name
quiz_seed
question
question_number
timestamp_question_shown
timestamp_answer_submitted
selected_answer
is_correct
difficulty_weight
weighted_points
```

This creates a direct connection between the interactive quiz and the project's empirical response dataset.

The important design principle is that the empirical logger receives the **question snapshot that was shown to the player**, rather than reconstructing the question later.

This preserves the experimental context of the response.

---

# 32. Response-time measurement

The response-time calculation occurs in the application layer, not in `QuizSession`.

This follows the responsibility boundary documented by `quiz_engine.py`.

The calculation is:

$$
T =
t_{\text{answer}}
-
t_{\text{question}}
$$

where both timestamps are UTC-aware `datetime` values.

The result is stored in seconds.

This value is:

- displayed in feedback;
- passed to empirical logging;
- not used by the quiz engine to determine correctness.

---

# 33. Leaderboard integration

When a quiz is complete, the results page calls:

```python
build_leaderboard_record(...)
```

and:

```python
append_leaderboard_record(...)
```

The leaderboard is protected against repeated saving by:

```text
leaderboard_saved
```

This matters because Streamlit reruns can occur multiple times.

The page therefore avoids writing the same completed session repeatedly.

---

# 34. Final results screen

## `display_results()`

The results screen displays:

### Weighted score

The primary score is:

```text
weighted_percentage
```

It is displayed using a score ring.

The percentage is bounded to:

$$
0 \leq p \leq 100
$$

for visual rendering.

### Summary statistics

The page displays:

- correct answers;
- ordinary accuracy;
- weighted points;
- maximum possible weight.

### Ranking

The page requests:

```python
get_player_ranking(session_id)
```

and, when available, displays:

```text
#rank out of total_players
```

along with the player's weighted percentage.

### Session details

The player can expand:

```text
Session details
```

to see:

```text
Session ID
Quiz seed
```

This is useful for reproducibility and debugging.

---

# 35. Results navigation

The results page can expose:

```text
Leaderboard
Analysis
Play Again
```

depending on configuration.

### Leaderboard

Available only when:

```python
ENABLE_LEADERBOARD
```

is enabled.

### Analysis

Available only when:

```python
ENABLE_ANALYSIS
```

is enabled.

### Play Again

Calls:

```python
reset_quiz()
```

and starts a fresh application state.

---

# 36. Developer diagnostics

## `display_debug_panel(question)`

The debug panel is controlled by:

```python
ENABLE_DEBUG_PANEL
```

If disabled, it returns immediately.

When enabled, diagnostics appear in the Streamlit sidebar.

The panel is explicitly labelled:

```text
Admin / Debug
Developer diagnostics only
```

It is not part of the normal player-facing quiz experience.

---

# 37. Debug question information

The panel can display:

- question ID;
- question type;
- difficulty;
- target country;
- prompt;
- correct answer;
- answer options.

This is particularly useful when validating question-generation behavior.

---

# 38. Debug similarity information

If available in question metadata, the panel displays:

```text
similarity_scores
```

as horizontal bars.

The correct answer is visually distinguished.

This helps developers inspect whether distractors have the intended similarity relationships.

---

# 39. Debug selection probabilities

If generation metadata contains:

```text
selection_probabilities
```

the panel displays those probabilities as horizontal bars.

This makes the stochastic distractor-selection process inspectable during development.

---

# 40. Debug generation metadata

The panel can expose fields including:

```text
target_similarity
difficulty_target_similarity
similarity_calibration_tolerance
fixed_target
difficulty_method
candidate_count
candidate_pool_size
excluded_features
calibration_method
calibration_method_exposed_by_generator
```

The complete metadata dictionary can also be inspected through:

```text
Full question metadata
```

This is valuable for diagnosing generation behavior without modifying the generator.

---

# 41. HTML safety

The play page uses:

```python
from html import escape
```

for user-facing values inserted into custom HTML.

Examples include:

- player name;
- prompt;
- option text;
- debug values;
- statistic labels;
- ranking-related display values.

This is especially important because the page uses:

```python
unsafe_allow_html=True
```

for custom UI components.

Escaping dynamic text prevents user-controlled strings from being interpreted as arbitrary HTML.

---

# 42. UI helper functions

The page contains several small rendering helpers.

## `_chip()`

Creates a styled metadata chip.

Used for:

- question number;
- player;
- question type;
- other compact metadata.

---

## `_difficulty_tone()`

Maps:

```text
easy
medium
hard
```

to corresponding CSS difficulty classes.

Unknown values return an empty tone.

---

## `_difficulty_chip()`

Creates the visible:

```text
Difficulty: Easy
Difficulty: Medium
Difficulty: Hard
```

style indicator.

---

## `_stat_tile()`

Creates a reusable statistics tile containing:

- icon;
- value;
- label;
- optional difficulty tone.

It is used in feedback and final results.

---

## `_progress_html()`

Creates the progress-bar HTML.

The input is clamped to `[0, 1]` before conversion to a percentage.

---

## `_select_answer()`

Stores the selected option in Streamlit session state.

It is used as the callback for answer buttons.

---

## `_pretty()`

Converts internal names such as:

```text
country_to_capital
```

into:

```text
Country To Capital
```

for UI presentation.

---

# 43. Debug helper functions

The debug system uses:

## `_dbg_card()`

Builds a diagnostic card.

## `_dbg_row()`

Builds a key/value diagnostic row with escaped values.

## `_dbg_bars()`

Converts numeric diagnostic values into scaled horizontal bars.

The largest absolute value is used as the reference width.

This means the bars are intended for relative comparison rather than absolute charting.

---

# 44. Answer-review helper

## `_review_options_html()`

Creates the two-by-two answer-review grid.

Each option can receive one of these states:

```text
option
option is-correct
option is-incorrect
```

The state label distinguishes:

```text
Your answer · Correct
Correct answer
Your answer
```

This helper keeps the feedback rendering separate from answer-processing logic.

---

# 45. Rendering router

## `render()`

The final router is intentionally small:

```mermaid
flowchart TD
    A[render] --> B{quiz_finished?}
    B -->|Yes| C[display_results]
    B -->|No| D{answer_submitted?}
    D -->|Yes| E[display_answer_feedback]
    D -->|No| F[display_question]
```

The router establishes the priority:

1. completed quiz;
2. submitted-answer feedback;
3. active question.

This gives the application a deterministic UI lifecycle.

---

# 46. End-to-end data flow

The complete flow can be summarized as:

```mermaid
flowchart LR
    A[Master country CSV]
    --> B[load_master_dataset]

    B --> C[generate_questions]
    C --> D[Generated question list]

    D --> E[QuizSession]
    E --> F[display_question]

    F --> G[Player answer]
    G --> H[QuizSession.submit_answer]

    H --> I[Correctness]
    H --> J[Difficulty weight]
    H --> K[Weighted points]

    I --> L[Empirical record]
    J --> L
    K --> L

    L --> M[empirical responses CSV]

    H --> N[Answer feedback]
    N --> O{More questions?}

    O -->|Yes| F
    O -->|No| P[get_results]

    P --> Q[Leaderboard record]
    Q --> R[Leaderboard CSV]

    P --> S[Final results]
    R --> S
```

---

# 47. Responsibility boundaries

A major architectural goal is to keep the modules independent.

| Responsibility | Module |
|---|---|
| Country master data | `data_loader.py` / processed dataset |
| Question generation | `question_generator.py` |
| Distractor selection | `distractors.py` |
| Difficulty selection | `difficulty.py` |
| Quiz progression | `quiz_engine.py` |
| Question-level scoring | `scoring.py` |
| Streamlit presentation | `ui/pages/play.py` |
| Response timing | `ui/pages/play.py` |
| Empirical response logging | `empirical_logging.py` |
| Leaderboard persistence | `leaderboard.py` |
| Leaderboard presentation | `ui/pages/leaderboard.py` |
| Statistical analysis | `analysis.py` |

The play page orchestrates these components but does not replace them.

---

# 48. Error handling

The main defensive checks include:

### Missing master dataset

```text
FileNotFoundError
```

from `load_master_dataset()`.

### Empty question list

```text
ValueError
```

from `QuizSession.__init__()`.

### Invalid answer

```text
ValueError
```

from `QuizSession.submit_answer()`.

### Submitting after completion

```text
RuntimeError
```

from `QuizSession.submit_answer()`.

### Requesting final results too early

```text
RuntimeError
```

from `QuizSession.get_results()`.

### Invalid generated options

`question_generator.py` validates:

- required fields;
- exactly four options;
- unique options;
- presence of the correct answer.

These checks establish several layers of protection before a question reaches the player.

---

# 49. Why the answer is validated twice conceptually

The system has two different validation responsibilities.

### Generator-side validation

`question_generator.py` ensures the generated question itself is structurally valid.

For example:

```text
4 unique options
+
correct answer present
```

### Player-submission validation

`quiz_engine.py` ensures that the submitted value is one of the displayed options.

This protects the runtime session from invalid external input.

The two checks address different failure modes.

---

# 50. Reproducibility

Each quiz session receives:

```text
quiz_seed
session_id
```

The seed is used to initialize:

```python
np.random.default_rng(quiz_seed)
```

and is stored in the `QuizSession`.

The session ID uniquely identifies the attempt.

The combination gives the application a useful reproducibility/audit trail:

```text
session_id
    └── identifies the quiz attempt

quiz_seed
    └── identifies the random generation seed
```

The seed is also retained in final results and empirical records through the application layers.

---

# 51. Data separation

The architecture deliberately separates three different kinds of information.

## Generated question data

Owned by:

```text
question_generator.py
```

Examples:

```text
prompt
options
correct_answer
difficulty
generation metadata
```

## Player-response data

Owned by:

```text
empirical_logging.py
```

Examples:

```text
selected_answer
is_correct
response time
timestamps
difficulty weight
weighted points
```

## Completed-session ranking data

Owned by:

```text
leaderboard.py
```

Examples include:

```text
player
session
accuracy
weighted score
completion information
```

This avoids mixing experimental question-generation metadata with player-response persistence.

---

# 52. Security and presentation considerations

The page constructs custom HTML for several components.

Dynamic values are escaped before insertion.

Examples include:

```python
escape(str(text))
```

and:

```python
escape(label)
```

This is particularly important for:

- player names;
- question prompts;
- answer options;
- debug values.

The page also keeps the correct answer out of the ordinary safe presentation method `get_current_question()`.

The complete correct answer is available only through trusted application methods and the internal question object.

---

# 53. Testing strategy

Testing should be divided by responsibility.

## `question_generator.py`

Test:

- supported question types;
- valid question structure;
- exactly four options;
- uniqueness of options;
- correct answer presence;
- valid difficulty labels;
- valid metadata;
- insufficient candidate pools;
- invalid country data;
- ranking questions.

## `quiz_engine.py`

Test:

- non-empty session creation;
- initial index;
- question numbering;
- completion detection;
- safe question presentation;
- full question access;
- answer validation;
- case/whitespace normalization;
- correct answers;
- incorrect answers;
- difficulty-weighted points;
- answer-record creation;
- accuracy;
- incomplete-result protection;
- final result generation.

## `play.py`

Test primarily through integration or Streamlit-level testing:

- session initialization;
- quiz startup;
- page transitions;
- answer selection;
- submission;
- response-time calculation;
- feedback state;
- empirical logging;
- leaderboard persistence;
- final results;
- reset behavior.

The most important unit tests should remain in the non-UI modules, because those modules contain the core deterministic logic.

---

# 54. Recommended test cases for `QuizSession`

A minimal test matrix should include:

| Scenario | Expected behavior |
|---|---|
| Empty question list | `ValueError` |
| One valid question | Session initializes |
| Initial state | Question 1 |
| Valid correct answer | Correct + points + progression |
| Valid incorrect answer | Incorrect + zero/appropriate points + progression |
| Invalid option | `ValueError` |
| Case variation | Accepted after normalization |
| Leading/trailing whitespace | Accepted after normalization |
| Submit after final question | Session becomes finished |
| Submit after completion | `RuntimeError` |
| Request results early | `RuntimeError` |
| Request results after completion | Result dictionary returned |
| No answers | Accuracy `0.0` |
| Multiple answers | Correct/incorrect counts consistent |

---

# 55. Integration test flow

A useful end-to-end integration test is:

```mermaid
flowchart TD
    A[Load valid master dataset]
    --> B[Generate N questions]
    --> C[Create QuizSession]
    --> D[Retrieve current question]
    --> E[Select valid option]
    --> F[Submit answer]
    --> G[Verify answer result]
    --> H[Verify answer record]
    --> I[Advance to next question]
    --> J[Repeat]
    --> K[Complete quiz]
    --> L[Get final results]
    --> M[Verify weighted score fields]
```

This tests the interaction between the generator and quiz engine without requiring the complete Streamlit interface.

---

# 56. Common failure modes

## Missing master dataset

Symptom:

```text
Master dataset not found
```

Cause:

The processed country CSV is missing or the configured path is incorrect.

Resolution:

Verify:

```text
PROCESSED_DATA_DIR
MASTER_DATASET_FILENAME
```

and ensure the processed dataset has been built.

---

## Insufficient distractors

A generated question may fail if the dataset cannot supply enough valid unique distractors.

This is handled primarily by `question_generator.py`.

The play page should not silently convert such a failure into an invalid question.

---

## Invalid answer submission

If an answer value does not correspond to a displayed option, `QuizSession.submit_answer()` raises `ValueError`.

The UI normally prevents this because answers are selected from rendered buttons.

---

## Repeated leaderboard writes

Streamlit reruns can cause the same code path to execute multiple times.

The play page therefore maintains:

```text
leaderboard_saved
```

to ensure the completed quiz is not repeatedly appended.

---

## Lost answer selection

Answer selections are stored using question-specific session-state keys.

This prevents a rerun from losing the currently selected answer.

---

## Lost response timing

The timestamp is stored in session state:

```text
question_shown_at
```

rather than relying on a local variable that would disappear on rerun.

---

# 57. Design principles

The play layer follows several important principles.

### Single responsibility

`play.py` handles presentation and orchestration.

### Separation of concerns

Quiz logic remains in `quiz_engine.py`.

### Centralized scoring

Scoring rules remain in `scoring.py`.

### Generator as source of truth

Question content and generation metadata remain owned by `question_generator.py`.

### Persistent application state

Streamlit session state preserves progress across reruns.

### Explicit lifecycle states

Question, feedback, and results are distinct states.

### Reproducibility

Each session receives a seed and session ID.

### Empirical traceability

Each answer is linked to its generated question, session, timing, correctness, and scoring information.

### Defensive validation

Invalid generated questions and invalid player submissions are rejected rather than silently accepted.

---

# 58. Complete module interaction

```mermaid
flowchart TB
    subgraph UI["Presentation Layer"]
        PLAY["ui/pages/play.py"]
    end

    subgraph CORE["Quiz Core"]
        QG["question_generator.py"]
        QE["quiz_engine.py"]
        SC["scoring.py"]
    end

    subgraph DATA["Data / Persistence"]
        EMP["empirical_logging.py"]
        LB["leaderboard.py"]
        DATASET["countries_master.csv"]
    end

    PLAY --> DATASET
    PLAY --> QG
    PLAY --> QE
    QE --> SC
    PLAY --> EMP
    PLAY --> LB

    QG --> QE
    QE --> PLAY
    EMP --> PLAY
    LB --> PLAY
```

The central architectural rule is:

```text
UI orchestrates.
Generator generates.
Engine validates and progresses.
Scoring scores.
Logging records.
Leaderboard persists rankings.
```

---

# 59. Summary

The quiz-play system is the application layer that turns the project's generated questions into a complete interactive quiz experience.

The key responsibilities are:

1. load the processed master dataset;
2. create a reproducible quiz seed;
3. generate the requested questions;
4. create a `QuizSession`;
5. present one question at a time;
6. preserve selected answers across Streamlit reruns;
7. measure response time;
8. delegate answer validation and scoring to `QuizSession`;
9. display immediate feedback;
10. write empirical response records;
11. calculate final weighted results;
12. persist the completed session to the leaderboard;
13. display the player's ranking;
14. allow navigation to analysis and leaderboard pages;
15. support a developer-only diagnostic view.

The most important architectural boundary is that `play.py` **does not implement the core quiz rules itself**. It orchestrates the specialized modules that already own those rules.

```text
                         AROUND THE GLOBE QUIZ
                                  │
                                  ▼
                         ┌─────────────────┐
                         │     play.py     │
                         │ UI + lifecycle  │
                         └────────┬────────┘
                                  │
              ┌───────────────────┼───────────────────┐
              ▼                   ▼                   ▼
       question_generator    quiz_engine          scoring
              │                   │                   │
              │                   └────────┬──────────┘
              │                            │
              ▼                            ▼
        Question content              Quiz results
              │                            │
              └──────────────┬─────────────┘
                             ▼
                    empirical_logging
                             │
                             ▼
                       leaderboard
```

This design keeps the interactive interface, question-generation system, quiz state machine, scoring system, empirical dataset, and leaderboard persistence modular and independently testable.