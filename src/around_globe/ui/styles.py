"""
Global Streamlit styling for Around the Globe Quiz.
"""

from __future__ import annotations

import streamlit as st


def apply_styles() -> None:
    """
    Apply global CSS styles used by the application.
    """

    st.markdown(
        """
        <style>

        .main {
            max-width: 1100px;
            margin: auto;
        }

        .quiz-title {
            text-align: center;
            font-size: 2.5rem;
            font-weight: 700;
            margin-bottom: 0.2rem;
        }

        .quiz-subtitle {
            text-align: center;
            color: #666666;
            font-size: 1.05rem;
            margin-bottom: 2rem;
        }

        .question-card {
            padding: 1.5rem;
            border-radius: 16px;
            border: 1px solid #e6e6e6;
            background-color: #ffffff;
            margin-bottom: 1.2rem;
        }

        .feedback-card {
            padding: 1.5rem;
            border-radius: 16px;
            border: 1px solid #e6e6e6;
            background-color: #ffffff;
            margin-top: 1rem;
            margin-bottom: 1.2rem;
        }

        .result-card {
            padding: 1.5rem;
            border-radius: 16px;
            border: 1px solid #e6e6e6;
            background-color: #ffffff;
            margin-top: 1rem;
            text-align: center;
        }

        .leaderboard-card {
            padding: 1rem;
            border-radius: 16px;
            border: 1px solid #e6e6e6;
            background-color: #ffffff;
            margin-top: 1rem;
            margin-bottom: 1rem;
        }

        .rank-highlight {
            text-align: center;
            padding: 1rem;
            border-radius: 14px;
            border: 1px solid #e6e6e6;
            margin-bottom: 1rem;
        }

        .analysis-card {
            padding: 1.25rem;
            border-radius: 16px;
            border: 1px solid #e6e6e6;
            background-color: #ffffff;
            margin-bottom: 1rem;
        }

        .analysis-section {
            margin-top: 1.5rem;
            margin-bottom: 1rem;
        }

        </style>
        """,
        unsafe_allow_html=True,
    )