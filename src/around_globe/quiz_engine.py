from around_globe.scoring import (
    calculate_weighted_score,
    calculate_question_points,
)

class QuizSession:
    """
    Manages one quiz session.

    The question generator creates the questions.
    This class manages presentation, answers and scoring.
    """

    def __init__(self, questions):
        if not questions:
            raise ValueError(
                "A quiz must contain at least one question."
            )

        self.questions = questions
        self.current_index = 0
        self.answers = []

        self.total_questions = len(questions)

    # --------------------------------------------------
    # Session status
    # --------------------------------------------------

    @property
    def is_finished(self):
        return self.current_index >= self.total_questions

    @property
    def current_question_number(self):
        if self.is_finished:
            return self.total_questions

        return self.current_index + 1

    # --------------------------------------------------
    # Get the current question
    # --------------------------------------------------

    def get_current_question(self):
        """
        Return the current question without revealing
        its correct answer or internal answer metadata.
        """

        if self.is_finished:
            return None

        question = self.questions[self.current_index]

        # Only expose metadata needed by the presentation layer.
        safe_metadata = {}

        if "flag_url" in question.get("metadata", {}):
            safe_metadata["flag_url"] = (
                question["metadata"]["flag_url"]
            )

        return {
            "question_id": question["question_id"],
            "question_number": self.current_question_number,
            "total_questions": self.total_questions,
            "question_type": question["question_type"],
            "difficulty": question["difficulty"],
            "prompt": question["prompt"],
            "options": question["options"].copy(),
            "metadata": safe_metadata,
        }

    # --------------------------------------------------
    # Submit an answer
    # --------------------------------------------------

    def submit_answer(self, selected_answer):
        """
        Check and record the player's answer.

        The selected answer must match one of the
        displayed options.
        """

        if self.is_finished:
            raise RuntimeError(
                "The quiz has already finished."
            )

        question = self.questions[self.current_index]

        valid_options = question["options"]

        normalized_options = {
            str(option).strip().casefold()
            for option in valid_options
        }

        normalized_answer = (
            str(selected_answer).strip().casefold()
        )

        if normalized_answer not in normalized_options:
            raise ValueError(
                "Please select one of the available options."
            )

        correct_answer = question["correct_answer"]

        is_correct = (
            normalized_answer
            == str(correct_answer).strip().casefold()
        )

        answer_record = {
            "question_id": question["question_id"],
            "question_type": question["question_type"],
            "difficulty": question["difficulty"],
            "selected_answer": selected_answer,
            "correct_answer": correct_answer,
            "is_correct": is_correct,
            "score_weight": (
                calculate_question_points(
                    difficulty=question["difficulty"],
                    is_correct=is_correct,
                )
            ),
        }

        self.answers.append(answer_record)

        # Move to the next question.
        self.current_index += 1

        return {
            "is_correct": is_correct,
            "selected_answer": selected_answer,
            "correct_answer": correct_answer,
            "question_number": self.current_index,
            "quiz_finished": self.is_finished,
        }

    # --------------------------------------------------
    # Score calculation
    # --------------------------------------------------

    @property
    def correct_count(self):
        return sum(
            answer["is_correct"]
            for answer in self.answers
        )

    @property
    def incorrect_count(self):
        return len(self.answers) - self.correct_count

    @property
    def answered_count(self):
        return len(self.answers)

    @property
    def accuracy(self):
        if self.answered_count == 0:
            return 0.0

        return (
            self.correct_count
            / self.answered_count
        ) * 100

    # --------------------------------------------------
    # Final results
    # --------------------------------------------------

    def get_results(self):
        """Return the final quiz results."""

        if not self.is_finished:
            raise RuntimeError(
                "Complete all questions before "
                "requesting final results."
            )

        weighted = calculate_weighted_score(
            self.answers
        )

        return {
            "total_questions": self.total_questions,
            "answered_questions": self.answered_count,
            "correct_answers": self.correct_count,
            "incorrect_answers": self.incorrect_count,
            "accuracy_percentage": round(
                self.accuracy,
                2,
            ),
            "weighted_score": weighted[
                "weighted_points"
            ],
            "maximum_weight": weighted[
                "maximum_weight"
            ],
            "weighted_percentage": weighted[
                "weighted_percentage"
            ],
            "answers": self.answers.copy(),
        }
