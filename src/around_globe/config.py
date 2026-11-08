
"""
Configuration for the Around the Globe Quiz data pipeline.

This module contains data source URLs, project paths,
and World Bank indicator definitions.
"""

from pathlib import Path


# ---------------------------------------------------------------------
# Project paths
# ---------------------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = PROJECT_ROOT / "data"

RAW_DATA_DIR = DATA_DIR / "raw"

PROCESSED_DATA_DIR = DATA_DIR / "processed"

REPORTS_DIR = PROJECT_ROOT / "reports"

# ---------------------------------------------------------------------
# External data sources
# ---------------------------------------------------------------------

COUNTRIES_DATA_URL = (
    "https://raw.githubusercontent.com/"
    "mledoze/countries/master/countries.json"
)

WORLD_BANK_API_URL = "https://api.worldbank.org/v2"

FLAG_CDN_URL = "https://flagcdn.com/w320"

# ---------------------------------------------------------------------
# World Bank indicators
# ---------------------------------------------------------------------

WORLD_BANK_INDICATORS = {
    "population": "SP.POP.TOTL",
    "gdp_usd": "NY.GDP.MKTP.CD",
    "gdp_per_capita_usd": "NY.GDP.PCAP.CD",
    "life_expectancy": "SP.DYN.LE00.IN",
}


# ---------------------------------------------------------------------
# API configuration
# ---------------------------------------------------------------------

REQUEST_TIMEOUT = 30

WORLD_BANK_PER_PAGE = 20000

USER_AGENT = "AroundTheGlobeQuiz/1.0"


# ---------------------------------------------------------------------
# Dataset configuration
# ---------------------------------------------------------------------

MASTER_DATASET_FILENAME = "countries_master.csv"

RAW_COUNTRIES_FILENAME = "countries.json"

RAW_WORLD_BANK_FILENAME = "world_bank_data.csv"

# ============================================================
# Reporting Config
# ============================================================

TEXT_REPORT_PATH = REPORTS_DIR / "question_generation_analysis.txt"
CSV_REPORT_PATH = REPORTS_DIR / "question_generation_summary.csv"
HTML_REPORT_PATH = REPORTS_DIR / "question_generation_report.html"

# ============================================================
# Streamlit UI Configuration
# ============================================================

# Master switch for the developer/admin debugging panel.
#
# False:
#     Debug information is hidden from players.
#
# True:
#     A debug panel is available during the quiz.
ENABLE_DEBUG_PANEL = True


# Master switch for the analysis page/button.
#
# Keep this True so the analysis entry point is visible.
# The actual dashboard can be expanded later.
ENABLE_ANALYSIS = True

# Enable leaderboard functionality.
ENABLE_LEADERBOARD = True

# Leaderboard configuration.
LEADERBOARD_DIR = DATA_DIR / "leaderboard"

LEADERBOARD_FILENAME = "leaderboard.csv"

LEADERBOARD_PATH = (
    LEADERBOARD_DIR / LEADERBOARD_FILENAME
)

# ============================================================
# Empirical player-response data
# ============================================================

EMPIRICAL_DATA_DIR = (
    PROJECT_ROOT
    / "data"
    / "empirical"
)

EMPIRICAL_RESPONSES_PATH = (
    EMPIRICAL_DATA_DIR
    / "quiz_responses.csv"
)