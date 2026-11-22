## 1. Overview

The `quiz_engine.py` module is the runtime session-management layer of the **Around the Globe Quiz** application.

Its responsibility is to take a previously generated list of quiz questions and manage one complete quiz attempt from the first question to the final result.

The engine is deliberately focused on **session state and answer processing**. It does not generate questions, calculate distractor similarity, render the Streamlit interface, write empirical datasets, or manage timestamps and persistence.

At a high level, the module performs five responsibilities:

1. **Question progression** — keeps track of which question is currently being answered.
2. **Answer validation** — verifies that the submitted answer is one of the displayed options.
3. **Correctness evaluation** — compares the selected answer with the generated correct answer.
4. **Performance statistics** — maintains counts and ordinary percentage accuracy.
5. **Difficulty-weighted scoring** — awards points according to the question's difficulty.

This separation keeps the quiz runtime independent from the question-generation and user-interface layers.

---

## 2. Module Responsibilities

The module explicitly manages:

- question progression
- answer validation
- correctness
- basic performance statistics
- difficulty-weighted scoring

It does **not** handle:

- Streamlit UI
- timestamps
- persistence
- empirical dataset writing

Those responsibilities belong to the application and empirical logging layers.

This boundary is important because `QuizSession` should remain a reusable Python-domain component rather than becoming coupled to Streamlit, CSV storage, or a particular presentation layer.

---

## 3. Position in the System

The quiz engine sits between the question-generation/scoring infrastructure and the application UI.

A simplified architecture is:

```text
Country / World Bank Data
          │
          ▼
   Dataset Builder
          │
          ▼
 Question Generator
          │
          │  generated question objects
          ▼
     QuizSession
          │
     ┌────┴────┐
     │         │
     ▼         ▼
   UI       Empirical
            Logging
     │
     ▼
 Player Answers
     │
     ▼
 Quiz Results
```

The important design principle is:

> `QuizSession` consumes generated questions; it does not redefine what a question means.

The question generator therefore remains the source of truth for question content, difficulty, and metadata.

---

# 4. Dependencies

The module imports the scoring functions:

```python
from around_globe.scoring import (
    calculate_question_points,
    calculate_weighted_score,
    get_difficulty_weight,
)
```

These functions provide the scoring logic used by the session.

The engine therefore delegates score calculations to `scoring.py` rather than duplicating scoring formulas internally.

This gives the system a clear separation:

```text
quiz_engine.py
    │
    ├── manages session state
    ├── validates submitted answers
    ├── records answer outcomes
    └── requests scoring calculations
             │
             ▼
        scoring.py
```

---

# 5. Core Class: `QuizSession`

The central abstraction is:

```python
class QuizSession:
```

`QuizSession` represents **one complete quiz attempt**.

A session contains:

- the generated questions
- the current question position
- submitted answers
- the total number of questions
- an optional session identifier
- an optional quiz seed

The constructor is:

```python
QuizSession(
    questions: list[dict[str, Any]],
    session_id: str | None = None,
    quiz_seed: int | None = None,
)
```

## Parameters

### `questions`

A list of generated question dictionaries.

The engine expects these questions to already contain the information needed for presentation and answer evaluation, including:

- `question_id`
- `question_type`
- `difficulty`
- `prompt`
- `options`
- `correct_answer`
- optional `metadata`

The engine does not generate or modify the semantic content of these questions.

### `session_id`

Optional unique identifier for the quiz attempt.

It is preserved in the final result so the application or logging layer can associate the result with a particular session.

### `quiz_seed`

Optional seed associated with the quiz generation process.

The engine does not use the seed to generate questions itself. It preserves the value as session metadata and returns it with the final results.

---

# 6. Constructor Validation

The constructor rejects an empty quiz:

```python
if not questions:
    raise ValueError(
        "A quiz must contain at least one question."
    )
```

This establishes an important invariant:

\[
N_{\text{questions}} \geq 1
\]

A `QuizSession` therefore always represents a non-empty quiz.

After validation, the constructor initializes:

```python
self.questions = questions
self.current_index = 0
self.answers = []
self.total_questions = len(questions)
self.session_id = session_id
self.quiz_seed = quiz_seed
```

The initial state is therefore:

```text
current_index = 0
answers = []
answered_count = 0
```

The first question is represented internally by index `0`, while the public question number is one-based.

---

# 7. Session State Model

The engine maintains two important pieces of mutable state:

## Current question position

```python
self.current_index
```

This is a zero-based index into the question list.

For example:

| Internal index | Public question number |
|---:|---:|
| 0 | 1 |
| 1 | 2 |
| 2 | 3 |
| 9 | 10 |

The public question number is therefore:

\[
\text{question number}
=
\text{current index}+1
\]

unless the quiz has already finished.

## Answer history

```python
self.answers
```

This list contains one answer record for every submitted answer.

Therefore:

\[
\text{answered count}
=
|\text{answers}|
\]

The answer history is the basis for:

- correct count
- incorrect count
- accuracy
- weighted score
- final results
- empirical logging integration

---

# 8. Session State Flow

The normal lifecycle is:

```text
QuizSession created
       │
       ▼
current_index = 0
answers = []
       │
       ▼
Display current question
       │
       ▼
Player selects answer
       │
       ▼
submit_answer()
       │
       ├── validate option
       ├── determine correctness
       ├── calculate weighted points
       ├── record answer
       └── advance index
       │
       ▼
More questions?
   │           │
  Yes          No
   │           │
   ▼           ▼
Display     get_results()
next
question
```

---

# 9. `is_finished`

```python
@property
def is_finished(self) -> bool:
```

This property determines whether every question has been answered.

The implementation is:

```python
return self.current_index >= self.total_questions
```

Therefore:

\[
\text{finished}
\iff
i \geq N
\]

where:

- \(i\) = current index
- \(N\) = total number of questions

For a ten-question quiz:

```text
index 0 → not finished
index 1 → not finished
...
index 9 → not finished
index 10 → finished
```

The property is intentionally computed from state rather than stored as a separate mutable Boolean.

This avoids having two pieces of state that could become inconsistent.

---

# 10. `current_question_number`

```python
@property
def current_question_number(self) -> int:
```

This property exposes the current question using human-friendly one-based numbering.

If the quiz is still active:

```python
return self.current_index + 1
```

If the quiz has finished:

```python
return self.total_questions
```

The finished-state behavior prevents the public question number from becoming:

\[
N+1
\]

after the final answer.

For example, after answering question 10:

```text
current_index = 10
current_question_number = 10
is_finished = True
```

---

# 11. Question Presentation

The engine provides three closely related methods:

```text
get_current_question()
get_current_question_full()
get_current_question_for_logging()
```

They deliberately have different exposure levels.

This is an important security and architectural boundary.

---

# 12. `get_current_question()`

```python
def get_current_question(self) -> dict[str, Any] | None:
```

This method returns the question intended for normal presentation to the player.

If the quiz is finished:

```python
return None
```

Otherwise it returns:

```python
{
    "question_id": ...,
    "question_number": ...,
    "total_questions": ...,
    "question_type": ...,
    "difficulty": ...,
    "prompt": ...,
    "options": ...,
    "metadata": ...
}
```

The method deliberately does **not** expose the internal correct answer.

It also does not expose all generator metadata.

Only presentation-relevant metadata is copied.

Currently, the method preserves:

```python
flag_url
```

when it exists in the generated question metadata.

---

# 13. Why Safe Question Presentation Matters

A generated question may internally look conceptually like:

```text
prompt
options
correct_answer
difficulty
metadata
```

The player-facing representation should instead be:

```text
prompt
options
difficulty
safe presentation metadata
```

The correct answer must remain internal until the player submits an answer.

This creates a clean boundary:

```text
                 INTERNAL
                    │
      ┌─────────────┴─────────────┐
      │                           │
correct_answer              full metadata
      │                           │
      └─────────────┬─────────────┘
                    │
              QuizSession
                    │
                    ▼
              SAFE OUTPUT
                    │
          prompt + options +
          presentation metadata
                    │
                    ▼
                   UI
```

This prevents accidental leakage of answer information through the normal presentation API.

---

# 14. Defensive Copies

The question options are returned using:

```python
question["options"].copy()
```

Likewise, presentation metadata is copied.

This means the caller receives a separate dictionary/list object rather than the original mutable structures.

The design reduces the risk that UI code accidentally mutates the internally stored question.

Conceptually:

```text
Internal question
       │
       ├── original options
       │
       └── original metadata

get_current_question()
       │
       ├── copied options
       └── copied safe metadata
```

---

# 15. `get_current_question_full()`

```python
def get_current_question_full(self) -> dict[str, Any] | None:
```

This method returns the complete generated question.

It is intended for:

- empirical logging
- trusted application code

Unlike `get_current_question()`, it preserves the complete question structure.

The returned object contains:

```python
{
    **question,
    "options": question["options"].copy(),
    "metadata": question.get("metadata", {}).copy(),
}
```

Therefore the method preserves:

- question ID
- question type
- difficulty
- prompt
- options
- correct answer
- generator metadata

while still copying mutable options and metadata.

---

# 16. `get_current_question_for_logging()`

```python
def get_current_question_for_logging(self):
```

This method is specifically intended for the empirical logging layer.

It returns the information required to record the question that was actually presented and answered.

The returned structure contains:

```python
{
    "question_id": ...,
    "question_type": ...,
    "difficulty": ...,
    "prompt": ...,
    "options": ...,
    "correct_answer": ...,
    "metadata": ...
}
```

Unlike the normal presentation method, this includes:

```python
"correct_answer"
```

because the logging layer is trusted to use it for empirical records.

The distinction can therefore be summarized as:

| Method | Correct answer exposed? | Intended use |
|---|---|---|
| `get_current_question()` | No | Player/UI |
| `get_current_question_full()` | Yes | Trusted application code |
| `get_current_question_for_logging()` | Yes | Empirical logging |

---

# 17. Answer Submission

The central runtime operation is:

```python
submit_answer(selected_answer)
```

Its responsibility is to:

1. verify that the quiz is active
2. verify that the submitted answer is displayed
3. determine correctness
4. calculate difficulty-weighted points
5. create an answer record
6. append the record to session history
7. advance to the next question
8. return the immediate result

The complete flow is:

```text
submit_answer(selected_answer)
          │
          ▼
   Quiz finished?
      │       │
     Yes      No
      │        │
      ▼        ▼
   Runtime   Read current
    Error     question
                │
                ▼
        Validate submitted option
                │
                ▼
         Normalize answer text
                │
                ▼
        Compare with correct answer
                │
                ▼
       Calculate weighted points
                │
                ▼
         Create answer record
                │
                ▼
        Append to answer history
                │
                ▼
       current_index += 1
                │
                ▼
          Return result
```

---

# 18. Finished-Quiz Protection

Before processing an answer:

```python
if self.is_finished:
    raise RuntimeError(
        "The quiz has already finished."
    )
```

This prevents additional answers from being submitted after the final question.

The state transition is therefore one-directional:

```text
ACTIVE
  │
  │ submit answers
  ▼
ACTIVE
  │
  │ final answer
  ▼
FINISHED
```

There is no method in this module that moves a finished session back to an earlier question.

---

# 19. Answer Validation

The displayed options are retrieved:

```python
valid_options = question["options"]
```

The engine then normalizes all options:

```python
normalized_options = {
    str(option).strip().casefold()
    for option in valid_options
}
```

The submitted answer is normalized in the same way:

```python
normalized_answer = (
    str(selected_answer)
    .strip()
    .casefold()
)
```

This provides case-insensitive and whitespace-tolerant validation.

For example, an option such as:

```text
Paris
```

can be matched by:

```text
paris
PARIS
 Paris
PARIS 
```

because the comparison uses:

1. string conversion
2. whitespace stripping
3. case folding

---

# 20. Why Validation Uses the Displayed Options

The engine does not merely check whether the selected answer equals the correct answer.

It first checks whether the answer belongs to the options actually displayed to the player.

This is important because the player should only be allowed to submit an answer that was part of the current multiple-choice question.

The validation condition is:

\[
a \in O
\]

where:

- \(a\) = normalized submitted answer
- \(O\) = normalized set of displayed options

If the condition fails, the engine raises:

```python
ValueError(
    "Please select one of the available options."
)
```

No answer record is created and the question does not advance.

---

# 21. Correctness Evaluation

Once the submitted answer is confirmed to be one of the displayed options, the engine retrieves:

```python
correct_answer = question["correct_answer"]
```

Correctness is then determined by normalized comparison:

\[
C =
\begin{cases}
1 & \text{if } a = c \\
0 & \text{otherwise}
\end{cases}
\]

where:

- \(a\) = normalized selected answer
- \(c\) = normalized correct answer

The implementation:

```python
is_correct = (
    normalized_answer
    == str(correct_answer)
    .strip()
    .casefold()
)
```

This means the correctness comparison follows the same normalization rules as option validation.

---

# 22. Difficulty-Weighted Points

After correctness is determined, the engine calculates question points:

```python
weighted_points = calculate_question_points(
    difficulty=difficulty,
    is_correct=is_correct,
)
```

The quiz engine therefore does not implement the scoring formula itself.

Instead:

```text
QuizSession
     │
     ▼
calculate_question_points()
     │
     ▼
difficulty-aware points
```

This is important for maintainability because all scoring rules remain centralized in `scoring.py`.

---

# 23. Difficulty Weight

The engine also stores the difficulty weight associated with the question:

```python
self._get_difficulty_weight(difficulty)
```

This helper delegates to:

```python
get_difficulty_weight(difficulty)
```

from `scoring.py`.

The resulting value is recorded in the answer history.

This means every answer record preserves both:

- the difficulty label
- the numerical difficulty weight

---

# 24. Answer Record

For every valid submission, the engine creates an answer record containing:

```python
{
    "question_id": ...,
    "question_number": ...,
    "question_type": ...,
    "difficulty": ...,
    "selected_answer": ...,
    "correct_answer": ...,
    "is_correct": ...,
    "difficulty_weight": ...,
    "weighted_points": ...
}
```

This record is the fundamental unit of session performance data.

It preserves both the player's response and the scoring information required for later analysis.

---

# 25. Answer History

After creating the answer record:

```python
self.answers.append(answer_record)
```

The session then advances:

```python
self.current_index += 1
```

The ordering is important.

The engine first records the answer while the current question number still refers to the answered question, then advances the session state.

Therefore:

```text
Current question = 5

create answer record:
    question_number = 5

append answer

advance:
    current_index = 5

next public question:
    question_number = 6
```

---

# 26. Immediate Submission Result

`submit_answer()` returns:

```python
{
    "is_correct": ...,
    "selected_answer": ...,
    "correct_answer": ...,
    "question_number": ...,
    "quiz_finished": ...,
    "difficulty": ...,
    "difficulty_weight": ...,
    "weighted_points": ...
}
```

This result is intended for immediate application behavior.

For example, the UI can use it to determine:

- whether the answer was correct
- what the correct answer was
- how many questions have been processed
- whether the quiz has ended
- how many points the answer earned

---

# 27. Important Distinction: Submission Result vs Answer History

There are two related but different structures.

## Immediate result

Returned directly from:

```python
submit_answer()
```

It describes the result of the current submission.

## Answer history

Stored internally in:

```python
self.answers
```

It accumulates all submitted answers.

Therefore:

```text
submit_answer()
      │
      ├── immediate result → application/UI
      │
      └── answer record → self.answers
```

---

# 28. Score Helper: `_get_difficulty_weight`

```python
@staticmethod
def _get_difficulty_weight(
    difficulty: str,
) -> float:
```

This is a small delegation helper.

Its implementation is:

```python
return get_difficulty_weight(difficulty)
```

The method keeps difficulty-weight lookup encapsulated inside the quiz engine while ensuring the actual scoring definition remains in `scoring.py`.

---

# 29. `correct_count`

```python
@property
def correct_count(self) -> int:
```

Returns the number of correctly answered questions.

It is calculated as:

\[
C = \sum_{i=1}^{n} I_i
\]

where:

\[
I_i =
\begin{cases}
1 & \text{if answer } i \text{ is correct}\\
0 & \text{otherwise}
\end{cases}
\]

The implementation sums the Boolean `is_correct` values in the answer records.

Because Python treats:

```text
True  = 1
False = 0
```

the sum directly produces the number of correct answers.

---

# 30. `incorrect_count`

```python
@property
def incorrect_count(self) -> int:
```

Returns:

\[
I = A-C
\]

where:

- \(A\) = number of answered questions
- \(C\) = number of correct answers

The implementation is:

```python
len(self.answers) - self.correct_count
```

This avoids maintaining a second mutable counter.

---

# 31. `answered_count`

```python
@property
def answered_count(self) -> int:
```

Returns:

```python
len(self.answers)
```

Therefore:

\[
A = |\text{answers}|
\]

The property is always consistent with the answer history because it is derived directly from that list.

---

# 32. Ordinary Accuracy

```python
@property
def accuracy(self) -> float:
```

The engine calculates ordinary percentage accuracy as:

\[
\text{Accuracy}
=
\frac{C}{A}\times100
\]

where:

- \(C\) = correct answers
- \(A\) = answered questions

If no questions have been answered:

```python
return 0.0
```

This prevents division by zero.

For example, if a player answers 8 questions and gets 6 correct:

\[
\text{Accuracy}
=
\frac{6}{8}\times100
=
75\%
\]

The result is expressed as a percentage rather than a proportion.

---

# 33. Ordinary Accuracy vs Weighted Score

The quiz tracks two distinct performance concepts.

## Ordinary accuracy

Treats every question equally:

\[
\text{Accuracy}
=
\frac{\text{correct answers}}
{\text{answered questions}}
\times100
\]

## Difficulty-weighted performance

Uses the scoring system from `scoring.py`.

This distinction matters because two players with the same number of correct answers may have different weighted scores if they answered questions of different difficulties.

Conceptually:

```text
                    Player performance
                           │
              ┌────────────┴────────────┐
              ▼                         ▼
       Ordinary accuracy         Weighted score
       "How many correct?"      "How difficult were
                                  the questions?"
```

---

# 34. Final Results

The final results method is:

```python
def get_results(self) -> dict[str, Any]:
```

It can only be called after all questions have been answered.

If the quiz is incomplete:

```python
raise RuntimeError(
    "Complete all questions before requesting final results."
)
```

This establishes the invariant:

\[
\text{get\_results() allowed}
\iff
\text{is\_finished}
\]

---

# 35. Final Weighted Score Calculation

When the session is complete, the engine delegates weighted scoring to:

```python
calculate_weighted_score(self.answers)
```

The scoring module returns:

```python
weighted["weighted_points"]
weighted["maximum_weight"]
weighted["weighted_percentage"]
```

The quiz engine then packages these values with the session-level statistics.

This separation means the engine manages **when** scoring is performed, while `scoring.py` determines **how** weighted scoring is calculated.

---

# 36. Final Result Structure

`get_results()` returns:

```python
{
    "session_id": ...,
    "quiz_seed": ...,
    "total_questions": ...,
    "answered_questions": ...,
    "correct_answers": ...,
    "incorrect_answers": ...,
    "accuracy_percentage": ...,
    "weighted_points": ...,
    "maximum_weight": ...,
    "weighted_percentage": ...,
    "answers": ...
}
```

The final result therefore combines:

### Session metadata

- `session_id`
- `quiz_seed`

### Question totals

- `total_questions`
- `answered_questions`

### Performance

- `correct_answers`
- `incorrect_answers`
- `accuracy_percentage`

### Difficulty-aware scoring

- `weighted_points`
- `maximum_weight`
- `weighted_percentage`

### Detailed history

- `answers`

---

# 37. Accuracy Rounding

Final ordinary accuracy is rounded to two decimal places:

```python
round(self.accuracy, 2)
```

For example:

```text
66.666666... → 66.67
```

The underlying calculation remains based on the exact count ratio; rounding is applied only when constructing the final result.

---

# 38. Why `get_results()` Requires Completion

The engine intentionally does not expose a final result for an incomplete quiz.

This avoids ambiguity around fields such as:

```text
maximum_weight
weighted_percentage
```

and ensures that the final result represents a complete quiz attempt.

For an incomplete session, the application can instead use:

```python
answered_count
correct_count
incorrect_count
accuracy
```

to inspect intermediate performance.

---

# 39. Complete State Transition

The complete state transition can be represented as:

```text
                    ┌────────────────────┐
                    │   QuizSession()    │
                    └─────────┬──────────┘
                              │
                              ▼
                   ┌──────────────────────┐
                   │ current_index = 0    │
                   │ answers = []         │
                   └──────────┬───────────┘
                              │
                              ▼
                   ┌──────────────────────┐
                   │ get_current_question │
                   └──────────┬───────────┘
                              │
                              ▼
                   ┌──────────────────────┐
                   │   Player selects     │
                   │       answer         │
                   └──────────┬───────────┘
                              │
                              ▼
                   ┌──────────────────────┐
                   │   submit_answer()     │
                   └──────────┬───────────┘
                              │
                              ▼
                    Validate submitted option
                              │
                              ▼
                    Evaluate correctness
                              │
                              ▼
                    Calculate points
                              │
                              ▼
                     Record answer
                              │
                              ▼
                    Advance current_index
                              │
                              ▼
                       is_finished?
                       /           \
                     No             Yes
                     │               │
                     ▼               ▼
                Next question    get_results()
```

---

# 40. Interaction with `question_generator.py`

The quiz engine does not construct questions.

The expected relationship is:

```text
question_generator.py
          │
          │ generate_questions(...)
          ▼
   list[dict[str, Any]]
          │
          ▼
    QuizSession(...)
```

The generated question remains the source of truth for:

- prompt
- options
- correct answer
- question type
- difficulty
- metadata

The engine consumes this information without recalculating it.

This is particularly important for the project's difficulty system because the difficulty label attached to a generated question is preserved through the entire session and used by the scoring layer.

---

# 41. Interaction with `difficulty.py`

`difficulty.py` determines intended difficulty during question generation.

The quiz engine does not select difficulty.

Instead, it consumes the generated difficulty:

```python
difficulty = question["difficulty"]
```

and passes it to the scoring layer.

Therefore the dependency direction is:

```text
difficulty.py
      │
      ▼
question_generator.py
      │
      ▼
quiz_engine.py
      │
      ▼
scoring.py
```

This prevents the runtime session from changing the intended difficulty of a question.

---

# 42. Interaction with `distractors.py`

The distractor system is upstream of the quiz engine.

Distractors are selected while the question is generated.

The quiz engine only receives the completed option list:

```python
question["options"]
```

It does not:

- calculate distractor similarity
- rank distractors
- regenerate distractors
- validate statistical difficulty
- modify option plausibility

Therefore:

```text
distractors.py
      │
      ▼
question_generator.py
      │
      ▼
complete question
      │
      ▼
quiz_engine.py
```

---

# 43. Interaction with `scoring.py`

`scoring.py` is the most direct dependency.

The quiz engine calls:

```python
calculate_question_points()
```

for individual answers.

At completion it calls:

```python
calculate_weighted_score()
```

It also uses:

```python
get_difficulty_weight()
```

to store the numerical difficulty weight in each answer record.

This creates a clean division:

| Module | Main responsibility |
|---|---|
| `question_generator.py` | Generate question |
| `difficulty.py` | Select intended difficulty/type |
| `distractors.py` | Construct plausible options |
| `quiz_engine.py` | Manage quiz attempt |
| `scoring.py` | Calculate points |
| UI | Present quiz and collect input |
| empirical logging | Persist response data |

---

# 44. Interaction with the UI

The quiz engine is UI-independent.

The Streamlit layer can use methods such as:

```python
get_current_question()
submit_answer()
get_results()
```

without needing the quiz engine to know anything about Streamlit widgets.

A typical UI interaction is:

```text
Streamlit
    │
    ▼
get_current_question()
    │
    ▼
display prompt/options
    │
    ▼
user selects option
    │
    ▼
submit_answer(selected_answer)
    │
    ▼
display feedback
    │
    ▼
repeat
    │
    ▼
get_results()
```

This architecture makes the core quiz logic easier to test independently from the UI.

---

# 45. Interaction with Empirical Logging

The engine deliberately does not write the empirical dataset itself.

Instead, the application/logging layer can request:

```python
get_current_question_for_logging()
```

before or around answer submission and combine that information with the submission result.

This allows the empirical logging system to record information such as:

- question identity
- question type
- difficulty
- prompt
- options
- correct answer
- selected answer
- correctness
- scoring information
- generator metadata

without making `quiz_engine.py` responsible for file I/O.

---

# 46. Why Persistence Is Outside the Engine

The quiz engine stores state in memory:

```python
self.answers
self.current_index
```

It does not write these structures to:

- CSV
- database
- JSON
- session storage

This is intentional.

Persistence requirements can change independently from quiz logic.

For example, the application might later use:

```text
CSV
database
cloud storage
session state
API
```

without requiring changes to the core answer-validation logic.

---

# 47. Error Handling

The module uses explicit exceptions for invalid state and invalid input.

## Empty quiz

```python
ValueError
```

Raised when no questions are provided.

## Submission after completion

```python
RuntimeError
```

Raised when attempting to answer after the quiz has finished.

## Invalid answer

```python
ValueError
```

Raised when the selected answer is not one of the displayed options.

## Requesting final results too early

```python
RuntimeError
```

Raised when `get_results()` is called before every question has been answered.

The error model is therefore:

| Situation | Exception |
|---|---|
| Empty question list | `ValueError` |
| Invalid option | `ValueError` |
| Answer after completion | `RuntimeError` |
| Final results before completion | `RuntimeError` |

---

# 48. Input Normalization

Answer handling uses:

```python
str(...)
.strip()
.casefold()
```

The normalization process can be represented as:

\[
x
\rightarrow
\operatorname{str}(x)
\rightarrow
\operatorname{strip}(x)
\rightarrow
\operatorname{casefold}(x)
\]

This is applied both to:

- displayed options
- submitted answer
- correct answer

The same normalization pipeline therefore governs validation and correctness.

---

# 49. Why `casefold()` Is Used

`casefold()` provides stronger case normalization than a simple lowercase transformation and is appropriate for case-insensitive string comparison.

The engine's intention is not to alter the stored answer. It only normalizes values temporarily for comparison.

The original selected answer is preserved in the answer record:

```python
"selected_answer": selected_answer
```

This is important for empirical analysis because the original user input remains available.

---

# 50. Data Integrity Invariants

The engine maintains several important invariants.

## Non-empty quiz

\[
N \geq 1
\]

## Answer count

\[
A = |\text{answers}|
\]

## Correct + incorrect

\[
C + I = A
\]

## Current index

For an active quiz:

\[
0 \leq i < N
\]

For a finished quiz:

\[
i = N
\]

under the normal sequential progression.

## Accuracy

For \(A>0\):

\[
0 \leq \text{Accuracy} \leq 100
\]

These relationships make the session state internally consistent.

---

# 51. Sequential Progression

The engine is intentionally sequential.

Only:

```python
self.questions[self.current_index]
```

is treated as the active question.

After a valid answer:

```python
self.current_index += 1
```

There is no method for:

- skipping a question
- going backwards
- answering the same question twice
- changing a previous answer
- submitting multiple answers to one question

This gives the session a simple state machine and prevents accidental double scoring.

---

# 52. No Double Submission

Once an answer is accepted:

```text
answer recorded
      │
      ▼
index advanced
      │
      ▼
previous question is no longer current
```

A second submission cannot target the previous question because the current index has already advanced.

This is particularly important for weighted scoring because it prevents one question from receiving points multiple times through the normal API.

---

# 53. Complete Functional Inventory

| Function / property | Purpose |
|---|---|
| `QuizSession.__init__()` | Initialize a quiz attempt |
| `is_finished` | Determine whether all questions are answered |
| `current_question_number` | Return public question number |
| `get_current_question()` | Return safe player-facing question |
| `get_current_question_full()` | Return complete generated question |
| `get_current_question_for_logging()` | Return logging-oriented question data |
| `submit_answer()` | Validate, score, record, and advance |
| `_get_difficulty_weight()` | Delegate difficulty-weight lookup |
| `correct_count` | Count correct answers |
| `incorrect_count` | Count incorrect answers |
| `answered_count` | Count submitted answers |
| `accuracy` | Calculate ordinary percentage accuracy |
| `get_results()` | Return complete final result |

---

# 54. Complexity

Let:

- \(N\) = number of questions
- \(K\) = number of answer options for the current question
- \(A\) = number of answers already recorded

## Initialization

Creating the session is approximately:

\[
O(N)
\]

because the question list is stored and its length is obtained.

## Question retrieval

`get_current_question()` operates on the current question and its options:

\[
O(K)
\]

because the options are copied.

## Answer validation

The displayed options are normalized into a set:

\[
O(K)
\]

For a standard four-option question:

\[
K=4
\]

so this is effectively constant time.

## Answer recording

Appending an answer is amortized:

\[
O(1)
\]

## Correct count

`correct_count` scans the answer history:

\[
O(A)
\]

## Incorrect count

Uses `len(self.answers)` plus `correct_count`, so:

\[
O(A)
\]

## Accuracy

Also depends on `correct_count`:

\[
O(A)
\]

## Final weighted score

The complexity of `get_results()` is dominated by:

```python
calculate_weighted_score(self.answers)
```

and therefore depends on the implementation of `scoring.py`.

For a normal quiz with a small number of questions, these operations are computationally inexpensive.

---

# 55. Memory Complexity

The session retains:

```python
self.questions
self.answers
```

Therefore memory usage is approximately:

\[
O(N + A)
\]

where:

- \(N\) = number of questions
- \(A\) = number of submitted answers

At completion:

\[
A=N
\]

so the session's retained state is approximately:

\[
O(N)
\]

apart from the size of each question and answer record.

---

# 56. Reproducibility

The `quiz_seed` is stored with the session:

```python
self.quiz_seed = quiz_seed
```

The engine itself does not use this seed to generate randomness.

Instead, it preserves the seed that was associated with quiz generation.

This is useful for reproducibility because the final results can retain the identifier of the random-generation configuration used upstream.

The conceptual pipeline is:

```text
quiz_seed
    │
    ▼
question generation
    │
    ▼
generated questions
    │
    ▼
QuizSession
    │
    ▼
final result includes quiz_seed
```

---

# 57. Metadata Preservation

Question metadata is not discarded by the engine.

The complete-question methods preserve metadata so that downstream logging and analysis can retain information produced by the generator.

This is particularly useful for the project's statistical and empirical analyses because generated questions may contain metadata related to:

- difficulty
- source values
- distractor construction
- similarity diagnostics
- question-specific generation information

The engine itself does not interpret such metadata; it preserves it for trusted downstream use.

---

# 58. Statistical Interpretation of Engine Data

The engine produces an answer history that can serve as the basis for empirical quiz-performance analysis.

For each answered question, the record contains:

```text
question_id
question_number
question_type
difficulty
selected_answer
correct_answer
is_correct
difficulty_weight
weighted_points
```

This allows later analysis of performance by:

- difficulty
- question type
- player
- question
- score
- correctness

For example, ordinary correctness can be represented as:

\[
Y_i =
\begin{cases}
1 & \text{correct}\\
0 & \text{incorrect}
\end{cases}
\]

and empirical accuracy for a group can be estimated as:

\[
\hat p = \frac{\sum_i Y_i}{n}
\]

The engine itself does not perform this statistical inference. It simply records the structured observations needed by the empirical analysis layer.

---

# 59. Relationship to Difficulty Validation

The project includes statistical validation of generated question difficulty.

That analysis concerns whether generated questions exhibit the intended ordering of difficulty.

The quiz engine should not be confused with that validation system.

There are two distinct stages:

```text
GENERATION / VALIDATION
───────────────────────
difficulty.py
      │
question_generator.py
      │
distractors.py
      │
statistical validation
      │
      ▼
generated question

RUNTIME
───────
generated question
      │
      ▼
QuizSession
      │
      ▼
player response
      │
      ▼
empirical logging
```

The engine consumes the generated difficulty label; it does not statistically validate it.

---

# 60. Difficulty-Weighted Scoring Concept

The purpose of difficulty weighting is to distinguish between merely counting correct answers and accounting for the difficulty of the questions answered correctly.

For question \(i\), let:

- \(Y_i\) = correctness indicator
- \(w_i\) = difficulty weight

Then a generic weighted point contribution is:

\[
P_i = f(w_i,Y_i)
\]

where \(f\) is implemented in `scoring.py`.

The total weighted score is then determined from the collection:

\[
P = \sum_{i=1}^{N} P_i
\]

The exact scoring formula should therefore be documented and maintained in `scoring.py`, not duplicated here.

---

# 61. Why Scoring Is Delegated

Duplicating scoring formulas inside `quiz_engine.py` would create a maintenance risk.

For example, if the scoring system changed:

```text
Old scoring rule
       │
       ├── scoring.py updated
       └── quiz_engine.py old formula
```

the application could produce inconsistent results.

By delegating:

```text
QuizSession
     │
     ├── calculate_question_points()
     └── calculate_weighted_score()
             │
             ▼
         scoring.py
```

there is a single source of truth for score calculations.

---

# 62. Security and Information Exposure

Although this is not a security-sensitive application in the conventional sense, answer exposure is still an important design concern.

The normal presentation method intentionally excludes:

```text
correct_answer
```

The complete question and logging methods are explicitly intended for trusted internal code.

This produces three information levels:

```text
Level 1 — Player
    prompt
    options
    safe metadata

Level 2 — Trusted application
    complete question

Level 3 — Logging / analysis
    complete question + answer outcome
```

This separation reduces accidental leakage through the UI layer.

---

# 63. Defensive Copying and Mutation Control

The engine copies mutable structures when returning question data:

```python
"options": question["options"].copy()
```

and:

```python
"metadata": dict(...)
```

This avoids exposing the same mutable list/dictionary used internally.

However, the question dictionaries themselves are stored as provided to the constructor.

Therefore the broader application should treat the original generated question list as session-owned state after construction.

---

# 64. Recommended Usage Pattern

A typical application flow is:

```python
questions = generate_questions(...)

session = QuizSession(
    questions=questions,
    session_id=session_id,
    quiz_seed=quiz_seed,
)

while not session.is_finished:
    question = session.get_current_question()

    # UI displays question and collects selection
    selected_answer = ...

    result = session.submit_answer(selected_answer)

results = session.get_results()
```

This pattern keeps the engine independent of the UI.

---

# 65. Example Session Lifecycle

Suppose a quiz contains three questions.

Initial state:

```text
current_index = 0
answers = []
```

### Question 1

```text
get_current_question()
```

returns question 1.

Player answers.

```text
submit_answer(...)
```

records the response and advances:

```text
current_index = 1
answers = [answer_1]
```

### Question 2

The engine returns question 2.

After submission:

```text
current_index = 2
answers = [answer_1, answer_2]
```

### Question 3

After submission:

```text
current_index = 3
answers = [answer_1, answer_2, answer_3]
```

Now:

```python
session.is_finished
```

is:

```text
True
```

The application can call:

```python
session.get_results()
```

---

# 66. State Example

A completed session can conceptually be represented as:

```text
QuizSession
│
├── questions
│   ├── Q1
│   ├── Q2
│   └── Q3
│
├── current_index = 3
│
├── total_questions = 3
│
├── session_id
│
├── quiz_seed
│
└── answers
    ├── Q1 response
    ├── Q2 response
    └── Q3 response
```

The question list remains the original generated quiz, while `answers` represents the player's interaction with it.

---

# 67. Separation of Responsibilities

The module follows a strong separation-of-concerns design.

## Question generation

Responsible for:

- selecting question types
- selecting targets
- generating prompts
- selecting correct answers
- selecting distractors
- assigning difficulty
- attaching metadata

## Quiz engine

Responsible for:

- session state
- question progression
- answer validation
- correctness
- answer records
- performance statistics
- invoking scoring

## Scoring

Responsible for:

- difficulty weights
- question points
- aggregate weighted score

## UI

Responsible for:

- rendering
- buttons/widgets
- player interaction
- visual feedback
- navigation

## Empirical logging

Responsible for:

- timestamps
- response persistence
- empirical dataset construction

This modularity makes each component independently testable.

---

# 68. Testing Strategy

The quiz engine can be tested without launching Streamlit.

Important test categories include:

## Constructor tests

Verify:

- empty question list raises `ValueError`
- valid question list initializes correctly
- question count is correct
- index starts at zero
- answer history starts empty

## State tests

Verify:

- first question number is 1
- `is_finished` is initially false
- final submission changes `is_finished` to true
- question number remains equal to the total after completion

## Presentation tests

Verify:

- current question is returned
- finished session returns `None`
- correct answer is not included in safe presentation output
- options are copied
- flag metadata is exposed when available

## Validation tests

Verify:

- valid option is accepted
- case differences are accepted
- surrounding whitespace is accepted
- invalid option raises `ValueError`

## Correctness tests

Verify:

- correct answer produces `is_correct=True`
- incorrect answer produces `is_correct=False`

## Progression tests

Verify:

- one valid submission increments the current index
- each question can only be answered once through the sequential API
- final submission finishes the quiz

## Statistics tests

Verify:

\[
C + I = A
\]

and:

\[
\text{accuracy}
=
\frac{C}{A}\times100
\]

for non-empty answer histories.

## Completion tests

Verify:

- `get_results()` raises `RuntimeError` before completion
- final results contain all required summary fields
- final results contain the answer history

---

# 69. Example Test Scenarios

A minimal test fixture can use questions such as:

```python
questions = [
    {
        "question_id": "q1",
        "question_type": "country_to_capital",
        "difficulty": "easy",
        "prompt": "What is the capital of France?",
        "options": ["Paris", "Rome", "Berlin", "Madrid"],
        "correct_answer": "Paris",
        "metadata": {},
    }
]
```

Then:

```python
session = QuizSession(questions)
```

should produce:

```text
answered_count = 0
current_question_number = 1
is_finished = False
```

Submitting:

```python
session.submit_answer(" paris ")
```

should accept the answer because comparison is normalized using stripping and case folding.

After submission:

```text
answered_count = 1
correct_count = 1
incorrect_count = 0
is_finished = True
```

---

# 70. Common Failure Modes

## Empty quiz

Cause:

```python
QuizSession([])
```

Result:

```text
ValueError
```

Solution:

Provide at least one generated question.

## Invalid option

Cause:

```python
session.submit_answer("not an option")
```

Result:

```text
ValueError
```

The current question remains unanswered.

## Submission after completion

Cause:

```python
session.submit_answer(...)
```

after all questions have already been processed.

Result:

```text
RuntimeError
```

## Final results too early

Cause:

```python
session.get_results()
```

before every question has been answered.

Result:

```text
RuntimeError
```

These failures are intentional safeguards rather than unexpected system errors.

---

# 71. Important Integration Assumptions

The engine assumes that generated question dictionaries contain the fields required by the runtime.

In particular, the question-generation layer is expected to provide:

```text
question_id
question_type
difficulty
prompt
options
correct_answer
```

and optionally:

```text
metadata
```

The quiz engine does not perform the full schema validation that belongs to question generation.

Therefore malformed generated questions should ideally be detected before they reach `QuizSession`.

---

# 72. Why the Generator Remains the Source of Truth

The class documentation explicitly states that:

> The question generator remains the source of truth for question content, difficulty, and metadata.

This principle prevents the engine from silently changing generated questions.

For example, if the generator assigns:

```text
difficulty = hard
```

the engine does not reinterpret or downgrade that difficulty.

Likewise, if the generator provides specific metadata, the engine preserves it for trusted downstream use.

---

# 73. Runtime vs Generation-Time Validation

There are two different kinds of validation in the overall system.

## Generation-time validation

Performed before a question enters the quiz:

```text
question structure
answer validity
option uniqueness
difficulty
metadata
generation constraints
```

## Runtime validation

Performed by `QuizSession`:

```text
is the quiz active?
is the submitted answer displayed?
is the answer correct?
```

The distinction is:

```text
Generated question
       │
       ▼
Generation validation
       │
       ▼
QuizSession
       │
       ▼
Runtime answer validation
```

Neither layer should unnecessarily duplicate the other's responsibilities.

---

# 74. Empirical Data Pipeline

The quiz engine contributes to the broader empirical pipeline:

```text
Question Generator
       │
       ▼
Generated Question
       │
       ▼
QuizSession
       │
       ├──────────────┐
       │              │
       ▼              ▼
Question display   Answer submission
                       │
                       ▼
                 Answer record
                       │
                       ▼
               Empirical Logger
                       │
                       ▼
              quiz_responses.csv
                       │
                       ▼
             Empirical Analysis
```

The engine is therefore the runtime bridge between generated questions and observed player responses.

---

# 75. Role in the Statistical Analysis

The generated question dataset is used for validation of the difficulty-generation system.

The empirical quiz-response dataset is different.

It records actual player behavior.

The quiz engine contributes observations such as:

\[
Y_i \in \{0,1\}
\]

for correctness, together with:

- question type
- intended difficulty
- selected answer
- correct answer
- weighted points

These observations can later support descriptive and inferential analysis of actual quiz performance.

The engine itself does not perform those analyses.

---

# 76. Design Principles

The module follows several core design principles.

### 1. Single responsibility

`QuizSession` manages a quiz attempt rather than the entire application.

### 2. Separation of concerns

Question generation, scoring, UI, logging, and session management are separate.

### 3. Explicit state

The current question and answer history are represented directly.

### 4. Defensive validation

Invalid answers and invalid session transitions are rejected.

### 5. Delegated scoring

Scoring logic is centralized in `scoring.py`.

### 6. Safe presentation

Normal player-facing question retrieval does not expose the correct answer.

### 7. Metadata preservation

Trusted methods retain generated metadata for downstream analysis.

### 8. UI independence

The engine does not depend on Streamlit.

### 9. Sequential consistency

Each valid answer advances the session exactly once.

---

# 77. Why a Dedicated Quiz Engine Is Useful

Without a dedicated session layer, application code would have to manage:

```text
current question
answer history
validation
correctness
scoring
question progression
completion state
```

inside the UI.

That would create tightly coupled code such as:

```text
Streamlit widget
      │
      ├── question generation
      ├── answer validation
      ├── scoring
      ├── logging
      └── session state
```

The current architecture instead provides:

```text
Streamlit
    │
    ▼
QuizSession
    │
    ├── answer validation
    ├── progression
    ├── correctness
    └── scoring delegation
```

This makes the system easier to test, maintain, and extend.

---

# 78. Extension Opportunities

The current implementation is intentionally focused.

Possible future extensions could include:

- explicit question navigation
- answer review
- session restart
- time-aware scoring
- per-question response time
- pause/resume
- configurable retry behavior
- persistence adapters
- richer performance summaries

Such features should be added carefully so that the core responsibilities remain separated.

For example, timestamp collection should remain in the application or empirical logging layer unless the architecture explicitly decides that response timing belongs to the session domain.

---

# 79. Complete End-to-End Flow

The complete system-level runtime flow is:

```text
                  ┌──────────────────────┐
                  │   Dataset Builder    │
                  └──────────┬───────────┘
                             │
                             ▼
                  ┌──────────────────────┐
                  │ Question Generator   │
                  └──────────┬───────────┘
                             │
                             │ generated questions
                             ▼
                  ┌──────────────────────┐
                  │     QuizSession      │
                  └──────────┬───────────┘
                             │
                  ┌──────────┴───────────┐
                  │                      │
                  ▼                      ▼
          Safe question output    Logging question
                  │                      │
                  ▼                      ▼
                 UI              Empirical Logger
                  │                      │
                  ▼                      │
          Player selects answer         │
                  │                      │
                  ▼                      │
          submit_answer()               │
                  │                      │
                  ├── validation         │
                  ├── correctness       │
                  ├── scoring           │
                  ├── record            │
                  └── progression       │
                  │                      │
                  └──────────┬───────────┘
                             ▼
                     Next question
                             │
                             ▼
                         Completion
                             │
                             ▼
                       get_results()
                             │
                             ▼
                     Final performance
```

---

# 80. API Summary

## Constructor

```python
QuizSession(
    questions,
    session_id=None,
    quiz_seed=None,
)
```

## State

```python
session.is_finished
session.current_question_number
```

## Question access

```python
session.get_current_question()
session.get_current_question_full()
session.get_current_question_for_logging()
```

## Answer submission

```python
session.submit_answer(selected_answer)
```

## Performance

```python
session.correct_count
session.incorrect_count
session.answered_count
session.accuracy
```

## Final result

```python
session.get_results()
```

---

# 81. Function Call Flow

The main runtime call relationships are:

```text
QuizSession.__init__()
       │
       └── initialize state


get_current_question()
       │
       ├── is_finished
       └── current question


submit_answer()
       │
       ├── is_finished
       ├── normalize options
       ├── normalize selected answer
       ├── validate option
       ├── compare with correct answer
       ├── calculate_question_points()
       ├── _get_difficulty_weight()
       │       └── get_difficulty_weight()
       ├── append answer
       └── advance index


get_results()
       │
       ├── is_finished
       ├── calculate_weighted_score()
       └── build final result
```

---

# 82. Conceptual State Machine

The session can be described formally using three conceptual states:

```text
        ┌───────────┐
        │   READY   │
        └─────┬─────┘
              │
              ▼
        ┌───────────┐
        │   ACTIVE  │◄──────────────┐
        └─────┬─────┘               │
              │                     │
       valid answer                 │
              │                     │
              ├─────────────┐       │
              │             │       │
              │ more        │       │
              │ questions   │       │
              │             │       │
              └─────────────┘       │
                                    │
                              next question
                                    │
                                    │
              final answer          │
                    │               │
                    ▼               │
             ┌────────────┐         │
             │  FINISHED  │─────────┘
             └────────────┘
```

Operationally, the implementation uses `current_index` and `is_finished` rather than an explicit enum state.

---

# 83. Summary of Guarantees

When used with valid generated questions, `QuizSession` provides the following guarantees:

1. A session cannot start with zero questions.
2. Only the current question is presented.
3. The normal presentation API does not expose the correct answer.
4. Submitted answers must correspond to displayed options.
5. Answer comparison is whitespace- and case-insensitive.
6. Correctness is evaluated against the generated correct answer.
7. Difficulty-weighted points are calculated through the central scoring module.
8. Each accepted answer is recorded.
9. Each accepted answer advances the question index exactly once.
10. A completed session cannot accept further answers.
11. Final results cannot be requested before completion.
12. Ordinary accuracy is calculated from the recorded answer history.
13. Final weighted scoring is delegated to `scoring.py`.
14. Generated metadata can be preserved for trusted logging and analysis.
15. The engine remains independent of Streamlit and persistence.

---

# 84. Key Takeaways

`quiz_engine.py` is the **runtime state-management core** of the Around the Globe Quiz.

Its most important responsibilities are:

```text
generated questions
       │
       ▼
QuizSession
       │
       ├── present current question safely
       ├── validate player answer
       ├── determine correctness
       ├── calculate difficulty-weighted points
       ├── record response
       ├── advance question
       └── produce final results
```

The module intentionally does not generate questions, calculate distractor similarity, perform statistical validation, render the interface, persist empirical data, or manage timestamps.

Its architecture is therefore centered on a clean principle:

> **Question generation determines what is asked; the quiz engine determines how an attempt progresses; the scoring module determines how performance is quantified; and the logging layer determines how observations are persisted for analysis.**

This separation makes the quiz system modular, testable, reproducible, and suitable for both interactive use and the project's subsequent empirical/statistical analysis.