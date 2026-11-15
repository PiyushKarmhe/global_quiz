"""
Full-screen Earth video background for Around the Globe Quiz.
"""

from __future__ import annotations

import base64
from pathlib import Path

import streamlit as st

BACKGROUND_IMAGE = (
    Path(__file__).resolve().parent.parent
    / "assets"
    / "image1.jpeg"  # <-- Update to your exact image filename
)

@st.cache_data(show_spinner=False)
def load_image_base64(image_path: str) -> str:
    """Load an image file and encode it as Base64."""
    path = Path(image_path)
    if not path.exists():
        raise FileNotFoundError(f"Background image not found: {path}")
    return base64.b64encode(path.read_bytes()).decode("utf-8")


def render_background_video() -> None:
    """
    Render the Earth video as a fixed full-screen background.
    """
    image_base64 = load_image_base64(str(BACKGROUND_IMAGE))

    html = f"""
    <style>

        /* Full-screen Earth background */
        #earth-background {{
            position: fixed;

            inset: 0;

            width: 100vw !important;
            height: 100vh !important;

            object-fit: cover;
            object-position: center center;

            z-index: 0;
            pointer-events: none;

            border: none;
            margin: 0;
        }}

        #earth-background-image {{
            position: fixed;
            inset: 0;
            width: 100vw !important;
            height: 100vh !important;
            object-fit: cover;
            object-position: center center;
            z-index: 0;
            pointer-events: none;
            border: none;
            margin: 0;
        }}

    </style>

    <img
        id="earth-background"
        src="data:image/jpeg;base64,{image_base64}"
        alt="Earth background"
    />
    """

    st.html(html)