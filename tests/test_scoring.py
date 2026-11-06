
import pytest

from around_globe.scoring import (
    DIFFICULTY_WEIGHTS,
    get_difficulty_weight,
    calculate_question_points,
    calculate_weighted_score,
)


def test_difficulty_weights():
    assert DIFFICULTY_WEIGHTS == {
        "easy": 0.25,
        "medium": 0.50,
        "hard": 0.85,
    }


def test_correct_question_points():
    assert calculate_question_points("easy", True) == 0.25
    assert calculate_question_points("medium", True) == 0.50
    assert calculate_question_points("hard", True) == 0.85


def test_incorrect_question_points():
    assert calculate_question_points("easy", False) == 0.0
    assert calculate_question_points("medium", False) == 0.0
    assert calculate_question_points("hard", False) == 0.0


def test_weighted_score():
    answers = [
        {"difficulty": "easy", "is_correct": True},
        {"difficulty": "easy", "is_correct": False},
        {"difficulty": "medium", "is_correct": True},
        {"difficulty": "medium", "is_correct": False},
        {"difficulty": "hard", "is_correct": True},
        {"difficulty": "hard", "is_correct": True},
    ]

    result = calculate_weighted_score(answers)

    assert result["weighted_points"] == 2.45
    assert result["maximum_weight"] == 3.20
    assert result["weighted_percentage"] == 76.56


def test_empty_answers():
    result = calculate_weighted_score([])

    assert result["weighted_points"] == 0.0
    assert result["maximum_weight"] == 0.0
    assert result["weighted_percentage"] == 0.0


def test_invalid_difficulty():
    with pytest.raises(ValueError):
        get_difficulty_weight("expert")


def test_invalid_correctness_type():
    with pytest.raises(TypeError):
        calculate_question_points("easy", 1)


def test_missing_answer_field():
    with pytest.raises(ValueError):
        calculate_weighted_score([
            {"difficulty": "easy"}
        ])