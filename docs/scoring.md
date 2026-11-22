# Scoring

## 1. Overview

The `scoring.py` module implements the **difficulty-weighted scoring system** for the Around the Globe Quiz.

Its purpose is to convert individual question outcomes into a final performance score that accounts for question difficulty.

The scoring principle is straightforward:

- correctly answered questions earn points according to their difficulty;
- incorrectly answered questions earn zero points;
- the final weighted percentage is normalized by the maximum possible points represented by the questions attempted.

The module defines three difficulty weights:

| Difficulty | Weight |
|---|---:|
| Easy | 0.25 |
| Medium | 0.50 |
| Hard | 0.85 |

Therefore, correctly answering a hard question contributes more to the weighted score than correctly answering an easy question.

The module contains three public functions:

```python
get_difficulty_weight()
calculate_question_points()
calculate_weighted_score()
```

Together they form the complete scoring pipeline:

```text
Question difficulty
       │
       ▼
get_difficulty_weight()
       │
       ▼
Difficulty weight
       │
       ▼
calculate_question_points()
       │
       ▼
Points for one question
       │
       ▼
calculate_weighted_score()
       │
       ▼
Final weighted performance
```

---

# 2. Module Responsibility

`scoring.py` has one focused responsibility:

> Convert question difficulty and correctness into difficulty-weighted quiz performance.

It does **not**:

- generate questions;
- select question difficulty;
- generate distractors;
- manage quiz progression;
- validate whether a submitted answer was one of the displayed options;
- render the user interface;
- store empirical responses;
- calculate statistical difficulty validation;
- assign timestamps;
- manage persistence.

Those responsibilities belong to other components of the project.

The separation is:

```text
question_generator.py
        │
        │ generated question
        ▼
quiz_engine.py
        │
        │ difficulty + correctness
        ▼
scoring.py
        │
        ▼
weighted performance
```

---

# 3. Position in the Overall Architecture

The scoring module is used during the runtime quiz session.

A simplified system architecture is:

```text
                     DATA
                      │
                      ▼
             Dataset Builder
                      │
                      ▼
             Question Generator
                      │
                      ▼
                QuizSession
                      │
             ┌────────┴────────┐
             │                 │
             ▼                 ▼
       Player Answer       Question Data
             │                 │
             ▼                 │
        Correctness             │
             │                 │
             └────────┬────────┘
                      ▼
                 scoring.py
                      │
                      ▼
             Weighted Performance
                      │
                      ▼
              Final Quiz Results
```

The scoring module therefore receives information that has already been established by the quiz engine:

```text
difficulty
is_correct
```

It does not determine whether the player's answer is correct.

---

# 4. Difficulty Weights

The central configuration is:

```python
DIFFICULTY_WEIGHTS = {
    "easy": 0.25,
    "medium": 0.50,
    "hard": 0.85,
}
```

These values define the number of points available for a correctly answered question at each difficulty level.

Mathematically:

\[
w(d)=
\begin{cases}
0.25 & d=\text{easy}\\
0.50 & d=\text{medium}\\
0.85 & d=\text{hard}
\end{cases}
\]

The ordering is:

\[
0.25 < 0.50 < 0.85
\]

Therefore:

\[
w_{\text{easy}}
<
w_{\text{medium}}
<
w_{\text{hard}}
\]

This gives the scoring system an explicit difficulty hierarchy.

---

# 5. Interpretation of the Weights

The weights represent the **maximum points available for each question**.

For example:

```text
Easy question
    maximum = 0.25 points

Medium question
    maximum = 0.50 points

Hard question
    maximum = 0.85 points
```

If the player answers correctly, the full corresponding weight is awarded.

If the player answers incorrectly:

```text
points = 0
```

The weight is still included in the denominator when calculating the final weighted percentage.

This distinction is important.

---

# 6. Correct vs Incorrect Questions

For a question with difficulty weight \(w_i\), define:

\[
Y_i =
\begin{cases}
1 & \text{if the answer is correct}\\
0 & \text{if the answer is incorrect}
\end{cases}
\]

The points earned are:

\[
P_i=w_iY_i
\]

Therefore:

### Correct answer

\[
Y_i=1
\]

so:

\[
P_i=w_i
\]

### Incorrect answer

\[
Y_i=0
\]

so:

\[
P_i=0
\]

This is the fundamental scoring equation implemented by the module.

---

# 7. Example

Suppose a player answers three questions:

| Question | Difficulty | Weight | Correct? | Points |
|---|---|---:|---|---:|
| Q1 | Easy | 0.25 | Yes | 0.25 |
| Q2 | Medium | 0.50 | Yes | 0.50 |
| Q3 | Hard | 0.85 | No | 0.00 |

The weighted points are:

\[
0.25+0.50+0
=
0.75
\]

The maximum possible weight is:

\[
0.25+0.50+0.85
=
1.60
\]

Therefore:

\[
\text{Weighted percentage}
=
\frac{0.75}{1.60}\times100
=
46.875\%
\]

The module rounds the final percentage to:

\[
46.88\%
\]

---

# 8. Public API

The module exposes three main functions.

## `get_difficulty_weight()`

Returns the numerical weight associated with a difficulty label.

## `calculate_question_points()`

Calculates the points earned for one question.

## `calculate_weighted_score()`

Aggregates individual answers into a final weighted score.

The relationship is:

```text
get_difficulty_weight()
          │
          ▼
     question weight
          │
          ▼
calculate_question_points()
          │
          ▼
    question points
          │
          ▼
calculate_weighted_score()
          │
          ▼
   final score summary
```

---

# 9. `get_difficulty_weight()`

Signature:

```python
def get_difficulty_weight(difficulty: str) -> float:
```

Its responsibility is to return the scoring weight for a difficulty level.

The function performs three main operations:

1. validate the input type;
2. normalize the difficulty string;
3. look up the corresponding weight.

---

# 10. Type Validation

The function first checks:

```python
if not isinstance(difficulty, str):
    raise TypeError("Difficulty must be a string.")
```

Therefore the function requires a string input.

For example:

```python
get_difficulty_weight("easy")
```

is valid.

But:

```python
get_difficulty_weight(0.25)
```

raises:

```text
TypeError
```

This protects the scoring configuration from invalid input types.

---

# 11. Difficulty Normalization

The function applies:

```python
difficulty = difficulty.strip().casefold()
```

This performs two transformations.

### Whitespace normalization

```python
.strip()
```

removes leading and trailing whitespace.

For example:

```text
" easy "
```

becomes:

```text
"easy"
```

### Case normalization

```python
.casefold()
```

makes the comparison case-insensitive.

Therefore:

```text
"Easy"
"EASY"
"easy"
" Easy "
```

all normalize to:

```text
"easy"
```

---

# 12. Why Normalization Is Important

Difficulty labels may come from different parts of the application.

Without normalization, these values would be treated as different strings:

```text
easy
Easy
EASY
```

The normalization pipeline ensures that they all resolve to the same configured difficulty.

Conceptually:

\[
d
\rightarrow
\operatorname{strip}(d)
\rightarrow
\operatorname{casefold}(d)
\rightarrow
\text{lookup}
\]

This makes the scoring API more robust while preserving the canonical keys in `DIFFICULTY_WEIGHTS`.

---

# 13. Unknown Difficulty

After normalization, the function checks:

```python
if difficulty not in DIFFICULTY_WEIGHTS:
```

If the difficulty is not recognized, it raises:

```python
ValueError(
    f"Unknown difficulty: {difficulty}"
)
```

For example:

```python
get_difficulty_weight("very_hard")
```

raises:

```text
ValueError: Unknown difficulty: very_hard
```

This prevents silently assigning an incorrect scoring weight.

---

# 14. Valid Difficulty Values

The current implementation accepts exactly three canonical difficulty levels:

```text
easy
medium
hard
```

Their weights are:

```text
easy   → 0.25
medium → 0.50
hard   → 0.85
```

Any other difficulty label is rejected.

---

# 15. `calculate_question_points()`

Signature:

```python
def calculate_question_points(
    difficulty: str,
    is_correct: bool,
) -> float:
```

This function calculates the points earned for one question.

The rule is:

```text
correct → full difficulty weight
incorrect → zero
```

Mathematically:

\[
P_i=w_iY_i
\]

where:

- \(P_i\) = points earned;
- \(w_i\) = difficulty weight;
- \(Y_i\) = correctness indicator.

---

# 16. Boolean Validation

The function checks:

```python
if not isinstance(is_correct, bool):
    raise TypeError(
        "is_correct must be a boolean."
    )
```

Therefore:

```python
True
```

and:

```python
False
```

are valid.

The function does not accept arbitrary numeric or textual substitutes as correctness indicators.

This is important because the scoring logic is explicitly binary.

---

# 17. Incorrect Answer

The function checks:

```python
if not is_correct:
    return 0.0
```

Therefore every incorrect answer earns:

\[
P_i=0
\]

regardless of difficulty.

For example:

```python
calculate_question_points("easy", False)
```

returns:

```text
0.0
```

and:

```python
calculate_question_points("hard", False)
```

also returns:

```text
0.0
```

The difficulty affects the maximum possible contribution, but not the fact that an incorrect answer earns zero.

---

# 18. Correct Answer

If:

```python
is_correct == True
```

the function returns:

```python
get_difficulty_weight(difficulty)
```

Therefore:

```python
calculate_question_points("easy", True)
```

returns:

```text
0.25
```

```python
calculate_question_points("medium", True)
```

returns:

```text
0.50
```

```python
calculate_question_points("hard", True)
```

returns:

```text
0.85
```

---

# 19. Question-Level Scoring Table

The complete scoring rule is:

| Difficulty | Correct | Incorrect |
|---|---:|---:|
| Easy | 0.25 | 0.00 |
| Medium | 0.50 | 0.00 |
| Hard | 0.85 | 0.00 |

This can also be expressed as:

\[
P_i =
\begin{cases}
0.25 & \text{easy and correct}\\
0.50 & \text{medium and correct}\\
0.85 & \text{hard and correct}\\
0 & \text{incorrect}
\end{cases}
\]

---

# 20. `calculate_weighted_score()`

Signature:

```python
def calculate_weighted_score(
    answers: Sequence[dict[str, Any]],
) -> dict[str, float]:
```

This function calculates the aggregate difficulty-weighted quiz performance.

It receives a sequence of answer dictionaries.

Each answer must contain at least:

```text
difficulty
is_correct
```

The function then calculates:

```text
weighted_points
maximum_weight
weighted_percentage
```

---

# 21. Expected Answer Structure

Each answer is expected to resemble:

```python
{
    "difficulty": "hard",
    "is_correct": True,
}
```

The actual `QuizSession` answer records contain additional fields, such as:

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
    "weighted_points": ...,
}
```

`calculate_weighted_score()` only requires:

```text
difficulty
is_correct
```

from each record.

---

# 22. Empty Answer Sequence

If:

```python
not answers
```

the function immediately returns:

```python
{
    "weighted_points": 0.0,
    "maximum_weight": 0.0,
    "weighted_percentage": 0.0,
}
```

This provides a defined result for a quiz with no recorded answers.

It also prevents division by zero.

Mathematically:

\[
\sum_i w_i=0
\]

and the function defines the resulting weighted percentage as:

\[
0\%
\]

---

# 23. Answer Type Validation

The function iterates through the answers:

```python
for index, answer in enumerate(answers, start=1):
```

For every element, it checks:

```python
if not isinstance(answer, dict):
    raise TypeError(
        f"Answer {index} must be a dictionary."
    )
```

Therefore every answer record must be a dictionary.

For example:

```python
[
    {"difficulty": "easy", "is_correct": True}
]
```

is valid.

But:

```python
[
    "easy"
]
```

raises a `TypeError`.

The index is included in the error message to make malformed answer records easier to identify.

---

# 24. Required `difficulty` Field

The function checks:

```python
if "difficulty" not in answer:
```

If missing, it raises:

```python
ValueError(
    f"Answer {index} is missing difficulty."
)
```

The difficulty is required because it determines:

\[
w_i
\]

the maximum point contribution of the question.

---

# 25. Required `is_correct` Field

The function also checks:

```python
if "is_correct" not in answer:
```

If missing, it raises:

```python
ValueError(
    f"Answer {index} is missing is_correct."
)
```

The correctness value is required because it determines whether the question contributes its weight or zero points.

---

# 26. Aggregate Scoring Variables

The function initializes:

```python
weighted_points = 0.0
maximum_weight = 0.0
```

These represent:

\[
P=\sum_i w_iY_i
\]

and:

\[
W=\sum_i w_i
\]

respectively.

The final weighted percentage is then:

\[
S=
\frac{P}{W}\times100
\]

when:

\[
W>0
\]

---

# 27. Per-Answer Processing

For each answer, the function first obtains:

```python
weight = get_difficulty_weight(
    answer["difficulty"]
)
```

This determines the maximum possible points for that question.

It then calculates:

```python
points = calculate_question_points(
    difficulty=answer["difficulty"],
    is_correct=answer["is_correct"],
)
```

The maximum weight is updated:

```python
maximum_weight += weight
```

and earned points are updated:

```python
weighted_points += points
```

Therefore each answer contributes to both numerator and denominator.

---

# 28. Why Incorrect Answers Still Contribute to the Denominator

This is one of the most important features of the scoring system.

Suppose a hard question has:

\[
w_i=0.85
\]

and the player gets it wrong.

Then:

\[
P_i=0
\]

but:

\[
W_i=0.85
\]

still contributes to the denominator.

Therefore an incorrect hard question reduces the weighted percentage more strongly than an incorrect easy question, because the player failed to earn a larger available point contribution.

This follows directly from the normalization:

\[
S=
\frac{\sum_i w_iY_i}
{\sum_i w_i}
\times100
\]

---

# 29. Example: One Easy Question

Suppose the player answers one easy question correctly.

\[
P=0.25
\]

\[
W=0.25
\]

Therefore:

\[
S=
\frac{0.25}{0.25}\times100
=
100\%
\]

---

# 30. Example: One Hard Question

Suppose the player answers one hard question correctly.

\[
P=0.85
\]

\[
W=0.85
\]

Therefore:

\[
S=
\frac{0.85}{0.85}\times100
=
100\%
\]

The percentage is still 100% because the player achieved all available points.

The raw point total differs, but the normalized performance is identical.

---

# 31. Example: One Incorrect Question

Suppose the player answers one hard question incorrectly.

\[
P=0
\]

\[
W=0.85
\]

Therefore:

\[
S=
\frac{0}{0.85}\times100
=
0\%
\]

---

# 32. Example: Mixed Difficulty

Consider:

| Question | Difficulty | Weight | Correct | Points |
|---|---|---:|---|---:|
| Q1 | Easy | 0.25 | Yes | 0.25 |
| Q2 | Medium | 0.50 | No | 0.00 |
| Q3 | Hard | 0.85 | Yes | 0.85 |

Then:

\[
P=0.25+0+0.85=1.10
\]

and:

\[
W=0.25+0.50+0.85=1.60
\]

Therefore:

\[
S=
\frac{1.10}{1.60}\times100
=
68.75\%
\]

---

# 33. Weighted Percentage Formula

The module's documented formula is:

\[
\text{Weighted percentage}
=
\frac{
\sum_i
(w_i\times c_i)
}{
\sum_i w_i
}
\times100
\]

where:

- \(w_i\) = difficulty weight for question \(i\)
- \(c_i\) = correctness indicator for question \(i\)

with:

\[
c_i=
\begin{cases}
1 & \text{correct}\\
0 & \text{incorrect}
\end{cases}
\]

Therefore:

\[
\boxed{
S=
\frac{\sum_i w_i c_i}
{\sum_i w_i}
\times100
}
\]

This is the central mathematical definition of the scoring module.

---

# 34. Interpretation as a Weighted Mean

The weighted percentage can also be interpreted as a weighted mean of binary correctness indicators.

Because:

\[
c_i\in\{0,1\}
\]

the score is:

\[
S=
100\times
\frac{\sum_i w_i c_i}
{\sum_i w_i}
\]

This means questions with larger weights have greater influence on the final percentage.

A correct hard question therefore contributes more to the numerator than a correct easy question.

---

# 35. Maximum Possible Weight

The denominator is:

\[
W_{\max}=\sum_i w_i
\]

The function stores this value as:

```python
"maximum_weight"
```

Importantly, this is **not** necessarily the same as the number of questions.

For example, three questions could have:

```text
0.25 + 0.50 + 0.85 = 1.60
```

maximum possible weight.

Thus:

```text
3 questions
```

does not imply:

```text
maximum_weight = 3
```

---

# 36. Weighted Points

The numerator is:

\[
P=\sum_i w_i c_i
\]

and is returned as:

```python
"weighted_points"
```

This represents the actual number of difficulty-weighted points earned.

For example:

```text
Easy correct   → +0.25
Medium correct → +0.50
Hard correct   → +0.85
```

Incorrect answers contribute zero.

---

# 37. Weighted Percentage

The final percentage is:

\[
S=
\frac{P}{W_{\max}}\times100
\]

The implementation calculates:

```python
weighted_percentage = (
    weighted_points / maximum_weight * 100
    if maximum_weight > 0
    else 0.0
)
```

The conditional prevents division by zero.

---

# 38. Rounding Policy

The function returns different precision for different outputs.

## Weighted points

Rounded to four decimal places:

```python
round(weighted_points, 4)
```

## Maximum weight

Rounded to four decimal places:

```python
round(maximum_weight, 4)
```

## Weighted percentage

Rounded to two decimal places:

```python
round(weighted_percentage, 2)
```

Therefore the result has the structure:

```text
weighted_points      → 4 decimal places
maximum_weight       → 4 decimal places
weighted_percentage  → 2 decimal places
```

---

# 39. Why Different Precision Is Used

The raw point values are fractional:

```text
0.25
0.50
0.85
```

and may accumulate across many questions.

Keeping four decimal places for weighted points and maximum weight preserves more precision for the underlying score quantities.

The final percentage is presented at two decimal places because it is a user-facing performance measure.

---

# 40. Return Value

`calculate_weighted_score()` returns:

```python
{
    "weighted_points": ...,
    "maximum_weight": ...,
    "weighted_percentage": ...,
}
```

All values are floating-point numbers.

For example:

```python
{
    "weighted_points": 1.1,
    "maximum_weight": 1.6,
    "weighted_percentage": 68.75,
}
```

---

# 41. Relationship Between the Three Outputs

The returned values satisfy:

\[
\text{weighted percentage}
=
\frac{
\text{weighted points}
}{
\text{maximum weight}
}
\times100
\]

subject to the function's rounding behavior.

The three fields therefore represent:

| Field | Meaning |
|---|---|
| `weighted_points` | Points actually earned |
| `maximum_weight` | Points that could have been earned |
| `weighted_percentage` | Normalized percentage of available weighted points |

---

# 42. Relationship to `quiz_engine.py`

The quiz engine uses the scoring module in two ways.

## Individual question

When a player submits an answer:

```python
calculate_question_points(
    difficulty=difficulty,
    is_correct=is_correct,
)
```

is used.

This determines the points earned immediately.

## Final score

When the quiz is complete:

```python
calculate_weighted_score(self.answers)
```

is used.

This calculates the aggregate weighted performance.

The relationship is therefore:

```text
                    QuizSession
                        │
            ┌───────────┴───────────┐
            │                       │
            ▼                       ▼
calculate_question_points()   calculate_weighted_score()
            │                       │
            ▼                       ▼
      per-question points     final performance
```

---

# 43. Why the Scoring Module Is Separate

Keeping scoring separate from `quiz_engine.py` provides a clear architectural boundary.

`QuizSession` manages:

```text
state
progression
answer validation
correctness
```

while `scoring.py` manages:

```text
difficulty weights
question points
aggregate weighted score
```

This means scoring rules can be changed without rewriting session-management logic.

---

# 44. Relationship to `difficulty.py`

The difficulty system and scoring system use the same conceptual difficulty levels:

```text
easy
medium
hard
```

However, their responsibilities are different.

`difficulty.py` determines the intended difficulty of generated questions.

`scoring.py` determines how much that difficulty is worth during scoring.

The conceptual relationship is:

```text
difficulty.py
     │
     │ difficulty label
     ▼
question_generator.py
     │
     ▼
QuizSession
     │
     ▼
scoring.py
     │
     ▼
difficulty weight
```

The scoring module therefore consumes the difficulty label rather than selecting it.

---

# 45. Relationship to Question Generation

The question generator produces questions with a difficulty label such as:

```python
"difficulty": "hard"
```

The scoring module maps that label to:

```text
0.85
```

This creates a simple interface:

```text
Question:
    difficulty = "hard"

        │
        ▼

Scoring:
    get_difficulty_weight("hard")

        │
        ▼

Weight:
    0.85
```

The scoring module does not need to know how the question became hard.

---

# 46. Relationship to Distractor Similarity

Distractor similarity is used upstream in the project to construct and validate question difficulty.

The scoring module does not directly use:

- distractor similarity
- similarity thresholds
- softmax selection
- candidate ranking
- target difficulty values
- statistical validation results

Instead, the scoring module receives the final categorical difficulty label.

Therefore:

```text
Distractor similarity
        │
        ▼
Difficulty generation / validation
        │
        ▼
difficulty label
        │
        ▼
Scoring weight
```

This keeps the runtime scoring mechanism simple.

---

# 47. Difficulty and Score Are Not the Same Concept

It is important to distinguish:

```text
difficulty
```

from:

```text
score
```

A question can be labeled:

```text
hard
```

without the player necessarily answering it correctly.

The difficulty determines the available weight:

\[
w_i=0.85
\]

The player's answer determines:

\[
c_i\in\{0,1\}
\]

Together they determine:

\[
P_i=w_i c_i
\]

Therefore:

```text
Difficulty → determines weight
Correctness → determines whether weight is earned
```

---

# 48. Statistical Interpretation

The weighted score can be viewed as a weighted estimate of quiz correctness.

Let:

\[
Y_i\in\{0,1\}
\]

represent correctness.

Let:

\[
w_i>0
\]

represent question difficulty weight.

Then:

\[
\hat{p}_w
=
\frac{\sum_i w_iY_i}
{\sum_i w_i}
\]

and the percentage is:

\[
100\hat{p}_w
\]

Thus the weighted percentage is a weighted mean of the binary response variable.

The weighting scheme gives more influence to higher-difficulty questions.

---

# 49. Ordinary Accuracy vs Weighted Percentage

The project also calculates ordinary accuracy in `quiz_engine.py`.

Ordinary accuracy is:

\[
\hat p
=
\frac{\sum_iY_i}{n}
\]

Weighted percentage is:

\[
\hat p_w
=
\frac{\sum_iw_iY_i}
{\sum_iw_i}
\]

These are not necessarily equal.

For example, suppose:

| Difficulty | Weight | Correct |
|---|---:|---:|
| Easy | 0.25 | Yes |
| Hard | 0.85 | No |

Ordinary accuracy:

\[
\frac{1}{2}\times100
=
50\%
\]

Weighted percentage:

\[
\frac{0.25}{0.25+0.85}\times100
=
22.73\%
\]

The difference occurs because the incorrect hard question carries much more weight.

---

# 50. Why Both Metrics Are Useful

Ordinary accuracy answers:

> What proportion of questions did the player answer correctly?

Weighted percentage answers:

> What proportion of the available difficulty-weighted points did the player earn?

These metrics provide different information.

```text
Ordinary accuracy
      │
      └── treats all questions equally

Weighted percentage
      │
      └── accounts for difficulty weights
```

The project can therefore report both without treating them as interchangeable.

---

# 51. Worked Example: Equal Number of Correct Answers

Consider two players.

### Player A

```text
Easy   → correct
Easy   → correct
Hard   → incorrect
```

Ordinary accuracy:

\[
\frac{2}{3}\times100
=
66.67\%
\]

Weighted score:

\[
\frac{0.25+0.25}{0.25+0.25+0.85}\times100
=
29.63\%
\]

### Player B

```text
Easy   → incorrect
Easy   → correct
Hard   → correct
```

Ordinary accuracy:

\[
\frac{2}{3}\times100
=
66.67\%
\]

Weighted score:

\[
\frac{0.25+0.85}{0.25+0.25+0.85}\times100
=
81.48\%
\]

Thus both players have identical ordinary accuracy but substantially different weighted performance.

This illustrates the purpose of the scoring system.

---

# 52. Weighted Score Is Normalized

The final score is normalized by:

\[
\sum_iw_i
\]

This means a player who answers every question correctly receives:

\[
100\%
\]

regardless of the difficulty composition of the quiz.

If:

\[
Y_i=1
\]

for every question, then:

\[
\sum_iw_iY_i
=
\sum_iw_i
\]

and therefore:

\[
S=100\%
\]

Similarly, if every question is answered incorrectly:

\[
\sum_iw_iY_i=0
\]

so:

\[
S=0\%
\]

Therefore:

\[
0\leq S\leq100
\]

for valid non-empty answer sequences.

---

# 53. Maximum and Minimum Score

For a completed quiz with at least one question:

### Maximum

All answers correct:

\[
P=W_{\max}
\]

therefore:

\[
S=100\%
\]

### Minimum

All answers incorrect:

\[
P=0
\]

therefore:

\[
S=0\%
\]

Thus:

\[
0\leq\text{weighted percentage}\leq100
\]

---

# 54. Difficulty Weight Ordering

The current system defines:

\[
w_E=0.25
\]

\[
w_M=0.50
\]

\[
w_H=0.85
\]

Therefore:

\[
w_E<w_M<w_H
\]

The increments are:

\[
w_M-w_E=0.25
\]

and:

\[
w_H-w_M=0.35
\]

The hard-to-easy weight ratio is:

\[
\frac{0.85}{0.25}=3.4
\]

Thus a correct hard question contributes 3.4 times as many raw weighted points as a correct easy question.

This ratio describes the scoring configuration itself; it does not claim that human-perceived difficulty is 3.4 times greater.

---

# 55. Important Interpretation of the Weights

The weights should be understood as **scoring weights**, not probability estimates.

For example:

```text
easy = 0.25
```

does not mean:

```text
25% probability of answering correctly
```

It means:

```text
0.25 weighted points are available for a correct easy answer.
```

Similarly:

```text
hard = 0.85
```

does not mean an 85% difficulty level in a statistical sense.

It is a scoring coefficient.

---

# 56. Validation Behavior

The scoring module performs defensive validation at multiple levels.

## Difficulty validation

```text
type → string
value → known difficulty
```

## Correctness validation

```text
type → boolean
```

## Answer-record validation

```text
type → dictionary
required fields → difficulty, is_correct
```

This creates a validation hierarchy:

```text
calculate_weighted_score()
        │
        ▼
answer is dict?
        │
        ▼
required fields exist?
        │
        ▼
difficulty valid?
        │
        ▼
is_correct valid?
        │
        ▼
calculate points
```

---

# 57. Error Types

The module uses two main exception types.

## `TypeError`

Used when the type of an input is invalid.

Examples:

```python
get_difficulty_weight(0.25)
```

or:

```python
calculate_question_points(
    difficulty="easy",
    is_correct=1,
)
```

or an answer sequence containing a non-dictionary element.

## `ValueError`

Used when the type is appropriate but the value or required structure is invalid.

Examples:

```python
get_difficulty_weight("extreme")
```

or an answer dictionary missing:

```text
difficulty
```

or:

```text
is_correct
```

---

# 58. Error Handling Table

| Situation | Exception |
|---|---|
| Difficulty is not a string | `TypeError` |
| Unknown difficulty | `ValueError` |
| `is_correct` is not Boolean | `TypeError` |
| Answer is not a dictionary | `TypeError` |
| Answer lacks `difficulty` | `ValueError` |
| Answer lacks `is_correct` | `ValueError` |

These checks prevent invalid data from silently propagating into final scores.

---

# 59. Empty Input Behavior

An empty answer sequence is a valid special case.

```python
calculate_weighted_score([])
```

returns:

```python
{
    "weighted_points": 0.0,
    "maximum_weight": 0.0,
    "weighted_percentage": 0.0,
}
```

This is different from malformed input.

For example:

```python
calculate_weighted_score(["invalid"])
```

is not treated as an empty sequence and instead raises a `TypeError`.

---

# 60. Sequence Support

The function accepts:

```python
Sequence[dict[str, Any]]
```

rather than requiring a specific list type.

This means the function is designed to work with sequence-like collections of answer dictionaries.

The implementation only requires iteration and indexed enumeration.

This supports reuse with different sequence containers while preserving a simple interface.

---

# 61. Function Complexity

Let:

\[
n=|\text{answers}|
\]

be the number of answered questions.

## `get_difficulty_weight()`

Dictionary lookup is approximately:

\[
O(1)
\]

after normalization.

## `calculate_question_points()`

The function performs:

- Boolean validation
- optional difficulty lookup

Therefore:

\[
O(1)
\]

## `calculate_weighted_score()`

The function processes every answer once:

\[
O(n)
\]

Each answer performs constant-time work.

Therefore:

\[
\boxed{O(n)}
\]

time complexity.

---

# 62. Memory Complexity

The function creates a constant number of aggregate variables:

```python
weighted_points
maximum_weight
```

It does not create a second structure proportional to the number of answers.

Therefore additional working memory is:

\[
O(1)
\]

excluding the input sequence itself.

The input answers remain owned by the caller.

---

# 63. Numerical Stability

The scoring calculation uses simple additions and division:

\[
P=\sum_iw_iY_i
\]

\[
W=\sum_iw_i
\]

\[
S=\frac{P}{W}\times100
\]

The configured weights are small finite decimal values, so numerical issues are minimal for normal quiz sizes.

The explicit rounding at output boundaries further controls the representation of accumulated floating-point values.

---

# 64. Determinism

The scoring module is deterministic.

Given the same sequence of:

```text
difficulty
is_correct
```

values, it produces the same:

```text
weighted_points
maximum_weight
weighted_percentage
```

There is no randomness in:

- difficulty lookup
- question points
- weighted aggregation

Therefore:

\[
X_{\text{same input}}
\Rightarrow
Y_{\text{same output}}
\]

This is important for reproducibility and testing.

---

# 65. Reproducibility

Because scoring is deterministic, final results can be independently reproduced from the answer records.

For example, if an answer history contains:

```text
easy    correct
medium  incorrect
hard    correct
```

the score will always be:

\[
\frac{0.25+0+0.85}
{0.25+0.50+0.85}
\times100
=
68.75\%
\]

No random seed is required by the scoring module.

---

# 66. Separation from Randomness

Question generation may use randomness.

Scoring does not.

This distinction is important:

```text
Question generation
    │
    └── may be stochastic

Quiz session
    │
    └── records observed answers

Scoring
    │
    └── deterministic
```

The `quiz_seed` used elsewhere in the project therefore has no role in the mathematical scoring calculation.

---

# 67. Data Flow

The complete scoring data flow is:

```text
Question
   │
   ├── difficulty ───────────┐
   │                          │
   ▼                          ▼
Player answer           get_difficulty_weight()
   │                          │
   ▼                          ▼
is_correct              difficulty weight
   │                          │
   └──────────┬───────────────┘
              ▼
calculate_question_points()
              │
              ▼
       earned points
              │
              ▼
       answer history
              │
              ▼
calculate_weighted_score()
              │
       ┌──────┴──────┐
       ▼             ▼
weighted points   maximum weight
       │             │
       └──────┬──────┘
              ▼
      weighted percentage
```

---

# 68. End-to-End Scoring Flow

```text
START
  │
  ▼
Receive answer records
  │
  ▼
Are answers empty?
  │
  ├── Yes ──► Return all zeros
  │
  └── No
       │
       ▼
Initialize:
weighted_points = 0
maximum_weight = 0
       │
       ▼
For each answer
       │
       ▼
Is answer a dictionary?
       │
       ├── No ──► TypeError
       │
       └── Yes
             │
             ▼
      Has difficulty?
             │
             ├── No ──► ValueError
             │
             └── Yes
                   │
                   ▼
             Has is_correct?
                   │
                   ├── No ──► ValueError
                   │
                   └── Yes
                         │
                         ▼
                Validate difficulty
                         │
                         ▼
                Calculate weight
                         │
                         ▼
                Calculate points
                         │
                         ▼
          Add weight and points
                         │
                         ▼
                  More answers?
                    │       │
                   Yes      No
                    │       │
                    └───┐   ▼
                        │ Calculate:
                        │ percentage
                        ▼
                   Round outputs
                        │
                        ▼
                      RETURN
```

---

# 69. Function Call Diagram

```text
calculate_weighted_score()
        │
        ├── get_difficulty_weight()
        │
        └── calculate_question_points()
                │
                └── get_difficulty_weight()
```

Thus `get_difficulty_weight()` is the central mapping function.

It provides the common difficulty-to-weight definition used by both individual and aggregate scoring.

---

# 70. Single Source of Truth for Weights

A particularly important design choice is that the weight lookup is centralized.

Instead of duplicating:

```python
if difficulty == "easy":
    ...
elif difficulty == "medium":
    ...
elif difficulty == "hard":
    ...
```

throughout the module, all weight lookups use:

```python
get_difficulty_weight()
```

This means the dictionary:

```python
DIFFICULTY_WEIGHTS
```

is the single source of truth.

The architecture is:

```text
DIFFICULTY_WEIGHTS
        │
        ▼
get_difficulty_weight()
        │
   ┌────┴────┐
   ▼         ▼
question   aggregate
points     score
```

---

# 71. Maintainability

Centralizing the weights makes future configuration changes straightforward.

For example, if the scoring policy were changed from:

```text
easy   = 0.25
medium = 0.50
hard   = 0.85
```

to another set of weights, the central configuration would be the primary location to update.

The rest of the scoring logic would continue to use:

```python
get_difficulty_weight()
```

without requiring duplicated changes.

Any such change would, of course, alter the interpretation of historical scores if recalculated, so scoring configuration should be versioned or documented when used for empirical studies.

---

# 72. Integration with Empirical Analysis

The scoring output can be recorded alongside the player's response.

For each question, the engine can preserve:

```text
difficulty
is_correct
difficulty_weight
weighted_points
```

This supports later analysis of:

- raw correctness
- weighted performance
- performance by difficulty
- performance by question type
- relationship between difficulty and correctness

The scoring module itself does not perform those analyses.

---

# 73. Question-Level vs Quiz-Level Scoring

The module provides two levels of scoring.

## Question level

```python
calculate_question_points()
```

answers:

> How many weighted points did this particular question earn?

## Quiz level

```python
calculate_weighted_score()
```

answers:

> How many weighted points did the player earn across the answer sequence, and what percentage of the maximum did that represent?

This distinction is useful because the quiz engine needs immediate question-level feedback while the final results require aggregate scoring.

---

# 74. Why Maximum Weight Uses Every Answered Question

The documentation in the source explicitly defines:

> The maximum possible weight includes every answered question, whether correct or incorrect.

Therefore the denominator is:

\[
\sum_iw_i
\]

not:

\[
\sum_{i:Y_i=1}w_i
\]

This is essential.

If incorrect questions were removed from the denominator, a player could potentially receive an inflated score by failing high-weight questions.

The implemented normalization instead penalizes missed high-weight questions appropriately within the defined scoring scheme.

---

# 75. Comparison with an Incorrect Alternative

The implemented formula is:

\[
S=
\frac{\sum_iw_iY_i}
{\sum_iw_i}
\times100
\]

An incorrect alternative would be:

\[
\frac{\sum_{i:Y_i=1}w_i}
{\sum_{i:Y_i=1}w_i}
\times100
\]

which would produce 100% whenever at least one question was correct.

The current implementation avoids this because **all answered questions contribute their weight to the denominator**.

---

# 76. Bounds of the Weighted Percentage

For valid answer records:

\[
w_i>0
\]

and:

\[
Y_i\in\{0,1\}
\]

Therefore:

\[
0\leq w_iY_i\leq w_i
\]

Summing:

\[
0\leq
\sum_iw_iY_i
\leq
\sum_iw_i
\]

Dividing by the positive denominator:

\[
0\leq
\frac{\sum_iw_iY_i}
{\sum_iw_i}
\leq1
\]

Multiplying by 100:

\[
\boxed{
0\leq S\leq100
}
\]

Thus the weighted percentage is naturally bounded between 0% and 100%.

---

# 77. Important Difference Between Raw Points and Percentage

The raw weighted point total depends on the difficulty composition of the quiz.

For example:

```text
Quiz A:
5 easy questions
maximum weight = 1.25

Quiz B:
5 hard questions
maximum weight = 4.25
```

A player could earn more raw points in Quiz B simply because the questions carry larger weights.

The weighted percentage removes this dependence by normalizing by maximum available weight.

Therefore:

```text
weighted_points
```

is useful for understanding the absolute weighted contribution, while:

```text
weighted_percentage
```

is more suitable for comparing performance across quizzes with different difficulty compositions.

---

# 78. Worked Multi-Question Example

Suppose a six-question quiz contains:

| Q | Difficulty | Weight | Result | Points |
|---|---|---:|---|---:|
| 1 | Easy | 0.25 | Correct | 0.25 |
| 2 | Easy | 0.25 | Incorrect | 0.00 |
| 3 | Medium | 0.50 | Correct | 0.50 |
| 4 | Medium | 0.50 | Correct | 0.50 |
| 5 | Hard | 0.85 | Incorrect | 0.00 |
| 6 | Hard | 0.85 | Correct | 0.85 |

Weighted points:

\[
P=0.25+0+0.50+0.50+0+0.85
\]

\[
P=2.10
\]

Maximum weight:

\[
W=0.25+0.25+0.50+0.50+0.85+0.85
\]

\[
W=3.20
\]

Weighted percentage:

\[
S=
\frac{2.10}{3.20}\times100
\]

\[
S=65.625\%
\]

The returned result is therefore:

```python
{
    "weighted_points": 2.1,
    "maximum_weight": 3.2,
    "weighted_percentage": 65.63,
}
```

---

# 79. Testing Strategy

The scoring module is highly suitable for unit testing because it is deterministic and has no external dependencies.

Testing should cover:

## Weight lookup

- valid difficulty
- uppercase difficulty
- whitespace around difficulty
- invalid difficulty
- non-string difficulty

## Question scoring

- easy + correct
- medium + correct
- hard + correct
- each difficulty + incorrect
- non-Boolean correctness

## Aggregate scoring

- empty sequence
- one correct question
- one incorrect question
- mixed difficulty
- all correct
- all incorrect
- missing fields
- malformed answer records

---

# 80. Weight Lookup Test Cases

Expected:

```python
get_difficulty_weight("easy") == 0.25
get_difficulty_weight("medium") == 0.50
get_difficulty_weight("hard") == 0.85
```

Normalization should also make:

```python
get_difficulty_weight(" EASY ")
```

equivalent to:

```python
get_difficulty_weight("easy")
```

An invalid value such as:

```python
get_difficulty_weight("expert")
```

should raise `ValueError`.

---

# 81. Question Point Test Cases

Expected:

```python
calculate_question_points("easy", True)
# 0.25
```

```python
calculate_question_points("medium", True)
# 0.50
```

```python
calculate_question_points("hard", True)
# 0.85
```

and:

```python
calculate_question_points("easy", False)
# 0.0
```

```python
calculate_question_points("medium", False)
# 0.0
```

```python
calculate_question_points("hard", False)
# 0.0
```

---

# 82. Aggregate Score Test Cases

### Empty

```python
calculate_weighted_score([])
```

should return:

```python
{
    "weighted_points": 0.0,
    "maximum_weight": 0.0,
    "weighted_percentage": 0.0,
}
```

### All correct

For any non-empty valid answer sequence:

```text
weighted_percentage = 100.0
```

### All incorrect

For any non-empty valid answer sequence:

```text
weighted_points = 0.0
weighted_percentage = 0.0
```

### Mixed

The expected value should be independently calculated from:

\[
\frac{\sum_iw_iY_i}{\sum_iw_i}\times100
\]

---

# 83. Error Test Cases

The following should be explicitly tested.

### Invalid difficulty type

```python
get_difficulty_weight(1)
```

→ `TypeError`

### Unknown difficulty

```python
get_difficulty_weight("expert")
```

→ `ValueError`

### Invalid correctness type

```python
calculate_question_points(
    "easy",
    1,
)
```

→ `TypeError`

### Non-dictionary answer

```python
calculate_weighted_score(["invalid"])
```

→ `TypeError`

### Missing difficulty

```python
calculate_weighted_score([
    {"is_correct": True}
])
```

→ `ValueError`

### Missing correctness

```python
calculate_weighted_score([
    {"difficulty": "easy"}
])
```

→ `ValueError`

---

# 84. Testable Invariants

For valid non-empty inputs, the following properties should hold.

### Maximum weight is positive

\[
W_{\max}>0
\]

### Weighted points are non-negative

\[
P\geq0
\]

### Weighted points cannot exceed maximum weight

\[
P\leq W_{\max}
\]

### Weighted percentage is bounded

\[
0\leq S\leq100
\]

### All-correct condition

\[
P=W_{\max}
\Rightarrow
S=100
\]

### All-incorrect condition

\[
P=0
\Rightarrow
S=0
\]

These invariants provide strong property-based testing opportunities.

---

# 85. Example Property-Based Reasoning

For every valid answer:

\[
Y_i\in\{0,1\}
\]

and:

\[
w_i>0
\]

Therefore:

\[
0\leq w_iY_i\leq w_i
\]

Summing across all answers gives:

\[
0\leq P\leq W_{\max}
\]

which proves the score bounds.

This is useful for validating the implementation beyond a few manually selected examples.

---

# 86. Performance Considerations

The scoring system is computationally lightweight.

For a quiz containing \(n\) questions:

\[
O(n)
\]

operations are required for aggregate scoring.

There are no:

- network requests
- database operations
- file operations
- machine-learning models
- random number generation
- iterative optimization procedures

The module is therefore suitable for real-time scoring during interactive gameplay.

---

# 87. No External State

The scoring functions are effectively stateless.

They do not modify:

```text
global quiz state
question objects
answer records
files
databases
```

The functions receive data and return calculated values.

This makes them easy to reuse and test.

---

# 88. Functional Design

The module follows a functional style for its public operations:

```text
input
  │
  ▼
calculation
  │
  ▼
output
```

For example:

```python
calculate_question_points(
    "hard",
    True,
)
```

produces:

```text
0.85
```

without modifying external state.

Similarly:

```python
calculate_weighted_score(answers)
```

returns a new score summary.

This makes the scoring layer predictable and composable.

---

# 89. Data Immutability Considerations

The scoring module reads answer dictionaries but does not modify them.

For example:

```python
answer["difficulty"]
answer["is_correct"]
```

are read, not overwritten.

This is important because the same answer history can remain available for:

- empirical logging
- final result reporting
- further analysis

without being altered by the scoring calculation.

---

# 90. Recommended Usage Pattern

The normal application pattern is:

```python
# Individual question
points = calculate_question_points(
    difficulty=question["difficulty"],
    is_correct=is_correct,
)

# Final quiz
results = calculate_weighted_score(
    answers=session.answers,
)
```

In the actual architecture, `QuizSession` acts as the primary caller.

The scoring module should generally not be responsible for collecting answers itself.

---

# 91. Full Integration Example

Conceptually:

```python
question = {
    "difficulty": "hard",
    "correct_answer": "Paris",
    "options": ["Paris", "Rome", "Madrid", "Lisbon"],
}
```

The player selects an answer.

The quiz engine determines:

```python
is_correct = True
```

Then:

```python
points = calculate_question_points(
    difficulty="hard",
    is_correct=True,
)
```

returns:

```text
0.85
```

The engine records:

```python
{
    "difficulty": "hard",
    "is_correct": True,
    "weighted_points": 0.85,
}
```

At the end, all records are passed to:

```python
calculate_weighted_score(...)
```

which calculates the final normalized percentage.

---

# 92. Complete Architecture Diagram

```text
                    ┌──────────────────────┐
                    │  Question Generator  │
                    └──────────┬───────────┘
                               │
                               │ difficulty
                               ▼
                    ┌──────────────────────┐
                    │    QuizSession       │
                    └──────────┬───────────┘
                               │
                     player answer
                               │
                               ▼
                     determine correctness
                               │
                    ┌──────────┴───────────┐
                    │                      │
                    ▼                      ▼
          difficulty label          is_correct
                    │                      │
                    └──────────┬───────────┘
                               ▼
                    ┌──────────────────────┐
                    │      scoring.py      │
                    └──────────┬───────────┘
                               │
              ┌────────────────┼────────────────┐
              ▼                ▼                ▼
     get_difficulty_    calculate_question   calculate_
        weight()             _points()        weighted_score()
              │                │                │
              ▼                ▼                ▼
          weight          question points   final performance
```

---

# 93. Mathematical Summary

The entire scoring system can be summarized by three equations.

## Difficulty weight

\[
w_i=w(d_i)
\]

where:

\[
w(d)=
\begin{cases}
0.25 & d=\text{easy}\\
0.50 & d=\text{medium}\\
0.85 & d=\text{hard}
\end{cases}
\]

## Question points

\[
P_i=w_iY_i
\]

where:

\[
Y_i=
\begin{cases}
1 & \text{correct}\\
0 & \text{incorrect}
\end{cases}
\]

## Final weighted percentage

\[
\boxed{
S=
\frac{\sum_{i=1}^{n}w_iY_i}
{\sum_{i=1}^{n}w_i}
\times100
}
\]

These three equations completely define the scoring logic implemented in the module.

---

# 94. Design Decisions

## Difficulty weights are explicit

The weights are stored in one configuration dictionary.

## Incorrect answers earn zero

There is no partial credit in the current implementation.

## Difficulty affects available points

Hard questions provide more potential points than medium or easy questions.

## All answered questions contribute to the denominator

This ensures missed high-weight questions affect the normalized result.

## Final score is normalized

The weighted percentage remains comparable across quizzes with different difficulty compositions.

## Scoring is deterministic

The same answer records always produce the same score.

## Validation is explicit

Invalid types and malformed answer records raise informative exceptions.

## Scoring is separated from session management

`quiz_engine.py` manages state while `scoring.py` performs scoring calculations.

---

# 95. Limitations of the Current Scoring System

The current implementation intentionally uses a simple deterministic model.

It does not include:

- negative marking;
- partial credit;
- response-time bonuses;
- streak bonuses;
- penalties for skipped questions;
- adaptive weights;
- player-specific difficulty calibration;
- confidence weighting;
- uncertainty estimates;
- statistical standardization across players.

These are not missing implementation details; they are outside the current scoring design.

The current model is intentionally:

\[
\text{difficulty weight}
\times
\text{binary correctness}
\]

followed by normalization.

---

# 96. Important Distinction: Scoring Weight vs Statistical Difficulty

The value:

```text
hard = 0.85
```

is a scoring weight.

It should not be interpreted as a statistically estimated probability of failure, probability of success, or latent difficulty parameter.

The project's statistical difficulty validation operates separately.

The architecture is:

```text
Generated difficulty
        │
        ├── statistical validation
        │
        └── scoring interpretation
                │
                ▼
            weight
```

The scoring weight is a design parameter.

---

# 97. Relationship to the Project's Difficulty Validation

The project validates whether generated questions exhibit meaningful separation between easy, medium, and hard groups.

That validation may use quantities such as distractor similarity.

The scoring module does not perform that validation.

Instead, once a question has been assigned:

```text
easy
medium
hard
```

the scoring module maps the label to:

```text
0.25
0.50
0.85
```

Thus the statistical validation asks:

> Does the generated question set exhibit the intended difficulty structure?

while the scoring module asks:

> Given the assigned difficulty, how many points is a correct answer worth?

These are separate analytical questions.

---

# 98. Reproducibility and Auditing

Because the scoring function is deterministic, an observed final score can be audited from the answer history.

For each question, an auditor can inspect:

```text
difficulty
is_correct
```

and reconstruct:

\[
w_i
\]

then:

\[
P_i=w_iY_i
\]

and finally:

\[
S=
\frac{\sum_iP_i}{\sum_iw_i}\times100
\]

This makes the scoring system transparent and explainable.

---

# 99. Audit Example

Suppose the answer history contains:

```text
Q1: easy, correct
Q2: medium, incorrect
Q3: hard, correct
```

An audit calculates:

```text
Q1:
weight = 0.25
points = 0.25

Q2:
weight = 0.50
points = 0.00

Q3:
weight = 0.85
points = 0.85
```

Then:

```text
weighted_points = 1.10
maximum_weight = 1.60
weighted_percentage = 68.75
```

Because every intermediate quantity is directly derivable, the result is reproducible.

---

# 100. Final Takeaways

`scoring.py` is the dedicated **difficulty-weighted scoring layer** of the Around the Globe Quiz.

Its core logic is intentionally compact:

```text
difficulty
    │
    ▼
difficulty weight
    │
    ▼
correct?
 ┌──┴──┐
 │     │
Yes    No
 │     │
 ▼     ▼
weight  0
 │     │
 └──┬──┘
    ▼
aggregate points
    │
    ▼
normalize by all
answered weights
    │
    ▼
weighted percentage
```

The three public functions provide a clean hierarchy:

```text
get_difficulty_weight()
        │
        ▼
calculate_question_points()
        │
        ▼
calculate_weighted_score()
```

The fundamental mathematical model is:

\[
\boxed{
S=
\frac{\sum_iw_iY_i}
{\sum_iw_i}
\times100
}
\]

with:

\[
w_{\text{easy}}=0.25,
\qquad
w_{\text{medium}}=0.50,
\qquad
w_{\text{hard}}=0.85
\]

and:

\[
Y_i\in\{0,1\}
\]

for incorrect and correct answers respectively.

The module is deterministic, stateless, independently testable, computationally lightweight, and cleanly separated from question generation, quiz-session management, UI rendering, empirical logging, and statistical validation.

Most importantly, the design provides an interpretable bridge between the project's generated difficulty labels and the player's final performance:

> **Difficulty determines the available weight; correctness determines whether that weight is earned; normalization converts the accumulated weighted points into a percentage of the maximum possible weighted score.**