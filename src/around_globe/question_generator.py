import numpy as np
import pandas as pd

from around_globe.difficulty import (
    QUESTION_TYPES,
    get_eligible_question_types,
    get_question_type_probabilities,
    get_target_difficulty,
)

from around_globe.distractors import (
    DIFFICULTY_PERCENTILES,
    DIFFICULTY_TARGETS,
    numeric_similarity,
    select_distractors,
    select_value_distractors,
    similarity_probabilities,
)


# --------------------------------------------------
# Configuration
# --------------------------------------------------

DEFAULT_N_OPTIONS = 4

DIFFICULTY_PRIORS = {
    "easy": 0.40,
    "medium": 0.40,
    "hard": 0.20,
}

SUPPORTED_QUESTION_TYPES = {
    "country_to_capital",
    "capital_to_country",
    "country_to_continent",
    "continent_to_country", 
    "country_to_currency",
    "country_to_languages",
    "flag_to_country",
    "country_to_borders",
    "population_ranking",
    "area_ranking",
    "gdp_ranking",
    "gdp_per_capita_ranking",
    "life_expectancy_ranking",
}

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

# --------------------------------------------------
# General helper functions
# --------------------------------------------------

def normalize_value(value):
    """Normalize a value for comparisons."""

    if pd.isna(value):
        return ""

    return " ".join(
        str(value).strip().casefold().split()
    )


def is_valid_value(value):
    """Check whether a value is usable."""

    if pd.isna(value):
        return False

    return bool(str(value).strip())


def split_multi_value(value):
    """
    Convert semicolon-separated values into a list.

    Example:
        'English;French' -> ['English', 'French']
    """

    if not is_valid_value(value):
        return []

    values = str(value).split(";")

    return [
        item.strip()
        for item in values
        if item.strip()
    ]


def get_country_row(df, country_name):
    """Return a country's row or raise an informative error."""

    matches = df.loc[
        df["country_name"].apply(normalize_value)
        == normalize_value(country_name)
    ]

    if matches.empty:
        raise ValueError(
            f"Country '{country_name}' was not found."
        )

    return matches.iloc[0]


def choose_difficulty(rng=None):
    """Randomly select a difficulty using the configured priors."""

    if rng is None:
        rng = np.random.default_rng()

    levels = list(DIFFICULTY_PRIORS.keys())

    probabilities = np.array(
        list(DIFFICULTY_PRIORS.values()),
        dtype=float,
    )

    probabilities /= probabilities.sum()

    return rng.choice(
        levels,
        p=probabilities,
    )


def get_unique_values(df, column):
    """Return unique non-missing values from a column."""

    if column not in df.columns:
        return []

    values = {}

    for value in df[column].dropna():

        cleaned = str(value).strip()

        if not cleaned:
            continue

        key = normalize_value(cleaned)

        if key not in values:
            values[key] = cleaned

    return list(values.values())


def sample_unique_options(
    correct_answer,
    candidate_answers,
    n_options=DEFAULT_N_OPTIONS,
    rng=None,
):
    """
    Create options containing exactly one correct answer.

    Candidate answers are deduplicated and the correct answer
    is excluded from the distractor pool.
    """

    if rng is None:
        rng = np.random.default_rng()

    correct = str(correct_answer).strip()

    correct_key = normalize_value(correct)

    candidates = {}

    for answer in candidate_answers:

        if not is_valid_value(answer):
            continue

        cleaned = str(answer).strip()
        key = normalize_value(cleaned)

        if not key or key == correct_key:
            continue

        candidates[key] = cleaned

    distractors = list(candidates.values())

    required = n_options - 1

    if len(distractors) < required:
        raise ValueError(
            f"Not enough unique distractors for '{correct}'. "
            f"Need {required}, found {len(distractors)}."
        )

    selected_indices = rng.choice(
        len(distractors),
        size=required,
        replace=False,
    )

    selected = [
        distractors[index]
        for index in selected_indices
    ]

    options = selected + [correct]

    rng.shuffle(options)

    # Final validation
    normalized_options = [
        normalize_value(option)
        for option in options
    ]

    if len(set(normalized_options)) != n_options:
        raise ValueError(
            "Generated duplicate answer options."
        )

    if normalized_options.count(correct_key) != 1:
        raise ValueError(
            "Correct answer must appear exactly once."
        )

    return options


def validate_question(question):
    """Validate the common question structure."""

    required_fields = {
        "question_id",
        "question_type",
        "difficulty",
        "prompt",
        "correct_answer",
        "options",
        "metadata",
    }

    missing_fields = required_fields - set(question)

    if missing_fields:
        raise ValueError(
            f"Question is missing fields: {missing_fields}"
        )

    options = question["options"]

    if len(options) != DEFAULT_N_OPTIONS:
        raise ValueError(
            "A question must have exactly four options."
        )

    normalized_options = [
        normalize_value(option)
        for option in options
    ]

    if len(set(normalized_options)) != len(options):
        raise ValueError(
            "Question contains duplicate options."
        )

    if (
        normalize_value(question["correct_answer"])
        not in normalized_options
    ):
        raise ValueError(
            "Correct answer is missing from the options."
        )

    return True


# --------------------------------------------------
# Question configuration helper
# --------------------------------------------------

def get_answer_column(question_type):
    """
    Get the answer column from QUESTION_TYPES.

    Different versions of difficulty.py may call this
    configuration field either 'answer_column' or 'answer'.

    The current project configuration uses answer_column.
    """

    if question_type not in QUESTION_TYPES:
        raise KeyError(
            f"Unknown question type: {question_type}"
        )

    config = QUESTION_TYPES[question_type]

    if "answer_column" in config:
        return config["answer_column"]

    # Backward compatibility with an older configuration.
    if "answer" in config:
        return config["answer"]

    raise KeyError(
        f"QUESTION_TYPES['{question_type}'] does not contain "
        f"'answer_column'. Available keys: {list(config.keys())}"
    )


# --------------------------------------------------
# Country-name distractors
# --------------------------------------------------

def generate_country_name_options(
    df,
    correct_country,
    difficulty,
    question_type,
    rng=None,
):
    """Generate country-name options using country similarity."""

    result = select_distractors(
        df=df,
        correct_country=correct_country,
        difficulty=difficulty,
        n_distractors=DEFAULT_N_OPTIONS - 1,
        rng=rng,
        question_type=question_type,
        calibrate_difficulty=True,
    )

    correct_name = str(
        correct_country["country_name"]
    ).strip()

    options = result["distractors"] + [correct_name]

    rng.shuffle(options)

    metadata = {
        "target_similarity": result["target_similarity"],
        "fixed_target": result["fixed_target"],
        "candidate_count": result["candidate_count"],
        "similarity_scores": result["similarity_scores"],
        "selection_probabilities": result[
            "selection_probabilities"
        ],
    }

    return options, metadata


# --------------------------------------------------
# Question type: country -> capital
# --------------------------------------------------

def generate_country_to_capital(
    df,
    country,
    difficulty,
    rng=None,
):
    """Ask for the capital of a given country."""

    correct_answer = str(
        country["capital"]
    ).strip()

    result = select_distractors(
        df=df,
        correct_country=country,
        difficulty=difficulty,
        n_distractors=DEFAULT_N_OPTIONS - 1,
        rng=rng,
        question_type="country_to_capital",
        calibrate_difficulty=True,
    )

    candidate_answers = []

    for country_name in result["distractors"]:

        row = get_country_row(
            df,
            country_name,
        )

        capital = row.get("capital")

        if is_valid_value(capital):

            capital = str(capital).strip()

            if normalize_value(capital) != normalize_value(
                correct_answer
            ):
                candidate_answers.append(capital)

    options = sample_unique_options(
        correct_answer=correct_answer,
        candidate_answers=candidate_answers,
        rng=rng,
    )

    return {
        "prompt": (
            f"What is the capital of "
            f"{country['country_name']}?"
        ),
        "correct_answer": correct_answer,
        "options": options,
        "metadata": {
            "difficulty_method": (
                "country_context_similarity"
            ),
            "similarity_scores": (
                result["similarity_scores"]
            ),
            "selection_probabilities": (
                result["selection_probabilities"]
            ),
            "target_similarity": (
                result["target_similarity"]
            ),
            "fixed_target": (
                result["fixed_target"]
            ),
        },
    }


# --------------------------------------------------
# Question type: capital -> country
# --------------------------------------------------

def generate_capital_to_country(
    df,
    country,
    difficulty,
    rng=None,
):
    """Ask which country has a particular capital."""

    capital = str(
        country["capital"]
    ).strip()

    options, metadata = generate_country_name_options(
        df=df,
        correct_country=country,
        difficulty=difficulty,
        question_type="capital_to_country",
        rng=rng,
    )

    return {
        "prompt": (
            f"Which country has {capital} "
            f"as its capital?"
        ),
        "correct_answer": str(
            country["country_name"]
        ).strip(),
        "options": options,
        "metadata": metadata,
    }


# --------------------------------------------------
# Question type: country -> continent
# --------------------------------------------------

def generate_country_to_continent(
    df,
    country,
    difficulty,
    rng=None,
):
    """Ask which continent a country belongs to."""

    correct_answer = str(
        country["continent"]
    ).strip()

    all_continents = get_unique_values(
        df,
        "continent",
    )

    # There are only a small number of continents,
    # so use random unique alternatives rather than
    # pretending their similarity is continuous.
    #
    # Difficulty is represented by the question type
    # baseline for this template, while ensuring that
    # the options remain valid and distinct.
    options = sample_unique_options(
        correct_answer=correct_answer,
        candidate_answers=all_continents,
        rng=rng,
    )

    return {
        "prompt": (
            f"Which continent is "
            f"{country['country_name']} located in?"
        ),
        "correct_answer": correct_answer,
        "options": options,
        "metadata": {
            "difficulty_method": (
                "categorical_continent_sampling"
            ),
        },
    }

# --------------------------------------------------
# Question type: country -> currency
# --------------------------------------------------

def generate_country_to_currency(
    df,
    country,
    difficulty,
    rng=None,
):
    """Ask which currency code is associated with a country."""

    correct_values = split_multi_value(
        country["currency_codes"]
    )

    if not correct_values:
        raise ValueError(
            f"No currency data for "
            f"{country['country_name']}."
        )

    correct_answer = rng.choice(
        correct_values
    )

    result = select_value_distractors(
        df=df,
        correct_country=country,
        answer_column="currency_codes",
        difficulty=difficulty,
        n_distractors=DEFAULT_N_OPTIONS - 1,
        question_type="country_to_currency",
        rng=rng,
        multi_value=True,
    )

    options = result["distractors"] + [
        correct_answer
    ]

    rng.shuffle(options)

    return {
        "prompt": (
            f"Which currency code is associated "
            f"with {country['country_name']}?"
        ),
        "correct_answer": correct_answer,
        "options": options,
        "metadata": {
            "all_valid_answers": correct_values,
            "difficulty_method": (
                "country_context_similarity"
            ),
            "target_similarity": (
                result["target_similarity"]
            ),
            "fixed_target": (
                result["fixed_target"]
            ),
            "similarity_scores": (
                result["similarity_scores"]
            ),
            "selection_probabilities": (
                result["selection_probabilities"]
            ),
        },
    }


# --------------------------------------------------
# Question type: country -> languages
# --------------------------------------------------

def generate_country_to_languages(
    df,
    country,
    difficulty,
    rng=None,
):
    """Ask which language is listed for a country."""

    correct_values = split_multi_value(
        country["languages"]
    )

    if not correct_values:
        raise ValueError(
            f"No language data for "
            f"{country['country_name']}."
        )

    correct_answer = rng.choice(
        correct_values
    )

    result = select_value_distractors(
        df=df,
        correct_country=country,
        answer_column="languages",
        difficulty=difficulty,
        n_distractors=DEFAULT_N_OPTIONS - 1,
        question_type="country_to_languages",
        rng=rng,
        multi_value=True,
    )

    options = result["distractors"] + [
        correct_answer
    ]

    rng.shuffle(options)

    return {
        "prompt": (
            f"Which language is listed for "
            f"{country['country_name']}?"
        ),
        "correct_answer": correct_answer,
        "options": options,
        "metadata": {
            "all_valid_answers": correct_values,
            "difficulty_method": (
                "country_context_similarity"
            ),
            "target_similarity": (
                result["target_similarity"]
            ),
            "fixed_target": (
                result["fixed_target"]
            ),
            "similarity_scores": (
                result["similarity_scores"]
            ),
            "selection_probabilities": (
                result["selection_probabilities"]
            ),
        },
    }


# --------------------------------------------------
# Question type: flag -> country
# --------------------------------------------------

def generate_flag_to_country(
    df,
    country,
    difficulty,
    rng=None,
):
    """Generate a flag identification question."""

    options, metadata = generate_country_name_options(
        df=df,
        correct_country=country,
        difficulty=difficulty,
        question_type="flag_to_country",
        rng=rng,
    )

    return {
        "prompt": (
            "Which country does this flag represent?"
        ),
        "correct_answer": str(
            country["country_name"]
        ).strip(),
        "options": options,
        "metadata": {
            **metadata,
            "flag_url": country["flag_url"],
        },
    }

# --------------------------------------------------
# Question type: country -> boarders
# --------------------------------------------------

def generate_country_to_borders(
    df,
    country,
    difficulty,
    rng=None,
):
    """
    Ask which country shares a land border
    with the target country.
    """

    border_codes = split_multi_value(
        country["borders"]
    )

    if not border_codes:
        raise ValueError(
            f"No border data for "
            f"{country['country_name']}."
        )

    border_codes = {
        normalize_value(code)
        for code in border_codes
    }

    # Find actual countries represented by
    # those ISO3 border codes.
    valid_border_countries = []

    for _, candidate in df.iterrows():

        iso3 = candidate.get("iso3")

        if not is_valid_value(iso3):
            continue

        if (
            normalize_value(iso3)
            in border_codes
        ):
            valid_border_countries.append(
                candidate
            )

    if not valid_border_countries:
        raise ValueError(
            f"No valid bordering countries found "
            f"for {country['country_name']}."
        )

    # Select one true neighbour as the answer.
    correct_index = rng.integers(
        0,
        len(valid_border_countries),
    )

    correct_country = valid_border_countries[
        correct_index
    ]

    correct_answer = str(
        correct_country["country_name"]
    ).strip()

    # Candidate countries must NOT actually border
    # the target country.
    def non_border_candidate(candidate):

        candidate_name = candidate.get(
            "country_name"
        )

        if not is_valid_value(candidate_name):
            return False

        candidate_iso3 = candidate.get("iso3")

        if not is_valid_value(candidate_iso3):
            return False

        return (
            normalize_value(candidate_iso3)
            not in border_codes
        )

    result = select_distractors(
        df=df,
        correct_country=country,
        difficulty=difficulty,
        n_distractors=DEFAULT_N_OPTIONS - 1,
        rng=rng,
        question_type=None,
        exclude_features={"border"},
        candidate_filter=non_border_candidate,
        calibrate_difficulty=True,
    )

    options = result["distractors"] + [
        correct_answer
    ]

    rng.shuffle(options)

    return {
        "prompt": (
            f"Which country shares a land border "
            f"with {country['country_name']}?"
        ),
        "correct_answer": correct_answer,
        "options": options,
        "metadata": {
            "difficulty_method": (
                "similarity_among_non_neighbors"
            ),
            "target_similarity": (
                result["target_similarity"]
            ),
            "fixed_target": (
                result["fixed_target"]
            ),
            "similarity_scores": (
                result["similarity_scores"]
            ),
            "selection_probabilities": (
                result["selection_probabilities"]
            ),
            "border_count": len(
                valid_border_countries
            ),
        },
    }

# --------------------------------------------------
# Numeric ranking candidate selection
# --------------------------------------------------

def select_numeric_ranking_candidates(
    df,
    correct_country,
    numeric_column,
    difficulty,
    n_options=DEFAULT_N_OPTIONS,
    rng=None,
):
    """
    Select countries for a numeric ranking question.

    Difficulty is controlled by the similarity of the
    countries' numeric values to the reference country.

    Easy:
        relatively different numeric values.

    Medium:
        moderately similar numeric values.

    Hard:
        very similar numeric values.

    The final correct answer is determined only after
    the option set has been created.
    """

    if rng is None:
        rng = np.random.default_rng()

    if difficulty not in DIFFICULTY_TARGETS:
        raise ValueError(
            f"Unknown difficulty: {difficulty}"
        )

    if numeric_column not in df.columns:
        raise ValueError(
            f"Numeric column '{numeric_column}' "
            f"does not exist."
        )

    if n_options < 2:
        raise ValueError(
            "n_options must be at least 2."
        )

    reference_value = pd.to_numeric(
        correct_country[numeric_column],
        errors="coerce",
    )

    if pd.isna(reference_value):
        raise ValueError(
            f"Country '{correct_country['country_name']}' "
            f"has no valid value for "
            f"'{numeric_column}'."
        )

    # --------------------------------------------------
    # Build a valid candidate pool.
    # --------------------------------------------------

    numeric_values = pd.to_numeric(
        df[numeric_column],
        errors="coerce",
    )

    valid_mask = (
        df["country_name"].notna()
        & numeric_values.notna()
    )

    candidates = df.loc[
        valid_mask
    ].copy()

    # Remove the reference country itself.
    correct_name = normalize_value(
        correct_country["country_name"]
    )

    candidates = candidates.loc[
        candidates["country_name"].apply(
            normalize_value
        ) != correct_name
    ]

    if len(candidates) < (
        n_options - 1
    ):
        raise ValueError(
            f"Not enough valid numeric candidates "
            f"for '{numeric_column}'."
        )

    # --------------------------------------------------
    # Calculate numeric similarity.
    # --------------------------------------------------

    similarities = {}

    for _, candidate in candidates.iterrows():

        similarity = numeric_similarity(
            reference_value,
            candidate[numeric_column],
        )

        if similarity is None:
            continue

        similarities[
            str(candidate["country_name"]).strip()
        ] = float(similarity)

    if len(similarities) < (
        n_options - 1
    ):
        raise ValueError(
            "Not enough candidates with valid "
            "numeric similarity."
        )

    # --------------------------------------------------
    # Difficulty calibration.
    # --------------------------------------------------

    fixed_target = DIFFICULTY_TARGETS[
        difficulty
    ]

    percentile = DIFFICULTY_PERCENTILES[
        difficulty
    ]

    similarity_values = np.asarray(
        list(similarities.values()),
        dtype=float,
    )

    target_similarity = float(
        np.quantile(
            similarity_values,
            percentile,
        )
    )

    # --------------------------------------------------
    # Convert similarity into probabilities.
    # --------------------------------------------------

    probabilities = similarity_probabilities(
        similarities=similarities,
        difficulty=difficulty,
        temperature=0.20,
        target=target_similarity,
    )

    candidate_names = list(
        probabilities.keys()
    )

    candidate_probabilities = np.asarray(
        list(probabilities.values()),
        dtype=float,
    )

    # We need n_options - 1 additional
    # countries because correct_country is
    # always included.
    n_distractors = (
        n_options - 1
    )

    selected_names = rng.choice(
        candidate_names,
        size=n_distractors,
        replace=False,
        p=candidate_probabilities,
    ).tolist()

    # Add the reference country.
    option_names = [
        str(
            correct_country["country_name"]
        ).strip()
    ] + selected_names

    rng.shuffle(
        option_names
    )

    return {
        "options": option_names,
        "similarity_scores": {
            name: similarities[name]
            for name in selected_names
        },
        "selection_probabilities": {
            name: probabilities[name]
            for name in selected_names
        },
        "target_similarity": (
            target_similarity
        ),
        "fixed_target": fixed_target,
        "candidate_count": len(
            similarities
        ),
    }

# --------------------------------------------------
# Question type: continent -> country
# --------------------------------------------------

def generate_continent_to_country(
    df,
    country,
    difficulty,
    rng=None,
):
    """
    Ask which country is located in a given continent.

    The target country is the correct answer.

    Distractors must come from different continents so that
    only one option can be correct.

    Country similarity is used to control difficulty, but
    continent similarity is excluded because the continent
    is explicitly given in the question.
    """

    if rng is None:
        rng = np.random.default_rng()

    continent = str(
        country["continent"]
    ).strip()

    correct_answer = str(
        country["country_name"]
    ).strip()

    if not continent:
        raise ValueError(
            f"Country '{correct_answer}' has no valid continent."
        )

    if not correct_answer:
        raise ValueError(
            "Correct country name is missing."
        )

    # --------------------------------------------------
    # Candidate filter
    # --------------------------------------------------
    #
    # The question already tells the player the continent.
    # Therefore, countries from the same continent cannot
    # be used as distractors because they would also satisfy
    # the question.
    #
    # Example:
    #   "Which country is located in Africa?"
    #
    # Botswana, Ghana and Kenya cannot all appear as options,
    # because all three would be correct.
    #
    def different_continent_candidate(candidate):
        candidate_continent = candidate.get(
            "continent"
        )

        if pd.isna(candidate_continent):
            return False

        return (
            normalize_value(candidate_continent)
            != normalize_value(continent)
        )

    # --------------------------------------------------
    # Select country-name distractors
    # --------------------------------------------------
    #
    # Exclude "continent" from similarity because it is
    # directly revealed by the question.
    #
    result = select_distractors(
        df=df,
        correct_country=country,
        difficulty=difficulty,
        n_distractors=DEFAULT_N_OPTIONS - 1,
        rng=rng,
        question_type=None,
        exclude_features={"continent"},
        candidate_filter=different_continent_candidate,
        calibrate_difficulty=True,
    )

    # --------------------------------------------------
    # Build options
    # --------------------------------------------------

    options = (
        result["distractors"]
        + [correct_answer]
    )

    rng.shuffle(options)

    # --------------------------------------------------
    # Return question
    # --------------------------------------------------

    return {
        "prompt": (
            f"Which country is located in "
            f"{continent}?"
        ),
        "correct_answer": correct_answer,
        "options": options,
        "metadata": {
            "continent": continent,
            "difficulty_method": (
                "country_context_similarity"
            ),
            "similarity_scores": (
                result["similarity_scores"]
            ),
            "selection_probabilities": (
                result["selection_probabilities"]
            ),
            "target_similarity": (
                result["target_similarity"]
            ),
            "fixed_target": (
                result["fixed_target"]
            ),
            "candidate_count": (
                result["candidate_count"]
            ),
            "excluded_features": (
                result["excluded_features"]
            ),
        },
    }

# --------------------------------------------------
# Question type: numeric ranking
# --------------------------------------------------

def generate_numeric_ranking_question(
    df,
    country,
    difficulty,
    question_type,
    rng=None,
):
    """
    Generate a numeric ranking MCQ.

    The question displays four countries and asks
    which one has the highest value for the selected
    numeric variable.
    """

    if rng is None:
        rng = np.random.default_rng()

    if question_type not in NUMERIC_QUESTION_CONFIG:
        raise ValueError(
            f"Unknown numeric question type: "
            f"{question_type}"
        )

    config = NUMERIC_QUESTION_CONFIG[
        question_type
    ]

    column = config["column"]

    result = (
        select_numeric_ranking_candidates(
            df=df,
            correct_country=country,
            numeric_column=column,
            difficulty=difficulty,
            n_options=DEFAULT_N_OPTIONS,
            rng=rng,
        )
    )

    option_names = result["options"]

    values = {}

    for country_name in option_names:

        row = get_country_row(
            df,
            country_name,
        )

        value = pd.to_numeric(
            row[column],
            errors="coerce",
        )

        if pd.isna(value):
            raise ValueError(
                f"Country '{country_name}' "
                f"has invalid value for "
                f"'{column}'."
            )

        values[
            str(
                row["country_name"]
            ).strip()
        ] = float(value)

    # --------------------------------------------------
    # Determine the actual correct answer.
    # --------------------------------------------------

    correct_answer = max(
        values,
        key=values.get,
    )

    if config["direction"] == "largest":
        ranking_word = "largest"
    else:
        ranking_word = "highest"

    prompt = (
        f"Which country has the "
        f"{ranking_word} "
        f"{config['label']} among the following?"
    )

    return {
        "prompt": prompt,
        "correct_answer": correct_answer,
        "options": option_names,
        "metadata": {
            "numeric_column": column,
            "values": values,
            "difficulty_method": (
                "numeric_similarity"
            ),
            "target_similarity": (
                result[
                    "target_similarity"
                ]
            ),
            "fixed_target": (
                result["fixed_target"]
            ),
            "similarity_scores": (
                result[
                    "similarity_scores"
                ]
            ),
            "selection_probabilities": (
                result[
                    "selection_probabilities"
                ]
            ),
            "candidate_count": (
                result["candidate_count"]
            ),
        },
    }

# --------------------------------------------------
# Question type dispatcher
# --------------------------------------------------

QUESTION_GENERATORS = {
    "country_to_capital":
        generate_country_to_capital,

    "capital_to_country":
        generate_capital_to_country,

    "country_to_continent":
        generate_country_to_continent,

    "continent_to_country":
        generate_continent_to_country,

    "country_to_currency":
        generate_country_to_currency,

    "country_to_languages":
        generate_country_to_languages,

    "flag_to_country":
        generate_flag_to_country,

    "country_to_borders":
        generate_country_to_borders,

    "population_ranking":
        lambda df, country, difficulty, rng=None:
            generate_numeric_ranking_question(
                df=df,
                country=country,
                difficulty=difficulty,
                question_type="population_ranking",
                rng=rng,
            ),

    "area_ranking":
        lambda df, country, difficulty, rng=None:
            generate_numeric_ranking_question(
                df=df,
                country=country,
                difficulty=difficulty,
                question_type="area_ranking",
                rng=rng,
            ),

    "gdp_ranking":
        lambda df, country, difficulty, rng=None:
            generate_numeric_ranking_question(
                df=df,
                country=country,
                difficulty=difficulty,
                question_type="gdp_ranking",
                rng=rng,
            ),

    "gdp_per_capita_ranking":
        lambda df, country, difficulty, rng=None:
            generate_numeric_ranking_question(
                df=df,
                country=country,
                difficulty=difficulty,
                question_type="gdp_per_capita_ranking",
                rng=rng,
            ),

    "life_expectancy_ranking":
        lambda df, country, difficulty, rng=None:
            generate_numeric_ranking_question(
                df=df,
                country=country,
                difficulty=difficulty,
                question_type="life_expectancy_ranking",
                rng=rng,
            ),
}

# --------------------------------------------------
# Main question generation function
# --------------------------------------------------

def generate_question(
    df,
    difficulty=None,
    question_type=None,
    rng=None,
    question_id=1,
):
    """
    Generate one complete multiple-choice question.

    Difficulty and question type are selected automatically
    when they are not supplied.
    """

    if rng is None:
        rng = np.random.default_rng()

    if difficulty is None:
        difficulty = choose_difficulty(rng)

    if difficulty not in DIFFICULTY_PRIORS:
        raise ValueError(
            f"Unknown difficulty: {difficulty}"
        )

    eligible_types = get_eligible_question_types(df)

    eligible_types = [
        item
        for item in eligible_types
        if item in SUPPORTED_QUESTION_TYPES
        and item in QUESTION_GENERATORS
    ]

    if not eligible_types:
        raise ValueError(
            "No supported question types are eligible "
            "for the current dataset."
        )

    if question_type is None:

        target_difficulty = get_target_difficulty(
            difficulty
        )

        probabilities = get_question_type_probabilities(
            eligible_types=eligible_types,
            target_difficulty=target_difficulty,
        )

        question_type = rng.choice(
            list(probabilities.keys()),
            p=list(probabilities.values()),
        )

    elif question_type not in eligible_types:

        raise ValueError(
            f"Question type '{question_type}' "
            f"is not eligible."
        )

    # --------------------------------------------------
    # Get the answer column.
    #
    # IMPORTANT:
    # QUESTION_TYPES uses 'answer_column',
    # not 'answer'.
    # --------------------------------------------------

    answer_column = get_answer_column(
        question_type
    )

    if answer_column not in df.columns:
        raise ValueError(
            f"Answer column '{answer_column}' for "
            f"question type '{question_type}' "
            f"does not exist in the dataset."
        )

    # Find countries with valid data for the selected type.
    valid_countries = df.loc[
        df["country_name"].notna()
        & df[answer_column].notna()
        & (
            df[answer_column]
            .astype(str)
            .str.strip()
            != ""
        )
    ]

    if valid_countries.empty:
        raise ValueError(
            f"No valid countries for "
            f"{question_type}."
        )

    # Try multiple countries if one has insufficient
    # distractors or duplicate answer options.
    last_error = None

    country_indices = rng.permutation(
        valid_countries.index.to_numpy()
    )

    for index in country_indices:

        country = df.loc[index]

        try:

            generated = QUESTION_GENERATORS[
                question_type
            ](
                df=df,
                country=country,
                difficulty=difficulty,
                rng=rng,
            )

            question = {
                "question_id": question_id,
                "question_type": question_type,
                "difficulty": difficulty,
                "prompt": generated["prompt"],
                "correct_answer": generated["correct_answer"],
                "options": generated["options"],
                "target_country": str(
                    country["country_name"]
                ).strip(),
                "metadata": generated.get(
                    "metadata",
                    {},
                ),
            }

            validate_question(question)

            return question

        except (
            ValueError,
            KeyError,
            TypeError,
        ) as error:

            last_error = error

    raise ValueError(
        f"Could not generate a valid "
        f"{question_type} question. "
        f"Last error: {last_error}"
    )


# --------------------------------------------------
# Generate multiple questions
# --------------------------------------------------

def generate_questions(
    df,
    n_questions=10,
    difficulty=None,
    rng=None,
):
    """Generate multiple questions."""

    if n_questions < 1:
        raise ValueError(
            "n_questions must be at least 1."
        )

    if rng is None:
        rng = np.random.default_rng()

    questions = []

    for question_number in range(
        1,
        n_questions + 1,
    ):

        question = generate_question(
            df=df,
            difficulty=difficulty,
            rng=rng,
            question_id=question_number,
        )

        questions.append(question)

    return questions