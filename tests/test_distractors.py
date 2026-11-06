
import numpy as np
import pandas as pd
import pytest

from around_globe.distractors import (
    categorical_similarity,
    jaccard_similarity,
    numeric_similarity,
    calculate_country_similarity,
    similarity_probabilities,
    select_distractors,
)

from around_globe.distractors import (
    get_calibrated_target,
    get_question_feature_exclusions,
    validate_candidate_pool,
)


@pytest.fixture
def sample_countries():

    return pd.DataFrame([
        {
            "country_name": "France",
            "iso3": "FRA",
            "continent": "Europe",
            "region": "Western Europe",
            "borders": "AND;BEL;DEU;ITA;LUX;MCO;ESP;CHE",
            "currency_codes": "EUR",
            "languages": "French",
            "population": 68000000,
            "area": 551695,
            "gdp_per_capita_usd": 45000,
        },
        {
            "country_name": "Germany",
            "iso3": "DEU",
            "continent": "Europe",
            "region": "Western Europe",
            "borders": "AUT;BEL;CZE;DNK;FRA;LUX;NLD;POL;CHE",
            "currency_codes": "EUR",
            "languages": "German",
            "population": 84000000,
            "area": 357022,
            "gdp_per_capita_usd": 52000,
        },
        {
            "country_name": "Belgium",
            "iso3": "BEL",
            "continent": "Europe",
            "region": "Western Europe",
            "borders": "FRA;DEU;LUX;NLD",
            "currency_codes": "EUR",
            "languages": "Dutch;French;German",
            "population": 11700000,
            "area": 30528,
            "gdp_per_capita_usd": 53000,
        },
        {
            "country_name": "Japan",
            "iso3": "JPN",
            "continent": "Asia",
            "region": "Eastern Asia",
            "borders": "",
            "currency_codes": "JPY",
            "languages": "Japanese",
            "population": 124000000,
            "area": 377975,
            "gdp_per_capita_usd": 34000,
        },
        {
            "country_name": "Brazil",
            "iso3": "BRA",
            "continent": "South America",
            "region": "South America",
            "borders": "ARG;BOL;COL;GUY;PRY;PER;SUR;URY;VEN",
            "currency_codes": "BRL",
            "languages": "Portuguese",
            "population": 203000000,
            "area": 8515767,
            "gdp_per_capita_usd": 10000,
        },
    ])


def test_categorical_similarity():

    assert categorical_similarity("Europe", "Europe") == 1.0
    assert categorical_similarity("Europe", "Asia") == 0.0
    assert categorical_similarity(None, "Asia") is None


def test_jaccard_similarity():

    result = jaccard_similarity(
        "English;French",
        "French;German",
    )

    assert result == pytest.approx(1 / 3)


def test_numeric_similarity():

    result = numeric_similarity(100, 100)

    assert result == pytest.approx(1.0)


def test_numeric_similarity_rejects_invalid_values():

    assert numeric_similarity(None, 100) is None
    assert numeric_similarity(-10, 100) is None


def test_country_similarity_is_between_zero_and_one(
    sample_countries,
):

    france = sample_countries.iloc[0]
    germany = sample_countries.iloc[1]

    score = calculate_country_similarity(
        france,
        germany,
    )

    assert 0 <= score <= 1


def test_similarity_probabilities_sum_to_one():

    similarities = {
        "Germany": 0.90,
        "Japan": 0.10,
        "Brazil": 0.20,
    }

    probabilities = similarity_probabilities(
        similarities,
        difficulty="hard",
    )

    assert sum(probabilities.values()) == pytest.approx(1.0)


def test_hard_prefers_more_similar_candidates():

    similarities = {
        "Germany": 0.90,
        "Japan": 0.10,
        "Brazil": 0.20,
    }

    probabilities = similarity_probabilities(
        similarities,
        difficulty="hard",
    )

    assert probabilities["Germany"] > probabilities["Japan"]


def test_easy_prefers_less_similar_candidates():

    similarities = {
        "Germany": 0.90,
        "Japan": 0.10,
        "Brazil": 0.20,
    }

    probabilities = similarity_probabilities(
        similarities,
        difficulty="easy",
    )

    assert probabilities["Japan"] > probabilities["Germany"]


def test_select_distractors_returns_three_distinct_countries(
    sample_countries,
):

    france = sample_countries.loc[
        sample_countries["country_name"] == "France"
    ].iloc[0]

    result = select_distractors(
        df=sample_countries,
        correct_country=france,
        difficulty="medium",
        rng=np.random.default_rng(42),
    )

    distractors = result["distractors"]

    assert len(distractors) == 3
    assert len(set(distractors)) == 3
    assert "France" not in distractors


def test_select_distractors_returns_scores(
    sample_countries,
):

    france = sample_countries.loc[
        sample_countries["country_name"] == "France"
    ].iloc[0]

    result = select_distractors(
        df=sample_countries,
        correct_country=france,
        difficulty="hard",
        rng=np.random.default_rng(42),
    )

    assert set(result["distractors"]) == set(
        result["similarity_scores"]
    )

    assert set(result["distractors"]) == set(
        result["selection_probabilities"]
    )


def test_select_distractors_respects_candidate_filter(
    sample_countries,
):

    france = sample_countries.loc[
        sample_countries["country_name"] == "France"
    ].iloc[0]

    result = select_distractors(
        df=sample_countries,
        correct_country=france,
        difficulty="medium",
        n_distractors=2,
        candidate_filter=lambda row: (
            row["continent"] == "Europe"
        ),
        rng=np.random.default_rng(42),
    )

    assert len(result["distractors"]) == 2

    assert all(
        name in {"Germany", "Belgium"}
        for name in result["distractors"]
    )


def test_select_distractors_rejects_small_candidate_pool(
    sample_countries,
):

    france = sample_countries.iloc[0]

    with pytest.raises(ValueError):
        select_distractors(
            df=sample_countries,
            correct_country=france,
            difficulty="hard",
            n_distractors=5,
        )



# --------------------------------------------------
# New tests: Question-type-aware similarity
# --------------------------------------------------

def test_question_type_feature_exclusions():

    exclusions = get_question_feature_exclusions(
        "capital_to_country"
    )

    assert "capital" in exclusions


def test_additional_feature_exclusions_are_combined():

    exclusions = get_question_feature_exclusions(
        question_type="capital_to_country",
        additional_exclusions={"population"},
    )

    assert exclusions == {"capital", "population"}


def test_unknown_question_type_is_rejected():

    with pytest.raises(ValueError):
        get_question_feature_exclusions(
            "unknown_question_type"
        )


def test_excluded_features_do_not_affect_similarity(
    sample_countries,
):

    france = sample_countries.iloc[0]
    germany = sample_countries.iloc[1]

    original_score = calculate_country_similarity(
        france,
        germany,
    )

    modified_france = france.copy()
    modified_germany = germany.copy()

    # Make capital values different.
    modified_france["capital"] = "Paris"
    modified_germany["capital"] = "Berlin"

    score_with_capital = calculate_country_similarity(
        modified_france,
        modified_germany,
    )

    score_without_capital = calculate_country_similarity(
        modified_france,
        modified_germany,
        exclude_features={"capital"},
    )

    # The capital feature should not contribute when excluded.
    assert score_without_capital == pytest.approx(
        original_score
    )

    assert score_with_capital <= score_without_capital


# --------------------------------------------------
# New tests: Difficulty calibration
# --------------------------------------------------

def test_calibrated_target_uses_candidate_distribution():

    similarities = {
        "A": 0.10,
        "B": 0.20,
        "C": 0.30,
        "D": 0.40,
        "E": 0.50,
        "F": 0.60,
        "G": 0.70,
        "H": 0.80,
        "I": 0.90,
        "J": 1.00,
    }

    easy_target = get_calibrated_target(
        similarities,
        "easy",
    )

    medium_target = get_calibrated_target(
        similarities,
        "medium",
    )

    hard_target = get_calibrated_target(
        similarities,
        "hard",
    )

    assert easy_target < medium_target < hard_target


def test_calibrated_target_is_within_candidate_range():

    similarities = {
        "A": 0.20,
        "B": 0.30,
        "C": 0.40,
        "D": 0.50,
    }

    target = get_calibrated_target(
        similarities,
        "hard",
    )

    assert 0.20 <= target <= 0.50


def test_calibrated_target_rejects_empty_candidates():

    with pytest.raises(ValueError):
        get_calibrated_target(
            {},
            "hard",
        )


def test_calibrated_target_rejects_invalid_difficulty():

    with pytest.raises(ValueError):
        get_calibrated_target(
            {"A": 0.5},
            "extreme",
        )


# --------------------------------------------------
# New tests: Candidate validation
# --------------------------------------------------

def test_candidate_pool_excludes_correct_country(
    sample_countries,
):

    france = sample_countries.iloc[0]

    candidates = validate_candidate_pool(
        sample_countries,
        france,
    )

    assert "France" not in candidates["country_name"].values


def test_candidate_pool_removes_duplicate_names(
    sample_countries,
):

    france = sample_countries.iloc[0]

    duplicate = sample_countries.iloc[1].copy()
    duplicate["country_name"] = " germany "

    df = pd.concat(
        [sample_countries, duplicate.to_frame().T],
        ignore_index=True,
    )

    candidates = validate_candidate_pool(
        df,
        france,
    )

    normalized_names = (
        candidates["country_name"]
        .str.strip()
        .str.casefold()
    )

    assert normalized_names.is_unique


def test_candidate_pool_removes_missing_names(
    sample_countries,
):

    france = sample_countries.iloc[0]

    df = sample_countries.copy()

    df.loc[len(df)] = df.iloc[1].copy()
    df.loc[len(df) - 1, "country_name"] = None

    candidates = validate_candidate_pool(
        df,
        france,
    )

    assert candidates["country_name"].notna().all()


def test_candidate_pool_respects_candidate_filter(
    sample_countries,
):

    france = sample_countries.iloc[0]

    candidates = validate_candidate_pool(
        sample_countries,
        france,
        candidate_filter=lambda row: (
            row["continent"] == "Europe"
        ),
    )

    assert all(
        candidates["continent"] == "Europe"
    )


def test_select_distractors_returns_calibration_details(
    sample_countries,
):

    france = sample_countries.iloc[0]

    result = select_distractors(
        df=sample_countries,
        correct_country=france,
        difficulty="hard",
        rng=np.random.default_rng(42),
    )

    assert "target_similarity" in result
    assert "fixed_target" in result
    assert "candidate_count" in result
    assert "excluded_features" in result

    assert result["candidate_count"] == 4
    assert 0 <= result["target_similarity"] <= 1


def test_select_distractors_applies_question_type_exclusions(
    sample_countries,
):

    france = sample_countries.iloc[0]

    result = select_distractors(
        df=sample_countries,
        correct_country=france,
        difficulty="medium",
        question_type="capital_to_country",
        rng=np.random.default_rng(42),
    )

    assert "capital" in result["excluded_features"]


def test_select_distractors_can_disable_calibration(
    sample_countries,
):

    france = sample_countries.iloc[0]

    result = select_distractors(
        df=sample_countries,
        correct_country=france,
        difficulty="hard",
        calibrate_difficulty=False,
        rng=np.random.default_rng(42),
    )

    assert result["target_similarity"] == pytest.approx(0.85)


def test_select_distractors_never_selects_duplicate_answers(
    sample_countries,
):

    france = sample_countries.iloc[0]

    result = select_distractors(
        df=sample_countries,
        correct_country=france,
        difficulty="medium",
        rng=np.random.default_rng(42),
    )

    normalized = [
        name.strip().casefold()
        for name in result["distractors"]
    ]

    assert len(normalized) == len(set(normalized))
    assert "france" not in normalized
