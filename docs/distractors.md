## 1. Overview

The `distractors.py` module is the core distractor-selection and difficulty-calibration component of the **Around the Globe Quiz**.

Its purpose is to generate plausible but incorrect multiple-choice options while controlling how similar those options are to the correct answer. Instead of selecting distractors uniformly at random, the module uses country-level similarity across geographic, linguistic, economic, demographic, and other attributes.

The central design idea is:

> **Similarity to the correct country is used as a proxy for distractor plausibility and therefore for question difficulty.**

The module supports three broad classes of answer options:

1. **Country-name distractors**
   - Used by question templates whose answer options are countries.
2. **Value distractors**
   - Used for categorical answers such as currencies and languages.
3. **Numeric-ranking country options**
   - Used when the question asks players to identify a country from a numeric indicator such as population, area, GDP, GDP per capita, or life expectancy.

The module is deliberately separated from the question-generation layer. `distractors.py` determines **which candidate answers should be selected and how plausible they are**; the question-generation layer determines **how those selected values are assembled into a complete question**.

---

## 2. Role in the Overall Quiz System

The overall question-generation pipeline can be viewed as:

```text
Country dataset
      |
      v
Question template
      |
      v
Correct country / correct answer
      |
      v
Candidate generation
      |
      v
Country / value similarity
      |
      v
Difficulty calibration
      |
      v
Softmax probability distribution
      |
      v
Random sampling without replacement
      |
      v
Distractors / answer options
      |
      v
Complete MCQ
```

The module therefore sits between the dataset and the final question.

### Main responsibility

For a target country, difficulty, and question type, the module:

- validates candidate data;
- removes invalid or duplicate candidates;
- computes feature-level similarity;
- combines feature similarities into one weighted country similarity;
- optionally excludes features that would reveal the answer;
- calibrates the desired similarity target against the actual candidate pool;
- converts similarity to probabilities;
- samples candidates without replacement;
- performs defensive validation of the final result.

---

## 3. Files and Dependencies

The module imports:

```python
from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

import numpy as np
import pandas as pd
```

### Main dependencies

| Dependency | Purpose |
|---|---|
| `logging` | Diagnostic and operational logging |
| `Callable` | Type annotation for candidate-filter callbacks |
| `Any` | Flexible return/value annotations |
| `numpy` | Numerical calculations, quantiles, exponentials, random sampling |
| `pandas` | Country dataset and row manipulation |

The module is therefore built around a `pandas.DataFrame` containing country-level observations and `pandas.Series` objects representing individual countries.

---

# 4. Configuration

The module begins with four major configuration groups:

1. Feature weights
2. Fixed difficulty targets
3. Candidate-pool percentile targets
4. Default sampling parameters

---

## 4.1 Feature Weights

The weighted country-similarity model uses:

```python
FEATURE_WEIGHTS = {
    "continent": 0.13,
    "region": 0.13,
    "border": 0.17,
    "currency": 0.09,
    "language": 0.09,
    "capital": 0.08,
    "population": 0.07,
    "area": 0.07,
    "gdp": 0.07,
    "gdp_per_capita": 0.06,
    "life_expectancy": 0.04,
}
```

The weights sum to:

\[
0.13+0.13+0.17+0.09+0.09+0.08+0.07+0.07+0.07+0.06+0.04=1.00
\]

This means the complete similarity model is a weighted combination of eleven country characteristics.

### Interpretation

| Feature | Weight | Role |
|---|---:|---|
| Continent | 0.13 | Broad geographic similarity |
| Region | 0.13 | More local geographic similarity |
| Border | 0.17 | Direct geographic adjacency |
| Currency | 0.09 | Shared monetary system |
| Language | 0.09 | Linguistic similarity |
| Capital | 0.08 | Capital-name similarity |
| Population | 0.07 | Demographic similarity |
| Area | 0.07 | Geographic-size similarity |
| GDP | 0.07 | Economic-scale similarity |
| GDP per capita | 0.06 | Economic-development similarity |
| Life expectancy | 0.04 | Demographic/health similarity |

The weights encode the design assumption that **geographic relationship and regional context are especially useful for determining whether two countries are plausible alternatives**.

---

# 5. Difficulty Configuration

## 5.1 Fixed Difficulty Targets

The module defines:

```python
DIFFICULTY_TARGETS = {
    "easy": 0.15,
    "medium": 0.50,
    "hard": 0.85,
}
```

These values represent the intended similarity target under the fixed-target formulation.

Therefore:

\[
T_{\text{easy}}=0.15
\]

\[
T_{\text{medium}}=0.50
\]

\[
T_{\text{hard}}=0.85
\]

The interpretation is:

- **Easy:** prefer relatively dissimilar alternatives.
- **Medium:** prefer moderately similar alternatives.
- **Hard:** prefer highly similar alternatives.

Importantly, these are not empirical probabilities and are not human-performance measurements. They are **algorithmic target values** used by the distractor-selection mechanism.

---

## 5.2 Candidate-Pool Percentiles

The module also defines:

```python
DIFFICULTY_PERCENTILES = {
    "easy": 0.25,
    "medium": 0.60,
    "hard": 0.90,
}
```

These are used by calibrated difficulty selection.

The targets therefore correspond to:

| Difficulty | Candidate similarity percentile |
|---|---:|
| Easy | 25th percentile |
| Medium | 60th percentile |
| Hard | 90th percentile |

This is an important distinction.

### Fixed target

A fixed target says:

> Prefer similarity near 0.15, 0.50, or 0.85.

### Calibrated target

A calibrated target says:

> Prefer a similarity near the relevant percentile of the actual candidate pool.

The second approach adapts to the countries available for the particular question.

---

# 6. Sampling Parameters

Two defaults are defined:

```python
DEFAULT_TEMPERATURE = 0.20
DEFAULT_N_DISTRACTORS = 3
```

Therefore, the normal MCQ configuration is:

- 3 distractors;
- 1 correct answer;
- 4 total options.

Temperature controls how concentrated the probability distribution is around the desired similarity target.

A lower temperature makes the selection more concentrated around the target.

A higher temperature makes the selection more spread out.

---

# 7. Question-Type Feature Exclusions

The module contains:

```python
QUESTION_FEATURE_EXCLUSIONS = {
    "country_to_capital": {"capital"},
    "capital_to_country": {"capital"},
    "flag_to_country": set(),
    "continent_to_country": {"continent"},
}
```

These exclusions are necessary because some features are already revealed by the question.

## Example: `country_to_capital`

If the question is:

> What is the capital of France?

the capital itself is the answer.

Therefore, capital similarity should not be used to choose country distractors.

Otherwise, the algorithm could accidentally use information directly tied to the answer when constructing the distractors.

## Example: `continent_to_country`

If the question asks:

> Which country is located in Europe?

then continent information is already given.

Therefore:

```python
{"continent"}
```

is excluded.

This prevents the distractor-selection algorithm from artificially increasing or decreasing similarity based on information already present in the question.

---

# 8. Data Preparation Utilities

The first group of functions prepares values for reliable comparison.

---

## 8.1 `is_missing()`

```python
def is_missing(value: Any) -> bool:
```

### Purpose

Determines whether a scalar value should be treated as missing.

The function handles:

- `None`;
- scalar pandas missing values;
- NumPy boolean missingness results;
- values for which `pd.isna()` raises a type-related exception.

### Logic

Conceptually:

```text
value
 |
 +-- None? -------- yes --> missing
 |
 +-- pd.isna(value)
       |
       +-- scalar boolean --> return result
       |
       +-- non-scalar/error --> not treated as scalar missing
```

This is important because the dataset contains heterogeneous data types.

---

## 8.2 `normalize_text()`

```python
def normalize_text(value: Any) -> str:
```

### Purpose

Creates a canonical text representation for comparisons.

The transformation is:

```text
missing -> ""
otherwise:
    str(value)
    -> strip()
    -> casefold()
```

For example:

```text
" France " -> "france"
"FRANCE"  -> "france"
"France"  -> "france"
```

This prevents capitalization and surrounding whitespace from affecting equality checks.

`casefold()` is used instead of simply calling `lower()` because it is intended for stronger case-insensitive text normalization.

---

## 8.3 `split_values()`

```python
def split_values(value: Any) -> set[str]:
```

### Purpose

Converts semicolon-separated multi-value fields into normalized sets.

For example:

```text
"French; English; German"
```

becomes conceptually:

```python
{"french", "english", "german"}
```

The function:

1. detects missing values;
2. splits on `;`;
3. strips whitespace;
4. applies `casefold()`;
5. removes empty values;
6. returns a set.

This is used for:

- languages;
- currencies;
- borders.

---

# 9. Individual Similarity Functions

The module provides several similarity measures rather than forcing every feature into the same mathematical representation.

---

# 10. Categorical Similarity

## `categorical_similarity()`

```python
def categorical_similarity(
    value_a: Any,
    value_b: Any,
) -> float | None:
```

### Definition

For non-missing categorical values:

\[
S(a,b)=
\begin{cases}
1 & a=b\\
0 & a\neq b
\end{cases}
\]

The comparison is performed after normalization.

Therefore:

```text
"Europe" == "europe"
```

is treated as a match.

### Missing values

If either value is missing:

\[
S(a,b)=\text{None}
\]

The feature is subsequently omitted from the weighted similarity calculation.

### Used for

- continent;
- region;
- capital.

---

# 11. Jaccard Similarity

## `jaccard_similarity()`

```python
def jaccard_similarity(
    value_a: Any,
    value_b: Any,
) -> float | None:
```

This function is used for multi-valued sets.

For sets \(A\) and \(B\):

\[
J(A,B)=\frac{|A\cap B|}{|A\cup B|}
\]

### Interpretation

- `1.0` → identical sets;
- `0.0` → no overlap;
- values between 0 and 1 → partial overlap.

### Example

Suppose:

\[
A=\{\text{english},\text{french}\}
\]

and

\[
B=\{\text{english},\text{german}\}
\]

Then:

\[
A\cap B=\{\text{english}\}
\]

and:

\[
A\cup B=\{\text{english},\text{french},\text{german}\}
\]

so:

\[
J(A,B)=\frac{1}{3}
\]

This is more informative than a binary equality comparison.

### Used for

- currency;
- language.

---

# 12. Numeric Similarity

## `numeric_similarity()`

```python
def numeric_similarity(
    value_a: Any,
    value_b: Any,
    sigma: float = 1.0,
) -> float | None:
```

Numeric variables are potentially highly skewed.

For example:

- population;
- GDP;
- GDP per capita;
- area.

Direct absolute differences would therefore be problematic.

The module instead compares values on a logarithmic scale.

---

## 12.1 Logarithmic Distance

First:

\[
d=\left|\log_{10}(a)-\log_{10}(b)\right|
\]

Then similarity is:

\[
S(a,b)=e^{-d/\sigma}
\]

where:

\[
\sigma>0
\]

is the scale parameter.

With the default:

\[
\sigma=1
\]

the similarity becomes:

\[
S(a,b)=e^{-|\log_{10}(a)-\log_{10}(b)|}
\]

---

## 12.2 Why logarithms?

Consider two populations:

```text
Country A = 1,000,000
Country B = 2,000,000
```

and:

```text
Country C = 100,000,000
Country D = 200,000,000
```

Both pairs differ by a factor of 2.

A raw difference would be:

\[
1,000,000
\]

for the first pair and:

\[
100,000,000
\]

for the second pair.

That would incorrectly imply that the second pair is much less similar.

A logarithmic scale recognizes that both pairs have the same multiplicative relationship.

---

## 12.3 Input Validation

The function returns `None` for:

- missing values;
- non-numeric values;
- non-finite values;
- zero;
- negative values.

This is appropriate because the logarithm requires positive numeric inputs.

It raises:

```python
ValueError("Sigma must be positive.")
```

if:

\[
\sigma \le 0
\]

---

# 13. Border Similarity

## `border_similarity()`

```python
def border_similarity(
    country_a: pd.Series,
    country_b: pd.Series,
) -> float | None:
```

This function determines whether two countries share a border.

It uses:

- each country's `borders`;
- each country's `iso3`.

The result is:

\[
S_{\text{border}}=
\begin{cases}
1 & \text{countries share a border}\\
0 & \text{otherwise}
\end{cases}
\]

If border information or ISO3 information is unavailable, the function returns `None`.

The function checks both directions:

```text
ISO3_B in borders_A
OR
ISO3_A in borders_B
```

This makes the comparison robust to directional inconsistencies in the stored border lists.

---

# 14. Feature-Level Similarity Breakdown

## `country_similarity_breakdown()`

```python
def country_similarity_breakdown(
    country_a: pd.Series,
    country_b: pd.Series,
) -> dict[str, float | None]:
```

This function calculates all individual feature similarities.

The output contains:

```text
continent
region
border
currency
language
capital
population
area
gdp
gdp_per_capita
life_expectancy
```

The feature-to-method mapping is:

| Feature | Similarity method |
|---|---|
| Continent | Categorical |
| Region | Categorical |
| Border | Border |
| Currency | Jaccard |
| Language | Jaccard |
| Capital | Categorical |
| Population | Numeric |
| Area | Numeric |
| GDP | Numeric |
| GDP per capita | Numeric |
| Life expectancy | Numeric |

This function is an important diagnostic layer because it preserves the individual components before they are aggregated.

---

# 15. Question-Type-Aware Feature Exclusions

## `get_question_feature_exclusions()`

```python
def get_question_feature_exclusions(
    question_type: str | None,
    additional_exclusions: set[str] | None = None,
) -> set[str]:
```

This function combines:

1. automatic exclusions based on question type;
2. additional exclusions explicitly supplied by the caller.

### Example

For:

```python
question_type="country_to_capital"
```

the automatic exclusion is:

```python
{"capital"}
```

If the caller additionally supplies:

```python
{"language"}
```

the final set becomes:

```python
{"capital", "language"}
```

### Validation

The function checks that all exclusions exist in `FEATURE_WEIGHTS`.

Unknown features raise:

```python
ValueError
```

This prevents silent configuration errors.

---

# 16. Overall Country Similarity

## `calculate_country_similarity()`

```python
def calculate_country_similarity(
    country_a: pd.Series,
    country_b: pd.Series,
    exclude_features: set[str] | None = None,
) -> float:
```

This is the central mathematical function of the module.

It combines all available feature similarities into a single score.

---

# 17. Same-Country Identity Rule

Before calculating feature similarity, the function checks ISO3 identifiers.

If:

\[
ISO3_A=ISO3_B
\]

and both are available, the function immediately returns:

\[
S(A,A)=1
\]

This is a deliberate identity rule.

It guarantees that a country compared with itself is considered perfectly similar even if some of its feature values are missing.

---

# 18. Weighted Similarity Formula

Let:

- \(F\) be the set of active features;
- \(w_f\) be the configured weight for feature \(f\);
- \(s_f\) be the feature-level similarity.

The raw weighted score is:

\[
\sum_{f\in F}w_fs_f
\]

However, the module does **not** simply divide by the original total weight of 1.0.

Instead, it renormalizes the weights over the features that are actually available.

Therefore:

\[
S(A,B)
=
\frac{
\sum_{f\in F}w_fs_f
}{
\sum_{f\in F}w_f
}
\]

where \(F\) excludes:

- missing feature similarities;
- explicitly excluded features.

This means missing data does not automatically make two countries appear less similar.

---

## 18.1 Example

Suppose only three features are active:

| Feature | Weight | Similarity |
|---|---:|---:|
| Continent | 0.13 | 1.0 |
| Border | 0.17 | 0.0 |
| Language | 0.09 | 0.5 |

Then:

\[
W=0.13+0.17+0.09=0.39
\]

and:

\[
S=
\frac{
0.13(1.0)+0.17(0.0)+0.09(0.5)
}{
0.39
}
\]

\[
S=
\frac{0.175}{0.39}
\approx0.449
\]

Thus the final score remains on:

\[
[0,1]
\]

---

# 19. Why Weight Renormalization Matters

Suppose the GDP value is missing for a country.

Without renormalization, the missing feature could effectively behave like zero similarity.

That would incorrectly penalize the candidate.

Instead, the module removes that feature from the active set and redistributes the relative importance of the remaining available features.

This implements the design principle:

> **Missing information should reduce the evidence available for similarity, not automatically become negative evidence.**

---

# 20. Calibrated Difficulty

## `get_calibrated_target()`

```python
def get_calibrated_target(
    similarities: dict[str, float],
    difficulty: str,
) -> float:
```

This function adapts the desired similarity target to the actual candidate pool.

---

## 20.1 Percentile-Based Calibration

For a candidate similarity vector:

\[
S_1,S_2,\ldots,S_n
\]

the function computes:

\[
T_d=Q_p(S)
\]

where \(Q_p\) is the empirical quantile and \(p\) depends on difficulty.

The configuration is:

\[
p_{\text{easy}}=0.25
\]

\[
p_{\text{medium}}=0.60
\]

\[
p_{\text{hard}}=0.90
\]

Therefore:

\[
T_{\text{easy}}=Q_{0.25}(S)
\]

\[
T_{\text{medium}}=Q_{0.60}(S)
\]

\[
T_{\text{hard}}=Q_{0.90}(S)
\]

This makes difficulty **relative to the candidate pool**.

---

# 21. Why Candidate Calibration Is Important

Suppose one question has candidate similarities:

```text
0.05, 0.10, 0.15, 0.20, 0.25
```

while another has:

```text
0.50, 0.55, 0.60, 0.65, 0.70
```

Using a universal hard target of `0.85` would be problematic for both questions because neither candidate pool contains values near 0.85.

Percentile calibration instead asks:

> Which candidates are among the most similar candidates available for this particular target country?

This produces a relative notion of difficulty that adapts to the data.

---

# 22. Similarity-Based Softmax

## `similarity_probabilities()`

```python
def similarity_probabilities(
    similarities: dict[str, float],
    difficulty: str,
    temperature: float = DEFAULT_TEMPERATURE,
    target: float | None = None,
) -> dict[str, float]:
```

This function converts similarity scores into sampling probabilities.

The function can use:

- the fixed difficulty target; or
- a calibrated target supplied by the caller.

---

# 23. Probability Model

For candidate \(i\), let:

\[
s_i
\]

be its similarity score and:

\[
t
\]

be the desired similarity target.

The logit is:

\[
z_i
=
-\frac{(s_i-t)^2}{2T^2}
\]

where \(T\) is temperature.

The probability is then obtained through softmax:

\[
P_i
=
\frac{e^{z_i}}
{\sum_j e^{z_j}}
\]

Therefore:

\[
P_i
=
\frac{
\exp\left(
-\frac{(s_i-t)^2}{2T^2}
\right)
}{
\sum_j
\exp\left(
-\frac{(s_j-t)^2}{2T^2}
\right)
}
\]

---

# 24. Interpretation of the Probability Model

The term:

\[
(s_i-t)^2
\]

measures the squared distance from the desired similarity.

Therefore:

- candidates close to the target get larger probabilities;
- candidates far from the target get smaller probabilities.

The negative sign converts distance into preference.

The result resembles a Gaussian-shaped preference around the target.

---

# 25. Temperature

Temperature controls concentration.

The logit is:

\[
z_i=-\frac{(s_i-t)^2}{2T^2}
\]

### Low temperature

Small \(T\):

\[
T\downarrow
\]

causes deviations from the target to be penalized more strongly.

The distribution becomes sharper.

### High temperature

Large \(T\):

\[
T\uparrow
\]

makes the distribution flatter.

The algorithm becomes more exploratory.

The default is:

```python
DEFAULT_TEMPERATURE = 0.20
```

Temperature must be positive.

---

# 26. Numerical Stability

The module applies stable softmax computation by subtracting the maximum logit:

```python
logits -= np.max(logits)
```

Then:

```python
exp_logits = np.exp(logits)
probabilities = exp_logits / exp_logits.sum()
```

Subtracting the maximum does not change the resulting softmax probabilities mathematically:

\[
\frac{e^{z_i}}{\sum_j e^{z_j}}
=
\frac{e^{z_i-z_{\max}}}
{\sum_j e^{z_j-z_{\max}}}
\]

but greatly reduces the risk of numerical overflow.

---

# 27. Candidate Pool Validation

## `validate_candidate_pool()`

```python
def validate_candidate_pool(
    df: pd.DataFrame,
    correct_country: pd.Series,
    candidate_filter: Callable[[pd.Series], bool] | None = None,
) -> pd.DataFrame:
```

This function prepares valid country-name candidates.

It excludes:

1. missing country names;
2. the correct country;
3. duplicate country names after normalization;
4. rows rejected by an optional candidate filter.

---

## 27.1 Correct Answer Exclusion

The correct country is normalized:

```text
strip + casefold
```

and removed from the candidate pool.

Therefore the correct answer cannot accidentally appear among country distractors.

---

## 27.2 Duplicate Handling

Country names are normalized before duplicate removal.

Thus:

```text
France
FRANCE
 France
```

are treated as the same candidate.

---

## 27.3 Optional Candidate Filtering

The caller may supply:

```python
candidate_filter: Callable[[pd.Series], bool]
```

This allows higher-level logic to impose additional constraints.

For example, a caller could restrict candidates to a specific subset.

---

# 28. Country-Name Distractors

## `select_distractors()`

```python
def select_distractors(
    df,
    correct_country,
    difficulty,
    n_distractors=3,
    exclude_features=None,
    temperature=0.20,
    rng=None,
    candidate_filter=None,
    question_type=None,
    calibrate_difficulty=True,
)
```

This is the main country-name distractor selection function.

It is used when answer options themselves are country names.

---

# 29. `select_distractors()` Pipeline

The function performs the following steps:

```text
1. Validate difficulty
       |
       v
2. Validate number of distractors
       |
       v
3. Validate temperature
       |
       v
4. Create RNG if necessary
       |
       v
5. Resolve question-type exclusions
       |
       v
6. Validate candidate pool
       |
       v
7. Compute country similarity
       |
       v
8. Calibrate target
       |
       v
9. Convert similarity to probabilities
       |
       v
10. Sample without replacement
       |
       v
11. Perform defensive validation
       |
       v
12. Return diagnostics + distractors
```

---

# 30. Country Distractor Similarity

For every candidate country \(c_i\):

\[
s_i=S(c_{\text{correct}},c_i)
\]

The module then obtains:

\[
p_i=P(c_i)
\]

from the similarity-based softmax.

Finally:

\[
n
\]

distractors are sampled without replacement.

---

# 31. Sampling Without Replacement

The module uses:

```python
rng.choice(
    candidate_names,
    size=n_distractors,
    replace=False,
    p=candidate_probabilities,
)
```

Therefore a candidate cannot be selected twice.

This is essential for a valid multiple-choice question.

---

# 32. Defensive Validation

After sampling, the function verifies:

### Correct answer is absent

\[
\text{correct}\notin\text{distractors}
\]

If violated:

```python
RuntimeError(
    "Correct answer was selected as a distractor."
)
```

### Distractors are unique

\[
|\text{unique distractors}|
=
|\text{distractors}|
\]

If violated:

```python
RuntimeError(
    "Duplicate distractors were selected."
)
```

These checks protect the final question-generation pipeline against unexpected sampling or data issues.

---

# 33. Return Value of `select_distractors()`

The function returns:

```python
{
    "distractors": [...],
    "similarity_scores": {...},
    "selection_probabilities": {...},
    "target_similarity": float,
    "fixed_target": float,
    "excluded_features": set,
    "candidate_count": int,
}
```

This is intentionally richer than simply returning a list.

The diagnostic fields make the algorithm inspectable and support downstream analysis.

---

# 34. Value Distractors

## `select_value_distractors()`

```python
def select_value_distractors(
    df,
    correct_country,
    answer_column,
    difficulty,
    n_distractors=3,
    question_type=None,
    exclude_features=None,
    temperature=0.20,
    rng=None,
    multi_value=False,
)
```

This function handles answers that are **not country names**.

Examples include:

- currency;
- language.

The central idea is:

```text
Target country
      |
      v
Similar countries
      |
      v
Their answer values
      |
      v
Candidate answer values
      |
      v
Similarity scoring
      |
      v
Difficulty calibration
      |
      v
Probability sampling
```

---

# 35. Why Value Distractors Need a Different Strategy

Suppose the correct answer is:

```text
EUR
```

for a country-to-currency question.

Selecting a random currency would not necessarily create a meaningful difficulty level.

Instead, the module finds countries similar to the target country and then looks at the currencies associated with those countries.

Thus the difficulty of a currency distractor is indirectly grounded in the similarity of the country that supplies it.

The same principle applies to languages.

---

# 36. Building the Value-to-Country Mapping

The function constructs:

```python
value_to_countries
```

conceptually:

```text
answer value -> countries having that value
```

For example:

```text
EUR -> [country A, country B, ...]
USD -> [country C, country D, ...]
JPY -> [country E, ...]
```

The correct country's own valid answer values are excluded.

---

# 37. Multi-Value Answers

When:

```python
multi_value=True
```

the answer field is split using `split_values()`.

For example:

```text
"French; English"
```

becomes:

```python
{"french", "english"}
```

Each individual value can then become a candidate answer.

This is important for fields such as languages and currencies where a country may have multiple stored values.

---

# 38. Correct Answer Protection

The function computes:

```python
correct_values
```

from the target country.

Any candidate value that is already a valid answer for the target country is removed.

Therefore, a correct answer cannot accidentally reappear as a distractor.

---

# 39. Similarity of a Value

A single answer value may be associated with multiple countries.

For example:

```text
Value X -> country A
          country B
          country C
```

The module computes country similarity for every source country:

\[
S_1,S_2,\ldots,S_k
\]

and assigns:

\[
S_{\text{value}}=\max(S_1,\ldots,S_k)
\]

This is implemented by:

```python
value_scores[value] = max(country_scores)
```

### Interpretation

The value receives the similarity of its **most plausible source country**.

This prevents a shared answer value from being penalized simply because it is also associated with less-similar countries.

---

# 40. Value Distractor Sampling

Once every answer value has a similarity score:

1. the candidate distribution is calibrated;
2. probabilities are calculated;
3. distractor values are sampled without replacement;
4. display values are recovered from the original data.

The returned structure contains:

```python
{
    "distractors": [...],
    "similarity_scores": {...},
    "selection_probabilities": {...},
    "target_similarity": target,
    "fixed_target": fixed_target,
    "candidate_count": len(value_scores),
    "excluded_features": exclusions,
}
```

---

# 41. Display Values vs Normalized Values

The algorithm uses normalized values internally.

For example:

```text
" EUR "
"eur"
"EUR"
```

may all map to:

```text
"eur"
```

for comparison.

However, the final answer should preserve a human-readable representation.

The function therefore reconstructs display values from the original data.

This separates:

```text
comparison representation
```

from:

```text
user-facing representation
```

which is an important data-quality design choice.

---

# 42. Numeric Ranking Candidates

## `select_numeric_ranking_candidates()`

```python
def select_numeric_ranking_candidates(
    df,
    correct_country,
    numeric_column,
    difficulty,
    n_options=4,
    rng=None,
    temperature=DEFAULT_TEMPERATURE,
)
```

This function handles ranking-style questions where answer options are country names but the question is based on a numeric variable.

Examples include:

- population;
- area;
- GDP;
- GDP per capita;
- life expectancy.

---

# 43. Numeric Ranking Logic

The correct country is always included first.

The algorithm then:

1. finds valid countries;
2. removes the correct country;
3. computes numeric similarity;
4. calibrates the target;
5. converts similarity into probabilities;
6. samples `n_options - 1` distractor countries;
7. adds the correct country;
8. shuffles the final options.

The final number of options is:

\[
n_{\text{options}}
\]

with exactly one correct country.

---

# 44. Numeric Difficulty

Numeric similarity is:

\[
S(a,b)=e^{-|\log_{10}(a)-\log_{10}(b)|/\sigma}
\]

Therefore:

### Easy

Prefer countries whose numeric value is relatively far away.

### Hard

Prefer countries whose numeric value is close.

For example, for a population question:

```text
Easy:
Correct = 2 million
Distractor = 100 million
```

is much easier than:

```text
Correct = 2 million
Distractor = 1.9 million
```

The latter requires finer discrimination and therefore represents a harder ranking question.

---

# 45. Final Option Shuffling

After selecting the correct country and distractors:

```python
options = selected + [correct_name]
rng.shuffle(options)
```

This prevents the correct answer from always appearing in a fixed position.

Thus the answer position is randomized independently of the similarity-based selection process.

---

# 46. Complete Architecture

The distractor module can be summarized as:

```mermaid
flowchart TD
    A[Country DataFrame] --> B[Target Country]
    A --> C[Candidate Countries]

    B --> D[Feature Extraction]
    C --> E[Feature Extraction]

    D --> F[Feature-Level Similarity]
    E --> F

    F --> G[Weighted Country Similarity]

    G --> H{Question Type}

    H -->|Country answer| I[Country Distractor Selection]
    H -->|Value answer| J[Value Distractor Selection]
    H -->|Numeric ranking| K[Numeric Ranking Selection]

    I --> L[Difficulty Calibration]
    J --> L
    K --> L

    L --> M[Similarity Target]

    M --> N[Similarity-Based Softmax]
    N --> O[Probability Distribution]

    O --> P[Sampling Without Replacement]

    P --> Q[Defensive Validation]
    Q --> R[Final Options / Distractors]
```

---

# 47. Country Similarity Flowchart

```mermaid
flowchart TD
    A[Country A] --> C[Feature Comparison]
    B[Country B] --> C

    C --> D[Continent]
    C --> E[Region]
    C --> F[Border]
    C --> G[Currency]
    C --> H[Language]
    C --> I[Capital]
    C --> J[Population]
    C --> K[Area]
    C --> L[GDP]
    C --> M[GDP per Capita]
    C --> N[Life Expectancy]

    D --> O[Feature Similarity Scores]
    E --> O
    F --> O
    G --> O
    H --> O
    I --> O
    J --> O
    K --> O
    L --> O
    M --> O
    N --> O

    O --> P[Remove Missing / Excluded Features]
    P --> Q[Renormalize Weights]
    Q --> R[Weighted Similarity]
```

---

# 48. Difficulty Calibration Flowchart

```mermaid
flowchart TD
    A[Candidate Similarity Scores] --> B{Difficulty}

    B -->|Easy| C[25th Percentile]
    B -->|Medium| D[60th Percentile]
    B -->|Hard| E[90th Percentile]

    C --> F[Target Similarity]
    D --> F
    E --> F

    F --> G[Squared Distance from Target]
    G --> H[Temperature Scaling]
    H --> I[Stable Softmax]
    I --> J[Selection Probabilities]
```

---

# 49. Country Distractor Selection Flowchart

```mermaid
flowchart TD
    A[Target Country] --> B[Validate Candidate Pool]
    B --> C[Remove Correct Country]
    C --> D[Remove Missing / Duplicate Names]

    D --> E[Apply Candidate Filter]
    E --> F[Resolve Feature Exclusions]

    F --> G[Calculate Similarity for Each Candidate]
    G --> H[Calibrate Difficulty Target]
    H --> I[Calculate Selection Probabilities]

    I --> J[Sample Without Replacement]
    J --> K[Check Correct Answer Absent]
    K --> L[Check Distractors Unique]
    L --> M[Return Distractors + Diagnostics]
```

---

# 50. Value Distractor Selection Flowchart

```mermaid
flowchart TD
    A[Target Country] --> B[Collect Dataset Values]
    B --> C[Map Values to Source Countries]
    C --> D[Remove Target Country's Correct Values]

    D --> E[Calculate Country Similarity]
    E --> F[Aggregate Similarity per Value]
    F --> G[Use Maximum Source-Country Similarity]

    G --> H[Calibrate Difficulty]
    H --> I[Similarity Softmax]
    I --> J[Sample Values Without Replacement]
    J --> K[Recover Display Values]
    K --> L[Return Value Distractors]
```

---

# 51. Numeric Ranking Flowchart

```mermaid
flowchart TD
    A[Target Country] --> B[Validate Numeric Value]
    B --> C[Build Numeric Candidate Pool]
    C --> D[Remove Correct Country]

    D --> E[Calculate Log-Scale Similarity]
    E --> F[Calibrate Target]
    F --> G[Similarity Softmax]

    G --> H[Sample n-1 Distractors]
    H --> I[Add Correct Country]
    I --> J[Shuffle Options]
    J --> K[Return Options + Diagnostics]
```

---

# 52. Mathematical Summary

The module contains four major mathematical ideas.

## 52.1 Categorical similarity

\[
S(a,b)=
\begin{cases}
1 & a=b\\
0 & a\neq b
\end{cases}
\]

---

## 52.2 Jaccard similarity

\[
J(A,B)=\frac{|A\cap B|}{|A\cup B|}
\]

---

## 52.3 Logarithmic numeric similarity

\[
S(a,b)=
\exp\left(
-\frac{
|\log_{10}(a)-\log_{10}(b)|
}{\sigma}
\right)
\]

---

## 52.4 Weighted country similarity

\[
S(A,B)=
\frac{
\sum_{f\in F}w_fs_f
}{
\sum_{f\in F}w_f
}
\]

---

## 52.5 Percentile-calibrated target

\[
T_d=Q_{p_d}(S)
\]

where:

\[
p_d\in\{0.25,0.60,0.90\}
\]

depending on difficulty.

---

## 52.6 Similarity probability

\[
P_i=
\frac{
\exp\left(
-\frac{(s_i-T)^2}{2\tau^2}
\right)
}{
\sum_j
\exp\left(
-\frac{(s_j-T)^2}{2\tau^2}
\right)
}
\]

where:

- \(s_i\) = candidate similarity;
- \(T\) = target similarity;
- \(\tau\) = temperature.

---

# 53. Relationship Between Difficulty and Distractor Similarity

The module implements a very specific interpretation of difficulty:

\[
\text{difficulty}
\longrightarrow
\text{desired distractor similarity}
\longrightarrow
\text{candidate probability}
\]

Therefore:

```text
Easy
  ↓
lower similarity target
  ↓
more distinguishable distractors
  ↓
easier question
```

while:

```text
Hard
  ↓
higher similarity target
  ↓
more plausible distractors
  ↓
harder question
```

This is an **algorithmic difficulty mechanism**.

It should not be interpreted as proof that humans will always perceive every hard question as harder.

That distinction is important for the project's later statistical validation.

---

# 54. Relationship to the `difficulty.py` Module

The `difficulty.py` module and `distractors.py` have different responsibilities.

## `difficulty.py`

Primarily decides:

- which difficulty level is targeted;
- which question template is eligible;
- which question type is probabilistically selected.

## `distractors.py`

Primarily decides:

- which answer candidates are plausible;
- how similar those candidates are to the correct country;
- how difficulty maps to similarity;
- which distractors are sampled.

The relationship is approximately:

```text
difficulty.py
      |
      | target difficulty
      v
question template
      |
      v
distractors.py
      |
      | similarity-controlled options
      v
complete question
```

---

# 55. Important Distinction: Intended vs Observed Difficulty

The distractor module controls **intended algorithmic difficulty**.

It does not directly measure:

- human accuracy;
- response time;
- perceived difficulty;
- item discrimination;
- human ability.

Therefore, a hard target such as:

\[
T=0.85
\]

means that the algorithm is intentionally selecting highly similar candidates.

It does not mathematically guarantee that:

\[
P(\text{human incorrect})
\]

will be higher.

Those empirical claims require human-response data and statistical analysis.

---

# 56. Relationship to Statistical Validation

The project's statistical validation can evaluate whether the algorithm actually produces ordered similarity distributions.

A typical hypothesis is:

\[
\mu_{\text{easy}}
<
\mu_{\text{medium}}
<
\mu_{\text{hard}}
\]

for an appropriate question-level similarity measure.

The distractor algorithm provides the mechanism that generates this intended ordering.

The statistical-validation layer determines whether the generated dataset actually exhibits the expected ordering.

Thus:

```text
Algorithm
   |
   v
Generate questions
   |
   v
Measure observed similarity
   |
   v
Descriptive statistics
   |
   v
Omnibus tests
   |
   v
Pairwise comparisons
   |
   v
Effect sizes
   |
   v
Evidence about difficulty ordering
```

---

# 57. Why Question-Level Aggregation Matters

A single question may contain multiple distractors.

For example:

```text
Question
├── Distractor 1
├── Distractor 2
└── Distractor 3
```

The three distractor similarities are not three independent questions.

If the statistical analysis treats them as independent observations, it risks pseudo-replication.

A more appropriate approach is to aggregate the distractor similarities to a **question-level statistic**, such as the mean similarity of the selected distractors.

For question \(q\):

\[
\bar S_q
=
\frac{1}{k}
\sum_{j=1}^{k}S_{qj}
\]

where \(k\) is the number of distractors.

The question remains the primary observation unit.

This distinction is especially important when validating the generated 7,800-question statistical dataset.

---

# 58. Error Handling

The module performs extensive validation.

## Invalid difficulty

Raises:

```python
ValueError
```

when difficulty is unknown.

---

## Invalid temperature

Raises:

```python
ValueError("Temperature must be positive.")
```

when:

\[
T\le0
\]

---

## Invalid number of distractors

Raises:

```python
ValueError
```

when:

\[
n_{\text{distractors}}<1
\]

---

## Missing required columns

Examples:

```text
country_name missing
answer column missing
numeric column missing
```

cause `ValueError`.

---

## Insufficient candidates

If the candidate pool cannot supply enough unique distractors, the function raises `ValueError`.

---

## Invalid numeric values

Numeric similarity rejects:

- missing;
- non-numeric;
- infinite;
- zero;
- negative values.

---

## Invalid similarity scores

Similarity-based functions require:

\[
0\le S_i\le1
\]

and finite values.

Invalid scores raise `ValueError`.

---

## Unknown excluded features

An exclusion not present in `FEATURE_WEIGHTS` raises `ValueError`.

This is useful because a typo such as:

```python
{"populaton"}
```

will fail loudly instead of silently changing the algorithm.

---

# 59. Reproducibility

Random sampling accepts:

```python
rng: np.random.Generator | None
```

If no generator is supplied:

```python
np.random.default_rng()
```

is created.

For reproducible experiments, the caller can supply a seeded generator:

```python
rng = np.random.default_rng(seed)
```

Then the same dataset, configuration, and seed can reproduce the same sampling sequence.

This is particularly useful for:

- debugging;
- dataset generation;
- statistical experiments;
- sensitivity analysis;
- testing.

---

# 60. Randomness vs Probability

The algorithm is probabilistic, not deterministic.

A candidate with the highest probability is **not guaranteed** to be selected.

Instead:

\[
P_i
\]

determines its chance of being selected.

This is intentional.

A deterministic top-\(k\) strategy would always produce the same distractors for the same target country.

Probability-based sampling introduces controlled diversity while retaining difficulty control.

---

# 61. Why Sampling Without Replacement Is Important

Suppose three distractors are required.

Sampling with replacement could theoretically produce:

```text
France
France
Germany
```

which is invalid for an MCQ.

The module therefore uses:

```python
replace=False
```

This guarantees that the same candidate cannot be selected more than once in a single sampling operation.

---

# 62. Why Similarity Is Weighted

The country representation is heterogeneous.

Some features are:

- categorical;
- set-valued;
- numeric;
- relational.

A single raw distance measure would therefore be inappropriate.

The module instead:

1. computes an appropriate similarity for each feature;
2. places all scores on a common `[0,1]` scale;
3. combines them using domain-specific weights.

This creates a unified country-similarity score.

---

# 63. Why Different Similarity Functions Are Used

A single comparison function would lose information.

### Categorical

Equality is meaningful:

```text
Europe vs Europe
```

### Multi-valued

Overlap is meaningful:

```text
English + French
```

versus:

```text
English + German
```

### Numeric

Relative magnitude is more meaningful than raw difference:

```text
population
GDP
area
```

### Borders

The relationship is naturally binary:

```text
shared border / no shared border
```

The module therefore uses a feature-specific similarity model.

---

# 64. Candidate-Context Adaptation

One of the strongest design features is the use of the actual candidate pool.

Instead of assuming that every country has the same similarity structure, the module calculates:

\[
S=\{s_1,s_2,\ldots,s_n\}
\]

for the actual target country.

The difficulty target is then derived from:

\[
Q_p(S)
\]

This makes the selection context-sensitive.

A country with many geographically and economically similar neighbors can therefore receive a different target than a highly isolated country.

---

# 65. Country-Name vs Value Distractors

The module intentionally separates these two problems.

## Country-name distractors

```text
Country
  ↓
Country similarity
  ↓
Select countries
```

## Value distractors

```text
Country
  ↓
Similar source countries
  ↓
Their answer values
  ↓
Select values
```

This distinction is necessary because the answer space changes.

For example:

```text
capital_to_country
```

has country names as answers.

But:

```text
country_to_currency
```

has currency values as answers.

---

# 66. Scope of the Module

`distractors.py` does **not**:

- create the full question text;
- decide which question template is selected;
- calculate human difficulty;
- evaluate player performance;
- score a player's answer;
- render the Streamlit interface;
- perform final statistical hypothesis testing.

Its scope is focused on:

> **candidate construction, similarity modelling, difficulty calibration, and probabilistic answer-option selection.**

---

# 67. Function Inventory

| Function | Main responsibility |
|---|---|
| `is_missing` | Scalar missing-value detection |
| `normalize_text` | Canonical text normalization |
| `split_values` | Normalize semicolon-separated values |
| `categorical_similarity` | Binary categorical similarity |
| `jaccard_similarity` | Set overlap similarity |
| `numeric_similarity` | Log-scale numeric similarity |
| `border_similarity` | Shared-border similarity |
| `country_similarity_breakdown` | Feature-level similarity vector |
| `get_question_feature_exclusions` | Question-aware feature exclusions |
| `calculate_country_similarity` | Weighted overall country similarity |
| `get_calibrated_target` | Percentile-based difficulty target |
| `similarity_probabilities` | Similarity-to-probability transformation |
| `validate_candidate_pool` | Clean country candidate pool |
| `select_distractors` | Select country-name distractors |
| `select_value_distractors` | Select categorical value distractors |
| `select_numeric_ranking_candidates` | Select numeric-ranking country options |

---

# 68. Complexity

Let:

- \(N\) = number of countries in the dataset;
- \(F\) = number of features;
- \(K\) = number of requested distractors.

For country-name distractors, similarity is calculated for approximately \(N\) candidates.

Because \(F=11\) is fixed:

\[
O(NF)\approx O(N)
\]

The sampling itself is small relative to candidate scoring.

For value distractors, the module may additionally iterate over:

- all countries;
- all answer values;
- source countries associated with each value.

Therefore its practical cost depends on the number of unique answer values and their multiplicities.

For numeric ranking questions, candidate scoring is approximately:

\[
O(N)
\]

because each candidate is compared once using the numeric similarity function.

---

# 69. Memory Considerations

The module operates primarily on:

- a DataFrame;
- temporary candidate DataFrames;
- dictionaries of similarities;
- dictionaries of probabilities.

For example:

```python
similarities
```

stores:

```text
candidate -> similarity
```

and:

```python
probabilities
```

stores:

```text
candidate -> selection probability
```

These structures are intentionally retained because they are also useful for diagnostics and statistical analysis.

---

# 70. Diagnostic Transparency

The return values expose internal information such as:

```text
similarity_scores
selection_probabilities
target_similarity
fixed_target
excluded_features
candidate_count
```

This is valuable for debugging.

For example, if a supposedly hard question receives a very dissimilar distractor, the developer can inspect:

```text
target_similarity
similarity_scores
selection_probabilities
```

rather than treating the generated question as a black box.

This transparency also supports the project's statistical validation workflow.

---

# 71. Design Principles

The module follows several important principles.

## 71.1 Plausibility over randomness

Distractors are not arbitrary wrong answers.

They are selected from structurally plausible alternatives.

---

## 71.2 Difficulty is continuous underneath the labels

Although the application exposes:

```text
easy
medium
hard
```

the underlying mechanism works with continuous similarity scores in:

\[
[0,1]
\]

This gives the system finer control than a purely categorical rule.

---

## 71.3 Relative difficulty

Percentile calibration means difficulty depends on the available candidate pool.

---

## 71.4 Missing-data awareness

Missing values are excluded rather than automatically treated as zero similarity.

---

## 71.5 Question-context awareness

Features already revealed by the question can be excluded.

---

## 71.6 Controlled randomness

Probability-based sampling creates variety without abandoning difficulty control.

---

## 71.7 Defensive validation

The module checks both input assumptions and final outputs.

---

# 72. Example Conceptual Execution

Consider a country-to-country question.

Suppose:

```text
Correct country = France
Difficulty = hard
Number of distractors = 3
```

The module might conceptually perform:

```text
France
 |
 +--> Candidate countries
 |
 +--> Calculate:
 |      continent similarity
 |      region similarity
 |      border similarity
 |      currency similarity
 |      language similarity
 |      capital similarity
 |      population similarity
 |      area similarity
 |      GDP similarity
 |      GDP-per-capita similarity
 |      life-expectancy similarity
 |
 +--> Exclude question-revealing features
 |
 +--> Weighted similarity
 |
 +--> Candidate similarity distribution
 |
 +--> 90th percentile target
 |
 +--> Softmax around target
 |
 +--> Sample 3 countries
 |
 +--> Validate
 |
 +--> Return distractors
```

The resulting distractors are therefore not simply:

```python
random.sample(countries, 3)
```

They are selected through a structured probabilistic model.

---

# 73. Conceptual Example of Temperature

Suppose the target similarity is:

\[
T=0.80
\]

and three candidates have:

\[
s_1=0.79
\]

\[
s_2=0.60
\]

\[
s_3=0.30
\]

Then:

\[
(s_1-T)^2
\]

is much smaller than:

\[
(s_2-T)^2
\]

and:

\[
(s_3-T)^2
\]

Therefore candidate 1 receives much greater probability.

The temperature determines how strongly the difference matters.

---

# 74. Relationship to the 13 Question Types

The broader quiz system defines 13 supported question templates.

The distractor module is particularly relevant to templates whose answers are:

### Country names

- `capital_to_country`
- `continent_to_country`
- `flag_to_country`

### Country names based on numeric indicators

- `population_ranking`
- `area_ranking`
- `gdp_ranking`
- `gdp_per_capita_ranking`
- `life_expectancy_ranking`

### Non-country categorical values

- `country_to_currency`
- `country_to_languages`

Other templates such as `country_to_capital` require different answer-space construction because the answer options are capital names rather than countries.

The module itself explicitly states that `select_distractors()` is for templates whose answer options are country names and does not generate capital, currency, continent, or numeric answer options.

---

# 75. Testing Strategy

Tests for this module should verify both mathematical correctness and MCQ validity.

## Utility tests

Test:

- missing-value detection;
- text normalization;
- multi-value splitting.

## Similarity tests

Test:

- categorical match = 1;
- categorical mismatch = 0;
- identical sets = 1;
- disjoint sets = 0;
- numeric identical values = 1;
- invalid numeric values;
- shared borders;
- missing border data.

## Weighted similarity tests

Test:

- same-country identity = 1;
- excluded features;
- missing features;
- weight renormalization;
- score range.

## Calibration tests

Test:

- correct percentile mapping;
- invalid difficulty;
- empty candidate set;
- invalid similarity values.

## Probability tests

Test:

- probabilities sum to 1;
- target-near candidates receive higher probability;
- invalid temperature;
- invalid similarity values.

## Distractor tests

Test:

- correct answer is never selected;
- distractors are unique;
- requested number is returned;
- insufficient candidates raise an error;
- seeded RNG produces reproducible results.

---

# 76. Statistical Properties Worth Monitoring

The following properties are especially important for empirical validation.

## 76.1 Score range

Every valid similarity should satisfy:

\[
0\le S\le1
\]

---

## 76.2 Probability normalization

For \(n\) candidates:

\[
\sum_{i=1}^{n}P_i=1
\]

up to floating-point precision.

---

## 76.3 Difficulty ordering

A central expected relationship is:

\[
S_{\text{easy}}
<
S_{\text{medium}}
<
S_{\text{hard}}
\]

when similarity is used as the observed difficulty proxy.

---

## 76.4 Target achievement

Observed selected similarity should be reasonably close to the requested/calibrated target.

However, because sampling is probabilistic, exact equality is not expected.

---

## 76.5 Diversity

Randomized sampling should prevent every target country from receiving exactly the same distractor set across independent runs when different random seeds are used.

---

# 77. Important Interpretation of the Difficulty Model

The module contains both:

```python
DIFFICULTY_TARGETS
```

and:

```python
DIFFICULTY_PERCENTILES
```

These serve different purposes.

### Fixed target

```text
easy   = 0.15
medium = 0.50
hard   = 0.85
```

provides a conceptual global difficulty scale.

### Percentile target

```text
easy   = 25th percentile
medium = 60th percentile
hard   = 90th percentile
```

adapts that scale to the actual candidate distribution.

The current `select_distractors()` and numeric/value selection functions use calibrated targets by default where implemented.

This means the actual generated similarity can depend on the candidate distribution, not just the nominal fixed difficulty value.

---

# 78. Why the Model Uses Squared Distance

The probability model uses:

\[
(s_i-T)^2
\]

rather than:

\[
|s_i-T|
\]

The squared distance penalizes larger deviations increasingly strongly.

For example:

\[
0.1^2=0.01
\]

while:

\[
0.3^2=0.09
\]

Thus a candidate three times as far from the target receives a nine-times larger squared deviation before temperature scaling.

This creates a smooth, symmetric preference around the target.

---

# 79. Why the Model Is Symmetric Around the Target

Because:

\[
(s_i-T)^2=(T-s_i)^2
\]

a candidate at:

\[
T-0.1
\]

and one at:

\[
T+0.1
\]

receive the same similarity-based preference.

The mechanism therefore cares about **distance from the target**, not whether the candidate is above or below it.

---

# 80. Boundary Considerations

Similarity is constrained to:

\[
[0,1]
\]

and difficulty targets are also constrained to:

\[
[0,1]
\]

This makes the probability model well-defined.

The module explicitly validates this range.

For numeric similarity, positivity of the original values is additionally required because:

\[
\log_{10}(x)
\]

is only defined for:

\[
x>0
\]

in the real-valued formulation used here.

---

# 81. Module-Level System Boundary

A useful way to understand `distractors.py` is:

```text
                 QUESTION GENERATOR
                        |
                        | target country
                        | question type
                        | difficulty
                        v
                +------------------+
                |   distractors.py |
                +------------------+
                   |      |      |
                   |      |      |
                   v      v      v
              Country   Value   Numeric
              Options   Options  Options
                   \      |      /
                    \     |     /
                     v    v    v
                    Final Options
                         |
                         v
                  Complete MCQ
```

The module therefore acts as the **option-selection engine**.

---

# 82. Summary of the Algorithm

The complete country-based distractor algorithm is:

1. Identify the correct country.
2. Validate the candidate dataset.
3. Remove the correct country.
4. Remove invalid and duplicate candidates.
5. Determine question-type feature exclusions.
6. Calculate feature-level similarities.
7. Combine them using weighted similarity.
8. Remove missing/excluded features from the active calculation.
9. Renormalize active weights.
10. Construct the candidate similarity distribution.
11. Determine the target similarity from the requested difficulty.
12. Convert target distance into sampling probabilities.
13. Sample without replacement.
14. Validate the sampled distractors.
15. Return distractors together with diagnostic metadata.

In mathematical form:

\[
\text{Country data}
\rightarrow
\text{feature similarities}
\rightarrow
\text{weighted similarity}
\rightarrow
\text{difficulty target}
\rightarrow
\text{softmax probabilities}
\rightarrow
\text{sampling}
\rightarrow
\text{MCQ options}
\]

---

# 83. Key Takeaways

The most important concepts in `distractors.py` are:

1. **Feature-specific similarity**
   - Categorical, set-valued, numeric, and border features are handled differently.

2. **Weighted country similarity**
   - Eleven country attributes are combined into a single score.

3. **Question-aware exclusions**
   - Information already revealed by the question can be excluded from distractor construction.

4. **Logarithmic numeric similarity**
   - Numeric features are compared by relative magnitude rather than raw difference.

5. **Percentile-based difficulty calibration**
   - Difficulty adapts to the actual candidate pool.

6. **Similarity-based softmax**
   - Candidates near the target similarity receive higher selection probability.

7. **Sampling without replacement**
   - Prevents duplicate answer options.

8. **Correct-answer protection**
   - The correct answer is explicitly removed and checked again after sampling.

9. **Diagnostic transparency**
   - Similarity scores, probabilities, targets, exclusions, and candidate counts are returned.

10. **Separation of concerns**
    - The module selects plausible answer options; other modules handle question templates, scoring, UI, and statistical validation.

The resulting architecture provides a principled bridge between **country data**, **algorithmic question difficulty**, and **probabilistic distractor generation** while keeping the process inspectable and reproducible.