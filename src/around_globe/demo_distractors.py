
import numpy as np
import pandas as pd

from around_globe.distractors import (
    calculate_country_similarity,
    country_similarity_breakdown,
    select_distractors,
)


# --------------------------------------------------
# 1. Load the master dataset
# --------------------------------------------------

DATA_PATH = "data/processed/countries_master.csv"

df = pd.read_csv(DATA_PATH)

print(f"Dataset loaded successfully: {len(df)} countries")


# --------------------------------------------------
# 2. Find the reference country
# --------------------------------------------------

REFERENCE_COUNTRY = "France"

reference_matches = df.loc[
    df["country_name"].str.strip().str.casefold()
    == REFERENCE_COUNTRY.casefold()
]

if reference_matches.empty:
    raise ValueError(
        f"{REFERENCE_COUNTRY} was not found in the dataset."
    )

france = reference_matches.iloc[0]


# --------------------------------------------------
# 3. Calculate similarity with every other country
# --------------------------------------------------

scores_dict = {}

for _, country in df.iterrows():

    if country["country_name"] == REFERENCE_COUNTRY:
        continue

    score = calculate_country_similarity(
        france,
        country,
    )

    scores_dict[country["country_name"]] = score


scores = pd.Series(
    scores_dict,
    name="similarity",
)

scores = scores.sort_values(ascending=False)


# --------------------------------------------------
# 4. Display similarity scores
# --------------------------------------------------

print("\nSIMILARITY SCORES BY COUNTRY (Descending)")
print("-" * 55)

print(scores.to_string())


# --------------------------------------------------
# 5. Inspect the similarity distribution
# --------------------------------------------------

print("\nSIMILARITY DISTRIBUTION")
print("-" * 55)

print(
    scores.describe(
        percentiles=[
            0.10,
            0.25,
            0.50,
            0.75,
            0.90,
            0.95,
        ]
    )
)


# --------------------------------------------------
# 6. Compare selected countries with France
# --------------------------------------------------

comparison_countries = [
    "Germany",
    "Japan",
    "Belgium",
    "Brazil",
]

print("\nCOUNTRY SIMILARITY TO FRANCE")
print("-" * 55)

for name in comparison_countries:

    matches = df.loc[
        df["country_name"] == name
    ]

    if matches.empty:
        print(f"{name:20} Not found")
        continue

    country = matches.iloc[0]

    score = calculate_country_similarity(
        france,
        country,
    )

    print(f"{name:20} {score:.3f}")


# --------------------------------------------------
# 7. Inspect feature-level similarity
# --------------------------------------------------

germany_matches = df.loc[
    df["country_name"] == "Germany"
]

if not germany_matches.empty:

    germany = germany_matches.iloc[0]

    breakdown = country_similarity_breakdown(
        france,
        germany,
    )

    print("\nFRANCE VS GERMANY: FEATURE BREAKDOWN")
    print("-" * 55)

    for feature, score in breakdown.items():
        print(f"{feature:22} {score}")


# --------------------------------------------------
# 8. Generate distractors for each difficulty
# --------------------------------------------------

print("\nDIFFICULTY-BASED DISTRACTORS")
print("-" * 55)

# Use a separate random generator for each difficulty.
# This makes each result reproducible while avoiding
# resetting the random generator to the same state.

rng = np.random.default_rng(42)

results = {}

for difficulty in ["easy", "medium", "hard"]:

    result = select_distractors(
        df=df,
        correct_country=france,
        difficulty=difficulty,
        n_distractors=3,
        rng=rng,
        calibrate_difficulty=True,
    )

    results[difficulty] = result

    print(f"\n{difficulty.upper()} DIFFICULTY")
    print("-" * 55)

    print(
        f"Fixed target similarity:      "
        f"{result['fixed_target']:.3f}"
    )

    print(
        f"Calibrated target similarity: "
        f"{result['target_similarity']:.3f}"
    )

    print(
        f"Candidate countries:          "
        f"{result['candidate_count']}"
    )

    print(
        f"Selected distractors:         "
        f"{len(result['distractors'])}"
    )

    print("\nSelected options:")

    for index, name in enumerate(
        result["distractors"],
        start=1,
    ):

        score = result["similarity_scores"][name]

        probability = result[
            "selection_probabilities"
        ][name]

        print(
            f"{index}. {name:22} "
            f"Similarity: {score:.3f} | "
            f"Probability: {probability:.4f}"
        )


# --------------------------------------------------
# 9. Compare calibrated targets across difficulties
# --------------------------------------------------

print("\nDIFFICULTY CALIBRATION SUMMARY")
print("-" * 55)

for difficulty, result in results.items():

    print(
        f"{difficulty.capitalize():10} "
        f"Fixed target: {result['fixed_target']:.3f} | "
        f"Calibrated target: {result['target_similarity']:.3f}"
    )


# --------------------------------------------------
# 10. Inspect selected distractor similarity averages
# --------------------------------------------------

print("\nSELECTED DISTRACTOR SIMILARITY SUMMARY")
print("-" * 55)

for difficulty, result in results.items():

    selected_scores = list(
        result["similarity_scores"].values()
    )

    if selected_scores:

        print(
            f"{difficulty.capitalize():10} "
            f"Mean: {np.mean(selected_scores):.3f} | "
            f"Min: {np.min(selected_scores):.3f} | "
            f"Max: {np.max(selected_scores):.3f}"
        )
