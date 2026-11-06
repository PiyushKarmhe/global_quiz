
import numpy as np
import pandas as pd
import pytest

from around_globe.difficulty import (
    softmax,
    get_difficulty_probabilities,
    select_difficulty,
    get_eligible_question_types,
    get_question_type_probabilities,
    select_question_type,
)


def test_softmax_probabilities_sum_to_one():

    probabilities = softmax([1.0, 2.0, 3.0])

    assert np.isclose(probabilities.sum(), 1.0)


def test_softmax_gives_higher_probability_to_higher_logit():

    probabilities = softmax([1.0, 2.0, 3.0])

    assert probabilities[2] > probabilities[1]
    assert probabilities[1] > probabilities[0]


def test_softmax_temperature():

    logits = [1.0, 2.0, 3.0]

    low_temperature = softmax(
        logits,
        temperature=0.5,
    )

    high_temperature = softmax(
        logits,
        temperature=2.0,
    )

    assert low_temperature[2] > high_temperature[2]


def test_softmax_rejects_zero_temperature():

    with pytest.raises(ValueError):
        softmax([1.0, 2.0], temperature=0)


def test_difficulty_probabilities():

    probabilities = get_difficulty_probabilities()

    assert np.isclose(
        sum(probabilities.values()),
        1.0,
    )

    assert probabilities["easy"] == pytest.approx(0.4)
    assert probabilities["medium"] == pytest.approx(0.4)
    assert probabilities["hard"] == pytest.approx(0.2)


def test_select_difficulty():

    rng = np.random.default_rng(42)

    result = select_difficulty(rng)

    assert result in {"easy", "medium", "hard"}


def test_eligible_question_types():

    df = pd.DataFrame({
        "country_name": ["A", "B", "C", "D"],
        "capital": ["A1", "B1", "C1", "D1"],
        "continent": ["Asia", "Asia", "Europe", "Africa"],
    })

    eligible = get_eligible_question_types(df)

    assert "country_to_capital" in eligible
    assert "country_to_continent" in eligible


def test_question_type_probabilities():

    eligible = [
        "country_to_capital",
        "country_to_currency",
        "gdp_ranking",
    ]

    probabilities = get_question_type_probabilities(
        eligible_types=eligible,
        target_difficulty=0.50,
    )

    assert np.isclose(
        sum(probabilities.values()),
        1.0,
    )

    assert (
        probabilities["country_to_currency"]
        > probabilities["country_to_capital"]
    )


def test_select_question_type():

    rng = np.random.default_rng(42)

    eligible = [
        "country_to_capital",
        "country_to_currency",
    ]

    result = select_question_type(
        rng=rng,
        eligible_types=eligible,
        target_difficulty=0.50,
    )

    assert result in eligible
