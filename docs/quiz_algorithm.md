# 🧠 How the Quiz Works: Question, Distractor & Scoring Algorithms

This document explains **exactly how one quiz question is produced and scored**, step by step, with the function that does each step, the mathematics, and worked examples for **every one of the 13 question types**.

> It complements the main [`README.md`](README.md) (project overview, setup, structure) and the per-module docs in [`docs/`](docs/).
> Source files covered: `difficulty.py`, `distractors.py`, `question_generator.py`, `quiz_engine.py`, `scoring.py`.

---

## 📑 Contents

1. [The big picture](#1-the-big-picture)
2. [Function map](#2-function-map)
3. [Step 1 – Choose the difficulty](#3-step-1--choose-the-difficulty)
4. [Step 2 – Find eligible question types](#4-step-2--find-eligible-question-types)
5. [Step 3 – Choose the question type](#5-step-3--choose-the-question-type)
6. [Step 4 – Choose the target country (with retry)](#6-step-4--choose-the-target-country-with-retry)
7. [Step 5 – The similarity engine](#7-step-5--the-similarity-engine)
8. [Step 6 – Calibrate and sample distractors](#8-step-6--calibrate-and-sample-distractors)
9. [Step 7 – Per-question-type algorithms (all 13)](#9-step-7--per-question-type-algorithms)
10. [Step 8 – Final validation](#10-step-8--final-validation)
11. [Playing a quiz: `QuizSession`](#11-playing-a-quiz-quizsession)
12. [Scoring system](#12-scoring-system)
13. [Parameter reference](#13-parameter-reference)

---

## How to read the examples

All worked examples use a **16-country illustrative dataset** (France, Germany, Italy, Spain, Switzerland, Belgium, Poland, Brazil, Argentina, Chile, Japan, India, Nigeria, Kenya, Egypt, Australia) with rounded real-world values.

Every probability, target and sampled question below was **produced by running the actual project functions** on that table, not hand-estimated. The real `countries_master.csv` has ~200 countries, so the exact numbers will differ, but the mechanics and formulas are identical. One consequence of the small table: candidate pools have 9–15 countries instead of ~200, so similarity scores are more clustered than they would be in the real data.

---

## 1. The big picture

Every question goes through the same pipeline. Only the *option-building* box differs per question type.

```mermaid
flowchart TD
    S([generate_question]) --> A["choose_difficulty<br/>easy 40% · medium 40% · hard 20%"]
    A --> B["get_eligible_question_types<br/>which of the 13 templates have enough data?"]
    B --> C["get_target_difficulty<br/>easy 0.25 · medium 0.50 · hard 0.85"]
    C --> D["get_question_type_probabilities<br/>softmax on baseline difficulty"]
    D --> E["rng.choice: question type"]
    E --> F["get_answer_column + valid_countries<br/>rows with usable data"]
    F --> G["rng.permutation: random country order"]
    G --> H{"try next country"}
    H --> I["QUESTION_GENERATORS[type]<br/>build prompt, answer, options"]
    I -->|ValueError / KeyError / TypeError| H
    I --> J["validate_question<br/>exactly 4 unique options, answer present"]
    J --> K([question dict])

    subgraph OPT["Inside the option builder"]
      direction TB
      O1["calculate_country_similarity<br/>11 weighted features"] --> O2["get_calibrated_target<br/>percentile of candidate pool"]
      O2 --> O3["similarity_probabilities<br/>Gaussian-shaped softmax"]
      O3 --> O4["rng.choice without replacement<br/>3 distractors"]
    end
    I -.-> OPT
```

**Three layers of randomness, all driven by one seeded `numpy` generator `rng`:**

| Layer | Question answered | Controlled by |
|---|---|---|
| Difficulty | How hard should this question be? | priors 40/40/20 |
| Question type | Which template fits that difficulty? | softmax over *baseline difficulty* |
| Distractors | Which wrong answers fit that difficulty? | softmax over *similarity to the correct answer* |

Because the same `rng` is used throughout, a given seed regenerates the same quiz exactly.

---

## 2. Function map

| Module | Function | What it does |
|---|---|---|
| `question_generator` | `generate_questions(df, n_questions, difficulty, rng)` | Loops `generate_question` to build a whole quiz (IDs 1…n) |
| | `generate_question(df, difficulty, question_type, rng, question_id)` | **Orchestrator**: steps 1–4 and 8 below |
| | `choose_difficulty(rng)` | Samples easy/medium/hard from `DIFFICULTY_PRIORS` |
| | `QUESTION_GENERATORS` | Dispatch table: type name → generator function |
| | `generate_country_to_capital`, `generate_capital_to_country`, `generate_country_to_continent`, `generate_continent_to_country`, `generate_country_to_currency`, `generate_country_to_languages`, `generate_flag_to_country`, `generate_country_to_borders`, `generate_numeric_ranking_question` | One generator per template (the numeric one serves 5 types) |
| | `generate_country_name_options` | Shared helper: country-name distractors + shuffle |
| | `select_numeric_ranking_candidates` | Picks the 4 countries of a ranking question |
| | `sample_unique_options` | Draws distractors uniformly from a candidate list, with checks |
| | `validate_question` | Final structural validation |
| `difficulty` | `QUESTION_TYPES` | Config for 13 templates (columns, baseline difficulty, minimums) |
| | `get_eligible_question_types(df)` | Data-sufficiency check per template |
| | `get_target_difficulty(level)` | `easy/medium/hard` → `0.25/0.50/0.85` |
| | `get_question_type_probabilities(...)` | Softmax over `−\|baseline − target\| / T` |
| | `softmax(logits, temperature)` | Numerically stable softmax |
| `distractors` | `calculate_country_similarity(a, b, exclude_features)` | Weighted, renormalised similarity of two countries ∈ [0,1] |
| | `country_similarity_breakdown(a, b)` | Per-feature similarities |
| | `categorical_similarity`, `jaccard_similarity`, `numeric_similarity`, `border_similarity` | The four feature-level measures |
| | `get_question_feature_exclusions(...)` | Which features are removed for a question type |
| | `validate_candidate_pool(...)` | Removes the correct country, duplicates, filtered-out rows |
| | `get_calibrated_target(sims, difficulty)` | Percentile of the pool's similarities |
| | `similarity_probabilities(sims, difficulty, T, target)` | Gaussian-shaped softmax → probabilities |
| | `select_distractors(...)` | Country-name distractors (full pipeline) |
| | `select_value_distractors(...)` | Currency / language value distractors |
| `quiz_engine` | `QuizSession` | One quiz attempt: progression, answer check, scoring state |
| `scoring` | `get_difficulty_weight`, `calculate_question_points`, `calculate_weighted_score` | Weighted scoring |

---

## 3. Step 1 – Choose the difficulty

**Function:** `choose_difficulty(rng)` in `question_generator.py` (unless the caller passes `difficulty`).

$$
P(\text{easy})=0.40,\qquad P(\text{medium})=0.40,\qquad P(\text{hard})=0.20
$$

The priors are normalised to sum to 1 and sampled with `rng.choice`.
*(`difficulty.py` also has `select_difficulty`, which applies a softmax with temperature to the same priors; at $T=1$ it returns the identical probabilities. The generator uses the simpler `choose_difficulty`.)*

For a 10-question quiz this means on average 4 easy, 4 medium, 2 hard.

---

## 4. Step 2 – Find eligible question types

**Function:** `get_eligible_question_types(df)` in `difficulty.py`.

A template is eligible only if the dataset can actually support it. For each of the 13 entries of `QUESTION_TYPES`:

1. all `required_columns` exist in `df`;
2. at least `min_valid_rows` (4) rows remain after `dropna()` on those columns;
3. the answer column has at least `min_unique_answers` distinct values (4, but 3 for continents), counted differently by column kind:
   - **multi-value** (`currency_codes`, `languages`, `borders`): split on `;`, lower-cased, then counted;
   - **numeric**: `nunique()` of the numeric values;
   - **categorical**: stripped, case-folded, non-empty, `nunique()`;
4. the prompt column has at least 2 distinct values.

This protects the generator from impossible requests (e.g. a dataset in which most countries have no GDP).

---

## 5. Step 3 – Choose the question type

**Functions:** `get_target_difficulty` → `get_question_type_probabilities` → `softmax` (`difficulty.py`).

Each template has a **baseline difficulty** $b_i$ (a design prior). For the requested level the target is $t\in\{0.25,\,0.50,\,0.85\}$. The logit of template $i$ is

$$
z_i=\log(w_i)-\frac{|b_i-t|}{T},\qquad T=0.20,\quad w_i=1\ \text{(default)}
$$

$$
P_i=\frac{e^{z_i}}{\sum_j e^{z_j}}
$$

Templates whose baseline is close to the target get larger probability.

### Worked example (easy, $t=0.25$, all 13 types eligible)

| Type | $b_i$ | $\lvert b_i-t\rvert$ | $z_i=-\lvert b_i-t\rvert/0.2$ | $e^{z_i}$ |
|---|---:|---:|---:|---:|
| `country_to_capital` | 0.25 | 0.00 | 0.00 | 1.000 |
| `capital_to_country` | 0.30 | 0.05 | −0.25 | 0.779 |
| `country_to_continent` | 0.20 | 0.05 | −0.25 | 0.779 |
| `flag_to_country` | 0.30 | 0.05 | −0.25 | 0.779 |
| `country_to_currency` | 0.45 | 0.20 | −1.00 | 0.368 |
| `continent_to_country` | 0.50 | 0.25 | −1.25 | 0.287 |
| `country_to_languages` | 0.50 | 0.25 | −1.25 | 0.287 |
| `country_to_borders` | 0.55 | 0.30 | −1.50 | 0.223 |
| `population_ranking`, `area_ranking`, `life_expectancy_ranking` | 0.65 | 0.40 | −2.00 | 0.135 each |
| `gdp_ranking` | 0.70 | 0.45 | −2.25 | 0.105 |
| `gdp_per_capita_ranking` | 0.75 | 0.50 | −2.50 | 0.082 |
| | | | **Σ** | **5.094** |

So $P(\texttt{country\_to\_capital})=1/5.094=19.6\%$ and $P(\texttt{gdp\_per\_capita})=0.082/5.094=1.6\%$.

### Resulting probabilities for all three levels (all 13 types eligible)

| Type | Baseline | Easy | Medium | Hard | Overall mix* |
|---|---:|---:|---:|---:|---:|
| `country_to_capital` | 0.25 | **19.6 %** | 4.2 % | 1.6 % | 9.8 % |
| `capital_to_country` | 0.30 | 15.3 % | 5.4 % | 2.1 % | 8.7 % |
| `flag_to_country` | 0.30 | 15.3 % | 5.4 % | 2.1 % | 8.7 % |
| `country_to_continent` | 0.20 | 15.3 % | 3.2 % | 1.2 % | 7.7 % |
| `country_to_currency` | 0.45 | 7.2 % | 11.3 % | 4.4 % | 8.3 % |
| `continent_to_country` | 0.50 | 5.6 % | **14.5 %** | 5.6 % | 9.2 % |
| `country_to_languages` | 0.50 | 5.6 % | **14.5 %** | 5.6 % | 9.2 % |
| `country_to_borders` | 0.55 | 4.4 % | 11.3 % | 7.2 % | 7.7 % |
| `population_ranking` | 0.65 | 2.7 % | 6.9 % | 11.8 % | 6.2 % |
| `area_ranking` | 0.65 | 2.7 % | 6.9 % | 11.8 % | 6.2 % |
| `life_expectancy_ranking` | 0.65 | 2.7 % | 6.9 % | 11.8 % | 6.2 % |
| `gdp_ranking` | 0.70 | 2.1 % | 5.4 % | 15.2 % | 6.0 % |
| `gdp_per_capita_ranking` | 0.75 | 1.6 % | 4.2 % | **19.5 %** | 6.2 % |

\* weighted by the 40/40/20 difficulty priors. Computed with `get_question_type_probabilities`; these values depend only on the baselines, not on the data, as long as all 13 types are eligible.

**Reading the table:** easy quizzes are dominated by capitals, flags and continents; hard quizzes by GDP and other numeric rankings. Temperature $T=0.2$ keeps this a *preference*, not a rule, so a hard quiz can still contain a capital question.

---

## 6. Step 4 – Choose the target country (with retry)

**Function:** `generate_question`, after the type is fixed.

1. `get_answer_column(type)` returns the answer column (e.g. `capital`, `gdp_usd`).
2. `valid_countries` = rows with a non-null `country_name` **and** a non-empty answer value.
3. `rng.permutation(valid_countries.index)` shuffles them.
4. For each country in turn, call `QUESTION_GENERATORS[type](df, country, difficulty, rng)`.
5. If the generator raises `ValueError`, `KeyError` or `TypeError` (e.g. too few valid distractors, no border data), **try the next country**.
6. If every country fails, raise a final `ValueError` that reports the last error.

The *target country* is therefore uniformly random among valid rows; difficulty acts on the **options**, not on which country is asked about.

---

## 7. Step 5 – The similarity engine

Most question types (all except `country_to_continent`) build wrong answers by asking: **"which other countries are plausible alternatives to the target country?"** The answer is a similarity score in $[0,1]$ between the target and every candidate.

```mermaid
flowchart LR
    A["target country"] --> C["country_similarity_breakdown"]
    B["candidate country"] --> C
    C --> D["11 feature similarities<br/>some may be None"]
    D --> E["drop None + excluded features"]
    E --> F["renormalise weights"]
    F --> G["calculate_country_similarity<br/>S in 0..1"]
```

### 7.1 The 11 features and their measures

| Feature | Weight | Function | Measure |
|---|---:|---|---|
| `border` | 0.17 | `border_similarity` | 1 if either country lists the other's ISO3 in `borders`, else 0 |
| `continent` | 0.13 | `categorical_similarity` | 1 if equal, else 0 |
| `region` | 0.13 | `categorical_similarity` | 1 if equal, else 0 |
| `currency` | 0.09 | `jaccard_similarity` | overlap of currency-code sets |
| `language` | 0.09 | `jaccard_similarity` | overlap of language sets |
| `capital` | 0.08 | `categorical_similarity` | 1 if identical capital name, else 0 |
| `population` | 0.07 | `numeric_similarity` | log-scale ratio |
| `area` | 0.07 | `numeric_similarity` | log-scale ratio |
| `gdp` | 0.07 | `numeric_similarity` | log-scale ratio |
| `gdp_per_capita` | 0.06 | `numeric_similarity` | log-scale ratio |
| `life_expectancy` | 0.04 | `numeric_similarity` | log-scale ratio |

Weights sum to $1.00$. Geography (border + continent + region = 0.43) dominates, because neighbours and same-region countries are the most convincing wrong answers.

### 7.2 The four measures

**Categorical:** $s=\mathbf 1[a=b]$ after `strip().casefold()`. Returns `None` if either value is missing.

**Jaccard** (sets split on `;`):

$$
J(A,B)=\frac{|A\cap B|}{|A\cup B|}
$$

Example: Switzerland `{german, french, italian, romansh}` vs France `{french}` → $J=1/4=0.25$ (matches the `language: 0.25` in the table below).

**Log-scale numeric** (`sigma = 1`):

$$
S(a,b)=\exp\!\left(-\,\bigl|\log_{10}a-\log_{10}b\bigr|\right)=\left(\frac{\max(a,b)}{\min(a,b)}\right)^{-1/\ln 10}\approx\left(\frac{\max}{\min}\right)^{-0.434}
$$

It compares **ratios**, so 1 M vs 2 M and 100 M vs 200 M are equally similar ($S=0.74$). Non-positive or non-finite values return `None`.

**Border:** 1.0 if adjacent, 0.0 if not, `None` if both countries have no border data or an ISO3 is missing.

### 7.3 Combining: renormalised weighted mean

Let $F$ be the features that are **not missing and not excluded**:

$$
S(A,B)=\frac{\sum_{f\in F} w_f\,s_f}{\sum_{f\in F} w_f}
$$

Two rules in `calculate_country_similarity`:

- **Identity rule:** if both rows have the same ISO3, $S=1.0$ exactly.
- **If $F$ is empty,** $S=0.0$.

Renormalising means a missing GDP *removes evidence* rather than counting as "dissimilar".

### 7.4 Features excluded per question type

A feature that **defines or reveals the answer** is excluded so it cannot also steer the distractors (`get_question_feature_exclusions`, `QUESTION_FEATURE_EXCLUSIONS`):

| Question type | Excluded features | Why |
|---|---|---|
| `country_to_capital` | `capital` | answer is a capital |
| `capital_to_country` | `capital` | the capital is in the question |
| `flag_to_country` | none | flag is not a data feature |
| `continent_to_country` | `continent` (+ candidate filter) | continent is in the question |
| `country_to_borders` | `border` (+ candidate filter) | border defines correctness |
| `country_to_currency`, `country_to_languages` | none | similarity is used to find source countries |

### 7.5 Worked example: France vs Germany

Per-feature scores, computed by `country_similarity_breakdown`:

| Feature | $w_f$ | $s_f$ | $w_f s_f$ |
|---|---:|---:|---:|
| border | 0.17 | 1.000 | 0.1700 |
| continent | 0.13 | 1.000 | 0.1300 |
| region | 0.13 | 1.000 | 0.1300 |
| currency (EUR vs EUR) | 0.09 | 1.000 | 0.0900 |
| language (French vs German) | 0.09 | 0.000 | 0.0000 |
| capital (Paris vs Berlin) | 0.08 | 0.000 | 0.0000 |
| population (68.2 M vs 84.5 M) | 0.07 | 0.911 | 0.0638 |
| area | 0.07 | 0.828 | 0.0580 |
| gdp | 0.07 | 0.845 | 0.0592 |
| gdp_per_capita | 0.06 | 0.928 | 0.0557 |
| life_expectancy | 0.04 | 0.993 | 0.0397 |
| **Σ** | **1.00** | | **0.7963** |

- Full similarity: $S=0.7963/1.00=\mathbf{0.796}$.
- For `country_to_capital` the `capital` feature is excluded, so the weights sum to $0.92$: $S=0.7963/0.92=\mathbf{0.866}$ (this is the 0.866 for Germany in the next section).

Population check: ratio $84.5/68.2=1.239$, $\;|\log_{10}|=0.0931$, $\;S=e^{-0.0931}=0.911$ ✓.

Other pairs vs France (all features): Spain 0.663, Italy 0.667, Switzerland 0.627, Japan 0.267, Kenya 0.200, Brazil 0.195.

---

## 8. Step 6 – Calibrate and sample distractors

Given similarity scores $s_i$ for every candidate, three functions in `distractors.py` pick the distractors.

### 8.1 Calibrated target: `get_calibrated_target`

Instead of using a fixed number, the target is a **percentile of the actual candidate pool**:

$$
t = Q_p(s_1,\dots,s_n),\qquad p_{\text{easy}}=0.25,\; p_{\text{medium}}=0.60,\; p_{\text{hard}}=0.90
$$

($Q_p$ is `numpy.quantile` with linear interpolation.) The fixed targets $0.15 / 0.50 / 0.85$ (`DIFFICULTY_TARGETS`) are still computed and stored in the metadata as `fixed_target`, but all generators call with `calibrate_difficulty=True`, so **the percentile target is the one actually used**.

Why calibrate? Raw similarities are rarely spread over $[0,1]$. In the example below the pool ranges from 0.19 to 0.87; a fixed hard target of 0.85 would favour only Germany and Belgium, while a fixed easy target of 0.15 would be *below every candidate*. A percentile always lands inside the available range.

### 8.2 Probabilities: `similarity_probabilities`

$$
z_i=-\frac{(s_i-t)^2}{2T^2},\qquad P_i=\frac{e^{z_i}}{\sum_j e^{z_j}},\qquad T=0.20
$$

A Gaussian-shaped preference centred on the target: candidates whose similarity is near $t$ are most likely; far ones are suppressed. (Max-subtraction is used for numerical stability.)

### 8.3 Sampling: `rng.choice(..., size=3, replace=False, p=P)`

Three distractors are drawn **without replacement** from $P$, so no duplicates. `select_distractors` finishes with defensive checks (the correct answer is not selected, no duplicates).

### 8.4 Full worked example: "What is the capital of France?"

Pool: the 15 other countries; the `capital` feature is excluded, so the scores below use the weight total 0.92.

**Targets from the percentiles.** Sorted ascending, the 15 scores are
0.185, 0.188, 0.212, 0.214, 0.217, 0.222, 0.226, 0.233, 0.290, 0.392, 0.681, 0.720, 0.725, 0.797, 0.866.

| Level | Index $p\cdot(n-1)$ | Interpolation | Target $t$ |
|---|---|---|---:|
| Easy | $0.25\cdot14=3.5$ | midway between 0.214 and 0.217 | **0.2154** |
| Medium | $0.60\cdot14=8.4$ | $0.290+0.4(0.392-0.290)$ | **0.3309** |
| Hard | $0.90\cdot14=12.6$ | $0.725+0.6(0.797-0.725)$ | **0.7681** |

**Gaussian logits at hard** ($t=0.7681$, $2T^2=0.08$):

- Germany ($s=0.866$): $z=-\dfrac{(0.866-0.7681)^2}{0.08}=-0.120$
- Japan ($s=0.290$): $z=-\dfrac{(0.290-0.7681)^2}{0.08}=-2.857$
- Ratio $e^{-0.120}/e^{-2.857}=e^{2.74}\approx15$ → Germany is ~15× more likely than Japan (17.3 % vs 1.1 % after normalising over all 15).

**Resulting probability of each candidate being drawn first:**

| Candidate | $s$ | Easy | Medium | Hard |
|---|---:|---:|---:|---:|
| Germany | 0.866 | 0.1 % | 0.3 % | **17.3 %** |
| Belgium | 0.797 | 0.1 % | 0.7 % | **19.3 %** |
| Italy | 0.725 | 0.4 % | 1.6 % | **19.0 %** |
| Spain | 0.720 | 0.4 % | 1.6 % | **18.9 %** |
| Switzerland | 0.681 | 0.7 % | 2.3 % | **17.7 %** |
| Poland | 0.392 | 6.9 % | 10.3 % | 3.3 % |
| Japan | 0.290 | 9.6 % | **10.6 %** | 1.1 % |
| Australia / Chile / Argentina / Kenya / Egypt / Brazil | 0.21–0.23 | ≈10 % each | ≈9 % each | ≈0.4–0.5 % |
| Nigeria / India | 0.19 | 10 % | 8 % | 0.3 % |

**Effect on the quiz.** Averaging over 1 500 seeded runs, the mean similarity of the three chosen distractors is **0.244 (easy) → 0.275 (medium) → 0.712 (hard)**.

**Actual seeded questions** (real output of `generate_country_to_capital`):

| Level | Options (shuffled) | Answer |
|---|---|---|
| Hard | Brussels, Rome, Berlin, **Paris** | Paris (wrong ones are capitals of neighbours) |
| Easy | Cairo, Buenos Aires, Warsaw, **Paris** | Paris (wrong ones are from distant countries) |

---

## 9. Step 7 – Per-question-type algorithms

Three families of option builders exist:

```mermaid
flowchart TD
    Q{"question type"} --> F1["A. Similar-country → their capital<br/>country_to_capital"]
    Q --> F2["B. Country-name options<br/>capital_to_country · flag_to_country<br/>continent_to_country · country_to_borders"]
    Q --> F3["C. Value options from similar countries<br/>country_to_currency · country_to_languages"]
    Q --> F4["D. Uniform sample of other continents<br/>country_to_continent"]
    Q --> F5["E. Four countries with close numeric values<br/>5 ranking types"]
    F1 --> S["select_distractors → map to capital"]
    F2 --> S2["select_distractors (+ filter / exclusion)"]
    F3 --> S3["select_value_distractors"]
    F4 --> S4["sample_unique_options"]
    F5 --> S5["select_numeric_ranking_candidates"]
```

Each subsection below follows the same layout: **question → function → how options are chosen → formula → three examples.**

---

### 9.1 `country_to_capital`

> **"What is the capital of *France*?"**

| | |
|---|---|
| Function | `generate_country_to_capital` |
| Correct answer | the target's `capital` |
| Option logic | 1) `select_distractors(question_type="country_to_capital")` picks 3 **countries** by similarity with `capital` excluded; 2) `get_country_row` looks up each country's capital; 3) `sample_unique_options` shuffles the 3 capitals + the correct one |
| Difficulty mechanism | hard → capitals of *neighbouring/similar* countries; easy → capitals of *unrelated* countries |
| Formula | §7.3 for $S$, §8.1 for $t$, §8.2 for $P_i$ |

**Example 1: France at three levels** (full tables in §8.4). Targets 0.2154 / 0.3309 / 0.7681; hard favours Belgium, Italy, Spain, Germany, Switzerland.

**Example 2: seeded outputs**
Hard → *Brussels, Rome, Berlin, Paris* · Easy → *Cairo, Buenos Aires, Warsaw, Paris*.

**Example 3: Spain as target** (capital excluded, 15 candidates). Targets easy 0.2208 / medium 0.3461 / hard 0.6119. Hard probabilities: France 13.6 %, Italy 14.9 %, Germany 13.8 %, Belgium 11.3 %, Poland 10.2 %, and only 1.3 % for India. Spain–France similarity $=0.720$; hard logit $z=-\dfrac{(0.720-0.6119)^2}{0.08}=-0.146$, whereas India $z=-\dfrac{(0.166-0.6119)^2}{0.08}=-2.49$.

---

### 9.2 `capital_to_country`

> **"Which country has *Madrid* as its capital?"**

| | |
|---|---|
| Function | `generate_capital_to_country` → `generate_country_name_options` |
| Correct answer | the target's `country_name` |
| Option logic | `select_distractors(question_type="capital_to_country")`; the options are the 3 country names + the correct one, shuffled |
| Excluded feature | `capital` (it is in the question, so capital-name similarity would be meaningless) |
| Difficulty mechanism | hard → countries similar to Spain (France, Italy…); easy → dissimilar countries |

**Example 1: Spain (full probability table)**

| Candidate | $s$ | Easy | Medium | Hard |
|---|---:|---:|---:|---:|
| France | 0.720 | 0.4 % | 1.5 % | 13.6 % |
| Italy | 0.681 | 0.6 % | 2.1 % | 14.9 % |
| Germany | 0.509 | 3.2 % | 6.2 % | 13.8 % |
| Belgium | 0.449 | 4.7 % | 7.5 % | 11.3 % |
| Poland | 0.425 | 5.4 % | 8.0 % | 10.2 % |
| Argentina / Switzerland / Chile | ≈0.345 | 7.5 % | 8.6 % | ≈6.5 % |
| Japan | 0.275 | 8.8 % | 8.1 % | 3.8 % |
| Kenya / Egypt / Brazil | 0.21–0.23 | ≈9 % | ≈7 % | ≈2.2 % |
| India | 0.166 | 8.8 % | 5.7 % | 1.3 % |

Targets: 0.2208 / 0.3461 / 0.6119.

**Example 2: Poland**: Poland has fewer close relatives, so the pool is flatter. Targets 0.2177 / 0.3035 / **0.4229**. Even "hard" settles at a moderate similarity (best candidate Germany, 0.574, is only 6.8 % likely at hard because the target is lower, while Spain/Italy ≈ 9.1 %). **The percentile target adapts to what is available.**

**Example 3: seeded hard output for Spain** (target 0.6119): *Chile, **Spain**, Germany, France*.

---

### 9.3 `flag_to_country`

> **"Which country does this flag represent?"** (the flag image comes from `metadata["flag_url"]`)

| | |
|---|---|
| Function | `generate_flag_to_country` → `generate_country_name_options` |
| Option logic | identical to 9.2 but **no feature is excluded** |
| Difficulty mechanism | hard → look-alike *countries by data similarity* (not literal flag similarity) |

> ⚠️ The model does not compare flag images. "Similar" means similar in the 11 data features, which is a reasonable proxy for neighbours and regional peers but not a visual measure.

**Example 1: Belgium** (targets 0.1461 / 0.2582 / 0.6659)

| Candidate | $s$ | Easy | Medium | Hard |
|---|---:|---:|---:|---:|
| France | 0.733 | 0.1 % | 0.6 % | **21.9 %** |
| Germany | 0.733 | 0.1 % | 0.6 % | **21.9 %** |
| Switzerland | 0.565 | 1.1 % | 2.9 % | **20.4 %** |
| Spain / Italy | 0.41 | 3.9 % | 6.9 % | 10.4 % |
| Poland | 0.341 | 6.0 % | 8.6 % | 6.2 % |
| Brazil / Nigeria / Kenya | ≈0.136 | ≈9.5 % | ≈7.8 % | 0.7 % |
| India | 0.103 | 9.4 % | 6.9 % | 0.4 % |

Check for France at hard: $z=-\dfrac{(0.733-0.6659)^2}{0.08}=-0.056$.

**Example 2: Argentina**: only Chile (0.755) and Brazil (0.643) are close; targets 0.1879 / 0.2106 / **0.5133**. At hard, Brazil 14.9 %, Spain 11.5 %, Chile 8.9 %. Because the hard target (0.513) is *between* the close pair and the rest, Spain also appears. This is a realistic mixed set.

**Example 3: seeded outputs for Belgium**
Hard → *Switzerland, **Belgium**, Germany, France* · Easy → *Kenya, **Belgium**, Brazil, Switzerland*.

---

### 9.4 `country_to_continent`

> **"Which continent is *Kenya* located in?"**

| | |
|---|---|
| Function | `generate_country_to_continent` |
| Option logic | `get_unique_values(df, "continent")` → `sample_unique_options` draws **3 other continents uniformly** and shuffles with the correct one |
| Difficulty mechanism | **none at the distractor level.** The code comment explains: continents are too few for a meaningful similarity gradient. Difficulty only affects *whether this type is selected* (§5) and the *score weight* (§12) |

**Formula.** With $K$ distinct continent labels in the dataset, each wrong continent is equally likely:

$$
P(\text{a given wrong continent appears})=\frac{3}{K-1}
$$

**Example 1: $K=5$** (the mini table): each wrong option appears with $3/4=75\%$.
**Example 2: $K=6$**: $3/5=60\%$.
**Example 3: $K=7$**: $3/6=50\%$.
(Use the number of distinct continent labels in *your* master CSV for $K$.)

Seeded output (hard request): *South America, Oceania, Europe, **Africa***. Nothing about it reflects "hard".

---

### 9.5 `continent_to_country`

> **"Which country is located in *Europe*?"**

| | |
|---|---|
| Function | `generate_continent_to_country` |
| Correct answer | the target country (which lies in that continent) |
| Candidate filter | `different_continent_candidate`: distractors **must be from other continents**, otherwise two options could both be correct |
| Excluded feature | `continent` (it's given in the question) |
| Option logic | `select_distractors(..., exclude_features={"continent"}, candidate_filter=...)` |
| Difficulty mechanism | similarity on the *remaining* 10 features (region, border, currency, language, economics…) |

**Example 1: Germany/Europe.** The pool shrinks to **9 non-European countries**. Targets 0.2056 / 0.2147 / 0.2506; top candidate Japan ($s=0.327$) gets 9.4 % / 9.7 % / 10.6 %.

**Example 2: Kenya/Africa.** Pool of 13. Targets 0.200 / 0.221 / 0.236; hard favours Chile 7.9 %, Spain 7.9 %, France 7.9 %.

**Example 3: seeded hard question** for Germany: *Egypt, **Germany**, Chile, Brazil*.

> 📌 Note how narrow the targets are (0.20–0.25): after removing same-continent countries *and* the continent feature, remaining candidates are all fairly dissimilar, so easy/medium/hard produce **nearly the same distribution** (all probabilities within 1–2 points of each other in these tables).

---

### 9.6 `country_to_currency`

> **"Which currency code is associated with *France*?"**

| | |
|---|---|
| Function | `generate_country_to_currency` → `select_value_distractors` |
| Correct answer | one currency chosen at random (`rng.choice`) from the target's currencies |
| Option logic | 1) collect **every distinct currency code** from all countries, **except any code the target country has**; 2) each code's score = the **highest similarity** between the target and any country that uses it; 3) calibrate and sample as in §8 |

$$
s(v)=\max_{c\,\in\,\text{countries using }v} S(\text{target},c)
$$

The "max" rule means a currency is as plausible as its most similar user.

**Example 1: France** (correct `EUR`, so `eur` is removed from the pool). Targets 0.1958 / 0.2082 / 0.3609.

| Currency | via | $s(v)$ | Easy | Medium | Hard |
|---|---|---:|---:|---:|---:|
| CHF | Switzerland | 0.627 | 1.0 % | 1.1 % | 5.2 % |
| PLN | Poland | 0.361 | 7.3 % | 7.6 % | **12.5 %** |
| JPY | Japan | 0.267 | 9.7 % | 9.8 % | 11.2 % |
| AUD, CLP, ARS, KES, EGP, BRL | various | 0.195–0.214 | ≈10.3 % | ≈10.2 % | ≈9.1 % |
| NGN, INR | | 0.17 | 10.2 % | 10.0 % | 8.0 % |

Interesting consequence: Germany, Italy, Spain and Belgium are France's closest relatives, but they all use EUR, which is the correct answer and therefore **removed**. So even the hard question can't use them. The hard target 0.361 lands on PLN.

**Example 2: Switzerland** (correct `CHF`). Targets 0.1302 / 0.1704 / 0.3341. EUR scores 0.627 (via France) but only 0.5 % / 0.8 % / 4.8 %, because it is *above* the target in every case; PLN peaks at hard (13.9 %).

**Example 3: India** (correct `INR`). All candidates are far (0.105–0.302); targets 0.1537 / 0.1881 / 0.2289 are very close together, so the three levels are almost identical (JPY 7.2 % → 9.0 %).

> ⚠️ See [§14 finding #1](#14-️-findings-from-reading-the-code): the distractor currencies come back **lower-case** (`kes`, `brl`, `pln`) while the correct answer is upper-case (`EUR`). This leaks the answer.

---

### 9.7 `country_to_languages`

> **"Which language is listed for *Belgium*?"**

| | |
|---|---|
| Function | `generate_country_to_languages` → `select_value_distractors` |
| Correct answer | one language chosen at random from the target's list |
| Excluded values | **all** of the target's languages (so a second valid language never appears as a distractor) |
| Option logic & formula | identical to 9.6 |

**Example 1: Belgium** (valid: Dutch, French, German → all three removed from the pool). Targets 0.1418 / 0.2536 / 0.5652.

| Language | via | $s(v)$ | Easy | Medium | Hard |
|---|---|---:|---:|---:|---:|
| Italian | Switzerland | 0.565 | 1.5 % | 4.0 % | **25.0 %** |
| Romansh | Switzerland | 0.565 | 1.5 % | 4.0 % | **25.0 %** |
| Spanish | Spain | 0.413 | 5.6 % | 9.8 % | 18.8 % |
| Polish | Poland | 0.341 | 8.5 % | 12.2 % | 13.3 % |
| English | Australia | 0.195 | 13.5 % | 12.9 % | 4.5 % |
| Hindi | India | 0.103 | 13.7 % | 10.2 % | 1.7 % |

Hard check for Italian: $t=0.5652$, $s=0.565$ → $z\approx0$, the maximum logit. Hard picks the most plausible alternatives (Swiss languages); easy picks languages from distant countries.

**Example 2: Argentina** (correct Spanish). Brazil's Portuguese (0.643) is very close but, being far above the targets (0.189 / 0.206 / 0.241), receives only 0.7–1.2 %. All other languages sit at 0.17–0.24 and are almost equally likely. Targets are tightly packed, so difficulty has little effect here.

**Example 3: Kenya** (valid: English, Swahili). Arabic (via Egypt, 0.361) is the only standout; targets 0.160 / 0.191 / 0.209.

---

### 9.8 `country_to_borders`

> **"Which country shares a land border with *France*?"**

| | |
|---|---|
| Function | `generate_country_to_borders` |
| Correct answer | one **true neighbour** chosen uniformly (`rng.integers`) from countries whose ISO3 is in the target's `borders` **and exists in the dataset** |
| Candidate filter | `non_border_candidate`: distractors must have a valid name/ISO3 and **must not** be in the border list |
| Excluded feature | `border` |
| Option logic | `select_distractors(question_type=None, exclude_features={"border"}, candidate_filter=non_border_candidate)`; similarity is measured against the **target** country (France), not the neighbour chosen as the answer |
| Difficulty mechanism | hard → non-neighbours similar to France in other respects (region, currency, economy); easy → dissimilar ones |

**Why exclude `border`?** Otherwise true neighbours would get maximum border-similarity, the very property that makes them *correct*, so the answer-defining feature would steer the distractors.

**Example 1: France** (true neighbours present in the table: Germany, Italy, Spain, Switzerland, Belgium; these 5 are removed → pool of 10). Targets 0.2355 / 0.2482 / 0.3327.

| Candidate | $s$ | Easy | Medium | Hard |
|---|---:|---:|---:|---:|
| Poland | 0.435 | 6.4 % | 6.8 % | 9.8 % |
| Japan | 0.321 | 9.6 % | 9.8 % | **11.1 %** |
| Australia / Chile / Argentina | ≈0.25 | 10.5 % | 10.5 % | ≈10.3 % |
| Nigeria / India | ≈0.21 | 10.4 % | ≈10.2 % | ≈9.1 % |

**Example 2: Chile** (only Argentina is a true neighbour in the table → correct answer is always Argentina; pool of 14). Targets 0.2307 / 0.2515 / 0.3549; Brazil (0.515) is only 2.8 % / 3.2 % / 6.1 %.

**Example 3: seeded outputs**
France hard → *Egypt, Argentina, India, **Belgium*** · Chile easy → *Kenya, **Argentina**, Spain, Germany*.

---

### 9.9 Numeric ranking (5 types)

> **"Which country has the *highest* population among the following?"**
> Types: `population_ranking`, `area_ranking`, `gdp_ranking`, `gdp_per_capita_ranking`, `life_expectancy_ranking`.

| | |
|---|---|
| Function | `generate_numeric_ranking_question` (driven by `NUMERIC_QUESTION_CONFIG`) → `select_numeric_ranking_candidates` |
| Option logic | 1) the **target country is a reference**; 2) every other country with a valid value gets `numeric_similarity(reference, candidate)`; 3) $t=Q_p$ of those similarities (same percentiles); 4) `similarity_probabilities` with $T=0.20$; 5) sample 3; 6) options = reference + 3 sampled, shuffled |
| Correct answer | **computed afterwards as the maximum** of the four values: `max(values, key=values.get)` |
| Prompt wording | `"Which country has the {highest/largest} {label} among the following?"` (all five types ask for the highest/largest) |

**Two important consequences:**

1. The reference country is **not necessarily** the answer. It's merely the anchor around which similar values are gathered.
2. Hard = the four values are close together, so the winner is hard to tell.

**Formula for the similarity of two values** (ratio $r=\max/\min$):

$$
S=r^{-0.434}\qquad\Rightarrow\qquad r=1.1:0.96,\quad r=2:0.74,\quad r=10:0.37,\quad r=100:0.14
$$

#### Population: reference Italy (58.9 M)

| Candidate | Value | Ratio $r$ | $S$ | Easy | Medium | Hard |
|---|---:|---:|---:|---:|---:|---:|
| Kenya | 55.1 M | 1.069 | 0.971 | 1.5 % | 6.1 % | **11.7 %** |
| France | 68.2 M | 1.158 | 0.938 | 2.0 % | 7.1 % | **11.9 %** |
| Spain | 48.6 M | 1.212 | 0.920 | 2.4 % | 7.6 % | **11.9 %** |
| Germany | 84.5 M | 1.435 | 0.855 | 4.1 % | 9.0 % | 11.1 % |
| Japan | 124.5 M | 2.114 | 0.722 | 8.5 % | 9.3 % | 6.9 % |
| Nigeria | 223 M | 3.786 | 0.561 | 11.4 % | 5.4 % | 2.2 % |
| India | 1 430 M | 24.28 | 0.250 | 3.2 % | 0.3 % | 0.0 % |

- **Example 1 (math).** Italy–Kenya: $\log_{10}(58.9/55.1)=0.0290$ → $S=e^{-0.0290}=0.971$. Italy–India: $\log_{10}(1430/58.9)=1.385$ → $S=e^{-1.385}=0.250$.
- **Example 2 (targets).** Easy 0.5677 / medium 0.7792 / hard 0.9310. At hard, Kenya's $z=-\dfrac{(0.971-0.931)^2}{0.08}=-0.02$; India's $z=-\dfrac{(0.250-0.931)^2}{0.08}=-5.80$: India is ≈ 320× less likely.
- **Example 3 (sampled).**
  Hard → *Spain (48.6 M), Kenya (55.1 M), France (68.2 M), Italy (58.9 M)* → answer **France**.
  Easy → *Belgium (11.7 M), Nigeria (223 M), Switzerland (8.8 M), Italy (58.9 M)* → answer **Nigeria**.
- **Measured effect** (1 500 seeded runs): median ratio between the reference and its *nearest* distractor is **1.61 (easy) → 1.21 (medium) → 1.16 (hard)**.

#### Area: reference France (551 695 km²)

| Candidate | Area | $r$ | $S$ | Easy | Medium | Hard |
|---|---:|---:|---:|---:|---:|---:|
| Kenya | 580 367 | 1.052 | 0.978 | 0.2 % | 7.1 % | **12.1 %** |
| Spain | 505 992 | 1.090 | 0.963 | 0.3 % | 7.6 % | **12.3 %** |
| Chile | 756 102 | 1.371 | 0.872 | 0.9 % | 10.2 % | 12.1 % |
| Argentina | 2 780 400 | 5.04 | 0.495 | 13.8 % | 3.8 % | 1.2 % |
| Brazil | 8 515 767 | 15.43 | 0.305 | 14.3 % | 0.6 % | 0.1 % |

- **Example 1 (math).** France–Brazil: $\log_{10}(15.43)=1.188$, $S=e^{-1.188}=0.305$.
- **Example 2 (targets).** 0.3925 / 0.7886 / 0.9267. Easy's target is *low*, so it favours Argentina, India, Brazil, Australia.
- **Example 3 (sampled, hard).** *Spain, Kenya, Germany, France* → answer **Kenya** (580 367 km², not the reference France).

#### GDP: reference Spain ($1.58 T)

| Candidate | GDP | $r$ | $S$ | Easy | Medium | Hard |
|---|---:|---:|---:|---:|---:|---:|
| Australia | 1.72 T | 1.089 | 0.964 | 1.6 % | 4.1 % | 9.5 % |
| Brazil | 2.17 T | 1.374 | 0.871 | 3.5 % | 6.4 % | **10.7 %** |
| Italy | 2.25 T | 1.424 | 0.858 | 3.8 % | 6.7 % | **10.7 %** |
| France | 3.03 T | 1.918 | 0.754 | 6.6 % | 8.4 % | 9.2 % |
| Germany | 4.46 T | 2.823 | 0.637 | 8.9 % | 7.8 % | 5.6 % |
| Kenya | 0.108 T | 14.63 | 0.312 | 3.4 % | 1.0 % | 0.2 % |

- **Example 1 (math).** Spain–Kenya: $r=1.58/0.108=14.63$ → $S=e^{-1.165}=0.312$.
- **Example 2 (targets).** 0.5927 / 0.7214 / 0.8658 (relatively compressed range).
- **Example 3 (sampled, hard).** *Italy (2.25 T), India (3.55 T), France (3.03 T), Spain (1.58 T)* → answer **India**.

#### GDP per capita: reference Japan ($33 800)

| Candidate | Value | $r$ | $S$ | Easy | Medium | Hard |
|---|---:|---:|---:|---:|---:|---:|
| Spain | 32 500 | 1.040 | 0.983 | 0.7 % | 6.2 % | **11.9 %** |
| Italy | 38 200 | 1.130 | 0.948 | 1.0 % | 7.3 % | **12.3 %** |
| France | 44 400 | 1.314 | 0.888 | 1.9 % | 9.0 % | 12.2 % |
| Switzerland | 99 990 | 2.958 | 0.624 | 11.6 % | 7.7 % | 4.0 % |
| Nigeria | 1 620 | 20.86 | 0.267 | 8.1 % | 0.4 % | 0.1 % |

- **Example 1 (math).** Japan–Nigeria: $\log_{10}(33800/1620)=1.319$ → $S=e^{-1.319}=0.267$.
- **Example 2 (targets).** 0.4852 / 0.7800 / 0.9243.
- **Example 3 (sampled, easy).** *Poland ($22 100), Kenya ($1 950), Switzerland ($99 990), Japan ($33 800)* → answer **Switzerland**, with an obvious gap to the rest.

#### Life expectancy: reference Chile (79.9 years)

| Candidate | Value | $r$ | $S$ | Easy | Medium | Hard |
|---|---:|---:|---:|---:|---:|---:|
| Germany | 81.0 | 1.014 | 0.994 | 6.7 % | 6.8 % | 6.8 % |
| Italy | 83.1 | 1.040 | 0.983 | 6.7 % | 6.8 % | 6.8 % |
| Japan | 84.8 | 1.061 | 0.974 | 6.8 % | 6.8 % | 6.8 % |
| Egypt | 70.2 | 1.138 | 0.945 | 6.8 % | 6.7 % | 6.7 % |
| Nigeria | 54.6 | 1.463 | 0.848 | 5.8 % | 5.4 % | 5.3 % |

- **Example 1 (math).** Chile–Nigeria: $\log_{10}(79.9/54.6)=0.1654$ → $S=e^{-0.1654}=0.848$.
- **Example 2 (targets).** 0.9599 / 0.9828 / 0.9882: nearly identical.
- **Example 3 (sampled, hard).** *Spain (83.2), Nigeria (54.6), Germany (81.0), Chile (79.9)* → answer **Spain**.

> ⚠️ **Life expectancy shows no difficulty effect** (measured: mean gap to the nearest distractor 2.45 years on easy vs 2.44 on hard). The reason: life expectancy only varies between ≈50 and ≈85 years, so the log-ratio is tiny and $S$ never drops below ≈0.85, hence every candidate looks "similar".

---

## 10. Step 8 – Final validation

**Functions:** `sample_unique_options` (in several generators) and `validate_question`.

`sample_unique_options` guarantees:
- candidates are cleaned (`strip`, `casefold`, `" ".join(split())`), de-duplicated, and the correct answer is removed;
- at least $n-1=3$ distractors exist (else `ValueError`, which triggers a retry on another country);
- the final options contain **no duplicates** and the correct answer appears **exactly once**.

`validate_question` then checks every question:

| Check | Rule |
|---|---|
| Fields | `question_id, question_type, difficulty, prompt, correct_answer, options, metadata` all present |
| Count | exactly **4** options |
| Uniqueness | no duplicates after normalisation |
| Correctness | the correct answer is among the options |

The final question dict:

```python
{
  "question_id": 3,
  "question_type": "country_to_capital",
  "difficulty": "hard",
  "prompt": "What is the capital of France?",
  "correct_answer": "Paris",
  "options": ["Brussels", "Rome", "Berlin", "Paris"],
  "target_country": "France",
  "metadata": {"target_similarity": 0.7681, "similarity_scores": {...},
               "selection_probabilities": {...}, ...},
}
```

The rich `metadata` (targets, similarities, probabilities) is what `empirical_logging.py` stores per answer, enabling the statistical validation of difficulty.

---

## 11. Playing a quiz: `QuizSession`

```mermaid
stateDiagram-v2
    [*] --> Ready: QuizSession(questions, session_id, quiz_seed)
    Ready --> Showing: get_current_question()
    Showing --> Showing: submit_answer(valid) → current_index += 1
    Showing --> Showing: submit_answer(invalid) → ValueError (no state change)
    Showing --> Finished: last answer → is_finished = True
    Finished --> Finished: get_results()
    Finished --> Finished: submit_answer() → RuntimeError
```

| Method / property | What it does |
|---|---|
| `__init__` | Rejects an empty question list; sets `current_index = 0`, `answers = []` |
| `is_finished`, `current_question_number` | Progress helpers (1-based number) |
| `get_current_question()` | **Safe for display**: question, options (copy), `flag_url` only. **Never exposes `correct_answer`** |
| `get_current_question_full()` / `get_current_question_for_logging()` | Trusted copies including `correct_answer` and full metadata, for the logging layer |
| `submit_answer(selected)` | See below |
| `correct_count`, `incorrect_count`, `answered_count`, `accuracy` | Ordinary statistics |
| `get_results()` | Final summary; **raises `RuntimeError` if the quiz isn't finished** |

**What `submit_answer` does:**

1. `RuntimeError` if the quiz already finished.
2. Normalise the selected answer with `str(x).strip().casefold()`; it must match one of the *displayed* options, otherwise `ValueError("Please select one of the available options.")` (and the question stays open).
3. `is_correct` = normalised answer equals normalised correct answer (so `"a "` matches `"A"`).
4. `calculate_question_points(difficulty, is_correct)` → points.
5. Append an answer record, advance `current_index`, and return the immediate result (`is_correct`, `correct_answer`, `difficulty_weight`, `weighted_points`, `quiz_finished`).

---

## 12. Scoring system

**Module:** `scoring.py`, called by `QuizSession`.

### 12.1 Weights

| Difficulty | Weight $w$ |
|---|---:|
| Easy | 0.25 |
| Medium | 0.50 |
| Hard | 0.85 |

`get_difficulty_weight(difficulty)` strips and case-folds the label, raises `TypeError` for non-strings and `ValueError` for unknown levels.

### 12.2 Points per question: `calculate_question_points`

$$
P_i=w_i\,c_i,\qquad c_i=\begin{cases}1&\text{correct}\\0&\text{incorrect}\end{cases}
$$

`is_correct` must be a real `bool`, otherwise `TypeError`.

### 12.3 Final score: `calculate_weighted_score`

$$
\boxed{\;\text{Weighted \%}=\frac{\sum_i w_i c_i}{\sum_i w_i}\times100\;}
$$

- Wrong answers earn 0 but **their weight stays in the denominator**: skipping or missing a hard question costs more than missing an easy one.
- Output: `weighted_points` (rounded to 4 d.p.), `maximum_weight` (4 d.p.), `weighted_percentage` (2 d.p.). An empty answer list returns zeros.
- Ordinary accuracy $=\text{correct}/\text{answered}\times100$ is reported alongside (`QuizSession.accuracy`).

```mermaid
flowchart LR
    A["submit_answer"] --> B["get_difficulty_weight<br/>0.25 / 0.50 / 0.85"]
    B --> C["calculate_question_points<br/>w × correct"]
    C --> D["answers list"]
    D --> E["calculate_weighted_score<br/>Σ points / Σ weights × 100"]
    E --> F["get_results<br/>accuracy + weighted %"]
    F --> G["leaderboard + empirical log"]
```

### 12.4 Worked examples (verified by running `QuizSession` / `scoring`)

**Example 1: three questions, one of each level**

| Q | Level | $w$ | Correct | Points |
|---|---|---:|:---:|---:|
| 1 | Easy | 0.25 | ✔ | 0.25 |
| 2 | Medium | 0.50 | ✔ | 0.50 |
| 3 | Hard | 0.85 | ✘ | 0.00 |

$\text{Weighted}=\dfrac{0.75}{1.60}\times100=\mathbf{46.88\%}$ vs ordinary accuracy $2/3=66.67\%$.
Engine output: `weighted_points 0.75, maximum_weight 1.6, weighted_percentage 46.88, accuracy_percentage 66.67`.

**Example 2: same accuracy, different skill**

| Player | Answers | Accuracy | Weighted score |
|---|---|---:|---:|
| A | Easy ✔, Easy ✔, Hard ✘ | 66.67 % | $\dfrac{0.25+0.25}{1.35}=\mathbf{37.04\%}$ |
| B | Easy ✘, Easy ✔, Hard ✔ | 66.67 % | $\dfrac{0.25+0.85}{1.35}=\mathbf{81.48\%}$ |

Both players got 2 of 3 right, but B solved the hard question.

**Example 3: a perfect quiz on any difficulty is 100 %**
All-easy 10/10 and all-hard 10/10 both score $100\%$ (numerator = denominator), and 8/10 on all-easy equals 8/10 on all-hard (80 %). The weighting only separates players who answered **different mixes** of difficulty. It is a *mix-adjusted accuracy*, not an absolute skill rating.

### 12.5 Leaderboard ranking (uses these results)

Sorted by `weighted_percentage` ↓, then `weighted_points` ↓, then `accuracy_percentage` ↓, then `completed_at` ↑ (earlier wins ties). See [`docs/leaderboard.md`](docs/leaderboard.md).

---

## 13. Parameter reference

| Parameter | Value | Where | Effect |
|---|---|---|---|
| Difficulty priors | 0.40 / 0.40 / 0.20 | `question_generator.DIFFICULTY_PRIORS` | Mix of easy/medium/hard |
| Difficulty target (types) | 0.25 / 0.50 / 0.85 | `difficulty.DIFFICULTY_LEVELS` | Centre for type selection |
| Type temperature | 0.20 | `get_question_type_probabilities` | Lower → stricter match of baseline to target |
| Baseline difficulties | 0.20 … 0.75 | `difficulty.QUESTION_TYPES` | Position of each template on the scale |
| Options per question | 4 (3 distractors) | `DEFAULT_N_OPTIONS`, `DEFAULT_N_DISTRACTORS` | Fixed |
| Feature weights | 11 features, Σ = 1 | `distractors.FEATURE_WEIGHTS` | Importance in country similarity |
| Numeric scale $\sigma$ | 1.0 | `numeric_similarity` | Decay of log-ratio similarity |
| Fixed similarity targets | 0.15 / 0.50 / 0.85 | `DIFFICULTY_TARGETS` | Recorded; used only if `calibrate_difficulty=False` |
| Calibration percentiles | 0.25 / 0.60 / 0.90 | `DIFFICULTY_PERCENTILES` | **Actual** targets (default) |
| Distractor temperature | 0.20 | `DEFAULT_TEMPERATURE` | Lower → sharper concentration on the target |
| Eligibility minimums | 4 rows, 4 unique answers (3 for continents), ≥2 prompts | `QUESTION_TYPES` | Data sufficiency |
| Score weights | 0.25 / 0.50 / 0.85 | `scoring.DIFFICULTY_WEIGHTS` | Points per correct answer |

---

📖 **Further reading:** [`docs/difficulty.md`](docs/difficulty.md) · [`docs/distractors.md`](docs/distractors.md) · [`docs/question_generation.md`](docs/question_generation.md) · [`docs/quiz_engine.md`](docs/quiz_engine.md) · [`docs/scoring.md`](docs/scoring.md) · [`README.md`](README.md)
