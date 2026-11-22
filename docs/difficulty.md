# Difficulty Modelling and Probabilistic Question Selection

## 1. Overview

`difficulty.py` is the configuration and probability layer of the **Around the Globe Quiz** question-generation system.

Its responsibility is to answer four main questions:

1. **Which question templates are supported?**
2. **Which templates are actually usable with the current dataset?**
3. **Which target difficulty should be selected for the next question?**
4. **Which question template should be selected for that target difficulty?**

The module therefore does **not** generate the final question text or distractor options itself. Instead, it supplies the question-generation system with a controlled probabilistic decision process.

The module's own description summarizes its role as defining supported templates, checking template eligibility, selecting target difficulty with softmax, and selecting a question template according to baseline difficulty.

---

## 2. Role in the Overall System

The difficulty module sits between the dataset and the question-generation process.

At a high level:

```text
                 countries_master.csv
                         |
                         v
                +-------------------+
                |   difficulty.py   |
                +-------------------+
                    |           |
          eligibility           |
                    |           |
                    v           v
          usable templates   target difficulty
                    \           /
                     \         /
                      v       v
                 question-type
                   selection
                      |
                      v
             question_generator.py
                      |
                      v
              distractor generation
                      |
                      v
                  Quiz question
```

The important design decision is that **difficulty is treated as a probabilistic selection problem**, rather than a fixed deterministic rule.

The system first chooses a difficulty level and then chooses a question type whose baseline difficulty is close to the requested target.

---

# 3. What This Module Controls

The module controls three distinct layers:

### Layer 1 — Question-template configuration

Each supported question type has metadata describing:

- prompt column
- answer column
- required dataset columns
- baseline difficulty
- minimum number of unique answers
- minimum number of valid rows
- whether the answer is multi-valued
- output format

### Layer 2 — Difficulty-level configuration

The three user-facing difficulty levels are mapped to numeric targets:

| Difficulty | Numeric target |
|---|---:|
| Easy | 0.25 |
| Medium | 0.50 |
| Hard | 0.85 |

### Layer 3 — Probability-based selection

The module uses:

- **softmax** for converting scores/logits into probabilities
- **temperature** to control concentration
- a NumPy random generator for sampling
- baseline-difficulty distance to prefer suitable question types
- optional type weights for additional control

---

# 4. Supported Question Types

`QUESTION_TYPES` defines 13 supported templates.

| Question type | Prompt | Answer | Base difficulty | Multi-value |
|---|---|---|---:|---|
| `country_to_capital` | `country_name` | `capital` | 0.25 | No |
| `capital_to_country` | `capital` | `country_name` | 0.30 | No |
| `country_to_continent` | `country_name` | `continent` | 0.20 | No |
| `continent_to_country` | `continent` | `country_name` | 0.50 | No |
| `country_to_currency` | `country_name` | `currency_codes` | 0.45 | Yes |
| `country_to_languages` | `country_name` | `languages` | 0.50 | Yes |
| `flag_to_country` | `flag_url` | `country_name` | 0.30 | No |
| `country_to_borders` | `country_name` | `borders` | 0.55 | Yes |
| `population_ranking` | `country_name` | `population` | 0.65 | No |
| `area_ranking` | `country_name` | `area` | 0.65 | No |
| `gdp_ranking` | `country_name` | `gdp_usd` | 0.70 | No |
| `gdp_per_capita_ranking` | `country_name` | `gdp_per_capita_usd` | 0.75 | No |
| `life_expectancy_ranking` | `country_name` | `life_expectancy` | 0.65 | No |

These values are **baseline difficulty values**, not measured human difficulty scores.

They provide the probabilistic selector with a numerical representation of how difficult each question family is expected to be.

---

# 5. Question-Type Configuration Structure

Each entry in `QUESTION_TYPES` follows the same conceptual structure:

```python
{
    "prompt_column": "...",
    "answer_column": "...",
    "required_columns": (...),
    "base_difficulty": 0.xx,
    "min_unique_answers": 4,
    "min_valid_rows": 4,
    "format": "multiple_choice",
}
```

Some question types additionally contain:

```python
"multi_value": True
```

This is used for fields such as:

- currencies
- languages
- borders

because one row can contain multiple semicolon-separated values.

For example:

```text
Arabic;French
```

is treated as two possible answer values during eligibility checking.

---

# 6. Baseline Difficulty

Each question type has a baseline difficulty between 0 and 1.

Examples:

```text
country_to_continent       0.20
country_to_capital         0.25
capital_to_country         0.30
country_to_currency        0.45
country_to_languages       0.50
country_to_borders         0.55
population_ranking         0.65
area_ranking               0.65
gdp_ranking                0.70
gdp_per_capita_ranking     0.75
```

The numerical value is used by the selection algorithm.

A lower value represents a question family expected to be easier, while a higher value represents a question family expected to be harder.

For example:

```text
Easy target = 0.25
```

will preferentially select question types whose baseline difficulty is close to `0.25`.

Likewise:

```text
Hard target = 0.85
```

will preferentially select question types closer to `0.85`.

This is a **selection prior**, not a claim that every generated question from a particular template has exactly that difficulty.

---

# 7. Difficulty Levels

The module defines:

```python
DIFFICULTY_LEVELS = {
    "easy": 0.25,
    "medium": 0.50,
    "hard": 0.85,
}
```

Therefore:

\[
d_{\text{easy}} = 0.25
\]

\[
d_{\text{medium}} = 0.50
\]

\[
d_{\text{hard}} = 0.85
\]

The function `get_target_difficulty()` converts the categorical label into this numerical value.

This conversion allows the rest of the probability system to operate mathematically on a continuous scale.

---

# 8. Default Difficulty Priors

The module defines:

```python
DEFAULT_DIFFICULTY_PRIORS = {
    "easy": 0.40,
    "medium": 0.40,
    "hard": 0.20,
}
```

Thus the default intended distribution is:

| Level | Prior |
|---|---:|
| Easy | 40% |
| Medium | 40% |
| Hard | 20% |

These are priors for **difficulty-level selection**.

They are not the same thing as the question-type baseline difficulties.

The distinction is important:

```text
Difficulty prior
    ↓
"What difficulty should the next question have?"

Question-type baseline difficulty
    ↓
"Which template is suitable for that target?"
```

---

# 9. Function Inventory

`difficulty.py` contains the following functions:

| Function | Purpose |
|---|---|
| `softmax()` | Converts logits into probabilities |
| `get_difficulty_probabilities()` | Converts difficulty priors into probabilities |
| `select_difficulty()` | Samples an Easy/Medium/Hard level |
| `get_eligible_question_types()` | Determines usable question templates |
| `get_question_type_probabilities()` | Calculates probabilities for eligible templates |
| `select_question_type()` | Samples one question template |
| `get_target_difficulty()` | Converts a difficulty label to a numeric target |

---

# 10. `softmax()`

## Signature

```python
def softmax(
    logits: list[float],
    temperature: float = 1.0,
) -> np.ndarray:
```

## Purpose

`softmax()` converts arbitrary numerical scores into a probability distribution.

The mathematical definition is:

\[
P_i =
\frac{e^{z_i/T}}
{\sum_j e^{z_j/T}}
\]

where:

- \(z_i\) is the logit for option \(i\)
- \(T\) is the temperature
- \(P_i\) is the resulting probability

The probabilities satisfy:

\[
0 < P_i < 1
\]

and:

\[
\sum_i P_i = 1
\]

---

## Temperature

Temperature controls how strongly the largest logit dominates.

### Lower temperature

A lower temperature makes the distribution more concentrated.

For example:

```text
T → small
```

means the highest-scoring option receives much more probability.

### Higher temperature

A higher temperature produces a more even distribution.

```text
T → large
```

makes the probability differences smaller.

Therefore:

```text
Low T  → exploitation / strong preference
High T → exploration / more randomness
```

---

# 11. Numerical Stability in Softmax

The implementation performs:

```python
scaled_values -= np.max(scaled_values)
```

before calculating exponentials.

Instead of directly calculating:

\[
e^{z_i/T}
\]

it calculates:

\[
e^{z_i/T-\max(z/T)}
\]

This does **not change the resulting probability distribution**, because the same constant is subtracted from every logit.

However, it prevents unnecessarily large exponentials and therefore reduces numerical overflow risk.

This is a standard numerical-stability technique for softmax.

---

# 12. Softmax Validation

`softmax()` explicitly validates:

### Temperature

```python
if temperature <= 0:
```

raises:

```text
ValueError:
Temperature must be positive.
```

Temperature must therefore satisfy:

\[
T > 0
\]

### Empty logits

An empty list is rejected.

```text
Logits cannot be empty.
```

### Non-finite values

NaN and infinite logits are rejected.

```text
Logits must contain finite values.
```

These checks prevent invalid probability distributions from propagating into question selection.

---

# 13. `get_difficulty_probabilities()`

## Signature

```python
def get_difficulty_probabilities(
    priors: dict[str, float] | None = None,
    temperature: float = 1.0,
) -> dict[str, float]:
```

## Purpose

This function converts the difficulty priors into an actual probability distribution.

If no custom priors are supplied:

```python
DEFAULT_DIFFICULTY_PRIORS
```

are used.

---

## Mathematical transformation

The function first converts each prior \(p_i\) into a logit:

\[
z_i = \log(p_i)
\]

Then softmax is applied:

\[
P_i =
\frac{e^{\log(p_i)/T}}
{\sum_j e^{\log(p_j)/T}}
\]

At:

\[
T=1
\]

this simplifies to:

\[
P_i =
\frac{p_i}{\sum_j p_j}
\]

Therefore, if the priors already sum to 1, the resulting probabilities are exactly the priors.

---

## Why use softmax if the priors already form probabilities?

Using the same softmax mechanism provides a unified probability-selection framework and allows temperature to modify how strongly the prior distribution is followed.

For \(T \neq 1\), the distribution can become more concentrated or more uniform.

---

# 14. `select_difficulty()`

## Signature

```python
def select_difficulty(
    rng: np.random.Generator,
    priors: dict[str, float] | None = None,
    temperature: float = 1.0,
) -> str:
```

## Purpose

This function performs the actual random selection.

The process is:

```text
priors
   |
   v
get_difficulty_probabilities()
   |
   v
probability distribution
   |
   v
numpy Generator.choice()
   |
   v
"easy" / "medium" / "hard"
```

The supplied `rng` is used instead of an implicit global random state.

This is important for reproducibility.

---

# 15. Reproducibility

The function accepts:

```python
rng: np.random.Generator
```

rather than creating a new generator internally.

This allows the caller to control the random seed.

Conceptually:

```python
rng = np.random.default_rng(seed)
```

followed by:

```python
select_difficulty(rng)
```

makes the stochastic selection reproducible when the same generator state is reproduced.

This is particularly important for:

- debugging
- experiments
- statistical dataset generation
- testing
- reproducibility of research results

---

# 16. `get_eligible_question_types()`

## Signature

```python
def get_eligible_question_types(
    df: pd.DataFrame,
) -> list[str]:
```

## Purpose

This function prevents unsuitable question templates from entering the probability-selection stage.

A template is considered eligible only when enough usable data exists for it.

The function checks:

1. Required columns exist.
2. Required values are not missing.
3. Enough valid rows exist.
4. Enough unique answer values exist.
5. Enough distinct prompt values exist.

---

# 17. Eligibility Pipeline

The function follows this logic:

```text
                 DataFrame
                     |
                     v
        Is every required column present?
                /             \
              No               Yes
              |                 |
          Reject type           v
                    Remove rows with missing values
                              |
                              v
                   Enough valid rows?
                       /          \
                     No            Yes
                     |              |
                 Reject type        v
                         Determine answer type
                           /      |       \
                          /       |        \
                  multi-value   numeric   categorical
                       |          |          |
                       v          v          v
                 count unique answer values
                              |
                              v
                    Enough unique answers?
                         /          \
                       No            Yes
                       |              |
                   Reject type        v
                           Check prompt diversity
                              |
                              v
                      At least 2 prompts?
                         /          \
                       No            Yes
                       |              |
                   Reject type      Eligible
```

---

# 18. Required-Column Validation

Each template specifies:

```python
"required_columns": (...)
```

For example:

```python
"country_to_capital": {
    "required_columns": (
        "country_name",
        "capital",
    ),
}
```

The function verifies that every required column exists.

If any required column is missing, the question type is skipped.

This prevents downstream generation failures caused by incompatible datasets.

---

# 19. Missing-Data Filtering

The function creates:

```python
valid_data = df[
    list(required_columns)
].dropna()
```

Therefore, rows with missing values in any required field are excluded from the eligibility calculation.

The default minimum number of valid rows is:

\[
n_{\min}=4
\]

This is necessary because an MCQ requires enough distinct candidate values to construct four answer options.

---

# 20. Multi-Value Answers

Three question types are configured as multi-value:

- `country_to_currency`
- `country_to_languages`
- `country_to_borders`

Their values can contain multiple entries separated by:

```text
;
```

For example:

```text
Arabic;French
```

is split into:

```text
Arabic
French
```

The function then:

1. strips whitespace
2. applies `casefold()`
3. removes empty values
4. stores unique answers in a set

This means the unique-answer count is based on individual values rather than complete semicolon-separated strings.

---

# 21. Why `casefold()` Is Used

The implementation normalizes text using:

```python
.casefold()
```

This is stronger and more general Unicode-aware case normalization than simply relying on exact capitalization.

For example:

```text
France
france
FRANCE
```

will not be counted as three different categorical values after normalization.

This avoids artificial inflation of the unique-answer count.

---

# 22. Numeric Answer Fields

For numeric fields, the function uses:

```python
pd.api.types.is_numeric_dtype(...)
```

and then:

```python
pd.to_numeric(..., errors="coerce").dropna()
```

The unique count is calculated using:

```python
numeric_values.nunique()
```

This is relevant for:

- population
- area
- GDP
- GDP per capita
- life expectancy

The eligibility system therefore treats numerical answers differently from categorical answers.

---

# 23. Categorical Answer Fields

For ordinary categorical fields, values are:

1. converted to strings
2. stripped
3. case-normalized
4. filtered for empty strings
5. counted using `nunique()`

This applies to fields such as:

- capitals
- countries
- continents
- flag URLs

---

# 24. Minimum Unique Answers

Each question type defines:

```python
"min_unique_answers": 4
```

except `country_to_continent`, which requires only:

```python
"min_unique_answers": 3
```

The purpose is to ensure the answer space contains enough distinct values.

For a four-option MCQ, four distinct answer values are normally required.

The continent question is an intentional exception because its answer domain is naturally smaller.

---

# 25. Prompt Diversity

The function additionally requires:

```python
normalized_prompts.nunique() >= 2
```

This prevents a template from being considered eligible when all usable rows have effectively the same prompt.

Thus, eligibility is not based only on answer diversity.

It requires both:

\[
\text{answer diversity}
\]

and

\[
\text{prompt diversity}
\]

---

# 26. `get_question_type_probabilities()`

## Signature

```python
def get_question_type_probabilities(
    eligible_types: list[str],
    target_difficulty: float,
    temperature: float = 0.20,
    type_weights: dict[str, float] | None = None,
) -> dict[str, float]:
```

## Purpose

This is the central question-template probability model.

It answers:

> Given the requested difficulty, how likely should each eligible question type be?

---

# 27. Distance-Based Question-Type Selection

For each question type, the function obtains:

```python
base_difficulty
```

and calculates its absolute distance from the requested target:

\[
d_i =
|b_i-t|
\]

where:

- \(b_i\) = baseline difficulty of question type \(i\)
- \(t\) = requested target difficulty
- \(d_i\) = distance from the target

A smaller distance means a better match.

---

# 28. Question-Type Logit

The actual logit is:

\[
z_i =
\log(w_i)
-
\frac{|b_i-t|}{T}
\]

where:

- \(w_i\) = optional type weight
- \(b_i\) = baseline difficulty
- \(t\) = target difficulty
- \(T\) = temperature

With the default:

\[
w_i=1
\]

the expression becomes:

\[
z_i =
-\frac{|b_i-t|}{T}
\]

Therefore:

```text
closer baseline → larger logit
farther baseline → smaller logit
```

---

# 29. Interpretation of the Temperature

The default question-type temperature is:

```python
temperature = 0.20
```

The resulting probability is:

\[
P_i =
\frac{e^{z_i}}
{\sum_j e^{z_j}}
\]

with:

\[
z_i =
\log(w_i)-\frac{|b_i-t|}{T}
\]

A lower temperature makes distance from the target more influential.

A higher temperature makes the probabilities more evenly distributed among eligible templates.

Thus:

```text
temperature ↓
      |
      v
target matching becomes stronger
```

while:

```text
temperature ↑
      |
      v
template exploration increases
```

---

# 30. Optional Question-Type Weights

The function supports:

```python
type_weights: dict[str, float] | None = None
```

If a weight is not supplied, the default is:

```python
1.0
```

The weight enters the logit as:

\[
\log(w_i)
\]

Therefore a higher positive weight increases the probability of selecting that question type.

Weights must satisfy:

\[
w_i > 0
\]

A non-positive weight raises:

```text
ValueError:
Question type weights must be positive.
```

---

# 31. Example of Template Matching

Suppose the target is:

\[
t=0.50
\]

and two eligible question types have:

```text
country_to_languages = 0.50
country_to_borders    = 0.55
```

Their distances are:

\[
|0.50-0.50|=0
\]

and:

\[
|0.55-0.50|=0.05
\]

Therefore the language question receives the larger logit.

The selector does **not** make the borders question impossible.

It simply makes the closer template more probable.

This is an important characteristic of the probabilistic design.

---

# 32. `select_question_type()`

## Signature

```python
def select_question_type(
    rng: np.random.Generator,
    eligible_types: list[str],
    target_difficulty: float,
    temperature: float = 0.20,
    type_weights: dict[str, float] | None = None,
) -> str:
```

## Purpose

This function performs the actual stochastic selection of a question template.

Its flow is:

```text
eligible_types
       |
       v
get_question_type_probabilities()
       |
       v
probability distribution
       |
       v
rng.choice(...)
       |
       v
selected question type
```

The random generator is supplied by the caller, preserving reproducibility.

---

# 33. Validation in `get_question_type_probabilities()`

The function validates:

### Eligible question types

```python
if not eligible_types:
```

raises:

```text
ValueError:
No eligible question types.
```

### Target difficulty

The target must satisfy:

\[
0 \le t \le 1
\]

Otherwise:

```text
ValueError:
Target difficulty must be between 0 and 1.
```

### Temperature

The requirement is:

\[
T>0
\]

Otherwise:

```text
ValueError:
Temperature must be positive.
```

### Question type names

Every supplied type must exist in `QUESTION_TYPES`.

Otherwise a `KeyError` is raised.

This prevents silent use of undefined templates.

---

# 34. `get_target_difficulty()`

## Signature

```python
def get_target_difficulty(
    level: str,
) -> float:
```

## Purpose

Converts:

```text
easy
medium
hard
```

into:

```text
0.25
0.50
0.85
```

The mapping is:

\[
f(\text{easy})=0.25
\]

\[
f(\text{medium})=0.50
\]

\[
f(\text{hard})=0.85
\]

If an unknown label is supplied, the function raises:

```text
ValueError:
Unknown difficulty level: <level>
```

---

# 35. Complete Difficulty-Selection Pipeline

The complete conceptual pipeline is:

```mermaid
flowchart TD
    A[Country master DataFrame] --> B[get_eligible_question_types]
    B --> C{Required columns present?}
    C -- No --> D[Reject template]
    C -- Yes --> E[Remove rows with missing required values]
    E --> F{Enough valid rows?}
    F -- No --> D
    F -- Yes --> G[Count unique answer values]
    G --> H{Enough unique answers?}
    H -- No --> D
    H -- Yes --> I[Check prompt diversity]
    I --> J{At least 2 distinct prompts?}
    J -- No --> D
    J -- Yes --> K[Eligible question types]

    L[Difficulty priors] --> M[get_difficulty_probabilities]
    M --> N[Softmax]
    N --> O[select_difficulty]
    O --> P[Target level]

    P --> Q[get_target_difficulty]
    Q --> R[Numeric target]

    K --> S[get_question_type_probabilities]
    R --> S
    S --> T[Calculate difficulty distance]
    T --> U[Calculate logits]
    U --> V[Softmax]
    V --> W[Question-type probabilities]
    W --> X[select_question_type]
    X --> Y[Selected question template]
```

---

# 36. Full Function-Call Flow

When the generator needs a new question, the relevant calls conceptually form:

```mermaid
flowchart LR
    A[Question generation request]
    --> B[select_difficulty]

    B --> C[get_difficulty_probabilities]
    C --> D[softmax]

    B --> E[Difficulty label]

    E --> F[get_target_difficulty]

    G[Country DataFrame]
    --> H[get_eligible_question_types]

    F --> I[Numeric target]
    H --> J[Eligible templates]

    I --> K[get_question_type_probabilities]
    J --> K

    K --> L[softmax]
    L --> M[Question-type probabilities]

    M --> N[select_question_type]
    N --> O[Selected template]
```

---

# 37. Relationship Between the Two Softmax Stages

There are two conceptually different probability models.

## Stage 1 — Difficulty selection

```text
Difficulty priors
       ↓
log(prior)
       ↓
softmax
       ↓
Easy / Medium / Hard probability
```

This determines the requested difficulty level.

## Stage 2 — Question-type selection

```text
Target difficulty
       ↓
distance from template baseline
       ↓
weighted logit
       ↓
softmax
       ↓
question-type probability
```

This determines the template.

Therefore the module implements a **hierarchical probabilistic selection process**:

\[
P(\text{question type})
\]

is conditioned indirectly on the sampled target difficulty.

---

# 38. Why the Selection Is Probabilistic

A deterministic nearest-template rule would always select the same question type for a given target.

For example:

```text
Hard → gdp_per_capita_ranking
```

would make the system rigid.

The current design instead assigns probabilities.

This provides:

- variation between questions
- exploration across question types
- avoidance of deterministic repetition
- controllable difficulty targeting
- reproducible randomness when seeded

The target difficulty is therefore a **probabilistic preference**, not an absolute constraint.

---

# 39. Important Distinction: Requested vs Generated Difficulty

The module selects a:

```text
requested difficulty
```

and maps it to a numeric target.

That does not mean the final generated question is guaranteed to have exactly that difficulty.

The actual difficulty of a generated question can depend on:

- the selected question type
- target country
- available distractors
- distractor similarity
- ranking values
- geographic relationships
- other generator constraints

This distinction is especially important for statistical validation.

The project's statistical validation evaluates whether generated Easy, Medium, and Hard questions actually produce distinguishable distractor-similarity distributions rather than assuming the labels are automatically correct.

---

# 40. Statistical Validation of the Difficulty System

The project includes a dedicated statistical validation notebook:

```text
notebooks/difficulty_statistical_validation.ipynb
```

The validation dataset contains:

- 13 question types
- 3 requested difficulty levels
- 200 questions per question-type/difficulty combination
- 7,800 generated questions

The statistical validation is performed separately by question type because different question types use different distractor-construction mechanisms.

The primary analysis unit is the **generated question**, not an individual distractor.

For each question, distractor-level similarities are aggregated to question-level summaries.

This avoids incorrectly treating the three distractors belonging to one question as independent observations.

---

# 41. What the Statistical Validation Tests

The validation asks:

1. Do Easy, Medium, and Hard questions have different distractor-similarity distributions?
2. Does observed distractor similarity increase according to intended difficulty?
3. Does the generator achieve its intended similarity targets?
4. Are conclusions robust when the same target country appears repeatedly?

These analyses evaluate the **algorithmic difficulty model**.

They do not establish whether human players perceive the questions as Easy, Medium, or Hard.

Human performance is evaluated separately.

---

# 42. Difficulty Targets and Statistical Interpretation

The difficulty module defines the intended target structure:

```text
Easy   → 0.25
Medium → 0.50
Hard   → 0.85
```

The statistical validation then examines whether the actual generated question characteristics are consistent with those intended levels.

This creates a useful distinction:

```text
difficulty.py
     |
     | specifies intended difficulty
     v
question generation
     |
     | creates actual distractors
     v
statistical validation
     |
     | tests observed difficulty behavior
     v
evidence about calibration
```

Thus the statistical notebook validates the behavior of the generator rather than merely repeating the configuration values.

---

# 43. Relationship to Distractor Similarity

The difficulty module does not calculate distractor similarity itself.

Instead, it determines:

```text
which difficulty level is requested
        +
which question template should be used
```

The downstream distractor-generation system then creates candidate answers.

For the statistical validation, distractor similarities are aggregated at the question level.

For example, if the three distractors have similarities:

\[
s_1,\;s_2,\;s_3
\]

the question-level mean is:

\[
\bar{s}
=
\frac{s_1+s_2+s_3}{3}
\]

Other question-level summaries can include:

\[
\text{median}(s_1,s_2,s_3)
\]

\[
s_{\min}
\]

\[
s_{\max}
\]

and the standard deviation across the distractors.

The important point is that these measurements are downstream validation metrics; they are not calculated by `difficulty.py`.

---

# 44. Data Structures

## `QUESTION_TYPES`

A dictionary:

```python
dict[str, dict]
```

where each key is a question-template identifier.

Example:

```python
QUESTION_TYPES["country_to_capital"]
```

returns configuration metadata for the capital question.

---

## `DIFFICULTY_LEVELS`

A dictionary:

```python
dict[str, float]
```

mapping human-readable difficulty labels to numeric targets.

---

## `DEFAULT_DIFFICULTY_PRIORS`

A dictionary:

```python
dict[str, float]
```

mapping difficulty labels to their default selection priors.

---

## Probability dictionaries

Both probability functions return:

```python
dict[str, float]
```

This makes the results easy to inspect, log, test, and pass to NumPy's `choice()`.

---

# 45. Error Handling

The module deliberately fails early for invalid configuration.

| Condition | Response |
|---|---|
| Softmax temperature ≤ 0 | `ValueError` |
| Empty logits | `ValueError` |
| Non-finite logits | `ValueError` |
| Empty difficulty priors | `ValueError` |
| Non-positive difficulty prior | `ValueError` |
| No eligible question types | `ValueError` |
| Target difficulty outside `[0,1]` | `ValueError` |
| Question-type temperature ≤ 0 | `ValueError` |
| Unknown question type | `KeyError` |
| Non-positive type weight | `ValueError` |
| Unknown difficulty label | `ValueError` |

This design avoids allowing malformed probability inputs to silently produce invalid questions.

---

# 46. Logging

The module creates:

```python
logger = logging.getLogger(__name__)
```

This establishes a module-level logger compatible with the project's logging infrastructure.

The current functions primarily return values and perform validation rather than emitting extensive log messages.

Therefore, logging infrastructure exists at module level without claiming that every selection step is currently logged.

---

# 47. Complexity

Let:

- \(Q\) = number of question types
- \(N\) = number of dataset rows
- \(A\) = number of answer values processed

## Eligibility

Each question type scans relevant dataset rows.

Approximately:

\[
O(QN)
\]

for ordinary fields, with additional work for multi-value fields.

For multi-value fields, the effective cost is approximately:

\[
O(A)
\]

for the values that must be split and normalized.

## Difficulty probability calculation

For \(Q\) eligible templates:

\[
O(Q)
\]

## Softmax

For \(K\) logits:

\[
O(K)
\]

## Random selection

Once probabilities are available, the selection itself is effectively constant-sized relative to the small number of templates.

Since the project has only 13 question types, the probability-selection portion is computationally very small compared with data preparation and question generation.

---

# 48. Determinism and Randomness

The module intentionally separates:

### Deterministic calculations

- eligibility
- numeric target conversion
- baseline-difficulty distance
- logits
- softmax probabilities

from:

### Random operations

- selecting a difficulty level
- selecting a question type

This separation is useful for testing.

For the same:

```text
dataset
+
configuration
+
temperature
+
weights
```

the probability distributions are deterministic.

Only the sampling step requires randomness.

---

# 49. Reproducible Experiment Design

The use of:

```python
np.random.Generator
```

means the calling system can create controlled experiments.

A reproducible pipeline conceptually looks like:

```text
seed
 |
 v
NumPy Generator
 |
 +--> select_difficulty()
 |
 +--> select_question_type()
 |
 v
question generation
 |
 v
statistical dataset
```

This is particularly important for the project's statistical dataset generation because repeated experiments can be reproduced using the same random seed.

---

# 50. Design Principles

The module follows several important design principles.

## Configuration-driven

Question templates are defined in one central dictionary instead of being hard-coded throughout the generator.

## Data-aware

A question type is not selected merely because it exists. It must first pass eligibility checks.

## Probabilistic

Difficulty and question-type choices are sampled rather than deterministically fixed.

## Temperature-controlled

The strength of probability concentration can be adjusted.

## Reproducible

Randomness is supplied through an explicit NumPy generator.

## Validated

Invalid priors, weights, temperatures, targets, and question types are rejected.

## Modular

Difficulty selection is separated from question construction and distractor generation.

---

# 51. Why Eligibility Is Performed Before Probability Selection

It would be unsafe to calculate probabilities over every configured question type without checking the data.

For example, a template may require:

```text
country_name
+
gdp_per_capita_usd
```

but the current dataset might not contain enough usable GDP-per-capita values.

If the template were selected anyway, downstream question generation could fail.

The current design therefore uses:

\[
\text{Dataset}
\rightarrow
\text{Eligibility}
\rightarrow
\text{Probability selection}
\rightarrow
\text{Generation}
\]

rather than:

\[
\text{Dataset}
\rightarrow
\text{Probability selection}
\rightarrow
\text{Failure}
\]

---

# 52. Why Absolute Distance Is Used

The question-type logit uses:

\[
|b_i-t|
\]

rather than:

\[
b_i-t
\]

The absolute value is important because both directions represent mismatch.

For example, with target:

\[
t=0.50
\]

a baseline of:

\[
b_i=0.30
\]

has distance:

\[
|0.30-0.50|=0.20
\]

while a baseline of:

\[
b_i=0.70
\]

has:

\[
|0.70-0.50|=0.20
\]

Both are equally distant from the target.

This makes the selector symmetric around the target.

---

# 53. Why the Weight Is Logarithmic

The type weight appears as:

\[
\log(w_i)
\]

inside the logit.

This is useful because probabilities are ultimately produced through exponentiation.

For example:

\[
e^{\log(w_i)}=w_i
\]

so the weight acts multiplicatively in the resulting softmax score.

This integrates the optional weight naturally into the probability model.

---

# 54. End-to-End Example

Suppose the system wants to generate a new question.

## Step 1 — Select difficulty

Default priors:

```text
Easy   0.40
Medium 0.40
Hard   0.20
```

`select_difficulty()` samples one of these levels.

Suppose:

```text
medium
```

is selected.

## Step 2 — Convert to target

```python
get_target_difficulty("medium")
```

returns:

```text
0.50
```

## Step 3 — Check eligibility

`get_eligible_question_types(df)` examines the current dataset and returns only usable templates.

## Step 4 — Calculate template probabilities

For each eligible template:

\[
z_i =
\log(w_i)
-
\frac{|b_i-0.50|}{0.20}
\]

## Step 5 — Apply softmax

The logits become probabilities.

## Step 6 — Sample the template

`select_question_type()` uses the random generator to choose one template.

## Step 7 — Continue downstream

The selected template is passed to the question-generation system.

The difficulty module has now completed its responsibility.

---

# 55. System-Level Flowchart

```mermaid
flowchart TD
    A[Start question generation] --> B[Load/receive country DataFrame]

    B --> C[Check question-template eligibility]
    C --> D[Required columns]
    D --> E[Valid rows]
    E --> F[Unique answer values]
    F --> G[Prompt diversity]

    G --> H[Eligible question types]

    H --> I[Use difficulty priors]
    I --> J[Convert priors to logits]
    J --> K[Softmax]
    K --> L[Sample difficulty]

    L --> M[Map level to numeric target]

    M --> N[Compare target with template baseline difficulties]
    N --> O[Apply optional type weights]
    O --> P[Calculate template logits]
    P --> Q[Softmax]
    Q --> R[Sample question type]

    R --> S[Return selected template]
    S --> T[Question generator]
```

---

# 56. Module Boundaries

The following responsibilities are intentionally outside this module.

### `difficulty.py`

Responsible for:

- template configuration
- eligibility
- difficulty selection
- probability calculation
- question-type selection

### Question generation

Responsible for:

- selecting a target country
- constructing the question
- generating answer options
- assembling the final question object

### Distractor generation

Responsible for:

- finding plausible incorrect answers
- calculating/using similarity
- applying distractor-specific constraints

### Statistical validation

Responsible for:

- measuring observed distractor similarity
- comparing difficulty groups
- testing ordering
- evaluating target achievement
- assessing robustness

This separation keeps the difficulty model interpretable and testable.

---

# 57. Relationship to the 7,800-Question Statistical Dataset

The project's statistical validation dataset was generated with:

\[
13 \text{ question types}
\times
3 \text{ difficulty levels}
\times
200 \text{ questions}
=
7800
\]

questions.

The statistical validation documentation confirms that the analysis treats the generated question as the primary observation unit and aggregates distractor-level similarities to that question level.

This matters because the difficulty module defines the requested difficulty and template-selection mechanism, while the validation dataset provides empirical evidence about how the resulting generated questions behave.

---

# 58. What `difficulty.py` Does Not Guarantee

The module guarantees neither:

- that every Easy question will have the same actual difficulty,
- that every Hard question will be harder than every Medium question,
- nor that humans will perceive the labels exactly as intended.

Instead, it creates a **controlled probabilistic generation mechanism**.

The empirical question is whether the resulting distributions demonstrate the intended separation.

That is why the statistical validation stage is necessary.

---

# 59. Testing Strategy

The module can be tested at several levels.

## Unit tests

Test:

- softmax normalization
- temperature validation
- invalid logits
- default difficulty probabilities
- custom priors
- difficulty selection with seeded RNG
- template eligibility
- missing columns
- insufficient rows
- insufficient unique answers
- numeric answer handling
- multi-value answer handling
- prompt diversity
- question-type probabilities
- invalid target difficulty
- invalid weights
- unknown question types
- target-difficulty conversion

## Probability invariants

For any valid softmax result:

\[
P_i > 0
\]

and:

\[
\sum_i P_i = 1
\]

These are important invariants for automated tests.

---

# 60. Practical Debugging Checklist

If question generation fails at the difficulty-selection stage, check:

### 1. Dataset columns

Do the required columns exist?

### 2. Missing values

Are enough rows complete for the selected template?

### 3. Unique answers

Are there at least enough distinct answers?

### 4. Prompt diversity

Are there at least two distinct prompts?

### 5. Difficulty target

Is the target within:

\[
[0,1]
\]

?

### 6. Temperature

Is:

\[
T>0
\]

?

### 7. Type weights

Are all supplied weights positive?

### 8. Random generator

Is a valid:

```python
np.random.Generator
```

being passed?

---

# 61. Summary of the Mathematical Model

The difficulty system can be summarized in three equations.

## Difficulty-level probabilities

Given priors \(p_i\):

\[
z_i=\log(p_i)
\]

then:

\[
P_i=
\frac{e^{z_i/T}}
{\sum_j e^{z_j/T}}
\]

---

## Template-selection logits

For template \(i\):

\[
z_i=
\log(w_i)
-
\frac{|b_i-t|}{T}
\]

where:

- \(w_i\) = template weight
- \(b_i\) = baseline difficulty
- \(t\) = requested target
- \(T\) = temperature

---

## Template-selection probabilities

\[
P_i=
\frac{e^{z_i}}
{\sum_j e^{z_j}}
\]

Together, these equations define the probabilistic selection mechanism.

---

# 62. Final Architecture Summary

```text
                    difficulty.py
                         |
        +----------------+----------------+
        |                                 |
        v                                 v
 QUESTION_TYPES                    DIFFICULTY_LEVELS
        |                                 |
        v                                 v
 eligibility                    difficulty priors
        |                                 |
        v                                 v
 eligible templates              softmax probabilities
        |                                 |
        |                                 v
        |                         select_difficulty
        |                                 |
        |                                 v
        |                       numeric difficulty target
        |                                 |
        +---------------+-----------------+
                        |
                        v
          question-type probability model
                        |
                        v
                    softmax
                        |
                        v
              select_question_type
                        |
                        v
             selected question template
                        |
                        v
              question_generator.py
                        |
                        v
                distractor system
                        |
                        v
                 final MCQ
                        |
                        v
             statistical validation
```

---

# 63. Key Takeaways

`difficulty.py` is the **probabilistic control layer** of the question-generation system.

Its most important contributions are:

1. A centralized definition of the 13 question templates.
2. Explicit baseline difficulty values for each template.
3. Dataset-aware eligibility checking.
4. Separate handling of categorical, numeric, and multi-value answers.
5. Easy/Medium/Hard numeric targets.
6. Configurable difficulty priors.
7. Numerically stable softmax.
8. Temperature-controlled probability concentration.
9. Distance-based matching between target difficulty and template difficulty.
10. Optional question-type weights.
11. Explicit random-generator injection for reproducibility.
12. Validation of invalid configurations.
13. A clean separation between requested difficulty and empirically observed difficulty.

The module therefore provides the foundation for **controlled, varied, reproducible, and statistically testable question generation**.
