## 1. Overview

The `around_globe.ui` package contains the complete Streamlit presentation layer of the **Around the Globe Quiz** application.

Its responsibility is to turn the underlying quiz, analysis, scoring, leaderboard, and data-processing modules into a coherent interactive application.

The UI layer is deliberately separated from the core logic:

- `app.py` starts the Streamlit application.
- `ui/layout.py` controls global page configuration and shared layout elements.
- `ui/styles.py` defines the global visual design system.
- `ui/navigation.py` manages page state and routing.
- `ui/pages/` contains individual application pages.
- `ui/components/` contains reusable visual components.
- `quiz_engine.py` manages quiz state and answer evaluation.
- `question_generator.py` generates the questions consumed by the UI.
- `scoring.py` calculates ordinary and difficulty-weighted scores.
- `empirical_logging.py` records quiz responses.
- `leaderboard.py` persists and retrieves leaderboard records.
- `analysis.py` performs statistical calculations used by the analysis pages.

The important design principle is:

> **The UI decides what to display and how the user interacts with it; the core modules decide what the data means.**

This separation keeps the Streamlit code readable and prevents statistical, scoring, question-generation, and persistence logic from being duplicated inside the interface.

---

## 2. UI Package Structure

The relevant UI structure is:

```text
src/
└── around_globe/
    └── ui/
        ├── __init__.py
        ├── layout.py
        ├── navigation.py
        ├── styles.py
        │
        ├── assets/
        │   └── image1.jpeg
        │
        ├── components/
        │   ├── __init__.py
        │   ├── background.py
        │   ├── background_video.py
        │   ├── charts.py
        │   ├── metrics.py
        │   └── tables.py
        │
        └── pages/
            ├── __init__.py
            ├── home.py
            ├── play.py
            ├── leaderboard.py
            │
            └── analysis/
                ├── __init__.py
                ├── overview.py
                ├── data_quality.py
                ├── algorithmic_similarity.py
                ├── algorithmic_ranking.py
                ├── calibration.py
                ├── human_performance.py
                ├── human_hypothesis_tests.py
                ├── question_type_analysis.py
                └── item_analysis.py
```

The UI can be understood as four layers:

```text
┌──────────────────────────────────────────────────────────┐
│                    Streamlit Application                 │
│                         app.py                            │
└─────────────────────────────┬────────────────────────────┘
                              │
                              ▼
┌──────────────────────────────────────────────────────────┐
│                  Navigation / Routing                     │
│                    ui/navigation.py                       │
└───────────────┬──────────────────────┬───────────────────┘
                │                      │
                ▼                      ▼
┌────────────────────────┐   ┌─────────────────────────────┐
│      Page Layer        │   │       Shared UI Layer       │
│      ui/pages/         │   │ layout.py / styles.py       │
│                        │   │ components/                 │
└───────────┬────────────┘   └──────────────┬──────────────┘
            │                               │
            ▼                               ▼
┌──────────────────────────────────────────────────────────┐
│                 Application / Core Logic                  │
│ question_generator / quiz_engine / scoring / analysis    │
│ empirical_logging / leaderboard                           │
└──────────────────────────────────────────────────────────┘
```

---

# 3. Application Entry Point

The application starts from:

```text
src/around_globe/app.py
```

The entry point is intentionally very small:

```python
def main() -> None:
    configure_page()
    initialize_session()
    display_header()
    route_current_page()
```

This gives the application a clear startup sequence.

## 3.1 Startup sequence

When Streamlit executes the application:

```text
main()
  │
  ├── configure_page()
  │     ├── set Streamlit page configuration
  │     ├── render background video
  │     └── inject global CSS
  │
  ├── initialize_session()
  │     └── initialise required Streamlit session state
  │
  ├── display_header()
  │     └── display Around the Globe branding
  │
  └── route_current_page()
        └── render the active page
```

The application therefore follows a **configuration → state → shared header → routing** pattern.

This is preferable to placing all application logic directly inside `app.py`.

---

# 4. Global Page Configuration

## File

```text
src/around_globe/ui/layout.py
```

The `layout.py` module contains reusable application-wide layout functions.

The most important function is:

```python
configure_page()
```

## 4.1 `configure_page()`

This function performs the global Streamlit configuration:

```python
st.set_page_config(
    page_title="Around the Globe Quiz",
    page_icon="🌍",
    layout="centered",
    initial_sidebar_state="collapsed",
)
```

Therefore the application:

- uses the title **Around the Globe Quiz**
- uses a globe emoji as the page icon
- uses a centered layout
- starts with the sidebar collapsed

After the Streamlit configuration, two additional UI systems are activated:

```python
render_background_video()
apply_styles()
```

So the global visual environment is established before individual pages are rendered.

---

# 5. Global Header

The function:

```python
display_header()
```

renders the application brand.

The header contains:

- a custom inline SVG globe icon
- the text `Around the Globe`
- the subtitle:

```text
Test your knowledge of countries, capitals,
flags, borders and global data.
```

The globe is implemented as an SVG rather than relying on an external icon image.

The SVG is stored in:

```python
_GLOBE_SVG
```

and inserted using Streamlit's HTML-capable Markdown rendering.

The header is therefore independent of the current page.

Every page receives the same application identity because `app.py` calls:

```python
display_header()
```

before routing.

---

# 6. Page Headers

`layout.py` also defines:

```python
display_page_header(title, subtitle=None)
```

This is the standard page-level heading component.

It produces:

```text
Page title
Optional page subtitle
```

The title receives the CSS class:

```text
page-title
```

and the subtitle receives:

```text
page-subtitle
```

This means individual pages do not need to implement their own typography.

For example, the Analysis section uses:

```python
display_page_header(
    "📊 Analysis",
    "Statistical validation and empirical performance analysis.",
)
```

The visual appearance is therefore controlled centrally by `styles.py`.

---

# 7. Global Design System

## File

```text
src/around_globe/ui/styles.py
```

The entire application uses a single stylesheet.

The module defines:

```python
_CSS
```

and exposes:

```python
apply_styles()
```

which injects the stylesheet through:

```python
st.markdown(_CSS, unsafe_allow_html=True)
```

The important architectural principle is:

> **Pages do not define their own visual system.**

Instead, pages use shared CSS classes and Streamlit components, while `styles.py` controls their appearance.

This ensures that Home, Quiz, Results, Leaderboard, and Analysis pages look like parts of one application.

---

# 8. Theme Architecture

The UI uses a dark, glass-style visual design.

The stylesheet controls the appearance of:

- page background
- glass panels
- buttons
- text
- inputs
- cards
- quiz options
- score elements
- metrics
- tables
- tabs
- alerts
- navigation controls

The design is intentionally centralized.

Conceptually:

```text
                    styles.py
                       │
                       ▼
              Global CSS / Tokens
                       │
        ┌──────────────┼──────────────┐
        ▼              ▼              ▼
      Home           Quiz          Analysis
        │              │              │
        └──────────────┼──────────────┘
                       ▼
              Same visual language
```

The Earth/background video is handled separately by:

```text
ui/components/background.py
ui/components/background_video.py
```

and is therefore not mixed into the main stylesheet.

---

# 9. Background System

The global page configuration calls:

```python
render_background_video()
```

before applying the stylesheet.

This creates a persistent visual background for the application.

The separation is intentional:

```text
background.py / background_video.py
        │
        └── Background rendering

styles.py
        │
        └── Foreground design system
```

This prevents background implementation details from being mixed with button, card, typography, and table styling.

---

# 10. Home Page

## File

```text
src/around_globe/ui/pages/home.py
```

The Home page is the entry point for the user.

Its primary responsibilities are:

1. introduce the application
2. collect the player's name
3. allow the user to select the number of questions
4. start a quiz
5. provide navigation to Leaderboard
6. provide navigation to Analysis when enabled

---

## 10.1 `render_home()`

The function signature is:

```python
render_home(
    start_quiz_callback: Callable[[str, int], None],
) -> None
```

The page does not directly implement quiz creation.

Instead, it receives a callback:

```python
start_quiz_callback
```

This is an important dependency-inversion decision.

The Home page knows:

> "The user wants to start a quiz."

It does not need to know every internal detail of:

- question generation
- random seeding
- quiz-session creation
- empirical logging
- Streamlit state management

Those responsibilities remain in the quiz/play layer.

---

# 11. Home Page Layout

The Home page uses:

```python
with st.container(key="home-glass"):
```

This creates the main glass-style panel.

Inside it, the content is organized into several sections.

## Hero section

The page displays:

```text
Ready to explore the world?
```

followed by a description of the quiz.

---

## Player configuration

Two columns are created:

```python
input_col, select_col = st.columns([1.6, 1], gap="medium")
```

The first column contains:

```python
st.text_input(...)
```

for the player name.

The second contains:

```python
st.selectbox(...)
```

for the question count.

Available question counts are:

```text
5
10
15
20
```

The player's name is limited to 80 characters.

---

# 12. Starting a Quiz

The main button is:

```text
Start Your Adventure
```

When clicked, the UI first validates the player's name.

If the name is empty:

```python
st.error("Enter your name to start the quiz.")
```

Otherwise:

```python
with st.spinner("Preparing your quiz..."):
    start_quiz_callback(...)
```

After the callback completes:

```python
st.rerun()
```

is called.

The rerun is important because Streamlit applications are rerun from top to bottom when interaction occurs.

The updated session state therefore becomes the source of truth for the next render.

---

# 13. Home Feature Strip

The Home page defines:

```python
_FEATURES
```

with three informational features:

```text
🌎 Explore the World
Countries, capitals, flags and borders

🧠 Test Your Knowledge
Questions across several difficulty levels

📊 Track Your Score
See how your results improve over time
```

The helper:

```python
_feature_strip_html()
```

converts these items into themed HTML.

This is presentation-only.

It does not contain quiz logic.

---

# 14. Home Navigation

The Home page conditionally displays:

- Leaderboard
- Performance / Analysis

depending on:

```python
ENABLE_LEADERBOARD
ENABLE_ANALYSIS
```

When the user selects one, the page updates:

```python
st.session_state.current_page
```

and then calls:

```python
st.rerun()
```

This means navigation is state-driven rather than URL-driven.

---

# 15. Navigation Architecture

## File

```text
src/around_globe/ui/navigation.py
```

The navigation system is responsible for:

- main page navigation
- analysis sub-navigation
- storing navigation state
- selecting the appropriate page
- dynamically importing analysis pages

The main navigation map is:

```python
MAIN_PAGES = {
    "home": "Home",
    "quiz": "Play Quiz",
    "results": "Results",
    "leaderboard": "Leaderboard",
    "analysis": "Analysis",
}
```

The analysis navigation map is:

```python
ANALYSIS_PAGES = {
    ...
}
```

This provides a central definition of available pages.

---

# 16. Main Navigation State

The key Streamlit state variable is:

```python
st.session_state.current_page
```

It stores the current application page.

Examples:

```text
home
quiz
results
leaderboard
analysis
```

The navigation function:

```python
navigate_to(page)
```

validates the requested page.

If the page is invalid:

```python
raise ValueError(...)
```

Otherwise:

```python
st.session_state.current_page = page
```

For the Analysis section, the function also initializes:

```python
st.session_state.analysis_page = "overview"
```

when necessary.

---

# 17. Main Navigation Rendering

The function:

```python
render_main_navigation()
```

creates three columns:

```text
┌────────────┬──────────────┬────────────┐
│    Home    │  Leaderboard │  Analysis  │
└────────────┴──────────────┴────────────┘
```

Leaderboard and Analysis are conditional.

For example:

```python
if ENABLE_LEADERBOARD:
```

controls whether the Leaderboard button is shown.

This allows features to be enabled or disabled without rewriting the navigation layer.

---

# 18. Why `st.rerun()` Is Used

After a navigation button is clicked:

```python
navigate_to("home")
st.rerun()
```

The state changes first.

Then Streamlit reruns the application.

The next execution sees the new:

```python
current_page
```

and routes to the appropriate page.

The general pattern is:

```text
User clicks button
       │
       ▼
Update session state
       │
       ▼
st.rerun()
       │
       ▼
app.py executes again
       │
       ▼
route_current_page()
       │
       ▼
New page rendered
```

This is the central navigation mechanism of the application.

---

# 19. Analysis Navigation

Analysis is itself a multi-page section.

The secondary state variable is:

```python
st.session_state.analysis_page
```

The available sections include:

```text
Overview
Data quality
Algorithmic difficulty — similarity
Algorithmic difficulty — ranking
Target calibration
Human performance
Human hypothesis testing
Question-type analysis
Item analysis
```

Each section has an icon defined by:

```python
ANALYSIS_ICONS
```

---

# 20. Analysis Navigation Grid

The function:

```python
render_analysis_navigation()
```

renders the analysis navigation as a three-column grid.

Conceptually:

```text
┌─────────────┬─────────────┬─────────────┐
│  Overview   │ Data quality │ Similarity  │
├─────────────┼─────────────┼─────────────┤
│   Ranking   │ Calibration  │   Human     │
├─────────────┼─────────────┼─────────────┤
│ Hypothesis  │ Question     │    Item     │
│   tests     │    type      │   analysis  │
└─────────────┴─────────────┴─────────────┘
```

The active page receives a different key prefix:

```text
anavon_
```

while inactive navigation controls use:

```text
anav_
```

The actual visual styling is handled by `styles.py`.

---

# 21. Dynamic Analysis Page Loading

The function:

```python
render_analysis_page()
```

uses:

```python
importlib.import_module(module_path)
```

to dynamically load the selected analysis page.

For example:

```text
overview
    ↓
around_globe.ui.pages.analysis.overview
```

The selected module must expose:

```python
render()
```

If it does not:

```python
raise AttributeError(...)
```

This gives every analysis page a consistent interface:

```text
Analysis module
      │
      └── render()
```

The navigation layer does not need to know the internal implementation of each analysis page.

---

# 22. Analysis Section Container

The entire Analysis section is rendered inside:

```python
with st.container(key="analysis-glass"):
```

The sequence is:

```text
Analysis header
      │
      ▼
Analysis navigation
      │
      ▼
Divider
      │
      ▼
Selected analysis page
      │
      ▼
Divider
      │
      ▼
Main navigation
```

This keeps the analysis area visually contained within the same glass-style product design.

---

# 23. Route Controller

The central routing function is:

```python
route_current_page()
```

It reads:

```python
current_page = st.session_state.get("current_page", "home")
```

and chooses what to render.

The routing table is conceptually:

```text
current_page
     │
     ├── home
     │      └── render_home()
     │
     ├── quiz
     │      └── play.render()
     │
     ├── results
     │      └── play.display_results()
     │
     ├── leaderboard
     │      └── leaderboard.render()
     │
     └── analysis
            └── render_analysis()
```

This is the central UI routing mechanism.

---

# 24. Fallback Routing

If `current_page` does not match a valid route, the application falls back to Home.

It performs:

```python
st.session_state.current_page = "home"
```

and then renders the Home page.

This prevents an invalid navigation state from leaving the application without a page.

---

# 25. Quiz Page

## File

```text
src/around_globe/ui/pages/play.py
```

The Quiz page is the primary interactive part of the application.

It connects:

```text
Home
  │
  ▼
Question generation
  │
  ▼
QuizSession
  │
  ▼
Question display
  │
  ▼
Answer submission
  │
  ▼
Feedback
  │
  ▼
Next question
  │
  ▼
Results
```

The UI does not itself decide whether an answer is correct.

That responsibility belongs to:

```text
quiz_engine.py
```

Similarly, the UI does not calculate the weighted score itself.

That responsibility belongs to:

```text
scoring.py
```

---

# 26. Quiz State

The quiz is stateful because the user interacts with one question at a time.

The state is distributed between:

1. Streamlit session state
2. `QuizSession`
3. generated question metadata
4. recorded answers

The conceptual structure is:

```text
st.session_state
       │
       ├── current_page
       ├── quiz session
       ├── player information
       └── UI-specific state
                │
                ▼
          QuizSession
                │
                ├── questions
                ├── current_index
                ├── answers
                ├── session_id
                └── quiz_seed
```

This allows Streamlit reruns to reconstruct the current UI without losing the active quiz.

---

# 27. Quiz Session Boundary

The core quiz state is managed by:

```text
src/around_globe/quiz_engine.py
```

The UI interacts with it through a clean interface.

The engine maintains:

```python
self.questions
self.current_index
self.answers
self.total_questions
self.session_id
self.quiz_seed
```

The UI therefore does not need to maintain its own independent answer-counting system.

---

# 28. Question Presentation

The quiz engine exposes:

```python
get_current_question()
```

for normal presentation.

The returned object contains safe information such as:

```text
question_id
question_number
total_questions
question_type
difficulty
prompt
options
metadata
```

The normal presentation method deliberately does not expose the correct answer.

Only safe metadata such as `flag_url` is exposed from metadata for normal display.

This is an important separation between:

```text
Presentation data
```

and:

```text
Internal answer data
```

---

# 29. Logging Access to the Question

The quiz engine also provides:

```python
get_current_question_for_logging()
```

This method exposes:

```text
question_id
question_type
difficulty
prompt
options
correct_answer
metadata
```

It is intended for the empirical logging layer rather than normal question rendering.

This distinction prevents the normal UI from unnecessarily exposing the correct answer.

---

# 30. Answer Submission

When the player submits an answer, the UI passes the selected answer to:

```python
QuizSession.submit_answer(...)
```

The engine validates the answer against the available options.

Both the selected answer and options are normalized using:

```python
strip()
casefold()
```

This means differences such as leading/trailing whitespace or capitalization do not incorrectly invalidate an otherwise valid selection.

---

# 31. Correctness Evaluation

The quiz engine compares the normalized selected answer with the normalized correct answer:

```text
selected answer
       │
       ▼
strip + casefold
       │
       ▼
compare with normalized correct answer
       │
       ├── True
       └── False
```

The result is stored as:

```python
is_correct
```

The UI can then show appropriate feedback.

---

# 32. Difficulty-Weighted Scoring in the UI

The UI does not independently calculate the score.

After correctness is established, the quiz engine calls:

```python
calculate_question_points(
    difficulty=difficulty,
    is_correct=is_correct,
)
```

The difficulty weight comes from:

```python
get_difficulty_weight(difficulty)
```

The resulting answer record includes:

```text
difficulty_weight
weighted_points
```

Therefore the UI can display score information without duplicating the scoring formula.

---

# 33. Ordinary Accuracy vs Weighted Score

The application maintains two distinct concepts.

### Ordinary accuracy

```text
correct answers / answered questions × 100
```

This answers:

> How many questions did the player answer correctly?

### Weighted score

The scoring system accounts for question difficulty.

This answers:

> How well did the player perform after giving greater value to harder questions?

The distinction is important because two players with the same ordinary accuracy can receive different weighted scores if their correct answers occurred at different difficulty levels.

---

# 34. Quiz Progression

After an answer is submitted:

```python
self.answers.append(answer_record)
self.current_index += 1
```

The UI therefore advances to the next question.

The current question number is derived from:

```python
current_index + 1
```

while finished state is:

```python
current_index >= total_questions
```

The conceptual state machine is:

```text
Question 1
    │
    ▼
Answer submitted
    │
    ▼
Feedback
    │
    ▼
Question 2
    │
    ▼
...
    │
    ▼
Last question
    │
    ▼
Answer submitted
    │
    ▼
Quiz finished
    │
    ▼
Results
```

---

# 35. Quiz Completion

The quiz engine exposes:

```python
is_finished
```

Once all questions have been answered, the UI transitions to the Results page.

Final results are obtained through:

```python
get_results()
```

The engine requires the quiz to be complete before returning final results.

If the quiz is incomplete:

```python
raise RuntimeError(...)
```

This protects the application from displaying a premature final score.

---

# 36. Results Data

The final result object contains:

```text
session_id
quiz_seed
total_questions
answered_questions
correct_answers
incorrect_answers
accuracy_percentage
weighted_points
maximum_weight
weighted_percentage
answers
```

This gives the Results UI enough information to display:

- total questions
- correct answers
- incorrect answers
- ordinary accuracy
- weighted points
- weighted percentage
- answer-level details

The same result object can also be passed into downstream persistence and leaderboard logic.

---

# 37. Results → Leaderboard

The Results page and leaderboard system are connected through the result record.

The leaderboard layer builds a persistent leaderboard record from quiz results.

The canonical leaderboard fields are:

```text
session_id
player_name
quiz_seed
completed_at
total_questions
correct_answers
accuracy_percentage
weighted_points
maximum_weight
weighted_percentage
```

The UI therefore follows:

```text
QuizSession
    │
    ▼
get_results()
    │
    ▼
Result dictionary
    │
    ▼
Leaderboard record
    │
    ▼
leaderboard.csv
```

---

# 38. Leaderboard Page

## File

```text
src/around_globe/ui/pages/leaderboard.py
```

The Leaderboard page is presentation-focused.

It imports:

```python
ENABLE_ANALYSIS
get_display_leaderboard
load_leaderboard
display_page_header
```

The page displays:

- top three podium positions
- summary statistics
- ranked leaderboard table
- navigation controls

---

# 39. Leaderboard Presentation

The page defines:

```python
MEDALS = {
    1: "🥇",
    2: "🥈",
    3: "🥉",
}
```

The first three positions therefore receive a visual podium treatment.

The ranking value is normalized through:

```python
_rank_value(rank)
```

and formatted through:

```python
_format_rank(rank)
```

The formatted value is HTML-escaped before being inserted into HTML.

---

# 40. Leaderboard Summary Tiles

The helper:

```python
_stat_tile(icon, value, label)
```

creates themed statistic cards.

The summary displays:

```text
Completed quizzes
Unique players
Highest weighted score
```

The function:

```python
_display_summary(...)
```

is responsible for this section.

---

# 41. Leaderboard Podium

The function:

```python
_podium_html(df)
```

creates the top-three podium.

It uses:

```text
Player
Rank
Weighted Score
Accuracy
```

where available.

Player names and displayed values are escaped before HTML rendering.

This is important because the leaderboard contains user-controlled player names.

---

# 42. Leaderboard Table

The main table is constructed by:

```python
_table_html(df)
```

The table:

- displays ranking information
- highlights the top three
- uses themed CSS classes
- escapes cell values

The top positions use:

```text
top-1
top-2
top-3
```

for differentiated styling.

The page defaults to displaying up to 20 records in the UI, while the underlying display function supports configurable limits.

---

# 43. Empty Leaderboard State

If no leaderboard records exist, the page does not attempt to construct an empty ranking table.

Instead:

```python
_display_empty_state()
```

shows a friendly message explaining that no rankings are available yet.

This is preferable to showing a broken or meaningless table.

---

# 44. Leaderboard Navigation

The page provides:

```python
_display_navigation()
```

which always provides a Home navigation option.

The Analysis option is displayed only when:

```python
ENABLE_ANALYSIS
```

is enabled.

Navigation again follows the same pattern:

```text
update session state
        ↓
st.rerun()
        ↓
route_current_page()
```

This keeps navigation behavior consistent across the application.

---

# 45. Analysis UI

The Analysis section connects the visual interface to:

```text
src/around_globe/analysis.py
```

The important design principle is:

> **Statistical calculations happen in `analysis.py`; the UI pages present those results.**

The analysis UI therefore acts as a visualization/reporting layer.

The pages are divided into:

```text
Algorithmic analysis
    ├── Overview
    ├── Data quality
    ├── Similarity difficulty
    ├── Ranking difficulty
    └── Calibration

Human-response analysis
    ├── Human performance
    ├── Human hypothesis testing
    ├── Question-type analysis
    └── Item analysis
```

---

# 46. Analysis Page Interface

Each analysis module follows the same interface:

```python
def render():
    ...
```

This standardization is what allows `navigation.py` to dynamically import pages.

For example:

```python
module = importlib.import_module(module_path)
module.render()
```

The router does not need to know how the individual page works internally.

---

# 47. Chart Component System

## File

```text
src/around_globe/ui/components/charts.py
```

The chart module is a presentation-only component library.

Its documentation explicitly separates:

```text
Statistical calculation
```

from:

```text
Chart rendering
```

The chart functions receive already-computed data and turn it into interactive Plotly figures.

This means:

```text
analysis.py
     │
     │ calculated dataframe
     ▼
charts.py
     │
     │ Plotly figure
     ▼
Streamlit UI
```

The chart module does not decide the statistical result.

---

# 48. Plotly Theme

The chart system uses a consistent dark-glass visual theme.

Important theme values are defined centrally:

```python
THEME
```

including:

```text
font
muted text
grid
axis
zero line
panel
accent
```

The standard font is:

```text
Inter, system-ui, -apple-system, 'Segoe UI', sans-serif
```

This keeps chart typography consistent with the rest of the application.

---

# 49. Difficulty Colour System

Difficulty is represented consistently by:

```python
DIFFICULTY_COLORS
```

with separate colors for:

```text
Easy
Medium
Hard
```

The chart module also defines:

```python
DIFFICULTY_SYMBOLS
```

so difficulty can be distinguished through both color and marker shape.

This is important for accessibility because:

> **Color is not the only cue used to distinguish difficulty.**

For example:

```text
Easy   → circle
Medium → diamond
Hard   → square
```

---

# 50. Global Chart Layout

The helper:

```python
_apply_layout(...)
```

applies the standard Plotly appearance.

It configures:

- transparent figure backgrounds
- dark theme
- font
- title
- margins
- hover labels
- legend
- axis appearance
- grid
- tick formatting
- automatic margins
- rounded bars where supported

This means individual chart functions do not need to repeat the complete theme configuration.

---

# 51. Chart Rendering

The helper:

```python
_show(figure, title=None)
```

uses:

```python
st.plotly_chart(...)
```

with:

```text
responsive=True
displaylogo=False
```

and removes selection/lasso controls.

It also configures the image-export filename from the chart title.

The chart is therefore optimized for interactive use within Streamlit.

---

# 52. Supported Chart Types

The chart component provides reusable functions for:

### Bar charts

```python
display_bar_chart(...)
```

Used for categorical comparisons.

It automatically detects accuracy-like columns and can display them as percentages.

---

### Difficulty grouped bar charts

```python
display_difficulty_bar_chart(...)
```

This is specifically designed for:

```text
Easy / Medium / Hard
```

comparisons.

The difficulty order is explicitly:

```text
easy
medium
hard
```

---

### Line charts

```python
display_line_chart(...)
```

Used for trends and comparisons across ordered categories.

Different dash styles are applied to help distinguish lines without relying only on color.

---

### Heatmaps

```python
display_heatmap(...)
```

Used for matrix-style comparisons.

It displays values inside cells and uses separated cells for readability.

---

### Box plots

```python
display_box_plot(...)
```

Shows:

- median
- quartiles
- outliers
- mean

The mean is enabled through:

```python
boxmean=True
```

---

### Violin plots

```python
display_violin_plot(...)
```

Shows the distribution shape of the data and includes a box representation.

---

### Donut charts

```python
display_donut_chart(...)
```

Shows composition data and places the total in the center.

---

### Scatter plots

```python
display_scatter_chart(...)
```

Supports:

- color
- symbol
- hover data
- percentage formatting
- optional diagonal reference line
- optional tolerance band

This is particularly useful for calibration analysis.

---

# 53. Chart Data Validation

All major chart functions check:

```python
if dataframe is None or dataframe.empty:
```

If no data is available, the UI displays:

```text
No chart data is available.
```

This prevents empty datasets from causing confusing or broken visualizations.

---

# 54. Chart Category Formatting

The helper:

```python
_prettify_categories(...)
```

converts internal machine-readable labels into human-readable labels.

For example:

```text
life_expectancy_ranking
```

becomes:

```text
life expectancy ranking
```

Difficulty values are converted to:

```text
Easy
Medium
Hard
```

The underlying dataframe is not modified.

Only the displayed chart labels are changed.

---

# 55. Percentage Formatting

The helper:

```python
_wants_percent(...)
```

detects columns such as:

```text
accuracy
accuracy_percentage
*_rate
```

and can format them as percentages.

This keeps raw analytical data separate from presentation formatting.

---

# 56. Calibration Visualization

The scatter chart has an optional:

```python
diagonal=True
```

mode.

This draws:

```text
observed = target
```

as a reference line.

It can also show:

```python
diagonal_tolerance
```

which creates a tolerance band around the ideal line.

This is appropriate for visualizing target calibration because points near the diagonal indicate observed values close to their intended targets.

---

# 57. UI Component Separation

The UI package follows a reusable-component approach.

```text
pages/
    └── decides what the page contains

components/
    └── decides how reusable visual elements are rendered

layout.py
    └── decides common page structure

styles.py
    └── decides visual appearance

navigation.py
    └── decides which page is active
```

This avoids large monolithic Streamlit scripts.

---

# 58. State Management

Streamlit reruns the Python script after interaction.

Therefore ordinary local variables are not sufficient for persistent application state.

The application uses:

```python
st.session_state
```

for state that must survive reruns.

The most important navigation state is:

```text
current_page
```

and Analysis uses:

```text
analysis_page
```

The quiz session additionally stores the active quiz object and associated player/session information through the play layer.

The exact initialization is handled by:

```python
initialize_session()
```

in `play.py`.

---

# 59. State-Driven UI Architecture

The overall UI state model can be represented as:

```text
                  st.session_state
                        │
            ┌───────────┴────────────┐
            │                        │
            ▼                        ▼
      current_page             analysis_page
            │                        │
      ┌─────┼─────┐                  │
      │     │     │                  ▼
      ▼     ▼     ▼             Analysis page
    Home   Quiz  Results
             │
             ▼
         QuizSession
             │
             ▼
         Quiz answers
```

The key principle is:

> **State determines what is rendered.**

The UI does not rely on the user's browser URL to decide the current application page.

---

# 60. Navigation State and Feature Flags

Two configuration values control optional navigation:

```python
ENABLE_LEADERBOARD
ENABLE_ANALYSIS
```

These are imported from:

```text
around_globe.config
```

They allow the application to hide or disable sections without changing the page architecture.

For example:

```text
ENABLE_LEADERBOARD = False
```

means:

- Leaderboard button is hidden
- leaderboard route is not rendered

Similarly:

```text
ENABLE_ANALYSIS = False
```

disables the Analysis section.

This provides a clean feature-toggle mechanism.

---

# 61. Navigation Error Handling

The navigation functions validate page keys.

For example:

```python
navigate_to(page)
```

raises:

```python
ValueError
```

if the requested page is unknown.

Likewise:

```python
navigate_to_analysis(page)
```

validates the analysis page key.

Dynamic analysis rendering also verifies that the imported module exposes:

```python
render()
```

and raises an `AttributeError` if it does not.

These checks prevent silent routing failures.

---

# 62. HTML Safety

Several UI elements are rendered using HTML.

Examples include:

```python
st.markdown(..., unsafe_allow_html=True)
```

and:

```python
st.html(...)
```

This is necessary for the custom visual design.

However, user-controlled content such as leaderboard player names is escaped before insertion into generated HTML.

This is particularly important in:

```text
leaderboard.py
```

where player names are external input.

The general principle is:

```text
Trusted UI markup
       +
Escaped user-controlled values
       =
Custom UI without unnecessarily exposing raw input
```

---

# 63. Page-to-Core Logic Flow

The complete user journey can be represented as:

```text
                        app.py
                          │
                          ▼
                  configure_page()
                          │
                          ▼
                 initialize_session()
                          │
                          ▼
                   display_header()
                          │
                          ▼
                route_current_page()
                          │
            ┌─────────────┼─────────────┐
            ▼             ▼             ▼
          Home           Quiz       Analysis
            │             │             │
            │             ▼             │
            │       QuizSession         │
            │             │             │
            │             ▼             │
            │       question_generator  │
            │             │             │
            │             ▼             │
            │          scoring          │
            │             │             │
            │             ▼             │
            │          Results          │
            │             │             │
            │             ▼             │
            │        leaderboard        │
            │                           │
            └───────────────────────────┘
```

---

# 64. Detailed Quiz Flow

The quiz-specific flow is:

```text
Home
 │
 │ player name + question count
 ▼
start_quiz()
 │
 ▼
question generation
 │
 ▼
QuizSession(...)
 │
 ▼
current_page = "quiz"
 │
 ▼
play.render()
 │
 ▼
get_current_question()
 │
 ▼
display prompt + options
 │
 ▼
player selects answer
 │
 ▼
submit_answer()
 │
 ▼
correctness + weighted points
 │
 ▼
empirical logging
 │
 ▼
next question
 │
 ├── more questions → repeat
 │
 └── finished
          │
          ▼
       results
          │
          ▼
      leaderboard
```

---

# 65. Why the UI Does Not Contain Statistical Logic

The Analysis pages may display:

- p-values
- confidence intervals
- effect sizes
- ANOVA results
- Welch ANOVA
- Kruskal-Wallis tests
- calibration metrics
- human-performance statistics

but the UI should not calculate these values.

Instead:

```text
analysis.py
    │
    ├── calculate statistics
    └── return dataframes/results
             │
             ▼
analysis page
    │
    └── display results
             │
             ▼
charts.py / tables.py / metrics.py
```

This is an important architectural boundary.

It makes the analysis reproducible and keeps statistical code testable independently of Streamlit.

---

# 66. Why the UI Does Not Generate Questions

The UI requests generated questions but does not implement the generation algorithms.

Question generation belongs to:

```text
question_generator.py
```

and its supporting modules:

```text
difficulty.py
distractors.py
data_loader.py
dataset_builder.py
```

The UI therefore treats a generated question as an input object.

This keeps the interface independent of the internal generation strategy.

---

# 67. Why the UI Does Not Implement Scoring

Likewise, scoring belongs to:

```text
scoring.py
```

The QuizSession calls the scoring functions and stores the result.

The UI then displays the result.

This avoids the dangerous situation where:

```text
Quiz UI score
```

and:

```text
Leaderboard score
```

could use different formulas.

There is one authoritative scoring implementation.

---

# 68. Responsibility Matrix

| Module | Primary responsibility |
|---|---|
| `app.py` | Application startup |
| `layout.py` | Global page layout |
| `styles.py` | Global visual design |
| `navigation.py` | Page routing and navigation state |
| `home.py` | Home-page interaction |
| `play.py` | Quiz interaction and quiz-page presentation |
| `leaderboard.py` | Leaderboard presentation |
| `analysis/*` | Analysis-page presentation |
| `charts.py` | Plotly chart rendering |
| `metrics.py` | Reusable metric UI |
| `tables.py` | Reusable table UI |
| `background.py` | Background presentation |
| `background_video.py` | Background video rendering |
| `quiz_engine.py` | Quiz state and answer validation |
| `question_generator.py` | Question creation |
| `difficulty.py` | Difficulty selection/scoring metadata |
| `distractors.py` | Distractor construction |
| `scoring.py` | Score calculation |
| `empirical_logging.py` | Response logging |
| `leaderboard.py` | Leaderboard persistence |
| `analysis.py` | Statistical analysis |

The UI therefore forms a presentation layer around the core application.

---

# 69. Complete Application Architecture

```text
                           ┌───────────────┐
                           │    app.py     │
                           └───────┬───────┘
                                   │
                 ┌─────────────────┼─────────────────┐
                 ▼                 ▼                 ▼
          configure_page()  initialize_session()  display_header()
                 │
                 ▼
        ┌────────────────┐
        │  navigation.py │
        └───────┬────────┘
                │
       ┌────────┼─────────┐
       ▼        ▼         ▼
     Home      Quiz    Analysis
       │        │         │
       │        │         ├── Overview
       │        │         ├── Data quality
       │        │         ├── Similarity
       │        │         ├── Ranking
       │        │         ├── Calibration
       │        │         ├── Human performance
       │        │         ├── Hypothesis tests
       │        │         ├── Question type
       │        │         └── Item analysis
       │        │
       │        ▼
       │   QuizSession
       │        │
       │        ├── question_generator
       │        ├── scoring
       │        └── empirical_logging
       │
       ▼
   start_quiz()
       │
       ▼
    Results
       │
       ▼
   leaderboard
```

---

# 70. UI Rendering Lifecycle

Every Streamlit interaction causes the application to execute again.

The lifecycle is therefore approximately:

```text
Browser interaction
       │
       ▼
Streamlit rerun
       │
       ▼
app.main()
       │
       ▼
configure_page()
       │
       ▼
initialize_session()
       │
       ▼
display_header()
       │
       ▼
route_current_page()
       │
       ▼
read session state
       │
       ▼
render active page
```

Because the current page and quiz state are stored in session state, the application can reconstruct the appropriate interface after each rerun.

---

# 71. Why the UI Is Modular

A monolithic Streamlit file would eventually contain:

```text
navigation
quiz generation
quiz state
scoring
leaderboard
statistics
charts
tables
CSS
HTML
```

all in one place.

This project avoids that.

Instead:

```text
app.py
   ↓
navigation.py
   ↓
pages/
   ↓
components/
   ↓
core modules
```

Each layer has a smaller and more understandable responsibility.

This is especially valuable because the project is not only a game but also a statistical and empirical analysis project.

---

# 72. Reusable Components

The UI component directory allows the same visual element to be reused across multiple pages.

For example:

```text
components/
├── charts.py
├── metrics.py
├── tables.py
├── background.py
└── background_video.py
```

This prevents duplicated chart, metric, table, and background code.

A visual change can therefore often be made in one place and automatically propagate across the application.

---

# 73. Visual Consistency

The UI follows a centralized visual hierarchy:

```text
Global background
       │
       ▼
Glass page container
       │
       ├── page header
       │
       ├── content
       │
       ├── charts / cards / tables
       │
       └── navigation
```

The same visual language is reused across:

- Home
- Quiz
- Results
- Leaderboard
- Analysis

This makes the application feel like one product rather than a collection of unrelated Streamlit pages.

---

# 74. Error and Empty-State Strategy

The UI handles several common conditions explicitly.

### Missing player name

Home page:

```text
Enter your name to start the quiz.
```

### Empty chart dataframe

Chart components:

```text
No chart data is available.
```

### Empty leaderboard

Leaderboard page shows a dedicated empty state.

### Disabled Analysis

Navigation displays:

```text
Analysis is currently disabled.
```

### Invalid page

Navigation falls back to Home.

### Invalid analysis module

An explicit `AttributeError` is raised if the module does not define `render()`.

This gives the UI predictable behavior instead of relying on accidental failures.

---

# 75. Feature Flags

The application uses configuration flags to control optional UI features:

```text
ENABLE_LEADERBOARD
ENABLE_ANALYSIS
```

The same flags are checked at multiple levels:

```text
Home
Navigation
Leaderboard routing
Analysis routing
Analysis rendering
```

This prevents disabled features from remaining accessible through another UI path.

---

# 76. Navigation Safety

The navigation layer does not blindly accept arbitrary page names.

For example:

```python
if page not in MAIN_PAGES:
    raise ValueError(...)
```

and:

```python
if page not in ANALYSIS_PAGES:
    raise ValueError(...)
```

This means navigation is constrained to known routes.

The fallback mechanism adds another layer of protection when state becomes invalid.

---

# 77. UI and Persistence Boundary

The UI does not directly manipulate leaderboard CSV data.

Instead:

```text
leaderboard.py
      │
      ├── build record
      ├── append record
      ├── load records
      └── rank records
```

The UI calls presentation-oriented functions such as:

```python
load_leaderboard()
get_display_leaderboard()
```

This prevents CSV persistence details from spreading into the UI.

---

# 78. UI and Empirical Logging Boundary

The quiz UI collects answers through the QuizSession.

The logging layer is responsible for recording them.

The conceptual flow is:

```text
Player
  │
  ▼
Quiz UI
  │
  ▼
QuizSession.submit_answer()
  │
  ▼
Answer record
  │
  ▼
Empirical logging
  │
  ▼
quiz_responses.csv
```

This separation is important because the empirical dataset is an analytical artifact and should not be reconstructed from UI display values.

---

# 79. Accessibility Considerations

The UI includes several design choices that improve interpretability:

- difficulty is represented with both color and marker symbols in charts
- chart legends are shown
- chart categories are converted to human-readable labels
- percentage formatting is applied where appropriate
- empty data states are explicitly communicated
- icons are used alongside navigation labels
- the UI avoids requiring color alone to distinguish difficulty in the chart layer

The dark theme is also consistently applied so text and visual elements do not change appearance unexpectedly between pages.

---

# 80. Code Flow Example: Starting a Quiz

The complete flow for the primary user action is:

```text
Home page
    │
    │ player_name = "Piyush"
    │ question_count = 10
    ▼
Start Your Adventure
    │
    ▼
Validate player name
    │
    ├── empty → show error
    │
    └── valid
          │
          ▼
      show spinner
          │
          ▼
   start_quiz(...)
          │
          ├── generate questions
          ├── create quiz session
          ├── store session state
          └── set current_page = "quiz"
          │
          ▼
       st.rerun()
          │
          ▼
   route_current_page()
          │
          ▼
       play.render()
```

---

# 81. Code Flow Example: Answering a Question

```text
play.render()
      │
      ▼
get_current_question()
      │
      ▼
Display prompt + four options
      │
      ▼
User selects answer
      │
      ▼
submit_answer(selected_answer)
      │
      ▼
Normalize answer
      │
      ▼
Validate option
      │
      ▼
Compare with correct answer
      │
      ▼
Calculate difficulty-weighted points
      │
      ▼
Store answer record
      │
      ▼
Increment current_index
      │
      ▼
Return feedback information
      │
      ▼
UI displays result
```

---

# 82. Code Flow Example: Completing a Quiz

```text
Last answer submitted
        │
        ▼
current_index == total_questions
        │
        ▼
is_finished == True
        │
        ▼
get_results()
        │
        ▼
calculate_weighted_score()
        │
        ▼
Results dictionary
        │
        ├── display results
        │
        ├── save empirical response data
        │
        └── build leaderboard record
```

---

# 83. Code Flow Example: Opening Analysis

```text
User clicks Analysis
        │
        ▼
navigate_to("analysis")
        │
        ▼
current_page = "analysis"
        │
        ▼
analysis_page = "overview"
        │
        ▼
st.rerun()
        │
        ▼
route_current_page()
        │
        ▼
render_analysis()
        │
        ▼
render_analysis_navigation()
        │
        ▼
render_analysis_page()
        │
        ▼
import selected module
        │
        ▼
module.render()
```

---

# 84. Code Flow Example: Switching Analysis Sections

```text
Current analysis page
        │
        ▼
User clicks another section
        │
        ▼
navigate_to_analysis("calibration")
        │
        ├── current_page = "analysis"
        └── analysis_page = "calibration"
        │
        ▼
st.rerun()
        │
        ▼
render_analysis()
        │
        ▼
render_analysis_page()
        │
        ▼
import calibration.py
        │
        ▼
calibration.render()
```

The analysis navigation therefore behaves like a lightweight internal router.

---

# 85. Design Principles

The UI architecture follows several principles.

## 85.1 Separation of concerns

Presentation code is separated from:

- question generation
- scoring
- statistics
- persistence

## 85.2 Single source of truth

Core calculations are implemented once and reused.

## 85.3 Centralized styling

Visual design is controlled by:

```text
styles.py
```

## 85.4 State-driven rendering

The active UI is determined from:

```text
st.session_state
```

## 85.5 Reusable components

Charts, metrics, tables, backgrounds, and layout elements are reusable.

## 85.6 Explicit routing

Pages are registered in navigation maps rather than scattered throughout the application.

## 85.7 Graceful empty states

Missing data is handled explicitly.

## 85.8 Safe HTML rendering

Trusted markup is separated from escaped user-controlled values.

---

# 86. Testing Strategy for the UI

The UI depends heavily on Streamlit, so not every presentation behavior needs to be tested at the same level as pure Python logic.

The most valuable testing boundary is:

```text
Core logic
    │
    ├── question generation
    ├── difficulty
    ├── distractors
    ├── scoring
    └── data cleaning
```

These components can be tested independently.

The UI can then be checked through integration/manual testing.

A useful UI test matrix is:

| Area | Test |
|---|---|
| Startup | Application opens successfully |
| Home | Player name is required |
| Home | Question count options appear |
| Home | Quiz starts correctly |
| Navigation | Home button returns Home |
| Navigation | Leaderboard opens when enabled |
| Navigation | Analysis opens when enabled |
| Quiz | Question is displayed |
| Quiz | Four options are displayed |
| Quiz | Invalid selection is rejected |
| Quiz | Correct feedback is shown |
| Quiz | Incorrect feedback is shown |
| Quiz | Next question is reached |
| Results | Final score is displayed |
| Leaderboard | Records are displayed |
| Leaderboard | Empty state works |
| Analysis | Overview opens |
| Analysis | Sub-navigation works |
| Charts | Empty dataframe is handled |
| Charts | Figures render |
| State | Page state survives reruns |

---

# 87. Debugging Strategy

When the UI behaves unexpectedly, debugging should proceed from the outside inward.

### Step 1 — Check page state

Inspect:

```python
st.session_state.current_page
```

and, for Analysis:

```python
st.session_state.analysis_page
```

### Step 2 — Check routing

Verify:

```python
route_current_page()
```

selects the expected page.

### Step 3 — Check page rendering

Verify the page's:

```python
render()
```

or equivalent function executes.

### Step 4 — Check core state

For the quiz:

```text
QuizSession.current_index
QuizSession.total_questions
QuizSession.answers
```

### Step 5 — Check data

For Analysis:

```text
dataframe shape
required columns
missing values
```

### Step 6 — Check component rendering

For charts:

```text
dataframe
figure
axis names
category columns
```

This layered approach prevents UI symptoms from being incorrectly diagnosed as statistical or scoring problems.

---

# 88. Common UI Failure Modes

## Wrong page after clicking a button

Check:

```text
current_page
```

and confirm `st.rerun()` is called after navigation.

---

## Analysis always returns to Overview

Check:

```text
analysis_page
```

and the `navigate_to_analysis()` call.

---

## Analysis page fails to load

Check that the configured module:

```python
module_path
```

exists and contains:

```python
render()
```

---

## Leaderboard is empty

Check:

```text
leaderboard.csv
```

and the leaderboard persistence layer.

Do not change the UI to fabricate data.

---

## Chart shows no data

The chart components intentionally display:

```text
No chart data is available.
```

Check the dataframe supplied by the analysis layer.

---

## Quiz state resets

Check:

```text
st.session_state
```

and the initialization logic in `play.py`.

The QuizSession must remain associated with the active Streamlit session.

---

# 89. Security and Input Handling

The application accepts player names as user input.

The Home page restricts the name length:

```python
max_chars=80
```

Leaderboard HTML additionally escapes player names before inserting them into HTML.

Question options are validated by the QuizSession against the generated options rather than being trusted blindly.

This creates multiple layers of input validation:

```text
User input
    │
    ▼
UI validation
    │
    ▼
Quiz engine validation
    │
    ▼
Core logic
```

---

# 90. Why `layout.py` and `styles.py` Are Separate

These two files have related but different responsibilities.

### `layout.py`

Defines:

```text
What components exist and where they appear.
```

Examples:

```text
header
page header
back button
page configuration
```

### `styles.py`

Defines:

```text
How those components look.
```

Examples:

```text
colors
spacing
borders
glass effects
button styling
typography
cards
tables
```

Therefore:

```text
layout.py = structure
styles.py = appearance
```

This is a clean separation between layout and presentation styling.

---

# 91. Why `navigation.py` Is Separate

Navigation is not simply another page.

It is a cross-cutting concern used by:

- Home
- Quiz
- Results
- Leaderboard
- Analysis

Putting routing into one module avoids duplicated logic.

The pages only need to request navigation changes.

The router decides what gets rendered next.

---

# 92. Why Charts Are Separate From Analysis Pages

An analysis page should answer:

> What should the user see?

The chart component answers:

> How should that visualization be rendered?

For example, a similarity-analysis page may request:

```python
display_box_plot(...)
```

without knowing the details of:

- Plotly layout
- hover formatting
- fonts
- colors
- margins
- axis formatting

This makes analysis pages shorter and easier to maintain.

---

# 93. UI as a Presentation Layer

The complete architecture can be summarized as:

```text
              DATA / CORE LAYER
                     │
                     ▼
        ┌────────────────────────┐
        │ Question generation    │
        │ Quiz engine            │
        │ Scoring                │
        │ Statistics             │
        │ Persistence            │
        └────────────┬───────────┘
                     │
                     ▼
              UI DATA CONTRACT
                     │
                     ▼
        ┌────────────────────────┐
        │ Navigation             │
        │ Pages                  │
        │ Components             │
        │ Charts                 │
        │ Layout                 │
        └────────────┬───────────┘
                     │
                     ▼
               STREAMLIT UI
                     │
                     ▼
                   USER
```

The UI is therefore not the source of truth for the underlying data.

It is the presentation and interaction layer.

---

# 94. End-to-End User Journey

A typical complete user journey is:

```text
Application starts
       │
       ▼
Global theme/background loaded
       │
       ▼
Home page
       │
       ▼
Player enters name
       │
       ▼
Player chooses question count
       │
       ▼
Start Your Adventure
       │
       ▼
Questions generated
       │
       ▼
QuizSession created
       │
       ▼
Quiz page
       │
       ├── Question
       │
       ├── Answer
       │
       ├── Feedback
       │
       └── Next question
       │
       ▼
Quiz completed
       │
       ▼
Final results
       │
       ├── accuracy
       ├── weighted score
       └── answer details
       │
       ▼
Leaderboard persistence
       │
       ▼
Leaderboard page
       │
       ▼
Optional Analysis
       │
       ├── algorithmic validation
       ├── calibration
       ├── human performance
       └── item-level analysis
```

---

# 95. Final Architecture Summary

The Around the Globe Quiz UI is built as a modular Streamlit presentation layer.

The most important architectural relationships are:

```text
app.py
  │
  ├── layout.py
  │     ├── configure_page()
  │     ├── display_header()
  │     └── display_page_header()
  │
  ├── navigation.py
  │     ├── navigate_to()
  │     ├── navigate_to_analysis()
  │     ├── render_main_navigation()
  │     ├── render_analysis_navigation()
  │     ├── render_analysis_page()
  │     └── route_current_page()
  │
  ├── pages/
  │     ├── home.py
  │     ├── play.py
  │     ├── leaderboard.py
  │     └── analysis/
  │
  └── components/
        ├── background.py
        ├── background_video.py
        ├── charts.py
        ├── metrics.py
        └── tables.py
```

The core interaction model is:

```text
                 STREAMLIT
                    │
                    ▼
              Session State
                    │
                    ▼
                Navigation
                    │
          ┌─────────┼─────────┐
          ▼         ▼         ▼
        Home       Quiz    Analysis
          │         │         │
          │         ▼         ▼
          │    QuizSession  analysis.py
          │         │         │
          │         ▼         ▼
          │      Scoring    Charts
          │         │
          ▼         ▼
       Start      Results
                    │
                    ▼
                Leaderboard
```

The UI architecture therefore achieves three goals simultaneously:

1. **Interactive quiz experience**  
   Streamlit handles user interaction, page transitions, question presentation, answer submission, feedback, and results.

2. **Consistent product design**  
   `layout.py`, `styles.py`, and reusable components provide one visual language across the entire application.

3. **Separation from analytical and business logic**  
   Question generation, quiz state, scoring, statistical analysis, empirical logging, and leaderboard persistence remain in their respective core modules.

The result is a UI that is modular, state-driven, reusable, and maintainable while remaining tightly integrated with the underlying Around the Globe Quiz system.