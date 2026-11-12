"""
Around the Globe Quiz — Streamlit application.

The application entry point is intentionally kept thin.
Navigation, page rendering, quiz interaction, and analysis
are delegated to the UI modules.
"""

from around_globe.ui.layout import (
    configure_page,
    display_header,
)
from around_globe.ui.navigation import (
    route_current_page,
)
from around_globe.ui.pages.play import (
    initialize_session,
)


def main() -> None:
    """Run the Streamlit application."""

    configure_page()
    initialize_session()
    display_header()
    route_current_page()


if __name__ == "__main__":
    main()