## 1. Overview

`question_generator.py` is the orchestration layer of the **Around the Globe Quiz** question-generation system.

Its responsibility is to transform:

- the cleaned country dataset,
- a requested or randomly selected difficulty,
- a requested or probabilistically selected question type,
- and a random-number generator,

into a complete, validated four-option multiple-choice question.

The module does not itself implement the complete similarity model. Instead, it coordinates the specialized algorithms implemented in `difficulty.py` and `distractors.py`.

At a high level:

```text
Country dataset
      |
      v
Check eligible question types
      |
      v
Select difficulty
      |
      v
Select question type
      |
      v
Select a valid target country
      |
      v
Call question-type generator
      |
      +-----------------------------+
      |                             |
      v                             v
Similarity-based options      Ranking-based options
      |                             |
      +-------------+---------------+
                    |
                    v
             Build question
                    |
                    v
             Validate question
                    |
                    v
              Final MCQ
```

The module therefore acts as the **central dispatcher and assembly layer** between the dataset, difficulty model, distractor model, and final question object.

---

# 2. System Role

The project separates question generation into several responsibilities.

| Module | Main responsibility |
|---|---|
| `data_loader.py` | Acquire raw country and World Bank data |
| `data_cleaning.py` | Clean and normalize source data |
| `dataset_builder.py` | Build the master country dataset |
| `difficulty.py` | Define difficulty levels and select eligible question types |
| `distractors.py` | Construct plausible distractors and control similarity |
| `question_generator.py` | Assemble complete MCQs |
| `quiz_engine.py` | Run the game/session |
| `scoring.py` | Calculate player scores |
| UI modules | Present questions and collect answers |

The relationship is:

```mermaid
flowchart LR
    A[Master Country Dataset] --> B[difficulty.py]
    A --> C[distractors.py]
    A --> D[question_generator.py]

    B --> D
    C --> D

    D --> E[Complete Question]
    E --> F[quiz_engine.py]
    F --> G[Player]
    G --> H[scoring.py]
```

`question_generator.py` is therefore not the lowest-level data or similarity module. It is the **orchestration layer** that combines those lower-level capabilities into a valid question.

---

# 3. Imports and Dependencies

The module uses:

```python
import numpy as np
import pandas as pd
```

It imports difficulty functionality:

```python
from around_globe.difficulty import (
    QUESTION_TYPES,
    get_eligible_question_types,
    get_question_type_probabilities,
    get_target_difficulty,
)
```

and distractor functionality:

```python
from around_globe.distractors import (
    DIFFICULTY_PERCENTILES,
    DIFFICULTY_TARGETS,
    numeric_similarity,
    select_distractors,
    select_value_distractors,
    similarity_probabilities,
)
```

### Dependency structure

```text
question_generator.py
        |
        +--> difficulty.py
        |       |
        |       +--> QUESTION_TYPES
        |       +--> eligibility
        |       +--> type probabilities
        |       +--> target difficulty
        |
        +--> distractors.py
                |
                +--> country similarity
                +--> numeric similarity
                +--> value distractors
                +--> country distractors
                +--> similarity probabilities
```

This separation keeps the question-generation layer relatively focused on orchestration and question semantics.

---

# 4. Global Configuration

## 4.1 `DEFAULT_N_OPTIONS`

```python
DEFAULT_N_OPTIONS = 4
```

Every generated question contains exactly:

\[
4
\]

answer options.

Therefore:

\[
1\text{ correct answer}+3\text{ distractors}=4\text{ options}
\]

This is a central invariant of the module.

---

## 4.2 Difficulty Priors

```python
DIFFICULTY_PRIORS = {
    "easy": 0.40,
    "medium": 0.40,
    "hard": 0.20,
}
```

The probabilities sum to:

\[
0.40+0.40+0.20=1.00
\]

Thus, when the caller does not specify a difficulty, the default distribution is:

| Difficulty | Probability |
|---|---:|
| Easy | 40% |
| Medium | 40% |
| Hard | 20% |

These are sampling priors, not measurements of human performance.

---

# 5. Supported Question Types

The module supports 13 question types:

```text
1. country_to_capital
2. capital_to_country
3. country_to_continent
4. continent_to_country
5. country_to_currency
6. country_to_languages
7. flag_to_country
8. country_to_borders
9. population_ranking
10. area_ranking
11. gdp_ranking
12. gdp_per_capita_ranking
13. life_expectancy_ranking
```

These correspond to the project's complete question-template system.

---

# 6. Numeric Question Configuration

The module defines:

```python
NUMERIC_QUESTION_CONFIG = {
    "population_ranking": {
        "column": "population",
        "label": "population",
        "direction": "highest",
    },
    "area_ranking": {
        "column": "area",
        "label": "area",
        "direction": "largest",
    },
    "gdp_ranking": {
        "column": "gdp_usd",
        "label": "GDP",
        "direction": "highest",
    },
    "gdp_per_capita_ranking": {
        "column": "gdp_per_capita_usd",
        "label": "GDP per capita",
        "direction": "highest",
    },
    "life_expectancy_ranking": {
        "column": "life_expectancy",
        "label": "life expectancy",
        "direction": "highest",
    },
}
```

This configuration prevents the numeric ranking generator from having to hard-code the dataset column separately for every question type.

---

# 7. General Helper Functions

The first group of functions provides normalization, validation, country lookup, difficulty selection, and generic option construction.

---

## 7.1 `normalize_value()`

```python
def normalize_value(value):
```

### Purpose

Creates a canonical representation for comparisons.

The transformation is:

```text
value
  |
  +--> missing -> ""
  |
  +--> str(value)
  |
  +--> strip whitespace
  |
  +--> casefold
  |
  +--> collapse repeated whitespace
  |
  v
normalized value
```

The implementation uses:

```python
" ".join(
    str(value).strip().casefold().split()
)
```

### Example

```text
"  United   States "
```

becomes:

```text
"united states"
```

This prevents formatting differences from creating false duplicates.

---

# 8. `is_valid_value()`

```python
def is_valid_value(value):
```

### Purpose

Determines whether a value can be used as a question answer or candidate.

A value is invalid when:

- it is missing;
- its string representation is empty after stripping.

Otherwise it is considered usable.

Conceptually:

\[
\text{valid}(x)=
\begin{cases}
0 & x\text{ missing or blank}\\
1 & \text{otherwise}
\end{cases}
\]

This is used throughout the module to prevent invalid answer options from entering the final MCQ.

---

# 9. `split_multi_value()`

```python
def split_multi_value(value):
```

### Purpose

Converts semicolon-separated fields into a list.

For example:

```text
English;French
```

becomes:

```python
["English", "French"]
```

The function:

1. checks validity;
2. converts to string;
3. splits on `;`;
4. strips whitespace;
5. removes empty entries.

This is required for fields such as:

- `languages`;
- `currency_codes`;
- `borders`.

---

# 10. `get_country_row()`

```python
def get_country_row(df, country_name):
```

### Purpose

Retrieves the first country row matching a normalized country name.

The comparison uses:

```python
normalize_value()
```

Therefore:

```text
France
FRANCE
 france
```

are treated as the same country name for lookup.

If no match exists:

```python
ValueError(
    f"Country '{country_name}' was not found."
)
```

is raised.

This helper is particularly important when distractor functions return country names and the question generator subsequently needs the complete country record.

---

# 11. `choose_difficulty()`

```python
def choose_difficulty(rng=None):
```

### Purpose

Randomly selects a difficulty according to `DIFFICULTY_PRIORS`.

The probabilities are normalized before sampling:

```python
probabilities /= probabilities.sum()
```

Therefore the function is robust even if the configured prior values do not sum exactly to 1 because of future configuration changes.

Sampling uses:

```python
rng.choice(
    levels,
    p=probabilities,
)
```

### Mathematical model

For:

\[
D\in\{\text{easy},\text{medium},\text{hard}\}
\]

the default prior distribution is:

\[
P(D=\text{easy})=0.40
\]

\[
P(D=\text{medium})=0.40
\]

\[
P(D=\text{hard})=0.20
\]

---

# 12. `get_unique_values()`

```python
def get_unique_values(df, column):
```

### Purpose

Returns unique non-missing values from a DataFrame column while preserving a cleaned display representation.

The function:

1. checks that the column exists;
2. ignores missing values;
3. strips whitespace;
4. ignores blank strings;
5. normalizes values for duplicate detection;
6. preserves the first cleaned representation.

This is used by categorical question generators such as `country_to_continent`.

---

# 13. `sample_unique_options()`

```python
def sample_unique_options(
    correct_answer,
    candidate_answers,
    n_options=DEFAULT_N_OPTIONS,
    rng=None,
):
```

This is the generic option-construction helper.

Its job is to produce:

\[
n_{\text{options}}
\]

unique answers containing exactly one correct answer.

---

## 13.1 Candidate processing

Candidate answers are:

1. checked for validity;
2. stripped;
3. normalized;
4. deduplicated;
5. compared against the correct answer.

The correct answer is explicitly excluded from the distractor pool.

---

## 13.2 Number of distractors

For:

\[
n=4
\]

the required number of distractors is:

\[
n-1=3
\]

The function checks whether enough unique candidates exist.

If not:

```python
ValueError
```

is raised.

---

## 13.3 Sampling

The distractors are sampled without replacement:

```python
replace=False
```

so the same answer cannot appear twice.

---

## 13.4 Final validation

The function checks:

\[
|\text{unique options}|=n_{\text{options}}
\]

and:

\[
\text{count(correct)}=1
\]

If either condition fails, a `ValueError` is raised.

---

# 14. `validate_question()`

```python
def validate_question(question):
```

This function validates the common question structure.

A generated question must contain:

```text
question_id
question_type
difficulty
prompt
correct_answer
options
metadata
```

---

## 14.1 Required Fields

The function computes:

```python
missing_fields = required_fields - set(question)
```

and raises an error if any are absent.

---

## 14.2 Exactly Four Options

The module requires:

\[
|\text{options}|=4
\]

Otherwise:

```python
ValueError("A question must have exactly four options.")
```

is raised.

---

## 14.3 No Duplicate Options

Normalized option values are compared.

Therefore:

```text
France
FRANCE
```

cannot coexist as separate options.

---

## 14.4 Correct Answer Must Exist

The normalized correct answer must occur in the normalized option list.

Thus the invariant is:

\[
\text{correct answer}\in\text{options}
\]

If not, generation fails.

---

# 15. `get_answer_column()`

```python
def get_answer_column(question_type):
```

### Purpose

Retrieves the dataset answer column associated with a question type.

The current project configuration uses:

```python
"answer_column"
```

The function also supports an older:

```python
"answer"
```

configuration for backward compatibility.

This is a useful defensive compatibility layer.

---

# 16. Question Generation Architecture

The module contains three main categories of question generation:

### A. Country-name options

Used when the answer choices are country names.

Examples:

- `capital_to_country`
- `flag_to_country`
- `continent_to_country`
- `country_to_borders`

### B. Value options

Used when answer choices are categorical values.

Examples:

- `country_to_currency`
- `country_to_languages`

### C. Numeric ranking

Used when the answer choices are country names but the question is based on a numeric indicator.

Examples:

- `population_ranking`
- `area_ranking`
- `gdp_ranking`
- `gdp_per_capita_ranking`
- `life_expectancy_ranking`

---

# 17. `generate_country_name_options()`

```python
def generate_country_name_options(
    df,
    correct_country,
    difficulty,
    question_type,
    rng=None,
):
```

### Purpose

Creates four country-name options using the similarity-based distractor system.

It calls:

```python
select_distractors()
```

with:

```python
n_distractors = DEFAULT_N_OPTIONS - 1
```

Therefore:

\[
3
\]

distractors are generated.

The correct country is then added:

```python
options = result["distractors"] + [correct_name]
```

and the four options are shuffled.

---

## Metadata

The function preserves:

- target similarity;
- fixed target;
- candidate count;
- similarity scores;
- selection probabilities.

This metadata is important for:

- debugging;
- diagnostics;
- statistical analysis;
- later interpretation of generated difficulty.

---

# 18. `generate_country_to_capital()`

```python
def generate_country_to_capital(
    df,
    country,
    difficulty,
    rng=None,
):
```

### Question form

The prompt is:

```text
What is the capital of [country]?
```

### Correct answer

The target country's:

```python
capital
```

field.

### Distractor mechanism

The function first selects similar countries using:

```python
select_distractors()
```

Then it resolves those country names back into country rows with:

```python
get_country_row()
```

and extracts each country's capital.

Thus the pipeline is:

```text
Target country
      |
      v
Similar countries
      |
      v
Resolve country rows
      |
      v
Extract capitals
      |
      v
Remove correct capital
      |
      v
Sample unique options
      |
      v
Shuffle
```

The difficulty method recorded in metadata is:

```text
country_context_similarity
```

---

# 19. Why Country Context Controls Capital Difficulty

The module does not directly compare capital strings for difficulty.

Instead, it uses the similarity of the **countries associated with the candidate capitals**.

This means:

```text
France
   |
   +--> Similar country A
   |        |
   |        +--> Capital A
   |
   +--> Similar country B
            |
            +--> Capital B
```

The assumption is that capitals associated with structurally similar countries create more plausible alternatives.

This keeps the difficulty mechanism consistent with the project's country-similarity model.

---

# 20. `generate_capital_to_country()`

```python
def generate_capital_to_country(
    df,
    country,
    difficulty,
    rng=None,
):
```

### Question form

```text
Which country has [capital] as its capital?
```

The correct answer is the target country's name.

Options are generated using:

```python
generate_country_name_options()
```

with:

```python
question_type="capital_to_country"
```

This delegates similarity-based country selection to `distractors.py`.

---

# 21. `generate_country_to_continent()`

```python
def generate_country_to_continent(
    df,
    country,
    difficulty,
    rng=None,
):
```

### Question form

```text
Which continent is [country] located in?
```

The correct answer is the target country's `continent`.

The function retrieves all unique continent values and uses:

```python
sample_unique_options()
```

to construct four unique options.

### Important design point

This question type does not use the country-similarity distractor mechanism directly.

The comment in the source explicitly treats continents as a small categorical answer space rather than pretending that continent values have a meaningful continuous similarity structure.

The metadata records:

```text
categorical_continent_sampling
```

as the difficulty method.

---

# 22. `generate_country_to_currency()`

```python
def generate_country_to_currency(
    df,
    country,
    difficulty,
    rng=None,
):
```

### Question form

```text
Which currency code is associated with [country]?
```

The country may have multiple currency codes.

First:

```python
correct_values = split_multi_value(
    country["currency_codes"]
)
```

A correct answer is randomly selected from those valid values.

Then:

```python
select_value_distractors()
```

constructs three plausible incorrect currency values.

The final options are:

```text
3 distractor currencies
+
1 correct currency
```

and are shuffled.

---

# 23. Currency Difficulty

Currency distractors are selected using the similarity of countries associated with those currencies.

Conceptually:

```text
Target country
      |
      v
Similar countries
      |
      v
Their currencies
      |
      v
Candidate currency values
      |
      v
Similarity-based probability
      |
      v
Three distractors
```

This is a value-distractor problem rather than a country-name problem.

---

# 24. `generate_country_to_languages()`

```python
def generate_country_to_languages(
    df,
    country,
    difficulty,
    rng=None,
):
```

This follows the same general architecture as currency questions.

### Question

```text
Which language is listed for [country]?
```

### Process

1. Extract valid target languages.
2. Randomly choose one as the correct answer.
3. Call `select_value_distractors()`.
4. Generate three plausible incorrect language values.
5. Add the correct answer.
6. Shuffle the options.

The metadata includes:

```text
all_valid_answers
difficulty_method
target_similarity
fixed_target
similarity_scores
selection_probabilities
```

---

# 25. `generate_flag_to_country()`

```python
def generate_flag_to_country(
    df,
    country,
    difficulty,
    rng=None,
):
```

### Question form

```text
Which country does this flag represent?
```

The answer choices are country names.

The function therefore calls:

```python
generate_country_name_options()
```

with:

```python
question_type="flag_to_country"
```

The target country's:

```python
flag_url
```

is included in metadata.

This allows the UI layer to render the flag image without making the question-generation layer responsible for visual presentation.

---

# 26. `generate_country_to_borders()`

```python
def generate_country_to_borders(
    df,
    country,
    difficulty,
    rng=None,
):
```

This question type requires special logic because the correct answer must actually share a land border with the target country.

### Question

```text
Which country shares a land border with [country]?
```

---

## 26.1 Identify True Neighbours

The target's:

```python
borders
```

field contains ISO3 country codes.

The function converts them to normalized codes.

It then searches the dataset for countries whose:

```python
iso3
```

appears in the target's border set.

These are valid true-neighbour candidates.

---

## 26.2 Select Correct Neighbour

One actual neighbouring country is selected randomly:

```python
correct_index = rng.integers(
    0,
    len(valid_border_countries),
)
```

This creates the correct answer.

---

## 26.3 Construct False Options

The distractors must not actually border the target country.

The candidate filter therefore rejects countries whose ISO3 appears in the target's border set.

The module then calls:

```python
select_distractors()
```

using similarity among non-neighbours.

The border feature itself is excluded:

```python
exclude_features={"border"}
```

This prevents the feature that defines correctness from simultaneously controlling distractor similarity.

---

# 27. Why Border Similarity Is Excluded

Consider:

```text
Which country shares a land border with France?
```

If border similarity were used directly to select distractors, countries that actually border France would receive maximum border similarity.

But those countries are valid answers.

The question therefore requires:

```text
True neighbour -> correct answer
Non-neighbour -> distractors
```

and the distractor-selection similarity excludes the border feature.

This prevents the answer-defining feature from contaminating the distractor-generation mechanism.

---

# 28. `select_numeric_ranking_candidates()`

```python
def select_numeric_ranking_candidates(
    df,
    correct_country,
    numeric_column,
    difficulty,
    n_options=DEFAULT_N_OPTIONS,
    rng=None,
):
```

This is the core candidate-selection function for numeric ranking questions.

It is used for:

- population;
- area;
- GDP;
- GDP per capita;
- life expectancy.

---

# 29. Numeric Ranking Design

The final question contains four country names and asks which one has the highest/largest value.

For example:

```text
Which country has the highest GDP among the following?

1. Country A
2. Country B
3. Country C
4. Country D
```

The correct answer is determined **after** the option set has been created.

This is important because the correct option is not necessarily the original reference country.

---

# 30. Numeric Candidate Validation

The function verifies:

### Difficulty

```python
difficulty in DIFFICULTY_TARGETS
```

### Numeric column

The requested column must exist.

### Number of options

\[
n_{\text{options}}\ge2
\]

### Reference value

The target country must have a valid numeric value.

### Candidate count

At least:

\[
n_{\text{options}}-1
\]

valid alternative countries must exist.

---

# 31. Numeric Similarity

For each candidate:

```python
numeric_similarity(
    reference_value,
    candidate[numeric_column],
)
```

is calculated.

The underlying similarity model is the log-scale model implemented in `distractors.py`:

\[
S(a,b)
=
\exp\left(
-\frac{
|\log_{10}(a)-\log_{10}(b)|
}{\sigma}
\right)
\]

This measures relative numerical closeness rather than raw absolute difference.

---

# 32. Numeric Difficulty Calibration

The function uses:

```python
DIFFICULTY_PERCENTILES
```

from the distractor module.

The similarity values are converted into an array:

\[
S_1,S_2,\ldots,S_n
\]

and the target is:

\[
T_d=Q_{p_d}(S)
\]

where:

| Difficulty | Percentile |
|---|---:|
| Easy | 25th |
| Medium | 60th |
| Hard | 90th |

Thus the target is adapted to the actual candidate distribution.

---

# 33. Numeric Similarity Probabilities

The function calls:

```python
similarity_probabilities(
    similarities=similarities,
    difficulty=difficulty,
    temperature=0.20,
    target=target_similarity,
)
```

This converts candidate similarity into sampling probabilities.

The conceptual model is:

\[
P_i
\propto
\exp\left(
-\frac{(S_i-T)^2}{2\tau^2}
\right)
\]

where:

- \(S_i\) = candidate similarity;
- \(T\) = target similarity;
- \(\tau=0.20\) = temperature.

Candidates close to the target are more likely to be selected.

---

# 34. Numeric Option Selection

The number of distractors is:

\[
4-1=3
\]

They are sampled without replacement.

The reference country is then added:

```python
option_names = [
    correct_country_name
] + selected_names
```

The complete option list is shuffled.

---

# 35. Determining the Actual Correct Answer

The module retrieves the numeric values of all four option countries.

It then calculates:

```python
correct_answer = max(
    values,
    key=values.get,
)
```

Therefore the country with the largest value is the correct answer.

This is important because the selected reference country is used to shape the distractor distribution but is not necessarily the final correct answer.

---

# 36. Numeric Ranking Prompt

The configuration determines the wording.

For example:

```text
population -> highest population
area -> largest area
GDP -> highest GDP
GDP per capita -> highest GDP per capita
life expectancy -> highest life expectancy
```

The prompt is constructed dynamically from:

```python
config["label"]
```

and:

```python
config["direction"]
```

---

# 37. Numeric Question Metadata

The returned metadata contains:

```text
numeric_column
values
difficulty_method
target_similarity
fixed_target
similarity_scores
selection_probabilities
candidate_count
```

This makes the generated numeric question fully inspectable.

---

# 38. `QUESTION_GENERATORS`

The module uses a dispatcher:

```python
QUESTION_GENERATORS = {
    ...
}
```

This maps every supported question type to its generator function.

For example:

```python
"country_to_capital":
    generate_country_to_capital
```

and:

```python
"population_ranking":
    lambda ...:
        generate_numeric_ranking_question(
            ...,
            question_type="population_ranking",
        )
```

---

# 39. Why a Dispatcher Is Used

Without a dispatcher, `generate_question()` would require a large chain of:

```python
if question_type == ...
elif question_type == ...
elif question_type == ...
```

The mapping approach makes the architecture more modular:

```text
question_type
      |
      v
QUESTION_GENERATORS
      |
      v
specific generator
```

Adding a new question type therefore primarily requires:

1. implementing its generator;
2. adding it to the dispatcher;
3. adding the corresponding configuration.

---

# 40. `generate_question()`

```python
def generate_question(
    df,
    difficulty=None,
    question_type=None,
    rng=None,
    question_id=1,
):
```

This is the main public orchestration function.

Its job is to generate **one complete validated MCQ**.

---

# 41. Step 1: Random Number Generator

If no RNG is supplied:

```python
rng = np.random.default_rng()
```

The RNG is then passed through the entire generation pipeline.

This is important because it centralizes randomness and allows reproducibility when a seeded generator is supplied.

---

# 42. Step 2: Select Difficulty

If:

```python
difficulty is None
```

then:

```python
difficulty = choose_difficulty(rng)
```

is called.

Thus the default distribution is:

\[
P(E)=0.40
\]

\[
P(M)=0.40
\]

\[
P(H)=0.20
\]

If a difficulty is explicitly supplied, it is validated against:

```python
DIFFICULTY_PRIORS
```

---

# 43. Step 3: Determine Eligible Question Types

The module calls:

```python
get_eligible_question_types(df)
```

from `difficulty.py`.

This checks whether the current dataset contains sufficient valid data for each question template.

The resulting list is further restricted to types that are both:

```python
SUPPORTED_QUESTION_TYPES
```

and:

```python
QUESTION_GENERATORS
```

This is an important two-stage protection.

---

# 44. Why Eligibility Is Checked Before Generation

A question type may theoretically exist in configuration but be unusable in the current dataset.

For example:

```text
required column missing
too few unique answers
too few valid rows
```

By filtering eligibility first, the generator avoids repeatedly attempting impossible question types.

The pipeline is:

```text
All configured types
        |
        v
Dataset eligibility
        |
        v
Supported types
        |
        v
Implemented generators
        |
        v
Actually selectable types
```

---

# 45. Step 4: Select Question Type

If the caller did not specify:

```python
question_type
```

the module calculates:

```python
target_difficulty = get_target_difficulty(
    difficulty
)
```

and then:

```python
get_question_type_probabilities(
    eligible_types=eligible_types,
    target_difficulty=target_difficulty,
)
```

This connects the selected difficulty level to the baseline difficulty of each question template.

---

# 46. Question-Type Probability Model

The exact probability model is implemented in `difficulty.py`.

For each eligible question type \(i\), it considers:

- baseline difficulty \(b_i\);
- target difficulty \(t\);
- optional type weight \(w_i\);
- temperature.

The logit is:

\[
z_i=
\log(w_i)
-
\frac{|b_i-t|}{T}
\]

and softmax converts these logits to:

\[
P_i=
\frac{e^{z_i}}
{\sum_j e^{z_j}}
\]

Thus question types whose baseline difficulty is closer to the requested difficulty receive higher probability.

---

# 47. Step 5: Validate Explicit Question Type

If the caller supplies:

```python
question_type="..."
```

the module verifies that it is eligible.

If not:

```python
ValueError
```

is raised.

This prevents callers from forcing a question type that the dataset cannot support.

---

# 48. Step 6: Resolve Answer Column

The module calls:

```python
get_answer_column(question_type)
```

The resulting column must exist in the DataFrame.

Otherwise generation fails with an informative `ValueError`.

---

# 49. Step 7: Build Valid Target-Country Pool

The generator requires:

```python
country_name
```

and the selected answer column to be valid.

The mask is conceptually:

\[
\text{valid country}
=
\text{country name exists}
\land
\text{answer exists}
\land
\text{answer not blank}
\]

Only countries satisfying this condition are eligible as target countries.

---

# 50. Step 8: Randomize Target-Country Order

The valid country indices are shuffled:

```python
country_indices = rng.permutation(
    valid_countries.index.to_numpy()
)
```

This prevents systematic preference for the first countries in the DataFrame.

---

# 51. Step 9: Retry Across Countries

For each candidate target country, the module calls:

```python
QUESTION_GENERATORS[question_type](...)
```

A particular country may fail because of:

- insufficient distractors;
- duplicate answers;
- missing secondary data;
- invalid numerical values;
- insufficient valid neighbours;
- other validation errors.

The generator catches:

```python
ValueError
KeyError
TypeError
```

and tries another valid country.

This is a robust fallback mechanism.

---

# 52. Step 10: Assemble the Common Question Structure

After a specific generator succeeds, the module constructs:

```python
question = {
    "question_id": question_id,
    "question_type": question_type,
    "difficulty": difficulty,
    "prompt": generated["prompt"],
    "correct_answer": generated["correct_answer"],
    "options": generated["options"],
    "target_country": ...,
    "metadata": generated.get("metadata", {}),
}
```

This creates a standardized interface for the rest of the application.

---

# 53. Common Question Schema

A generated question therefore has the structure:

```text
Question
├── question_id
├── question_type
├── difficulty
├── prompt
├── correct_answer
├── options
├── target_country
└── metadata
```

This standardization is important because the UI and quiz engine do not need to know how each question type was internally generated.

---

# 54. Step 11: Final Validation

The complete question is passed to:

```python
validate_question(question)
```

Only a question satisfying all structural invariants is returned.

If every possible target country fails, the function raises:

```python
ValueError(
    f"Could not generate a valid "
    f"{question_type} question. "
    f"Last error: {last_error}"
)
```

This makes failures explicit rather than silently returning malformed questions.

---

# 55. Complete `generate_question()` Flow

```mermaid
flowchart TD
    A[Input DataFrame] --> B{Difficulty supplied?}
    B -->|No| C[choose_difficulty]
    B -->|Yes| D[Validate difficulty]

    C --> D
    D --> E[get_eligible_question_types]

    E --> F[Filter supported + implemented types]

    F --> G{Question type supplied?}

    G -->|No| H[get_target_difficulty]
    H --> I[get_question_type_probabilities]
    I --> J[Sample question type]

    G -->|Yes| K[Validate requested type]

    J --> L[get_answer_column]
    K --> L

    L --> M[Build valid target-country pool]
    M --> N[Randomize country order]

    N --> O[Try target country]
    O --> P[QUESTION_GENERATORS]
    P --> Q[Build question]

    Q --> R[validate_question]
    R --> S[Return complete MCQ]

    P -->|Generation error| T[Try another country]
    T --> O

    O -->|All countries fail| U[Raise ValueError]
```

---

# 56. `generate_questions()`

```python
def generate_questions(
    df,
    n_questions=10,
    difficulty=None,
    rng=None,
):
```

This is the batch-generation wrapper.

It generates:

\[
n
\]

questions by repeatedly calling:

```python
generate_question()
```

---

# 57. Batch Generation

The function validates:

\[
n_{\text{questions}}\ge1
\]

Then:

```python
for question_number in range(
    1,
    n_questions + 1,
):
```

generates each question.

The question IDs therefore start at:

\[
1
\]

and increase sequentially.

---

# 58. Batch Generation Architecture

```mermaid
flowchart TD
    A[generate_questions] --> B[Validate n_questions]
    B --> C[Create RNG if needed]
    C --> D[Initialize questions list]

    D --> E{More questions?}
    E -->|Yes| F[generate_question]
    F --> G[Append question]
    G --> E

    E -->|No| H[Return list]
```

---

# 59. Question-Type Generation Matrix

| Question type | Answer space | Difficulty mechanism |
|---|---|---|
| `country_to_capital` | Capital names | Country-context similarity |
| `capital_to_country` | Country names | Country similarity |
| `country_to_continent` | Continents | Categorical sampling |
| `continent_to_country` | Country names | Country similarity, continent excluded |
| `country_to_currency` | Currency codes | Value distractor similarity |
| `country_to_languages` | Language values | Value distractor similarity |
| `flag_to_country` | Country names | Country similarity |
| `country_to_borders` | Country names | Similarity among non-neighbours |
| `population_ranking` | Country names | Numeric similarity |
| `area_ranking` | Country names | Numeric similarity |
| `gdp_ranking` | Country names | Numeric similarity |
| `gdp_per_capita_ranking` | Country names | Numeric similarity |
| `life_expectancy_ranking` | Country names | Numeric similarity |

This table is one of the most important ways to understand the architecture.

---

# 60. Two Main Difficulty Families

The project uses two fundamentally different difficulty mechanisms.

## Similarity-based question types

These use distractor similarity.

Examples:

- `country_to_capital`
- `capital_to_country`
- `continent_to_country`
- `country_to_currency`
- `country_to_languages`
- `flag_to_country`
- `country_to_borders`

The core relationship is:

\[
\text{higher distractor similarity}
\rightarrow
\text{more plausible alternatives}
\rightarrow
\text{greater intended difficulty}
\]

## Ranking-based question types

These use numeric similarity.

Examples:

- population;
- area;
- GDP;
- GDP per capita;
- life expectancy.

The relationship is:

\[
\text{closer numeric values}
\rightarrow
\text{harder ranking discrimination}
\]

---

# 61. Important Statistical Distinction

The `difficulty` field represents the **requested algorithmic difficulty level**.

It does not by itself prove that:

- humans find the question harder;
- players have lower accuracy;
- response times increase;
- perceived difficulty increases.

The statistical validation notebook separately evaluates whether generated questions exhibit the intended similarity ordering.

The current experimental design contains:

\[
13\times3\times200=7800
\]

questions.

For similarity-based types, the three distractor similarities are aggregated to the question level before inferential testing because the three distractors belonging to one question are not independent observations.

---

# 62. Relationship to Statistical Validation

The question generator produces the experimental observations.

The downstream validation process evaluates them.

```mermaid
flowchart LR
    A[question_generator.py] --> B[Generated MCQs]
    B --> C[Observed Similarity]
    C --> D[Question-Level Aggregation]
    D --> E[Descriptive Statistics]
    E --> F[Variance Tests]
    F --> G[ANOVA / Welch / Kruskal-Wallis]
    G --> H[Post-hoc Tests]
    H --> I[Effect Sizes]
    I --> J[Difficulty Validation]
```

The generator therefore supplies the mechanism; the statistical notebook supplies the evidence.

---

# 63. Question-Level Observation Unit

A generated MCQ contains:

```text
1 correct answer
3 distractors
```

For similarity-based questions, each distractor may have an associated similarity score.

Therefore one question may produce:

\[
S_{q1},S_{q2},S_{q3}
\]

The primary question-level similarity can be:

\[
\bar S_q
=
\frac{S_{q1}+S_{q2}+S_{q3}}{3}
\]

The question remains the unit of observation.

This prevents treating three distractors from one question as three independent experimental observations.

---

# 64. Metadata as an Audit Trail

The generator intentionally stores algorithmic metadata.

Depending on question type, this can include:

```text
target_similarity
fixed_target
candidate_count
similarity_scores
selection_probabilities
difficulty_method
numeric_column
values
all_valid_answers
flag_url
border_count
excluded_features
```

This allows the generated question to be traced back to the algorithmic decisions that produced it.

---

# 65. Reproducibility

All stochastic operations are based on:

```python
np.random.Generator
```

and the same RNG is passed through the generation pipeline.

For reproducible experiments:

```python
rng = np.random.default_rng(seed)
```

can be supplied.

This is especially important for:

- statistical dataset generation;
- debugging;
- unit tests;
- sensitivity analyses;
- reproducible demonstrations.

---

# 66. Randomness Is Deliberately Distributed

Randomness occurs at multiple levels:

```text
Difficulty selection
       |
       v
Question-type selection
       |
       v
Target-country selection
       |
       v
Correct value selection
       |
       v
Distractor sampling
       |
       v
Option shuffling
```

The shared RNG ensures these operations form one controlled random sequence.

---

# 67. Option Position Randomization

After options are assembled, the module uses:

```python
rng.shuffle(options)
```

This means the correct answer is not systematically placed at:

```text
A
B
C
D
```

This is important for reducing answer-position bias.

---

# 68. Correct-Answer Semantics by Question Type

The meaning of `correct_answer` differs by template.

| Type | Correct answer |
|---|---|
| `country_to_capital` | Target country's capital |
| `capital_to_country` | Target country |
| `country_to_continent` | Target country's continent |
| `continent_to_country` | Target country |
| `country_to_currency` | One valid target currency |
| `country_to_languages` | One valid target language |
| `flag_to_country` | Target country |
| `country_to_borders` | One true neighbouring country |
| Numeric ranking | Highest/largest-value country among options |

This distinction is important when interpreting metadata and downstream scoring.

---

# 69. Special Case: `continent_to_country`

This question type has an important logical constraint.

Question:

```text
Which country is located in Europe?
```

If the distractors were also European countries, there would be multiple correct answers.

Therefore the candidate filter requires:

\[
\text{candidate continent}
\ne
\text{target continent}
\]

At the same time, continent similarity is excluded from the difficulty calculation because the continent is explicitly given in the question.

This is an example of **semantic validity taking priority over generic similarity optimization**.

---

# 70. Special Case: `country_to_borders`

This question type has two separate selection problems:

### Correct answer

Must be:

\[
\text{actual neighbour}
\]

### Distractors

Must be:

\[
\text{non-neighbours}
\]

Therefore the generator first constructs the correct answer from actual border relationships and then constructs distractors from countries that do not share a border.

This prevents multiple correct answers.

---

# 71. Special Case: Numeric Ranking

Numeric ranking questions use a two-stage semantic process:

```text
Stage 1
Reference country
      |
      v
Similarity-controlled candidate selection

Stage 2
Selected countries
      |
      v
Compare actual numeric values
      |
      v
Largest/highest value = correct answer
```

This is different from simply asking the distractor module for a correct answer.

---

# 72. Why the Reference Country Is Not Always the Correct Answer

For ranking questions, the reference country determines the similarity distribution.

But the final correct answer is:

\[
\arg\max_i x_i
\]

where \(x_i\) is the numeric value of option \(i\).

Therefore:

```text
reference country
```

and:

```text
correct answer
```

are conceptually different roles.

This is an important architectural distinction.

---

# 73. Error Handling

The generator uses explicit errors rather than silently producing malformed questions.

Common failure conditions include:

- invalid difficulty;
- unsupported question type;
- no eligible question types;
- missing answer column;
- no valid target countries;
- missing country data;
- insufficient distractors;
- duplicate options;
- missing correct answer;
- invalid numeric values;
- no valid neighbours;
- insufficient non-neighbour candidates;
- all candidate target countries failing.

The retry mechanism makes the system resilient to country-level data problems while preserving a strict final validation requirement.

---

# 74. Defensive Validation Philosophy

The module validates at multiple levels.

### Level 1: Dataset eligibility

```text
Can this question type be generated?
```

### Level 2: Candidate validation

```text
Can this target country support the question?
```

### Level 3: Option validation

```text
Are the options unique?
```

### Level 4: Semantic validation

```text
Is the correct answer actually correct?
```

### Level 5: Structural validation

```text
Does the final question contain all required fields?
```

This layered approach is preferable to relying on a single validation step at the end.

---

# 75. Complexity

Let:

- \(N\) = number of countries;
- \(F\) = number of similarity features;
- \(K\) = number of options.

For country similarity:

\[
O(NF)
\]

Since the number of features is fixed at a small value, this is effectively:

\[
O(N)
\]

per candidate-pool construction.

For numeric ranking:

\[
O(N)
\]

candidate similarity calculations are required.

For batch generation of \(Q\) questions, the approximate cost is:

\[
O(QN)
\]

for the main candidate-scanning component, ignoring small constant factors and retries.

The actual runtime can be higher when the generator needs to retry several target countries.

---

# 76. Memory Complexity

The generator primarily maintains:

- the country DataFrame;
- temporary candidate subsets;
- dictionaries of similarities;
- probability dictionaries;
- one generated question;
- the final question list for batch generation.

For `generate_questions()`, the returned list contains:

\[
O(Q)
\]

question objects, while the DataFrame remains the main memory consumer.

---

# 77. Design Principles

## 77.1 Separation of concerns

Similarity algorithms live in `distractors.py`.

Difficulty selection lives in `difficulty.py`.

Question assembly lives here.

---

## 77.2 Centralized dispatch

`QUESTION_GENERATORS` provides one controlled mapping between templates and implementations.

---

## 77.3 Strict MCQ invariants

Every question must have:

\[
4
\]

unique options and exactly one correct answer.

---

## 77.4 Semantic correctness

Distractors are constrained so that the question does not accidentally contain multiple correct answers.

---

## 77.5 Reproducible randomness

A shared NumPy generator controls stochastic operations.

---

## 77.6 Diagnostic transparency

Metadata preserves the information needed to inspect how a question was generated.

---

# 78. End-to-End Example

A typical call:

```python
rng = np.random.default_rng(42)

question = generate_question(
    df=countries_df,
    difficulty="hard",
    rng=rng,
    question_id=1,
)
```

Conceptually produces:

```text
1. Validate difficulty
2. Determine eligible question types
3. Calculate question-type probabilities
4. Select a question type
5. Determine valid target countries
6. Randomly select a target country
7. Invoke the corresponding generator
8. Generate distractors/options
9. Assemble metadata
10. Validate the complete question
11. Return the question
```

A returned object resembles:

```python
{
    "question_id": 1,
    "question_type": "capital_to_country",
    "difficulty": "hard",
    "prompt": "...",
    "correct_answer": "...",
    "options": [
        "...",
        "...",
        "...",
        "...",
    ],
    "target_country": "...",
    "metadata": {
        ...
    },
}
```

---

# 79. Complete System Flowchart

```mermaid
flowchart TD
    A[Clean Country Dataset] --> B[generate_question]

    B --> C{Difficulty supplied?}
    C -->|No| D[choose_difficulty]
    C -->|Yes| E[Validate difficulty]
    D --> E

    E --> F[get_eligible_question_types]
    F --> G[Filter supported and implemented types]

    G --> H{Question type supplied?}

    H -->|No| I[get_target_difficulty]
    I --> J[get_question_type_probabilities]
    J --> K[Sample Question Type]

    H -->|Yes| L[Validate Question Type]

    K --> M[get_answer_column]
    L --> M

    M --> N[Find valid target countries]
    N --> O[Random permutation of candidates]

    O --> P[Select target country]
    P --> Q[QUESTION_GENERATORS]

    Q --> R{Generator type}

    R -->|Country answer| S[Country-name distractors]
    R -->|Value answer| T[Value distractors]
    R -->|Numeric ranking| U[Numeric candidates]

    S --> V[Build options]
    T --> V
    U --> V

    V --> W[Assemble common question object]
    W --> X[validate_question]

    X -->|Valid| Y[Return MCQ]
    X -->|Invalid| Z[Try another target country]

    Z --> P
```

---

# 80. Relationship with `difficulty.py`

`question_generator.py` depends on `difficulty.py` for:

- `QUESTION_TYPES`;
- dataset eligibility;
- target difficulty;
- question-type probabilities.

The flow is:

```text
Requested difficulty
        |
        v
get_target_difficulty()
        |
        v
Question-type baseline difficulty
        |
        v
get_question_type_probabilities()
        |
        v
Selected question type
```

Thus `difficulty.py` determines **which template is appropriate for the requested difficulty**.

---

# 81. Relationship with `distractors.py`

`question_generator.py` depends on `distractors.py` for:

- country distractor selection;
- value distractor selection;
- numeric similarity;
- similarity-based probabilities;
- difficulty targets;
- difficulty percentiles.

The flow is:

```text
Target country
      |
      v
distractors.py
      |
      +--> similarity
      +--> calibration
      +--> probability
      +--> sampling
      |
      v
Candidate options
      |
      v
question_generator.py
      |
      v
Complete MCQ
```

---

# 82. Relationship with the Quiz Engine

The question generator produces questions; it does not run the quiz.

The downstream relationship is:

```mermaid
flowchart LR
    A[question_generator.py] --> B[Question Dictionary]
    B --> C[quiz_engine.py]
    C --> D[Display Question]
    D --> E[Player Selects Answer]
    E --> F[scoring.py]
    F --> G[Score]
```

The question generator therefore has no responsibility for:

- timers;
- answer submission;
- score calculation;
- leaderboard updates;
- Streamlit rendering.

---

# 83. Relationship with the UI

The UI receives a standardized question object.

It can use:

```python
question["prompt"]
question["options"]
question["correct_answer"]
question["metadata"]
```

without knowing how the options were generated.

For a flag question, for example, the UI can read:

```python
question["metadata"]["flag_url"]
```

and render the flag.

This keeps visual rendering separate from question-generation logic.

---

# 84. Testing Strategy

The question generator should be tested at several levels.

## Helper tests

Test:

- normalization;
- validity checks;
- multi-value splitting;
- country lookup;
- unique value extraction.

## Option tests

Test:

- exactly four options;
- no duplicates;
- exactly one correct answer;
- correct answer included;
- insufficient candidates raise errors.

## Generator tests

Test each of the 13 question types.

## Semantic tests

Verify:

### Border question

Correct answer is an actual neighbour.

### Continent question

Correct answer is in the stated continent and distractors are from different continents.

### Numeric ranking

Correct answer has the maximum numeric value among the four displayed options.

### Capital question

Correct answer is the actual capital of the target country.

### Currency/language

Correct answer belongs to the target country's valid values.

---

# 85. Reproducibility Tests

With:

```python
rng1 = np.random.default_rng(123)
rng2 = np.random.default_rng(123)
```

and identical inputs, repeated generation should follow the same random sequence.

This is useful for regression tests and statistical experiments.

However, reproducibility applies to the algorithm under the same:

- dataset;
- code;
- configuration;
- RNG seed.

Changes to any of these may legitimately change the generated question.

---

# 86. Statistical Dataset Generation

The project uses the generator to create a balanced experimental dataset.

The design is:

\[
13
\times
3
\times
200
=
7800
\]

questions.

That means:

| Dimension | Levels |
|---|---:|
| Question types | 13 |
| Difficulty levels | 3 |
| Replications per cell | 200 |
| Total | 7,800 |

The question generator is therefore not merely a game component; it is also the data-generating mechanism for the project's statistical validation experiment.

---

# 87. Experimental Implications

Because question generation is stochastic, the statistical dataset must be treated as generated experimental data rather than as a deterministic lookup table.

The generator intentionally introduces:

- random difficulty selection when unspecified;
- random question-type selection;
- random target-country selection;
- random distractor selection;
- random correct-value selection for multi-value fields;
- random option ordering.

This creates variation across generated questions while preserving the intended structural constraints.

---

# 88. Important Limitation

The generator controls **algorithmic construction**.

It does not establish human difficulty.

For example, a hard question is constructed to contain highly similar alternatives according to the defined similarity model.

That does not automatically imply:

\[
\text{human accuracy}_{hard}
<
\text{human accuracy}_{easy}
\]

That empirical question belongs to the human-performance analysis.

---

# 89. Why Metadata Is Important for Research

Suppose a generated question has unexpectedly low observed similarity.

Without metadata, debugging requires reconstructing the generation process.

With metadata, the system can inspect:

```text
target_similarity
fixed_target
similarity_scores
selection_probabilities
candidate_count
```

This makes the question generator auditable.

It also supports later sensitivity analysis.

---

# 90. Summary of All Functions

| Function | Responsibility |
|---|---|
| `normalize_value` | Canonicalize values |
| `is_valid_value` | Validate usable values |
| `split_multi_value` | Split semicolon-separated fields |
| `get_country_row` | Find a country record |
| `choose_difficulty` | Sample difficulty from priors |
| `get_unique_values` | Get unique valid column values |
| `sample_unique_options` | Build unique four-option MCQs |
| `validate_question` | Validate common question structure |
| `get_answer_column` | Resolve template answer column |
| `generate_country_name_options` | Generate country-name options |
| `generate_country_to_capital` | Capital identification |
| `generate_capital_to_country` | Capital-to-country identification |
| `generate_country_to_continent` | Country-to-continent question |
| `generate_country_to_currency` | Currency question |
| `generate_country_to_languages` | Language question |
| `generate_flag_to_country` | Flag identification |
| `generate_country_to_borders` | Border question |
| `select_numeric_ranking_candidates` | Numeric candidate selection |
| `generate_continent_to_country` | Continent-to-country question |
| `generate_numeric_ranking_question` | Complete ranking question |
| `generate_question` | Generate one complete MCQ |
| `generate_questions` | Generate multiple MCQs |

---

# 91. Algorithmic Summary

The complete architecture can be summarized mathematically as:

### Difficulty selection

\[
D\sim P(D)
\]

with:

\[
P(E)=0.40,\quad
P(M)=0.40,\quad
P(H)=0.20
\]

### Question-type selection

\[
P(Q_i)
=
\operatorname{softmax}
\left(
\log w_i
-
\frac{|b_i-t_D|}{T}
\right)
\]

### Country similarity

\[
S(A,B)
=
\frac{
\sum_f w_fs_f
}{
\sum_f w_f
}
\]

over available, non-excluded features.

### Difficulty calibration

\[
T_D=Q_{p_D}(S)
\]

### Distractor probability

\[
P_i
=
\frac{
\exp\left(
-\frac{(S_i-T_D)^2}{2\tau^2}
\right)
}{
\sum_j
\exp\left(
-\frac{(S_j-T_D)^2}{2\tau^2}
\right)
}
\]

### Sampling

\[
\text{distractors}
\sim
\operatorname{SampleWithoutReplacement}(P_i)
\]

### Final MCQ validation

\[
|\text{options}|=4
\]

\[
|\text{unique options}|=4
\]

\[
\operatorname{count}(\text{correct answer})=1
\]

---

# 92. Key Architectural Takeaways

The most important things to understand about `question_generator.py` are:

1. **It is the orchestration layer.**
   - It connects difficulty selection, distractor selection, and question semantics.

2. **It supports 13 question templates.**
   - Each template has a specialized generation function.

3. **It uses two major difficulty families.**
   - Similarity-based and numeric-ranking-based.

4. **It enforces four-option MCQs.**
   - One correct answer plus three distractors.

5. **It uses semantic candidate filters.**
   - Especially important for borders and continent questions.

6. **It separates target-country selection from final answer determination.**
   - This is especially important for ranking questions.

7. **It uses a central dispatcher.**
   - `QUESTION_GENERATORS` keeps the architecture modular.

8. **It retries failed target countries.**
   - This makes generation robust to country-level data limitations.

9. **It preserves detailed metadata.**
   - This makes the generated questions auditable and statistically analyzable.

10. **It validates every final question.**
    - Invalid questions are never silently returned.

11. **It is reproducible when supplied with a seeded RNG.**

12. **It provides the actual data-generating mechanism behind the project's 7,800-question statistical experiment.**

In short:

\[
\boxed{
\text{Dataset}
\rightarrow
\text{Difficulty}
\rightarrow
\text{Question Type}
\rightarrow
\text{Target Country}
\rightarrow
\text{Options}
\rightarrow
\text{Validation}
\rightarrow
\text{Complete MCQ}
}
\]

That pipeline is the central role of `question_generator.py` in the Around the Globe Quiz architecture.
