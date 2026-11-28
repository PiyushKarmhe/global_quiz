# Analysis Module

## Overview

`analysis.py` is the central statistical-analysis module of the **Around the Globe Quiz** project. It provides reusable, UI-independent functions for evaluating both the generated question bank and real player responses.

The module deliberately keeps statistical logic outside the Streamlit interface. The UI can call these functions, display their returned `DataFrame`/dictionary results, and build charts or tables without implementing statistical procedures itself.

The module has two major responsibilities:

1. **Algorithmic question-generation validation**
   - generated-dataset quality checks
   - similarity-based difficulty analysis
   - ranking-based difficulty analysis
   - calibration against intended difficulty targets
   - effect-size estimation
   - multiple-testing correction
   - post-hoc pairwise comparisons
   - monotonic difficulty-ordering checks

2. **Human-response analysis**
   - descriptive player performance
   - performance by difficulty
   - performance by question type
   - exploratory hypothesis tests
   - question/item-level analysis

---

## File Location

```text
src/around_globe/analysis.py
```

The module is imported by the application's analysis/visualization layer rather than being responsible for rendering UI components itself.

---

## Design Principle

The central design principle is **separation of statistical logic from presentation**.

```text
                         ┌─────────────────────────┐
                         │       Streamlit UI      │
                         │  tables / charts / UX   │
                         └────────────┬────────────┘
                                      │ calls
                                      ▼
                         ┌─────────────────────────┐
                         │       analysis.py       │
                         │ statistical calculations│
                         └────────────┬────────────┘
                                      │
                    ┌─────────────────┴─────────────────┐
                    ▼                                   ▼
          ┌───────────────────┐               ┌───────────────────┐
          │ Generated Dataset │               │ Human Responses   │
          │ 7,800 questions   │               │ empirical records │
          └───────────────────┘               └───────────────────┘
```

This makes the statistical procedures reusable from the UI, notebooks, scripts, tests, and future reporting workflows.

---

# 1. Statistical Scope

The generated statistical dataset contains the planned combinations of:

- 13 question types
- 3 requested difficulty levels
- 200 generated questions per question-type/difficulty cell

This gives an expected total of:

$$
13 \times 3 \times 200 = 7{,}800
$$

questions.

The analysis module separates the generated question types into two families because their difficulty diagnostics are fundamentally different.

### Similarity-based question types

```python
SIMILARITY_QUESTION_TYPES = [
    "country_to_capital",
    "capital_to_country",
    "continent_to_country",
    "country_to_currency",
    "country_to_languages",
    "flag_to_country",
    "country_to_borders",
]
```

For these question types, difficulty is evaluated primarily through the similarity of the distractors to the correct answer.

### Ranking-based question types

```python
RANKING_QUESTION_TYPES = [
    "population_ranking",
    "area_ranking",
    "gdp_ranking",
    "gdp_per_capita_ranking",
    "life_expectancy_ranking",
]
```

For ranking questions, the module uses the nearest distractor's logarithmic distance from the correct value.

Together they form:

```python
ALL_QUESTION_TYPES = (
    SIMILARITY_QUESTION_TYPES + RANKING_QUESTION_TYPES
)
```

---

# 2. Difficulty Definitions

The module evaluates three requested difficulty levels:

```python
DIFFICULTIES = ["easy", "medium", "hard"]
```

For similarity-based questions, the intended similarity targets are:

| Difficulty | Target similarity |
|---|---:|
| Easy | 0.15 |
| Medium | 0.50 |
| Hard | 0.85 |

These values are stored in:

```python
SIMILARITY_TARGETS = {
    "easy": 0.15,
    "medium": 0.50,
    "hard": 0.85,
}
```

Calibration is considered within tolerance when the observed similarity is no more than `0.10` away from the intended target:

```python
CALIBRATION_TOLERANCE = 0.10
```

Therefore, for a target $T$ and observed similarity $S$, the question achieves the calibration target when:

$$
|S-T| \le 0.10
$$

---

# 3. Dependencies

The module uses the following statistical/data-science libraries:

- `numpy`
- `pandas`
- `scipy`
- `statsmodels`

Important statistical components include:

- `scipy.stats` for Levene tests, t-tests, Kruskal-Wallis tests, F-tests, chi-square tests, and Spearman correlations.
- `statsmodels.formula.api.ols` for classical ANOVA models.
- `statsmodels.stats.anova.anova_lm` for ANOVA tables.
- `statsmodels.stats.multitest.multipletests` for FDR and Holm corrections.
- `statsmodels.stats.proportion.proportion_confint` for Wilson confidence intervals.
- `statsmodels.stats.oneway.anova_oneway` for Welch ANOVA.

---

# 4. Paths and Input Files

The module determines the project root using:

```python
PROJECT_ROOT = Path(__file__).resolve().parents[2]
```

Reports are stored in:

```python
REPORTS_DIR = PROJECT_ROOT / "reports"
```

The generated statistical dataset is expected at:

```text
reports/statistical_question_dataset.csv
```

and is represented by:

```python
STATISTICAL_DATASET_PATH
```

The precomputed dataset summary is expected at:

```text
reports/statistical_question_dataset_summary.csv
```

and is represented by:

```python
STATISTICAL_SUMMARY_PATH
```

The functions also accept alternative paths where appropriate, which makes the module usable with test fixtures or alternative datasets.

---

# 5. Generic Helper Functions

## `_numeric(series)`

```python
def _numeric(series: pd.Series) -> pd.Series:
```

Safely converts a pandas Series to numeric values.

Invalid values are converted to `NaN` using:

```python
pd.to_numeric(series, errors="coerce")
```

This is important because statistical functions should operate on numerical observations rather than fail because of a malformed string or missing value.

---

## `_safe_float(value)`

```python
def _safe_float(value) -> float | None:
```

Attempts to convert a single value to `float`.

Invalid values, `None`, and missing values return `None` rather than raising an exception.

This helper is primarily useful when processing ranking diagnostics containing optional values.

---

## `_format_p_value(value)`

```python
def _format_p_value(value: float | None) -> str:
```

Formats statistical p-values for readable presentation.

The formatting rule is:

- `p < 0.001` → scientific notation
- otherwise → four decimal places
- missing values → `—`

This function is a presentation helper rather than a statistical calculation.

---

## `_group_values(df, value_column, question_type)`

Returns three numerical groups corresponding to:

1. Easy
2. Medium
3. Hard

for a specified question type and measurement column.

Missing/non-numeric observations are removed before testing.

This helper is used by the similarity and ranking omnibus analyses.

---

# 6. Effect Sizes

## `_classical_anova_effect_sizes(...)`

This function calculates two classical one-way ANOVA effect sizes:

- eta-squared $\eta^2$
- omega-squared $\omega^2$

The fitted model is:

$$
Y = \text{difficulty} + \varepsilon
$$

implemented using:

```python
ols(
    f"{value_column} ~ C(requested_difficulty)",
    data=subset,
).fit()
```

### Eta-squared

The module calculates:

$$
\eta^2 = \frac{SS_{between}}{SS_{total}}
$$

It describes the proportion of observed variance attributable to the difficulty grouping in the classical ANOVA decomposition.

### Omega-squared

The module calculates:

$$
\omega^2
=
\frac{SS_{between}-df_{between}MS_{error}}
     {SS_{total}+MS_{error}}
$$

Omega-squared provides a less upward-biased estimate of explained variance than eta-squared.

If fewer than three usable observations are available, both effect sizes are returned as `NaN`.

---

## `_epsilon_squared(h_statistic, n, k)`

Calculates the Kruskal-Wallis epsilon-squared effect size:

$$
\epsilon^2
=
\frac{H-k+1}{n-k}
$$

where:

- $H$ is the Kruskal-Wallis statistic,
- $n$ is the total sample size,
- $k$ is the number of groups.

For the difficulty analyses, $k=3$.

---

# 7. Dataset Loading

## `load_statistical_dataset(path=None)`

Loads the generated statistical question dataset.

By default it reads:

```text
reports/statistical_question_dataset.csv
```

The function explicitly checks whether the file exists and raises `FileNotFoundError` when it does not.

The dataset is loaded using:

```python
pd.read_csv(dataset_path, low_memory=False)
```

The documented expected size is 7,800 generated questions.

---

## `load_statistical_summary(path=None)`

Loads the precomputed statistical dataset summary.

Unlike the main dataset loader, absence of the summary file is not treated as an error. The function returns an empty `DataFrame` instead.

This allows the UI to remain operational when the optional summary artifact has not yet been generated.

---

# 8. Generated Dataset Quality Analysis

## `get_data_quality_summary(df)`

Provides high-level validation metrics for the generated question dataset.

The returned dictionary includes:

| Metric | Meaning |
|---|---|
| `rows` | Number of generated records |
| `columns` | Number of columns |
| `question_types` | Number of distinct question types |
| `difficulty_levels` | Number of distinct requested difficulty labels |
| `expected_cell_count` | Expected observations per type/difficulty cell: 200 |
| `all_cells_have_200` | Whether every cell contains exactly 200 records |
| `difficulty_label_match_rate` | Proportion whose difficulty label matches the generator diagnostic |
| `resolved_targets` | Number of successfully resolved target countries |
| `unresolved_targets` | Number of unresolved target countries |
| `target_resolution_rate` | Proportion of successfully resolved targets |
| `unique_target_countries` | Number of unique target countries |
| `missing_target_country` | Missing target-country count |
| `duplicate_question_ids` | Duplicate experiment question IDs |
| `duplicate_generator_ids` | Duplicate generator question IDs |
| `valid_similarity_questions` | Questions with valid mean distractor similarity |
| `similarity_target_achieved` | Questions within calibration tolerance |
| `similarity_target_not_achieved` | Questions outside calibration tolerance |
| `resolution_counts` | Counts by target-country resolution status |

This function therefore acts as the first diagnostic layer before inferential testing.

---

## `get_cell_counts(df)`

Returns the number of generated questions for every combination of:

```text
question_type × requested_difficulty
```

The returned columns are:

```text
question_type
requested_difficulty
n
```

For the intended 7,800-question design, each of the 39 cells should contain:

$$
200
$$

observations.

---

# 9. Similarity-Based Difficulty Analysis

The similarity analysis is designed for question types where distractor similarity is a meaningful measure of algorithmic difficulty.

The principal question is whether generated similarity increases systematically from Easy to Medium to Hard.

The intended ordering is:

$$
\text{Easy} < \text{Medium} < \text{Hard}
$$

where the value represents mean distractor similarity.

---

## `get_similarity_descriptive_statistics(df)`

Calculates descriptive statistics for:

```text
mean_distractor_similarity
```

within each question-type/difficulty cell.

Returned statistics include:

- `n`
- `mean`
- `median`
- `sd`

The standard deviation is pandas' sample standard deviation.

The analysis excludes question types outside `SIMILARITY_QUESTION_TYPES` and removes missing similarity values.

---

# 10. Similarity Omnibus Testing

## `get_similarity_omnibus_results(df)`

Performs a complete omnibus comparison for each similarity-based question type.

The procedure includes:

1. Levene/Brown-Forsythe variance test
2. Classical one-way ANOVA
3. Welch ANOVA
4. Kruskal-Wallis test
5. Selection of a primary test
6. Effect-size calculation
7. FDR correction across question types

### Step 1 — Levene/Brown-Forsythe test

The function uses:

```python
stats.levene(*groups, center="median")
```

Using the median makes this a Brown-Forsythe-style robustness variant.

The variance assumption is treated as satisfied when:

$$
p \ge 0.05
$$

### Step 2 — Classical ANOVA

The classical model is:

$$
Y_{q} = \mu + \alpha_d + \varepsilon_q
$$

where the factor is `requested_difficulty`.

### Step 3 — Welch ANOVA

Welch ANOVA is calculated regardless of the Levene result so that its result is available for reporting.

It is particularly relevant when equal variance cannot reasonably be assumed.

### Step 4 — Kruskal-Wallis

A non-parametric omnibus test is also calculated:

```python
stats.kruskal(*groups)
```

This provides a rank-based robustness comparison against the parametric analyses.

### Primary-test rule

The selected primary test is:

```text
Levene p >= 0.05  →  One-way ANOVA
Levene p <  0.05  →  Welch ANOVA
```

The corresponding p-value is stored as `primary_p_value`.

### Returned fields

The result contains:

- `question_type`
- `levene_statistic`
- `levene_p_value`
- `equal_variance_assumption`
- `anova_p_value`
- `welch_statistic`
- `welch_p_value`
- `kruskal_h`
- `kruskal_p_value`
- `primary_test`
- `primary_p_value`
- `eta_squared`
- `omega_squared`
- `epsilon_squared`
- `p_value_fdr`
- `significant_fdr`

---

# 11. Multiple-Testing Correction for Omnibus Results

Because multiple question types are tested, the module applies the Benjamini-Hochberg false-discovery-rate procedure:

```python
multitest.multipletests(
    result["primary_p_value"],
    alpha=0.05,
    method="fdr_bh",
)
```

The adjusted p-value is stored as:

```text
p_value_fdr
```

and the corresponding significance decision as:

```text
significant_fdr
```

This prevents interpreting a collection of unadjusted p-values as though only one hypothesis had been tested.

---

# 12. Similarity Post-Hoc Analysis

## `get_similarity_posthoc_results(df)`

If the omnibus analysis identifies differences across difficulty levels, pairwise comparisons help identify where those differences occur.

The three comparisons are:

1. Easy vs Medium
2. Easy vs Hard
3. Medium vs Hard

Each comparison uses an independent-samples Welch t-test:

```python
stats.ttest_ind(
    group_a,
    group_b,
    equal_var=False,
)
```

The three raw p-values within each question type are then corrected using Holm's step-down procedure.

Returned fields include:

- `question_type`
- `comparison`
- `t_statistic`
- `raw_p_value`
- `p_value_holm`
- `significant_holm`

The Holm correction controls family-wise error more conservatively than leaving the three pairwise tests unadjusted.

---

# 13. Similarity Ordering

## `get_similarity_ordering(df)`

Checks whether the observed mean similarity follows the intended sequence:

$$
\bar S_{Easy}<\bar S_{Medium}<\bar S_{Hard}
$$

The function first obtains descriptive means and reshapes them into one row per question type.

The central diagnostic is:

```python
(pivot["easy"] < pivot["medium"])
& (pivot["medium"] < pivot["hard"])
```

The returned table contains:

```text
question_type
easy_mean
medium_mean
hard_mean
monotonic_easy_medium_hard
```

This is an ordering diagnostic, not a significance test.

A monotonic pattern can occur without statistically significant differences, and statistically significant differences do not by themselves establish the exact intended ordering.

---

# 14. Calibration Analysis

## `get_calibration_results(df)`

Compares observed mean distractor similarity with the intended target for each difficulty level.

For every question:

$$
E_q = |S_q-T_q|
$$

where:

- $S_q$ = observed mean distractor similarity
- $T_q$ = intended target similarity
- $E_q$ = absolute calibration error

The target is assigned using:

```python
requested_difficulty.map(SIMILARITY_TARGETS)
```

The function reports, for every question-type/difficulty cell:

- sample size
- observed mean
- observed median
- observed standard deviation
- intended target
- mean absolute error
- mean signed error
- whether the mean absolute error is within the `0.10` tolerance

### Mean signed error

$$
\text{Mean Error}=ar S-T
$$

This distinguishes systematic over-targeting from under-targeting.

### Mean absolute error

$$
MAE = \frac{1}{n}\sum_{q=1}^{n}|S_q-T_q|
$$

This measures the average magnitude of calibration error without cancellation between positive and negative deviations.

---

## `get_calibration_overall(df)`

Returns overall calibration achievement metrics:

```text
valid_questions
achieved_questions
achievement_rate
```

A question is considered achieved when:

$$
|S_q-T_q|\le0.10
$$

The overall achievement rate is:

$$
\frac{\text{number of achieved valid questions}}
     {\text{number of valid questions}}
$$

If no valid similarity/target pairs exist, the function returns zero valid questions and `NaN` for the achievement rate.

---

# 15. Ranking-Based Difficulty Analysis

Ranking questions do not use distractor similarity in the same way as categorical questions. Instead, difficulty is derived from how close the nearest distractor is to the correct numerical value.

The module uses a logarithmic distance measure already stored in the generated dataset:

```text
option_N_log_distance_from_correct
```

For each question, the smallest distractor distance is selected.

---

## `_nearest_ranking_log_distance(row)`

For a question row, this helper:

1. identifies the correct option number;
2. ignores the correct option;
3. reads the log-distance of each distractor;
4. discards unavailable values;
5. returns the smallest remaining distance.

If no valid distractor distances exist, it returns `NaN`.

The smallest distance represents the closest distractor and therefore the most difficult competing option under this metric.

---

## `add_ranking_difficulty_metric(df)`

Creates a copy of the input DataFrame and adds:

```text
nearest_distractor_log_distance
```

Only ranking question types receive calculated values; other question types remain `NaN`.

The function does not mutate the caller's original DataFrame.

---

# 16. Ranking Descriptive Statistics

## `get_ranking_descriptive_statistics(df)`

Calculates, for every ranking question type and difficulty:

- `n`
- mean
- median
- standard deviation

of:

```text
nearest_distractor_log_distance
```

For the intended difficulty construction, the expected ordering is:

$$
\text{Easy} > \text{Medium} > \text{Hard}
$$

because a larger distance means the nearest distractor is farther away from the correct value.

Thus, easy questions should generally have larger separation, while hard questions should have smaller separation.

---

# 17. Ranking Omnibus Testing

## `get_ranking_omnibus_results(df)`

Runs the same broad inferential framework used for similarity questions, but with the ranking metric:

```text
nearest_distractor_log_distance
```

For each ranking question type, the function calculates:

1. Levene/Brown-Forsythe test
2. classical one-way ANOVA
3. Welch ANOVA
4. Kruskal-Wallis test
5. primary-test selection
6. eta-squared
7. omega-squared
8. epsilon-squared
9. Benjamini-Hochberg FDR correction

The primary-test rule is:

```text
Levene p >= 0.05  →  One-way ANOVA
Levene p <  0.05  →  Welch ANOVA
```

This is the same decision rule used in the similarity analysis.

---

# 18. Ranking Post-Hoc Tests

## `get_ranking_posthoc_results(df)`

Performs the same three pairwise comparisons:

- Easy vs Medium
- Easy vs Hard
- Medium vs Hard

Each uses Welch's independent-samples t-test followed by Holm correction.

The returned result has the same general structure as the similarity post-hoc table.

---

# 19. Ranking Ordering

## `get_ranking_ordering(df)`

Checks whether ranking difficulty follows:

$$
\bar D_{Easy}>\bar D_{Medium}>\bar D_{Hard}
$$

where $D$ is nearest-distractor log distance.

The function returns:

```text
question_type
easy_mean
medium_mean
hard_mean
monotonic_easy_medium_hard
```

Again, this is a descriptive ordering check rather than an inferential test.

---

# 20. Human Response Loading

## `load_human_responses(path)`

Loads the empirical quiz-response CSV.

If the response file does not exist, the function returns an empty `DataFrame` instead of raising an exception. This is useful because a new installation may not have player-response data yet.

When present, two columns receive explicit normalization:

### Response time

```text
response_time_seconds
```

is converted using `_numeric()`.

### Correctness

```text
is_correct
```

is normalized from common textual/numeric encodings:

```text
true / 1 / yes  → True
false / 0 / no  → False
```

This makes empirical CSV files more robust to differences in serialization.

---

# 21. Human Performance by Difficulty

## `get_human_performance_by_difficulty(responses)`

Calculates descriptive player performance separately for:

- Easy
- Medium
- Hard

For each difficulty it reports:

- `n`
- accuracy
- Wilson 95% confidence interval for accuracy
- mean response time
- median response time

### Accuracy

If $n$ attempts contain $x$ correct answers:

$$
\hat p=\frac{x}{n}
$$

### Wilson confidence interval

The module uses `proportion_confint(..., method="wilson")` rather than the simple Wald interval.

Wilson intervals are generally preferable for binomial proportions, especially when sample sizes or proportions make the Wald approximation unstable.

### Response time

Response time is summarized using both mean and median so that the analysis provides a central tendency that is less sensitive to unusually slow responses.

---

# 22. Human Performance by Question Type

## `get_human_performance_by_question_type(responses)`

Aggregates empirical performance by `question_type`.

It reports:

- number of responses
- accuracy
- mean response time
- median response time

Results are sorted by accuracy in ascending order, making lower-performing question types appear first.

This supports identification of question types that may be systematically harder for players.

---

# 23. Exploratory Human Hypothesis Testing

## `get_human_hypothesis_tests(responses)`

Runs a collection of exploratory tests on empirical responses.

The implementation intentionally labels these analyses as **exploratory**. It does not claim a mixed-effects model or other repeated-measures model merely because repeated observations may exist.

The function returns a dictionary containing results for the hypotheses that can be evaluated with the available data.

---

## H1 — Accuracy differs across difficulty

The test is a chi-square test of independence:

```python
stats.chi2_contingency(contingency)
```

The contingency table crosses:

```text
difficulty × is_correct
```

The null hypothesis is that correctness is independent of difficulty.

The alternative is that the distribution of correct/incorrect responses differs by difficulty.

Returned fields include:

- test name
- chi-square statistic
- p-value
- degrees of freedom
- hypothesis description

---

## H2 — Response time differs across difficulty

Response times are divided into Easy, Medium and Hard groups.

First, Levene/Brown-Forsythe is used to evaluate the variance assumption.

If:

$$
p<0.05
$$

Welch ANOVA is used as the reported test.

Otherwise classical one-way ANOVA is used.

This follows the same variance-aware strategy used in the generated-question validation.

The result also retains the Levene p-value so the choice of test is transparent.

---

## H3 — Accuracy differs by question type

A second chi-square test of independence crosses:

```text
question_type × is_correct
```

This evaluates whether the distribution of correct and incorrect responses differs among question types.

---

## H4 — Difficulty and correctness association

Difficulty is encoded ordinally as:

```text
easy   → 1
medium → 2
hard   → 3
```

The module then calculates Spearman's rank correlation with correctness encoded as 0/1.

The intended interpretation is whether increasing requested difficulty is associated with decreasing correctness.

This is an association test, not a causal test.

---

## H5 — Response time and correctness

The module calculates Spearman's rank correlation between:

```text
response_time_seconds
```

and binary correctness.

This evaluates whether response time is associated with correctness.

Again, the result should be interpreted as an association rather than evidence that response time causes correctness or vice versa.

---

# 24. Item-Level Analysis

## `get_item_analysis(responses)`

Aggregates empirical performance at the individual-question level.

The required fields are:

```text
question_id
question_type
difficulty
is_correct
response_time_seconds
```

If these columns are unavailable, the function returns an empty `DataFrame` rather than attempting an incomplete calculation.

Questions are grouped by:

```text
question_id
question_type
difficulty
prompt
```

and the function calculates:

- `attempts`
- `accuracy`
- `mean_response_time`
- `median_response_time`

The output is sorted by:

1. lowest accuracy first;
2. highest attempt count first when accuracy ties.

This makes potentially problematic or difficult individual questions easy to inspect.

---

# 25. Algorithmic Analysis Overview

## `get_algorithmic_overview(df)`

Provides a compact set of headline statistics for an Analysis Overview page.

The function combines results from:

```python
get_similarity_ordering(df)
get_ranking_ordering(df)
get_similarity_omnibus_results(df)
get_ranking_omnibus_results(df)
get_calibration_overall(df)
```

It returns:

| Key | Meaning |
|---|---|
| `dataset_size` | Number of generated questions analyzed |
| `similarity_types` | Number of similarity-based question types |
| `ranking_types` | Number of ranking-based question types |
| `similarity_ordering_success` | Similarity types satisfying Easy < Medium < Hard |
| `similarity_ordering_total` | Total similarity types evaluated |
| `similarity_significant_fdr` | Similarity types significant after FDR correction |
| `similarity_significant_total` | Similarity types with omnibus results |
| `ranking_ordering_success` | Ranking types satisfying Easy > Medium > Hard |
| `ranking_ordering_total` | Total ranking types evaluated |
| `ranking_significant_fdr` | Ranking types significant after FDR correction |
| `ranking_significant_total` | Ranking types with omnibus results |
| `calibration` | Overall similarity-target achievement dictionary |

This function is intended to support a concise dashboard without duplicating statistical logic in the UI.

---

# 26. End-to-End Algorithmic Analysis Flow

```mermaid
flowchart TD
    A[Load statistical_question_dataset.csv] --> B[Data quality validation]
    B --> C{Question type family}

    C -->|Similarity| D[Mean distractor similarity]
    C -->|Ranking| E[Nearest distractor log distance]

    D --> F[Descriptive statistics]
    D --> G[Levene/Brown-Forsythe]
    G --> H{Equal variance?}
    H -->|Yes| I[Classical one-way ANOVA]
    H -->|No| J[Welch ANOVA]
    D --> K[Kruskal-Wallis]
    I --> L[Effect sizes]
    J --> L
    K --> L
    L --> M[FDR correction]
    M --> N[Pairwise Welch tests + Holm correction]
    D --> O[Easy < Medium < Hard ordering]
    D --> P[Calibration against targets]

    E --> Q[Descriptive statistics]
    E --> R[Levene/Brown-Forsythe]
    R --> S{Equal variance?}
    S -->|Yes| T[Classical ANOVA]
    S -->|No| U[Welch ANOVA]
    E --> V[Kruskal-Wallis]
    T --> W[Effect sizes]
    U --> W
    V --> W
    W --> X[FDR correction]
    X --> Y[Pairwise Welch tests + Holm correction]
    E --> Z[Easy > Medium > Hard ordering]
```

---

# 27. End-to-End Human-Response Flow

```mermaid
flowchart TD
    A[Load empirical response CSV] --> B[Normalize response time]
    B --> C[Normalize correctness]
    C --> D[Descriptive analysis]

    D --> E[Performance by difficulty]
    D --> F[Performance by question type]
    D --> G[Item-level analysis]

    C --> H[Exploratory hypothesis tests]
    H --> I[H1 Accuracy × difficulty]
    H --> J[H2 Response time × difficulty]
    H --> K[H3 Accuracy × question type]
    H --> L[H4 Difficulty × correctness]
    H --> M[H5 Response time × correctness]
```

---

# 28. Statistical Decision Structure

The generated-question analysis uses a transparent decision sequence.

```text
                  Variance test
                       │
             ┌─────────┴─────────┐
             │                   │
         p >= .05             p < .05
             │                   │
     Classical ANOVA        Welch ANOVA
             │                   │
             └─────────┬─────────┘
                       │
                Primary p-value
                       │
                 FDR correction
                       │
                Significant? 
                       │
                 Pairwise tests
                       │
                 Holm correction
```

Kruskal-Wallis is calculated in parallel as a non-parametric reference rather than being automatically substituted into the primary-test decision rule.

---

# 29. Statistical Interpretation

The module supports several distinct questions, which should not be conflated.

### Question 1 — Did the generator create different difficulty distributions?

Addressed by:

- descriptive statistics
- ANOVA/Welch ANOVA
- Kruskal-Wallis
- effect sizes
- post-hoc tests

### Question 2 — Did the generated difficulty follow the intended ordering?

Addressed by:

- `get_similarity_ordering()`
- `get_ranking_ordering()`

### Question 3 — Did observed similarity match the numerical target?

Addressed by:

- `get_calibration_results()`
- `get_calibration_overall()`

### Question 4 — Did human players actually experience the questions as different in difficulty?

Addressed by the empirical-response functions, particularly:

- accuracy by difficulty
- response time by difficulty
- exploratory hypothesis tests
- item-level analysis

These are different levels of validation and should not be treated as interchangeable evidence.

---

# 30. Generated Difficulty vs Human-Perceived Difficulty

A particularly important conceptual distinction is that this module evaluates **algorithmic difficulty construction** and **human performance** separately.

For generated questions, a result such as:

$$
\bar S_{Easy}<\bar S_{Medium}<\bar S_{Hard}
$$

shows that the generated similarity metric follows the intended direction.

It does **not** by itself prove that human players find Hard questions harder.

Human difficulty requires empirical evidence such as:

- lower accuracy;
- longer response time;
- or another validated behavioral measure.

Therefore, the project has two validation layers:

```text
Generator validation
        ↓
Does the algorithm construct the intended difficulty?

Human validation
        ↓
Do players actually perform differently across those difficulties?
```

---

# 31. Multiple Testing Strategy

The module uses two distinct multiple-testing corrections because the testing families serve different purposes.

### Benjamini-Hochberg FDR

Used for the collection of primary omnibus p-values across question types.

```python
method="fdr_bh"
```

This controls the expected false-discovery rate.

### Holm correction

Used for the three pairwise comparisons within each question type.

```python
method="holm"
```

This provides family-wise error control for the pairwise comparison family.

The distinction is intentional and should be retained when reporting results.

---

# 32. Assumptions and Robustness

The module does not rely on a single statistical test.

For generated questions, it provides:

- variance testing;
- classical ANOVA;
- Welch ANOVA;
- Kruskal-Wallis;
- effect sizes;
- corrected pairwise tests.

This gives several perspectives on the same difficulty-group comparison.

The use of Welch ANOVA when variance equality is questionable reduces dependence on the equal-variance assumption.

The Kruskal-Wallis result provides a rank-based non-parametric comparison that can be useful when the distributional assumptions of classical ANOVA are questionable.

---

# 33. Missing Data Handling

The module generally handles invalid numerical values using coercion to `NaN` and then excludes them from calculations where appropriate.

Examples include:

```python
pd.to_numeric(..., errors="coerce")
```

and:

```python
.dropna()
```

Functions that cannot meaningfully perform an analysis return an empty DataFrame or a dictionary containing `NaN` values rather than fabricating results.

For example:

- missing statistical dataset → `FileNotFoundError`
- missing optional summary → empty DataFrame
- missing human-response file → empty DataFrame
- missing required item-analysis columns → empty DataFrame
- no valid calibration observations → zero valid questions and `NaN` achievement rate

---

# 34. Important Data Assumptions

The module assumes that the generated statistical dataset contains the fields used by the analysis functions, including fields such as:

```text
question_type
requested_difficulty
mean_distractor_similarity
similarity_target_achieved
target_country_resolution_status
difficulty_label_match
experiment_question_id
generator_question_id
correct_option_number
option_1_log_distance_from_correct
option_2_log_distance_from_correct
option_3_log_distance_from_correct
option_4_log_distance_from_correct
```

Human-response analysis expects fields such as:

```text
question_id
question_type
difficulty
prompt
is_correct
response_time_seconds
```

The exact schema is therefore an important contract between the dataset-generation/logging layers and `analysis.py`.

---

# 35. Why the Question Is the Analysis Unit

For generated questions, the statistical analysis uses one question as the primary observational unit.

This is particularly important for similarity analysis because a question can contain several distractors.

The dataset already provides a question-level summary:

```text
mean_distractor_similarity
```

Using this value avoids treating three distractors from the same question as three independent observations.

The question-level mean is:

$$
\bar S_q
=
\frac{1}{m_q}
\sum_{j=1}^{m_q} S_{qj}
$$

where $m_q$ is the number of valid distractor similarity measurements for question $q$.

This is important because treating individual distractors as independent observations would create pseudo-replication and artificially increase the apparent sample size.

---

# 36. Relationship with Other Project Modules

`analysis.py` does not generate questions or calculate the original difficulty values itself.

Its position in the project is approximately:

```text
countries_master.csv
        │
        ▼
data loading / cleaning
        │
        ▼
question generation
        │
        ├───────────────┐
        ▼               ▼
statistical dataset   empirical logging
        │               │
        └───────┬───────┘
                ▼
          analysis.py
                │
       ┌────────┴────────┐
       ▼                 ▼
algorithmic analysis   human analysis
       │                 │
       └────────┬────────┘
                ▼
            Streamlit UI
```

The module therefore consumes outputs from the generation and empirical-logging layers rather than duplicating their responsibilities.

---

# 37. Recommended Analysis Workflow

A complete analysis should normally proceed in this order.

## Step 1 — Load the generated dataset

```python
from around_globe.analysis import load_statistical_dataset

df = load_statistical_dataset()
```

## Step 2 — Validate data quality

```python
quality = get_data_quality_summary(df)
cell_counts = get_cell_counts(df)
```

## Step 3 — Run similarity diagnostics

```python
similarity_desc = get_similarity_descriptive_statistics(df)
similarity_omnibus = get_similarity_omnibus_results(df)
similarity_posthoc = get_similarity_posthoc_results(df)
similarity_order = get_similarity_ordering(df)
```

## Step 4 — Evaluate calibration

```python
calibration = get_calibration_results(df)
overall_calibration = get_calibration_overall(df)
```

## Step 5 — Run ranking diagnostics

```python
ranking_desc = get_ranking_descriptive_statistics(df)
ranking_omnibus = get_ranking_omnibus_results(df)
ranking_posthoc = get_ranking_posthoc_results(df)
ranking_order = get_ranking_ordering(df)
```

## Step 6 — Produce a compact overview

```python
overview = get_algorithmic_overview(df)
```

## Step 7 — Load empirical responses

```python
responses = load_human_responses(response_path)
```

## Step 8 — Analyze human performance

```python
performance_difficulty = get_human_performance_by_difficulty(responses)
performance_type = get_human_performance_by_question_type(responses)
hypothesis_tests = get_human_hypothesis_tests(responses)
item_analysis = get_item_analysis(responses)
```

---

# 38. Example Analysis Pipeline

```python
from pathlib import Path

from around_globe.analysis import (
    load_statistical_dataset,
    get_data_quality_summary,
    get_similarity_omnibus_results,
    get_similarity_posthoc_results,
    get_similarity_ordering,
    get_calibration_results,
    get_ranking_omnibus_results,
    get_ranking_posthoc_results,
    get_ranking_ordering,
    get_algorithmic_overview,
    load_human_responses,
    get_human_performance_by_difficulty,
    get_human_performance_by_question_type,
    get_human_hypothesis_tests,
    get_item_analysis,
)

# Generated-question analysis
df = load_statistical_dataset()

quality = get_data_quality_summary(df)

similarity_omnibus = get_similarity_omnibus_results(df)
similarity_posthoc = get_similarity_posthoc_results(df)
similarity_order = get_similarity_ordering(df)

calibration = get_calibration_results(df)

ranking_omnibus = get_ranking_omnibus_results(df)
ranking_posthoc = get_ranking_posthoc_results(df)
ranking_order = get_ranking_ordering(df)

overview = get_algorithmic_overview(df)

# Human-response analysis
response_path = Path("data/empirical/quiz_responses.csv")
responses = load_human_responses(response_path)

performance_by_difficulty = get_human_performance_by_difficulty(responses)
performance_by_type = get_human_performance_by_question_type(responses)
hypothesis_tests = get_human_hypothesis_tests(responses)
item_analysis = get_item_analysis(responses)
```

The analysis functions return data structures suitable for direct use by reporting and visualization code.

---

# 39. Output Tables and Their Purpose

The main generated-question outputs can be thought of as follows:

| Analysis | Main question answered |
|---|---|
| Data quality | Is the generated dataset structurally valid? |
| Similarity descriptive statistics | What are the observed similarity distributions? |
| Similarity omnibus | Do difficulty groups differ? |
| Similarity post-hoc | Which difficulty pairs differ? |
| Similarity ordering | Is Easy < Medium < Hard? |
| Calibration | How close are observations to intended targets? |
| Ranking descriptive statistics | What are the observed ranking-distance distributions? |
| Ranking omnibus | Do ranking difficulty groups differ? |
| Ranking post-hoc | Which ranking difficulty pairs differ? |
| Ranking ordering | Is Easy > Medium > Hard? |
| Human difficulty performance | Do players perform differently by difficulty? |
| Human question-type performance | Do players perform differently by question type? |
| Human hypothesis tests | Are the observed associations statistically detectable? |
| Item analysis | Which individual questions are difficult? |

---

# 40. Interpretation of P-Values

A p-value is used here as evidence against the relevant null hypothesis under the assumptions of the selected statistical test.

It should not be interpreted as:

- the probability that the null hypothesis is true;
- the probability that the result occurred by chance;
- the size or practical importance of an effect.

That is why the module reports effect sizes alongside hypothesis-test results.

For generated questions, a statistically significant result should therefore be considered together with:

- mean differences;
- effect sizes;
- confidence/uncertainty where available;
- ordering diagnostics;
- calibration;
- post-hoc comparisons.

---

# 41. Interpretation of Effect Sizes

The module reports:

- eta-squared;
- omega-squared;
- Kruskal-Wallis epsilon-squared.

These quantify the magnitude of group separation rather than merely whether a p-value crosses a threshold.

This is particularly important for the 7,800-question generated dataset because large sample sizes can make small differences statistically detectable.

Therefore, the analysis should distinguish:

```text
Statistical significance
        ≠
Practical significance
```

---

# 42. Interpretation of Calibration

Calibration is not the same as statistical significance.

Suppose a hard target is:

$$
T=0.85
$$

and the observed mean similarity is:

$$
S=0.82
$$

Then:

$$
|0.82-0.85|=0.03
$$

which is within the configured `0.10` tolerance.

Calibration therefore answers a design question:

> How closely does the generated difficulty metric match the target chosen by the question-generation system?

It does not answer whether human players perceive the question as hard.

---

# 43. Interpretation of Ranking Distance

The ranking metric has a different direction from the similarity metric.

For similarity:

```text
larger similarity → harder
```

For nearest-distractor log distance:

```text
smaller distance → harder
```

Therefore the expected ordering is reversed:

```text
Similarity:
Easy < Medium < Hard

Ranking distance:
Easy > Medium > Hard
```

This directional distinction is essential when interpreting tables and charts.

---

# 44. Human-Response Analysis Limitations

The current implementation intentionally uses relatively simple exploratory analyses.

In particular, `get_human_hypothesis_tests()` does not fit a mixed-effects model to account for repeated responses from the same player.

Therefore, when repeated observations per player exist, the results should be described as exploratory rather than as a definitive population-level repeated-measures analysis.

The module explicitly documents this limitation in its function-level description rather than silently presenting a more complex model that it does not actually fit.

---

# 45. Reproducibility

The statistical procedures themselves are deterministic given the same input DataFrame and software/library versions.

The module does not generate random observations during analysis.

Consequently, reproducibility depends primarily on:

- the exact generated dataset;
- the exact empirical response dataset;
- pandas/scipy/statsmodels versions;
- the configured analysis constants.

The generated dataset should therefore be treated as an analysis artifact and preserved alongside the reported statistical results.

---

# 46. Testing Strategy

Testing should verify both numerical correctness and structural behavior.

Recommended tests include:

### Dataset loading

- missing dataset raises `FileNotFoundError`;
- valid CSV loads successfully;
- optional summary returns an empty DataFrame when absent.

### Data quality

- row counts are correct;
- cell counts are correct;
- duplicate IDs are detected;
- target-resolution metrics are calculated correctly.

### Similarity analysis

- Easy/Medium/Hard groups are selected correctly;
- descriptive statistics are correct;
- Levene results are generated;
- primary-test selection follows the variance rule;
- FDR-adjusted values are present;
- Holm-adjusted pairwise results are present;
- ordering is evaluated in the correct direction.

### Calibration

- target values map correctly;
- absolute errors are correct;
- `0.10` tolerance is applied correctly;
- empty valid data is handled safely.

### Ranking analysis

- correct option is excluded from nearest-distractor selection;
- minimum distractor log distance is selected;
- ranking ordering uses `>` rather than `<`;
- omnibus and post-hoc outputs are generated correctly.

### Human analysis

- boolean normalization works for supported encodings;
- response times are converted to numeric;
- Wilson confidence intervals are generated;
- empty datasets return empty results;
- required-column checks work;
- exploratory hypotheses return the expected keys when sufficient data exist.

---

# 47. Error Handling Philosophy

The module uses a combination of explicit exceptions and safe empty-result behavior.

### Explicit failure

The primary generated dataset is mandatory for statistical analysis. Therefore:

```python
load_statistical_dataset()
```

raises `FileNotFoundError` when the dataset is missing.

### Safe absence

Human response data are optional because the quiz may not yet have been played.

Therefore:

```python
load_human_responses(...)
```

returns an empty DataFrame when the file does not exist.

This distinction prevents a missing optional empirical dataset from being treated as a software failure.

---

# 48. Performance Considerations

The generated dataset contains 7,800 rows, which is small enough for the implemented pandas/statsmodels workflow to run comfortably in memory.

The main potentially expensive operations are:

- repeated filtering/grouping;
- OLS model fitting for each question type;
- pairwise statistical tests;
- row-wise ranking-distance extraction.

The ranking-distance function uses a row-wise `.apply()` because the four option-specific diagnostic columns need to be inspected together. For the current dataset size this is acceptable and keeps the logic explicit.

---

# 49. UI Integration

The Streamlit layer should treat `analysis.py` as a statistical service layer.

For example:

```python
quality = get_data_quality_summary(df)
```

can be transformed into metric cards.

Likewise:

```python
similarity_omnibus = get_similarity_omnibus_results(df)
```

can be displayed as a DataFrame or visualized as an effect-size/p-value chart.

The UI should **not** reimplement:

- Levene tests;
- ANOVA selection;
- Welch ANOVA;
- Kruskal-Wallis;
- FDR correction;
- Holm correction;
- calibration calculations;
- ranking-distance extraction.

Keeping those operations here ensures that the notebook, command-line workflow, and UI can use the same definitions.

---

# 50. Suggested Streamlit Page Structure

A natural analysis dashboard can be organized into:

```text
Analysis Overview
│
├── Dataset Quality
│   ├── Rows
│   ├── Cells
│   ├── Resolution rate
│   └── Duplicate diagnostics
│
├── Similarity Difficulty
│   ├── Descriptive statistics
│   ├── Difficulty ordering
│   ├── Omnibus tests
│   ├── Effect sizes
│   ├── Post-hoc tests
│   └── Calibration
│
├── Ranking Difficulty
│   ├── Descriptive statistics
│   ├── Difficulty ordering
│   ├── Omnibus tests
│   ├── Effect sizes
│   └── Post-hoc tests
│
└── Human Performance
    ├── Accuracy by difficulty
    ├── Response time by difficulty
    ├── Accuracy by question type
    ├── Exploratory hypothesis tests
    └── Item analysis
```

This organization follows the actual responsibilities implemented in `analysis.py`.

---

# 51. Important Statistical Caveats

## 51.1 Generated questions are not independent human observations

The generated dataset is an algorithmic validation dataset. Statistical significance describes differences among generated observations under the specified model; it does not automatically generalize to player behavior.

## 51.2 Difficulty labels are requested difficulty levels

`requested_difficulty` represents the difficulty requested from the generation system. The module also evaluates whether the generated numerical diagnostics actually support that intended ordering.

## 51.3 Human difficulty requires empirical evidence

A generated question marked `hard` is not necessarily hard for players. Human accuracy and response time provide a separate validation layer.

## 51.4 Large samples can detect small effects

With thousands of generated questions, very small differences can produce small p-values. Effect sizes and practical magnitude should therefore be reported.

## 51.5 Exploratory human tests are not a complete inferential model

The current human hypothesis tests do not model player-level repeated measurements through mixed-effects methods.

---

# 52. Function Inventory

For quick reference, `analysis.py` exposes the following main functions and helpers.

### General helpers

```text
_numeric
_safe_float
_format_p_value
_group_values
_classical_anova_effect_sizes
_epsilon_squared
```

### Dataset loading

```text
load_statistical_dataset
load_statistical_summary
```

### Data quality

```text
get_data_quality_summary
get_cell_counts
```

### Similarity analysis

```text
get_similarity_descriptive_statistics
get_similarity_omnibus_results
get_similarity_posthoc_results
get_similarity_ordering
```

### Calibration

```text
get_calibration_results
get_calibration_overall
```

### Ranking analysis

```text
_nearest_ranking_log_distance
add_ranking_difficulty_metric
get_ranking_descriptive_statistics
get_ranking_omnibus_results
get_ranking_posthoc_results
get_ranking_ordering
```

### Human-response analysis

```text
load_human_responses
get_human_performance_by_difficulty
get_human_performance_by_question_type
get_human_hypothesis_tests
```

### Item analysis

```text
get_item_analysis
```

### Dashboard summary

```text
get_algorithmic_overview
```

---

# 53. Summary

`analysis.py` is the statistical backbone of the Around the Globe Quiz project.

It provides a unified, reusable implementation for two complementary forms of validation:

### Algorithmic validation

It checks whether the generated question bank:

- has the expected structure;
- contains the expected number of observations;
- produces valid target-country resolutions;
- follows intended similarity-based difficulty ordering;
- follows intended ranking-distance ordering;
- differs across difficulty levels statistically;
- produces meaningful effect sizes;
- remains robust to unequal variances;
- survives multiple-testing correction;
- behaves as expected in pairwise comparisons;
- and is calibrated against its numerical difficulty targets.

### Empirical human validation

It evaluates whether real player responses show differences in:

- accuracy;
- response time;
- question-type performance;
- difficulty-related performance;
- difficulty/correctness association;
- response-time/correctness association;
- and individual-item performance.

The most important architectural property is that all of this statistical logic remains **UI-independent**. The Streamlit interface can therefore present the results without becoming the source of statistical definitions or calculations.

The module consequently provides the bridge between the project's generated-question experiments, empirical quiz-response data, and the final statistical analysis/reporting layer.
