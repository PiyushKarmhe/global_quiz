# 🌍 Around the Globe Quiz

An application that **automatically generates multiple-choice geography quizzes**, lets a human play them, and **scores the player with a difficulty-weighted metric**. Difficulty is not hard-coded per question: it is produced by a probabilistic, similarity-based **distractor-selection model**, and then **statistically validated** against both generated data and real player responses.

Every quiz question has **one question and four options, exactly one correct**. Harder questions use wrong answers that are *more similar* to the correct one.

---

## 📑 Table of Contents

1. [Features](#-features)
2. [Quick Start](#-quick-start)
3. [Data Sources](#-data-sources)
4. [Project Structure](#-project-structure)
5. [Architecture & Workflow](#-architecture--workflow)
6. [Question Types](#-question-types)
7. [Mathematics & Formulas](#-mathematics--formulas)
8. [Statistical Validation](#-statistical-validation)
9. [Streamlit Application](#-streamlit-application)
10. [Data Outputs](#-data-outputs)
11. [Testing](#-testing)
12. [Documentation Map (read in depth)](#-documentation-map-read-in-depth)
13. [Mapping to the Evaluation Criteria](#-mapping-to-the-evaluation-criteria)
14. [Limitations & Future Work](#-limitations--future-work)

---

## ✨ Features

| Area | What the project does |
|---|---|
| **Data pipeline** | Downloads country data (mledoze/countries) + indicators (World Bank API), cleans, merges on ISO3, validates, saves one master CSV |
| **Question generation** | 13 question templates (capitals, flags, currencies, languages, borders, population, GDP, …) |
| **Difficulty model** | Easy / Medium / Hard controlled by *distractor similarity* using softmax sampling |
| **Scoring** | Difficulty-weighted percentage (hard questions are worth more) alongside ordinary accuracy |
| **Play & persistence** | Streamlit quiz, global leaderboard, per-answer empirical logging |
| **Statistical analysis** | ANOVA / Welch / Kruskal-Wallis, post-hoc tests, effect sizes, FDR/Holm corrections, calibration checks, human-response tests |
| **Reproducibility** | Seeded random-number generators, fixed dataset pipeline, unit tests |

---

## 🚀 Quick Start

### 1. Setup (first time only)

```bash
git clone <your-repository-url>
cd global_quiz

python3 -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate

pip install -r requirements.txt
pip install -e .                  # makes the `around_globe` package importable (src/ layout)
```

### 2. Run the project (after activating the environment)

```bash
source venv/bin/activate          # activate the environment

# (Optional) rebuild the master dataset from the raw sources
python -m around_globe.dataset_builder

# Launch the web application
streamlit run app.py
```

Then open the URL printed in the terminal (normally <http://localhost:8501>).

> The repository already ships `data/processed/countries_master.csv`, so the app runs without rebuilding the dataset.

### 3. Other useful commands

```bash
# Regenerate the statistical question dataset used by the analysis pages
python -m around_globe.generate_statistical_dataset

# Console demos of question and distractor generation
python -m around_globe.demo_questions
python -m around_globe.demo_distractors

# Run the unit tests
pytest -v

# Notebooks (analysis & validation)
jupyter notebook notebooks/
```

---

## 🗂 Data Sources

| Source | Used for | Notes |
|---|---|---|
| [**mledoze/countries**](https://github.com/mledoze/countries) | Names, ISO codes, capital, continent/region, languages, currencies, borders, flag URL, area, coordinates, landlocked / UN-member status | Saved unchanged as `data/raw/countries.json` |
| [**World Bank API**](https://datahelpdesk.worldbank.org/knowledgebase/articles/889392-about-the-indicators-api-documentation) | Population, GDP, GDP per capita, life expectancy | Latest available observation per country, with its year; saved as `data/raw/world_bank_data.csv` |

**Key design decisions** (made in the planning phase):

- **ISO3 is the join key**, not the country name → avoids spelling mismatches between sources.
- The merge is `one_to_one`, so duplicate ISO3 codes fail loudly instead of silently multiplying rows.
- Missing values stay **missing** (never replaced by zero).
- Raw files are kept untouched so the cleaning/merging can be reproduced at any time.
- Multi-valued fields (languages, currencies, borders) are stored **semicolon-separated** in the CSV, e.g. `borders = FRA;AUT;CHE;SVN`.

📖 Details: [`docs/dataset_builder.md`](docs/dataset_builder.md)

---

## 📁 Project Structure

```text
global_quiz/
├── app.py                     # Streamlit entry point
├── requirements.txt           # pinned dependencies
├── pyproject.toml             # package configuration (src layout)
├── README.md                  # ← you are here
│
├── data/
│   ├── raw/                   # countries.json, world_bank_data.csv (untouched downloads)
│   ├── processed/             # countries_master.csv (quiz dataset)
│   ├── empirical/             # quiz_responses.csv   (one row per answered question)
│   └── leaderboard/           # leaderboard.csv      (one row per completed quiz)
│
├── src/around_globe/
│   ├── config.py              # paths, URLs, indicator codes
│   ├── data_loader.py         # downloads + loads raw data (JSON, World Bank API)
│   ├── data_cleaning.py       # extracts & standardises country fields
│   ├── dataset_builder.py     # orchestrates the full pipeline → master CSV
│   │
│   ├── difficulty.py          # question templates, difficulty levels, softmax selection
│   ├── distractors.py         # similarity model + similarity-based distractor sampling
│   ├── question_generator.py  # assembles & validates complete 4-option questions
│   ├── quiz_engine.py         # QuizSession: progression, validation, scoring state
│   ├── scoring.py             # difficulty-weighted score
│   │
│   ├── empirical_logging.py   # per-answer research dataset
│   ├── leaderboard.py         # per-session ranking storage
│   ├── analysis.py            # statistical tests (UI-independent)
│   ├── visualization.py       # plotting helpers
│   ├── generate_statistical_dataset.py   # builds the 7,800-question test dataset
│   ├── demo_questions.py / demo_distractors.py
│   │
│   └── ui/                    # Streamlit presentation layer
│       ├── layout.py, styles.py, navigation.py
│       ├── components/        # charts, metrics, tables, background
│       └── pages/             # home, play, leaderboard, analysis/*
│
├── docs/                      # in-depth module documentation (10 files)
├── notebooks/                 # statistical validation & empirical analysis
├── reports/                   # exported statistical tables and reports
└── tests/                     # pytest unit tests
```

**Design principle:** *the UI decides what to display; the core modules decide what the data means.* No statistics, scoring or generation logic lives in the Streamlit code.

---

## 🏗 Architecture & Workflow

### High-level pipeline

```mermaid
flowchart LR
    A[mledoze/countries JSON] --> C[data_cleaning]
    B[World Bank API] --> C
    C --> D[Merge on ISO3 + validate]
    D --> E[(countries_master.csv)]
    E --> F[question_generator]
    F --> G[quiz_engine]
    G --> H[Streamlit UI]
    G --> I[scoring]
    H --> J[(quiz_responses.csv)]
    H --> K[(leaderboard.csv)]
    J --> L[analysis + notebooks]
    F --> M[(statistical dataset)] --> L
```

### How one question is generated

```mermaid
flowchart TD
    A[Master dataset] --> B[Select difficulty<br/>prior 40/40/20 %]
    B --> C[Find eligible question types<br/>enough non-missing data?]
    C --> D[Select question type<br/>softmax on baseline difficulty]
    D --> E[Pick a valid target country]
    E --> F[Correct answer]
    E --> G[Distractors sampled by similarity<br/>distractors.py]
    F --> H[Shuffle 4 options]
    G --> H
    H --> I[validate_question<br/>exactly 4, unique, correct present]
    I --> J[Final MCQ]
```

### How a quiz session runs

```mermaid
sequenceDiagram
    participant P as Player
    participant UI as Streamlit (play.py)
    participant QG as question_generator
    participant QE as QuizSession
    participant SC as scoring
    participant LOG as logging / leaderboard

    P->>UI: name + number of questions
    UI->>QG: generate_questions(seeded RNG)
    UI->>QE: QuizSession(questions)
    loop each question
        UI->>P: show question + 4 options (timer starts)
        P->>UI: select answer
        UI->>QE: submit_answer()
        QE->>SC: points = weight(difficulty) × correct
        UI->>LOG: log response row
    end
    QE->>SC: weighted percentage
    UI->>LOG: append leaderboard record
```

---

## 🧩 Question Types

13 templates, each with a **baseline difficulty** between 0 and 1 (a *selection prior*, not a measured human difficulty):

| Type | Question | Baseline |
|---|---|---:|
| `country_to_continent` | Which continent is *X* in? | 0.20 |
| `country_to_capital` | What is the capital of *X*? | 0.25 |
| `capital_to_country` | *Capital* is the capital of which country? | 0.30 |
| `flag_to_country` | Which country has this flag? | 0.30 |
| `country_to_currency` | Which currency does *X* use? | 0.45 |
| `country_to_languages` | Which language is spoken in *X*? | 0.50 |
| `continent_to_country` | Which country is in *continent*? | 0.50 |
| `country_to_borders` | Which country shares a land border with *X*? | 0.55 |
| `population_ranking` | Which has the highest population? | 0.65 |
| `area_ranking` | Which has the largest area? | 0.65 |
| `life_expectancy_ranking` | Which has the highest life expectancy? | 0.65 |
| `gdp_ranking` | Which has the highest GDP? | 0.70 |
| `gdp_per_capita_ranking` | Which has the highest GDP per capita? | 0.75 |

Two difficulty families:

- **Similarity-based** (capital, flag, currency, language, borders, continent→country): distractors are chosen by **how similar they are to the correct answer**.
- **Ranking-based** (population, area, GDP, …): options are chosen by **numeric closeness** (log-scale), so hard questions have values close to the correct one.

📖 [`docs/question_generation.md`](docs/question_generation.md) · [`docs/difficulty.md`](docs/difficulty.md)

---

## 🧮 Mathematics & Formulas

### 1. Softmax with temperature (used everywhere for sampling)

Given logits $z_i$ and temperature $T>0$:

$$
P_i=\frac{e^{z_i/T}}{\sum_j e^{z_j/T}}
$$

Low $T$ → sharp, near-deterministic. High $T$ → flatter, more exploratory. The code subtracts $\max(z)$ before exponentiating for numerical stability (mathematically identical result).

### 2. Choosing the difficulty

| Level | Target value | Default prior |
|---|---:|---:|
| Easy | 0.25 | 40 % |
| Medium | 0.50 | 40 % |
| Hard | 0.85 | 20 % |

### 3. Choosing the question type

For target difficulty $t$ and question type $i$ with baseline difficulty $b_i$:

$$
z_i=\log(w_i)-\frac{|b_i-t|}{T},\qquad T=0.20,\; w_i=1\text{ by default}
$$

**Example** — target *hard* ($t=0.85$), three eligible types:

| Type | $b_i$ | $z_i=-\lvert b_i-t\rvert/0.2$ | Probability |
|---|---:|---:|---:|
| `gdp_per_capita_ranking` | 0.75 | −0.50 | **46.6 %** |
| `gdp_ranking` | 0.70 | −0.75 | 36.3 % |
| `country_to_borders` | 0.55 | −1.50 | 17.1 % |

Types whose baseline is close to the target are favoured, but not exclusively.

### 4. Country similarity (the core of the difficulty model)

Two countries $A,B$ are compared on **11 features**, each producing a similarity $s_f\in[0,1]$:

| Feature | Weight | Similarity method |
|---|---:|---|
| Border | 0.17 | adjacency (`border_similarity`) |
| Continent | 0.13 | categorical (1 if equal, else 0) |
| Region | 0.13 | categorical |
| Currency | 0.09 | Jaccard |
| Language | 0.09 | Jaccard |
| Capital | 0.08 | categorical on capital names |
| Population | 0.07 | log-scale numeric |
| Area | 0.07 | log-scale numeric |
| GDP | 0.07 | log-scale numeric |
| GDP per capita | 0.06 | log-scale numeric |
| Life expectancy | 0.04 | log-scale numeric |

(weights sum to 1.00)

**Jaccard similarity** for multi-valued sets:

$$
J(A,B)=\frac{|A\cap B|}{|A\cup B|}
\quad\Rightarrow\quad
\{\text{english},\text{french}\}\ \text{vs}\ \{\text{english},\text{german}\}:\ J=\tfrac13
$$

**Log-scale numeric similarity** (compares *ratios*, not raw gaps):

$$
S(a,b)=\exp\!\left(-\frac{|\log_{10}a-\log_{10}b|}{\sigma}\right),\quad\sigma=1
$$

> 1 M vs 2 M and 100 M vs 200 M both differ by a factor of 2, so both give $S=e^{-0.301}\approx0.74$. A raw difference would wrongly call the second pair "far less similar". By contrast 1 M vs 100 M gives $S=e^{-2}\approx0.14$.

**Weighted overall similarity with renormalisation** (missing/excluded features are dropped, not treated as zero):

$$
S(A,B)=\frac{\sum_{f\in F}w_f\,s_f}{\sum_{f\in F}w_f}
$$

> Example with only three active features — continent (0.13, $s=1.0$), border (0.17, $s=0$), language (0.09, $s=0.5$):
> $S=\dfrac{0.13(1.0)+0.17(0)+0.09(0.5)}{0.39}=\dfrac{0.175}{0.39}\approx0.449$

Features that define the answer are excluded for that question type (e.g. `border` is excluded for border questions, `continent` for continent→country) so the correctness criterion cannot also drive the distractor choice.

### 5. Choosing distractors

Each difficulty has a **similarity target** $t$ (easy 0.15, medium 0.50, hard 0.85). With **calibration** (default) the target is instead a **percentile of the actual candidate pool's similarities** (easy 25th, medium 60th, hard 90th), so it adapts to the countries available. Each candidate $i$ with similarity $s_i$ gets a Gaussian-shaped preference:

$$
P_i=\frac{\exp\!\left(-\dfrac{(s_i-t)^2}{2T^2}\right)}{\sum_j\exp\!\left(-\dfrac{(s_j-t)^2}{2T^2}\right)},\qquad T=0.20
$$

Three distractors are then **sampled without replacement** from $P$.

> **Example** — hard target $t=0.85$. Candidate X has $s=0.80$, candidate Y has $s=0.30$:
> $z_X=-\frac{0.05^2}{0.08}=-0.03$, $z_Y=-\frac{0.55^2}{0.08}=-3.78$.
> X is ≈ **42× more likely** to be picked than Y (≈ 98 % vs 2 % between the two).

For ranking questions, the same formula is applied with the numeric log-scale similarity to the correct value.

### 6. Difficulty-weighted scoring

| Difficulty | Weight $w$ |
|---|---:|
| Easy | 0.25 |
| Medium | 0.50 |
| Hard | 0.85 |

With correctness $c_i\in\{0,1\}$:

$$
\boxed{\;\text{Weighted \%}=\frac{\sum_i w_i\,c_i}{\sum_i w_i}\times100\;}
$$

Wrong answers earn 0 points but **still count in the denominator**.

> **Example** — Easy ✔, Medium ✔, Hard ✘:
> $\frac{0.25+0.50+0}{0.25+0.50+0.85}=\frac{0.75}{1.60}=46.88\%$

**Why it matters** — two players with identical ordinary accuracy (2/3 = 66.67 %):

| Player | Answers | Weighted score |
|---|---|---:|
| A | Easy ✔, Easy ✔, Hard ✘ | 37.04 % |
| B | Easy ✘, Easy ✔, Hard ✔ | **81.48 %** |

The leaderboard ranks by weighted percentage → weighted points → accuracy → earlier completion time.

📖 [`docs/difficulty.md`](docs/difficulty.md) · [`docs/distractors.md`](docs/distractors.md) · [`docs/scoring.md`](docs/scoring.md)

---

## 📊 Statistical Validation

The project does not just *assume* that Hard questions are harder; it tests it, in two separate stages.

**Stage 1 – Algorithmic validation** (7,800 generated questions = 13 types × 3 difficulties × 200 questions)

| Check | Methods |
|---|---|
| Does mean distractor similarity follow Easy < Medium < Hard? | Levene/Brown-Forsythe → one-way ANOVA or Welch ANOVA; Kruskal-Wallis as robustness check |
| Where do the differences lie? | Pairwise Welch t-tests with **Holm** correction |
| How large are the effects? | η², ω², ε² effect sizes; **FDR** correction across question types |
| Are targets actually hit? | Calibration: a question *achieves* its target if $\lvert S-T\rvert\le0.10$ |
| Ranking questions | Nearest-distractor log-distance as difficulty metric, same test battery |

**Stage 2 – Human validation** (real responses in `quiz_responses.csv`, exploratory)

| Hypothesis | Test |
|---|---|
| H1 Accuracy differs by difficulty | χ² test of independence |
| H2 Response time differs by difficulty | Levene → ANOVA / Welch |
| H3 Accuracy differs by question type | χ² test |
| H4 Higher difficulty ↔ lower correctness | Spearman correlation |
| H5 Response time ↔ correctness | Spearman correlation |

Plus per-question **item analysis**. Algorithmic difficulty and human-perceived difficulty are deliberately kept as **separate** concepts.

📖 [`docs/analysis.md`](docs/analysis.md) · notebooks: `difficulty_statistical_validation.ipynb`, `empirical_quiz_performance.ipynb`, `weighted_scoring_analysis.ipynb` · exported tables in `reports/`

---

## 🖥 Streamlit Application

| Page | Purpose |
|---|---|
| **Home** | Enter player name, choose number of questions, start the quiz |
| **Play** | Timed questions, 4 options, instant feedback, final weighted result |
| **Leaderboard** | Podium and ranked table of completed sessions |
| **Analysis** | Overview · Data quality · Algorithmic similarity · Algorithmic ranking · Calibration · Human performance · Hypothesis tests · Question-type analysis · Item analysis |

Routing is handled by `ui/navigation.py` using Streamlit session state; pages call the core modules and only render the results.

📖 [`docs/ui.md`](docs/ui.md) · [`docs/quiz_play.md`](docs/quiz_play.md)

---

## 💾 Data Outputs

| File | Granularity | Purpose |
|---|---|---|
| `data/processed/countries_master.csv` | one row per country | Source of all questions |
| `data/empirical/quiz_responses.csv` | one row per **answered question** | Research dataset: question metadata + similarity diagnostics + player answer, correctness, response time, score |
| `data/leaderboard/leaderboard.csv` | one row per **completed session** | Player-facing ranking only |
| `reports/*.csv`, `reports/*.html` | analysis results | Statistical tables for the report |

Each quiz gets a unique `session_id` and a reproducible `quiz_seed` (derived from UUID bytes, below $2^{32}-1$), so any quiz can be regenerated exactly.

📖 [`docs/empirical_logging.md`](docs/empirical_logging.md) · [`docs/leaderboard.md`](docs/leaderboard.md)

---

## ✅ Testing

```bash
pytest -v
```

Unit tests cover `data_cleaning`, `difficulty`, `distractors` and `scoring` (`tests/`).

---

## 📚 Documentation Map (read in depth)

| If you want to understand… | Read |
|---|---|
| How the master dataset is downloaded, cleaned, merged, validated | [`docs/dataset_builder.md`](docs/dataset_builder.md) |
| Difficulty levels, softmax, question-type selection & eligibility | [`docs/difficulty.md`](docs/difficulty.md) |
| The similarity model and distractor sampling | [`docs/distractors.md`](docs/distractors.md) |
| How full questions are assembled and validated | [`docs/question_generation.md`](docs/question_generation.md) |
| Quiz session state, answer checking | [`docs/quiz_engine.md`](docs/quiz_engine.md) |
| The weighted score | [`docs/scoring.md`](docs/scoring.md) |
| The play-page lifecycle (timing, submission, results) | [`docs/quiz_play.md`](docs/quiz_play.md) |
| Response logging schema | [`docs/empirical_logging.md`](docs/empirical_logging.md) |
| Leaderboard storage and ranking | [`docs/leaderboard.md`](docs/leaderboard.md) |
| All statistical tests | [`docs/analysis.md`](docs/analysis.md) |
| Streamlit UI structure and routing | [`docs/ui.md`](docs/ui.md) |

**Suggested reading order:** `dataset_builder → difficulty → distractors → question_generation → scoring → quiz_engine → quiz_play → empirical_logging → leaderboard → analysis → ui`

---

## 🎓 Mapping to the Evaluation Criteria

| Criterion | Where it is demonstrated |
|---|---|
| **GitHub usage** | This README, `.gitignore`, commit history |
| **Project organization** | `src/around_globe/` modules with docstrings, `requirements.txt`, `pyproject.toml`, `tests/`, `docs/` |
| **Input / Output** | JSON download, World Bank API with error handling, CSV read/write (`data/`, `reports/`) |
| **Data manipulation** | `pandas` cleaning, ISO3 one-to-one merge, validation (`data_cleaning.py`, `dataset_builder.py`) |
| **Scientific computing** | `numpy` softmax/sampling; `scipy.stats` tests (ANOVA, Welch, Kruskal-Wallis, χ², Spearman); effect sizes and multiple-testing corrections (`difficulty.py`, `distractors.py`, `analysis.py`) |
| **Visualisation** | Charts in the Analysis pages (`visualization.py`, `ui/components/charts.py`) and notebooks |
| **Presentation** | Streamlit app (`app.py`) and Jupyter notebooks that call the project code instead of duplicating it |

---

## ⚠️ Limitations & Future Work

- Baseline difficulties and feature weights are **design assumptions**; human data is used to check them, not to fit them.
- Human hypothesis tests are **exploratory** (repeated measures per player are not modelled with a mixed-effects model).
- World Bank indicators use the *latest available* year per country, so years can differ between countries.
- Possible extensions: Natural Earth for map-based questions and distance-based similarity, adaptive difficulty per player, mixed-effects analysis of human responses.

---

## 📜 Data Credits

Country data: [mledoze/countries](https://github.com/mledoze/countries) · Indicators: [World Bank Open Data](https://data.worldbank.org/)
