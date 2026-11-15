"""
Global design system for Around the Globe Quiz.

One stylesheet for every page. Tokens live in :root; components
(buttons, inputs, cards, quiz options, score ring, metrics, tabs,
tables, alerts) are styled globally so Home, Quiz, Results and
Analysis all look like the same product.

The Earth video background is rendered separately in
components/background.py and is not touched here.
"""

from __future__ import annotations

import streamlit as st

_CSS = r"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

/* ==========================================================
   1. TOKENS
========================================================== */
:root {
    --font: 'Inter', system-ui, -apple-system, 'Segoe UI', sans-serif;

    --bg-0: #071426;               /* page */
    --bg-1: #0D2038;               /* panels */
    --bg-2: #142C48;               /* cards */
    --panel: rgba(10, 28, 50, 0.88);
    --card: rgba(20, 44, 72, 0.78);
    --input: rgba(7, 20, 38, 0.72);

    --border: rgba(140, 170, 205, 0.22);
    --border-strong: rgba(140, 170, 205, 0.42);

    --text: #F5F7FA;
    --text-2: #C3CFDD;
    --text-3: #9DAEC3;

    --accent: #19A7E0;
    --accent-hover: #2DB8F0;
    --accent-soft: rgba(25, 167, 224, 0.14);
    --sky: #7FB8D9;

    --success: #3FB985;
    --success-soft: rgba(63, 185, 133, 0.14);
    --warning: #D6A445;
    --warning-soft: rgba(214, 164, 69, 0.14);
    --error: #E5707A;
    --error-soft: rgba(229, 112, 122, 0.14);

    /* Radii: one scale, used by role */
    --r-sm: 8px;                   /* chips, small controls */
    --r-md: 12px;                  /* inputs, buttons, options */
    --r-lg: 16px;                  /* cards */
    --r-xl: 20px;                  /* main panel */

    --shadow-card: 0 6px 20px rgba(0, 0, 0, 0.18);
    --shadow-panel: 0 24px 64px rgba(0, 0, 0, 0.38);
    --ease: cubic-bezier(.2, .7, .2, 1);
}

/* ==========================================================
   2. GLOBAL
========================================================== */
html, body,
[data-testid="stApp"],
[data-testid="stAppViewContainer"],
[data-testid="stMain"] {
    background: transparent !important;
    font-family: var(--font);
    color: var(--text);
}
[data-testid="stHeader"] { background: transparent !important; }
[data-testid="stMainBlockContainer"] {
    max-width: 1040px !important;
    padding-top: 2rem !important;
    padding-bottom: 3rem !important;
}
h1, h2, h3, h4, h5, h6 {
    color: var(--text) !important;
    font-family: var(--font) !important;
    font-weight: 650 !important;
    letter-spacing: -0.02em;
}
p, li, label, span { font-family: var(--font); }
p, li { color: var(--text-2); }
a { color: var(--accent); }

/* ==========================================================
   3. MAIN PANEL (home + any page that wraps content in a
      st.container(key="...-glass"))
========================================================== */
.st-key-home-glass,
.st-key-quiz-glass, .st-key-feedback-glass, .st-key-results-glass,
.st-key-leaderboard-glass, .st-key-analysis-glass {
    padding: 2.6rem 2.8rem 2.4rem;
    background: var(--panel) !important;
    border: 1px solid var(--border) !important;
    border-radius: var(--r-xl) !important;
    backdrop-filter: blur(20px) saturate(140%);
    -webkit-backdrop-filter: blur(20px) saturate(140%);
    box-shadow: var(--shadow-panel), inset 0 1px 0 rgba(255,255,255,0.06);
}

/* ==========================================================
   4. TYPE SCALE
========================================================== */
.brand {
    display: flex; align-items: center; justify-content: center;
    gap: .6rem; margin-bottom: .25rem;
    font-weight: 650; font-size: 1.05rem; color: var(--text);
    letter-spacing: -0.01em;
}
.brand svg { width: 22px; height: 22px; color: var(--accent); }

.page-title, .quiz-title {
    text-align: center; color: var(--text);
    font-size: clamp(1.7rem, 3.4vw, 2.2rem);
    font-weight: 700; letter-spacing: -0.03em; line-height: 1.15;
    margin: 0 0 .35rem;
}
.page-subtitle, .quiz-subtitle {
    text-align: center; color: var(--text-2);
    font-size: 1rem; line-height: 1.6;
    max-width: 560px; margin: 0 auto 1.8rem;
}
.section-title, .explore-heading {
    color: var(--text); font-size: 1.05rem; font-weight: 600;
    margin: 1.6rem 0 .8rem;
}

.home-welcome {
    text-align: center; color: var(--text);
    font-size: clamp(2rem, 5vw, 3.2rem);
    font-weight: 700; line-height: 1.1; letter-spacing: -0.04em;
    margin: .4rem 0 .9rem;
}
.home-description {
    max-width: 560px; margin: 0 auto 2.2rem;
    text-align: center; color: var(--text-2);
    font-size: 1rem; line-height: 1.7;
}

/* ==========================================================
   5. FORM CONTROLS  (translucent glass fields)
========================================================== */
[data-testid="stWidgetLabel"] p, label {
    color: var(--text) !important;
    font-size: .9rem !important; font-weight: 550 !important;
    letter-spacing: .01em;
}

/* --- shared glass surface ------------------------------------ */
[data-testid="stTextInput"] [data-baseweb="input"],
[data-testid="stNumberInput"] [data-baseweb="input"],
[data-testid="stSelectbox"] [data-baseweb="select"] > div {
    min-height: 56px !important;
    background: linear-gradient(180deg,
        rgba(255,255,255,.12) 0%, rgba(255,255,255,.05) 100%) !important;
    border: 1px solid rgba(255,255,255,.22) !important;
    border-radius: 14px !important;
    backdrop-filter: blur(14px) saturate(140%);
    -webkit-backdrop-filter: blur(14px) saturate(140%);
    box-shadow:
        inset 0 1px 0 rgba(255,255,255,.14),
        inset 0 -1px 0 rgba(0,0,0,.18),
        0 8px 22px rgba(0,0,0,.16) !important;
    transition: background .25s ease, border-color .25s ease,
                box-shadow .25s ease, transform .25s var(--ease) !important;
}
/* every inner BaseWeb layer must be see-through or the glass is hidden */
[data-testid="stTextInput"] [data-baseweb="base-input"],
[data-testid="stNumberInput"] [data-baseweb="base-input"],
[data-testid="stTextInput"] [data-baseweb="input"] > div,
[data-testid="stSelectbox"] [data-baseweb="select"] > div > div {
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
}

/* hover */
[data-testid="stTextInput"] [data-baseweb="input"]:hover,
[data-testid="stNumberInput"] [data-baseweb="input"]:hover,
[data-testid="stSelectbox"] [data-baseweb="select"] > div:hover {
    background: linear-gradient(180deg,
        rgba(255,255,255,.17) 0%, rgba(255,255,255,.08) 100%) !important;
    border-color: rgba(131,228,255,.55) !important;
    transform: translateY(-1px);
}
/* focus */
[data-testid="stTextInput"] [data-baseweb="input"]:focus-within,
[data-testid="stNumberInput"] [data-baseweb="input"]:focus-within,
[data-testid="stSelectbox"] [data-baseweb="select"] > div:focus-within {
    border-color: var(--accent) !important;
    background: linear-gradient(180deg,
        rgba(255,255,255,.18) 0%, rgba(255,255,255,.09) 100%) !important;
    box-shadow:
        inset 0 1px 0 rgba(255,255,255,.18),
        0 0 0 3px rgba(25,167,224,.22),
        0 10px 28px rgba(25,167,224,.18) !important;
}

/* --- text input ---------------------------------------------- */
[data-testid="stTextInput"] input,
[data-testid="stNumberInput"] input {
    height: 54px !important; padding: 0 18px !important;
    background: transparent !important;
    color: #fff !important; -webkit-text-fill-color: #fff;
    font-family: var(--font) !important;
    font-size: 1.05rem !important; font-weight: 550 !important;
    letter-spacing: .005em;
    caret-color: var(--accent-hover);
    border: none !important; outline: none !important; box-shadow: none !important;
}
[data-testid="stTextInput"] input::placeholder {
    color: rgba(255,255,255,.52) !important;
    -webkit-text-fill-color: rgba(255,255,255,.52);
    font-weight: 400 !important; opacity: 1;
}
/* browser autofill paints a solid colour; keep it translucent */
[data-testid="stTextInput"] input:-webkit-autofill {
    -webkit-text-fill-color: #fff !important;
    transition: background-color 99999s ease-out 0s;
    box-shadow: 0 0 0 1000px transparent inset !important;
}

/* --- selectbox ----------------------------------------------- */
[data-testid="stSelectbox"] [data-baseweb="select"] > div { padding-left: 8px !important; cursor: pointer; }
[data-testid="stSelectbox"] [data-baseweb="select"] span,
[data-testid="stSelectbox"] [data-baseweb="select"] div {
    color: #fff !important;
    font-size: 1.05rem; font-weight: 550;
}
[data-testid="stSelectbox"] [data-baseweb="select"] svg {
    fill: rgba(255,255,255,.85) !important;
    transition: transform .25s var(--ease);
}
[data-testid="stSelectbox"] [data-baseweb="select"]:has([aria-expanded="true"]) svg {
    transform: rotate(180deg);
}

/* --- open dropdown (portal, so global) ------------------------ */
[data-baseweb="popover"] {
    background: rgba(9, 27, 49, .72) !important;
    border: 1px solid rgba(255,255,255,.20) !important;
    border-radius: 14px !important;
    backdrop-filter: blur(22px) saturate(160%);
    -webkit-backdrop-filter: blur(22px) saturate(160%);
    box-shadow: 0 20px 48px rgba(0,0,0,.45), inset 0 1px 0 rgba(255,255,255,.10) !important;
    overflow: hidden;
}
[data-baseweb="popover"] > div,
[data-baseweb="menu"], [role="listbox"], [data-baseweb="popover"] ul {
    background: transparent !important;
}
[role="listbox"] { padding: 6px !important; }
[role="option"] {
    position: relative;
    min-height: 42px !important; padding: 10px 14px !important;
    color: rgba(255,255,255,.92) !important; background: transparent !important;
    border-radius: 10px !important;
    font-size: .98rem !important; font-weight: 500 !important;
    transition: background .15s ease, padding-left .2s var(--ease) !important;
}
[role="option"]:hover, [role="option"][data-highlighted="true"] {
    background: rgba(25,167,224,.22) !important;
    padding-left: 18px !important;
}
[role="option"][aria-selected="true"] {
    background: rgba(25,167,224,.30) !important; color: #fff !important;
    font-weight: 650 !important;
}
[role="option"][aria-selected="true"]::after {
    content: "\2713"; position: absolute; right: 14px; top: 50%;
    transform: translateY(-50%); color: #83E4FF;
    font-weight: 700;
}

/* ---------- Radio -> 2 x 2 answer cards ---------------------- */
[data-testid="stRadio"] [role="radiogroup"] {
    display: grid !important;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: .9rem; counter-reset: opt;
}
[data-testid="stRadio"] label[data-baseweb="radio"] {
    position: relative; counter-increment: opt;
    display: flex !important; align-items: center; gap: .95rem;
    min-height: 84px; margin: 0 !important;
    padding: 1rem 3rem 1rem 1.15rem !important;
    cursor: pointer; overflow: hidden;
    background-image: linear-gradient(110deg,
        rgba(255,255,255,.07) 0%, rgba(255,255,255,.07) 40%,
        rgba(255,255,255,.20) 50%,
        rgba(255,255,255,.07) 60%, rgba(255,255,255,.07) 100%);
    background-size: 260% 100%; background-position: 100% 0;
    background-color: rgba(255,255,255,.04);
    border: 1px solid rgba(255,255,255,.22);
    border-radius: 16px;
    backdrop-filter: blur(12px); -webkit-backdrop-filter: blur(12px);
    box-shadow: inset 0 1px 0 rgba(255,255,255,.12), 0 8px 20px rgba(0,0,0,.16);
    transition: transform .3s var(--ease), border-color .25s,
                box-shadow .3s var(--ease), background-position .8s ease;
}
/* hide Streamlit's radio dot; the card itself is the control */
[data-testid="stRadio"] label[data-baseweb="radio"] > div:first-child { display: none !important; }
/* A / B / C / D badge */
[data-testid="stRadio"] label[data-baseweb="radio"]::before {
    content: counter(opt, upper-alpha);
    flex: none; width: 36px; height: 36px; display: grid; place-items: center;
    font-size: .9rem; font-weight: 700; color: var(--text-2);
    background: rgba(255,255,255,.07);
    border: 1px solid rgba(255,255,255,.28); border-radius: 11px;
    transition: transform .35s var(--ease), background .25s, color .25s, border-color .25s;
}
[data-testid="stRadio"] label[data-baseweb="radio"] [data-testid="stMarkdownContainer"] p {
    margin: 0; color: #fff !important;
    font-size: 1.05rem; font-weight: 550; line-height: 1.35;
}
[data-testid="stRadio"] label[data-baseweb="radio"]:hover {
    transform: translateY(-5px);
    background-position: 0 0;
    border-color: rgba(131,228,255,.65);
    box-shadow: inset 0 1px 0 rgba(255,255,255,.16),
                0 16px 34px rgba(0,0,0,.30), 0 0 26px rgba(25,167,224,.18);
}
[data-testid="stRadio"] label[data-baseweb="radio"]:hover::before {
    transform: scale(1.1) rotate(-6deg);
    background: var(--accent); border-color: var(--accent); color: #04121f;
}
[data-testid="stRadio"] label[data-baseweb="radio"]:has(input:checked) {
    border-color: var(--accent);
    background-color: rgba(25,167,224,.20);
    box-shadow: 0 0 0 3px rgba(25,167,224,.22), 0 14px 32px rgba(25,167,224,.20);
}
[data-testid="stRadio"] label[data-baseweb="radio"]:has(input:checked)::before {
    background: var(--accent); border-color: var(--accent); color: #04121f;
}
[data-testid="stRadio"] label[data-baseweb="radio"]:has(input:checked)::after {
    content: "\2713"; position: absolute; right: 1.1rem; top: 50%;
    transform: translateY(-50%);
    width: 24px; height: 24px; display: grid; place-items: center;
    font-size: .85rem; font-weight: 800; color: #04121f;
    background: #83E4FF; border-radius: 50%;
}

/* ==========================================================
   6. BUTTONS  -  one hover language for every button
      lift + light sheen + shimmering label + sliding arrow
========================================================== */
@keyframes cta-sheen  { 0% { transform: translateX(-130%) skewX(-18deg); }
                        55%, 100% { transform: translateX(260%) skewX(-18deg); } }
@keyframes btn-sheen  { from { transform: translateX(-130%) skewX(-18deg); }
                        to   { transform: translateX(380%)  skewX(-18deg); } }
@keyframes cta-label  { from { background-position: 220% center; }
                        to   { background-position: -120% center; } }
@keyframes cta-breathe {
    0%, 100% { box-shadow: 0 10px 26px rgba(8,115,173,.38), inset 0 1px 0 rgba(255,255,255,.35); }
    50%      { box-shadow: 0 14px 34px rgba(25,167,224,.50), inset 0 1px 0 rgba(255,255,255,.45); }
}

[data-testid="stButton"] button,
[data-testid="stDownloadButton"] button {
    position: relative; overflow: hidden;
    min-height: 50px; padding: 0 1.3rem;
    border-radius: 14px !important;
    border: 1px solid rgba(255,255,255,.24) !important;
    background: rgba(255,255,255,.08) !important;
    backdrop-filter: blur(12px); -webkit-backdrop-filter: blur(12px);
    box-shadow: inset 0 1px 0 rgba(255,255,255,.10), 0 6px 16px rgba(0,0,0,.14);
    color: var(--text) !important;
    font-family: var(--font) !important; font-weight: 600 !important;
    font-size: .98rem !important;
    transition: background .25s, border-color .25s, box-shadow .3s var(--ease),
                transform .3s var(--ease), filter .25s !important;
}
/* sheen: a light band that crosses the button */
[data-testid="stButton"] button::before,
[data-testid="stDownloadButton"] button::before {
    content: ""; position: absolute; top: 0; left: 0;
    width: 34%; height: 100%; pointer-events: none; opacity: 0;
    background: linear-gradient(90deg, transparent, rgba(255,255,255,.30), transparent);
}
[data-testid="stButton"] button:hover::before,
[data-testid="stDownloadButton"] button:hover::before {
    opacity: 1; animation: btn-sheen .9s var(--ease) 1;
}
/* label */
[data-testid="stButton"] button p,
[data-testid="stDownloadButton"] button p {
    position: relative; display: inline-flex; align-items: center; gap: 0;
    color: inherit !important; letter-spacing: 0;
    transition: letter-spacing .3s var(--ease), gap .3s var(--ease);
}
/* arrow that slides in on hover */
[data-testid="stButton"] button p::after,
[data-testid="stDownloadButton"] button p::after {
    content: "\2192";
    display: inline-block; width: 0; opacity: 0; overflow: hidden;
    -webkit-text-fill-color: #fff;
    transform: translateX(-8px);
    transition: width .3s var(--ease), opacity .25s, transform .3s var(--ease);
}
/* back-style buttons: no forward arrow (give them key="..back..") */
[class*="st-key-"][class*="back"] button p::after { display: none !important; }

[data-testid="stButton"] button:hover,
[data-testid="stDownloadButton"] button:hover {
    transform: translateY(-3px);
    background: rgba(255,255,255,.15) !important;
    border-color: rgba(131,228,255,.65) !important;
    box-shadow: inset 0 1px 0 rgba(255,255,255,.16),
                0 14px 30px rgba(0,0,0,.28), 0 0 22px rgba(25,167,224,.16);
}
[data-testid="stButton"] button:not([kind="primary"]):hover p,
[data-testid="stDownloadButton"] button:hover p {
    letter-spacing: .04em; gap: .5rem;
    background: linear-gradient(100deg,
        #c4ecff 0%, #c4ecff 38%, #ffffff 50%, #c4ecff 62%, #c4ecff 100%);
    background-size: 240% auto;
    -webkit-background-clip: text; background-clip: text;
    -webkit-text-fill-color: transparent; color: transparent !important;
    animation: cta-label 1.4s linear infinite;
}
[data-testid="stButton"] button:hover p::after,
[data-testid="stDownloadButton"] button:hover p::after {
    width: 1.1em; opacity: 1; transform: translateX(0);
}
[data-testid="stButton"] button:active { transform: translateY(0) scale(.99); }

/* ---------- Primary: same language, always-on shimmer ------- */
[data-testid="stButton"] button[kind="primary"] {
    min-height: 62px;
    background: linear-gradient(120deg, #0873AD 0%, #1196D2 50%, #0873AD 100%) !important;
    background-size: 220% 100% !important;
    border: 1px solid rgba(255,255,255,.38) !important;
    border-radius: 16px !important;
    animation: cta-breathe 3.6s ease-in-out infinite;
    transition: transform .25s var(--ease), background-position .6s ease, filter .25s !important;
}
[data-testid="stButton"] button[kind="primary"]::before {
    opacity: 1; animation: cta-sheen 4.2s ease-in-out infinite;
}
[data-testid="stButton"] button[kind="primary"] p {
    font-size: 1.15rem !important; font-weight: 700 !important; letter-spacing: .02em;
    background: linear-gradient(100deg,
        #c4ecff 0%, #c4ecff 38%, #ffffff 50%, #c4ecff 62%, #c4ecff 100%);
    background-size: 240% auto;
    -webkit-background-clip: text; background-clip: text;
    -webkit-text-fill-color: transparent; color: transparent !important;
    animation: cta-label 3.2s linear infinite;
}
[data-testid="stButton"] button[kind="primary"]:hover {
    transform: translateY(-3px) scale(1.01);
    background-position: 100% center !important;
    filter: brightness(1.1) saturate(1.1);
}
[data-testid="stButton"] button[kind="primary"]:hover p { letter-spacing: .05em; gap: .55rem; animation-duration: 1.3s; }
[data-testid="stButton"] button[kind="primary"]:active {
    transform: translateY(1px) scale(.99); animation: none;
    box-shadow: inset 3px 3px 9px rgba(0,30,70,.35) !important;
}

/* ---------- Disabled: calm and obviously inactive ----------- */
[data-testid="stButton"] button:disabled,
[data-testid="stButton"] button[kind="primary"]:disabled {
    opacity: .42; cursor: not-allowed;
    transform: none !important; filter: none !important;
    animation: none !important; box-shadow: none !important;
}
[data-testid="stButton"] button:disabled::before,
[data-testid="stButton"] button:disabled p,
[data-testid="stButton"] button:disabled p::after { animation: none !important; display: none; }
[data-testid="stButton"] button:disabled p { display: inline-flex; letter-spacing: 0; }

/* ==========================================================
   7. CARDS
========================================================== */
.card, .question-card, .feedback-card, .result-card,
.leaderboard-card, .analysis-card {
    padding: 1.4rem 1.5rem; margin-bottom: 1rem;
    background: var(--card); color: var(--text);
    border: 1px solid var(--border); border-radius: var(--r-lg);
    box-shadow: var(--shadow-card);
}
.rank-highlight {
    text-align: center; padding: 1rem; margin-bottom: 1rem;
    background: var(--accent-soft); border: 1px solid var(--border-strong);
    border-radius: var(--r-lg);
}
.analysis-section { margin: 1.5rem 0 1rem; }

/* ---------- Feature cards (home) ---------------------------- */
.feature-strip {
    display: grid; grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 1rem; margin: 2.2rem 0 1.4rem;
}
.feature-item {
    position: relative; overflow: hidden;
    display: flex; flex-direction: column; align-items: center;
    gap: .85rem; text-align: center;
    padding: 1.5rem 1.1rem 1.4rem;
    background: linear-gradient(180deg, rgba(255,255,255,.10), rgba(255,255,255,.04));
    border: 1px solid rgba(255,255,255,.20);
    border-radius: 18px;
    backdrop-filter: blur(10px);
    -webkit-backdrop-filter: blur(10px);
    box-shadow: inset 0 1px 0 rgba(255,255,255,.10), 0 8px 22px rgba(0,0,0,.16);
    transition: transform .35s var(--ease), border-color .3s,
                box-shadow .35s var(--ease), background .3s;
}
/* soft light that follows the card on hover */
.feature-item::before {
    content: ""; position: absolute; inset: 0; pointer-events: none;
    background: radial-gradient(120% 90% at 50% 0%,
        rgba(25,167,224,.30), transparent 60%);
    opacity: 0; transition: opacity .35s ease;
}
/* underline that draws in */
.feature-item::after {
    content: ""; position: absolute; left: 50%; bottom: 0;
    width: 0; height: 2px; background: var(--accent);
    transform: translateX(-50%);
    transition: width .4s var(--ease);
}
.feature-item:hover {
    transform: translateY(-6px);
    border-color: rgba(131,228,255,.55);
    background: linear-gradient(180deg, rgba(255,255,255,.15), rgba(255,255,255,.06));
    box-shadow: inset 0 1px 0 rgba(255,255,255,.16),
                0 18px 38px rgba(0,0,0,.30), 0 0 28px rgba(25,167,224,.14);
}
.feature-item:hover::before { opacity: 1; }
.feature-item:hover::after  { width: 64%; }

.feature-icon {
    position: relative; z-index: 1;
    width: 58px; height: 58px;
    display: grid; place-items: center;
    font-size: 1.9rem; line-height: 1;
    background: rgba(25,167,224,.16);
    border: 1px solid rgba(131,228,255,.30);
    border-radius: 16px;
    box-shadow: inset 0 1px 0 rgba(255,255,255,.18);
    transition: transform .45s var(--ease), background .3s, box-shadow .3s;
}
.feature-item:hover .feature-icon {
    transform: translateY(-2px) scale(1.14) rotate(-6deg);
    background: rgba(25,167,224,.28);
    box-shadow: 0 0 22px rgba(25,167,224,.40);
}
.feature-item:nth-child(2):hover .feature-icon { transform: translateY(-2px) scale(1.14) rotate(6deg); }
.feature-body { position: relative; z-index: 1; }
.feature-title { color: #fff; font-size: 1rem; font-weight: 650; margin-bottom: .3rem; }
.feature-text  { color: var(--text-2); font-size: .85rem; line-height: 1.55; transition: color .3s; }
.feature-item:hover .feature-text { color: rgba(255,255,255,.9); }

/* ==========================================================
   8. QUIZ COMPONENTS
   Usage (HTML):
   <div class="quiz-meta"><span class="chip">Question 3 of 10</span>
       <span class="chip">Capitals</span><span class="chip">Medium</span></div>
   <div class="progress"><div class="progress-fill" style="width:30%"></div></div>
   <div class="question-text">What is the capital of Australia?</div>
   <div class="option is-correct"><span class="option-key">A</span>
       <span class="option-label">Canberra</span><span class="option-state">Correct</span></div>
========================================================== */
.quiz-meta { display: flex; flex-wrap: wrap; gap: .5rem; margin-bottom: .9rem; }
.chip {
    padding: .25rem .65rem; font-size: .8rem; font-weight: 550;
    color: var(--text-2); background: var(--bg-2);
    border: 1px solid var(--border); border-radius: var(--r-sm);
}
.chip.is-accent { color: var(--accent); background: var(--accent-soft); border-color: transparent; }

.progress {
    height: 6px; margin: .4rem 0 1.6rem;
    background: rgba(140,170,205,.18); border-radius: 999px; overflow: hidden;
}
.progress-fill {
    height: 100%; background: var(--accent); border-radius: 999px;
    transition: width .5s var(--ease);
}
.question-text {
    color: var(--text); font-size: clamp(1.25rem, 2.6vw, 1.7rem);
    font-weight: 650; line-height: 1.35; letter-spacing: -0.02em;
    margin: 0 0 1.4rem;
}

.option {
    display: flex; align-items: center; gap: .9rem;
    min-height: 56px; padding: .8rem 1rem; margin-bottom: .6rem;
    background: var(--card); color: var(--text);
    border: 1px solid var(--border); border-radius: var(--r-md);
    transition: border-color .2s, background .2s;
}
.option:hover { border-color: var(--border-strong); background: var(--bg-2); }
.option-key {
    flex: none; width: 28px; height: 28px; display: grid; place-items: center;
    font-size: .8rem; font-weight: 650; color: var(--text-2);
    border: 1px solid var(--border-strong); border-radius: var(--r-sm);
}
.option-label { flex: 1; font-size: 1rem; font-weight: 500; }
.option-state { font-size: .8rem; font-weight: 600; }

/* States use border style + text label + colour, never colour alone */
.option.is-selected { border-color: var(--accent); background: var(--accent-soft); }
.option.is-selected .option-key { background: var(--accent); border-color: var(--accent); color: #04121f; }
.option.is-correct { border: 1px solid var(--success); background: var(--success-soft); }
.option.is-correct .option-key { background: var(--success); border-color: var(--success); color: #04121f; }
.option.is-correct .option-state { color: var(--success); }
.option.is-incorrect { border: 1px dashed var(--error); background: var(--error-soft); }
.option.is-incorrect .option-key { background: var(--error); border-color: var(--error); color: #04121f; }
.option.is-incorrect .option-state { color: var(--error); }

.explanation {
    margin: 1rem 0; padding: .9rem 1.1rem;
    color: var(--text-2); font-size: .95rem; line-height: 1.6;
    background: var(--bg-1); border-left: 3px solid var(--accent);
    border-radius: 0 var(--r-md) var(--r-md) 0;
}

/* ==========================================================
   9. RESULTS COMPONENTS
   Usage: <div class="score-ring" style="--pct:80"><div class="score-ring-inner">
          <div class="score-value">8/10</div><div class="score-label">80% accuracy</div></div></div>
========================================================== */
.score-ring {
    --pct: 0; --size: 200px;
    width: var(--size); height: var(--size); margin: 0 auto 1.4rem;
    display: grid; place-items: center; border-radius: 50%;
    background: conic-gradient(var(--accent) calc(var(--pct) * 1%), rgba(140,170,205,.18) 0);
}
.score-ring-inner {
    width: calc(var(--size) - 28px); height: calc(var(--size) - 28px);
    display: grid; place-content: center; text-align: center;
    background: var(--bg-1); border-radius: 50%;
}
.score-value { color: var(--text); font-size: 2.6rem; font-weight: 700; letter-spacing: -0.04em; line-height: 1; }
.score-label { color: var(--text-2); font-size: .85rem; margin-top: .35rem; }

.review-item {
    padding: 1rem 1.2rem; margin-bottom: .7rem;
    background: var(--card); border: 1px solid var(--border); border-radius: var(--r-md);
}
.review-item.is-correct { border-left: 3px solid var(--success); }
.review-item.is-incorrect { border-left: 3px dashed var(--error); }
.badge { font-size: .78rem; font-weight: 600; padding: .15rem .55rem; border-radius: var(--r-sm); }
.badge.is-correct { color: var(--success); background: var(--success-soft); }
.badge.is-incorrect { color: var(--error); background: var(--error-soft); }

/* ==========================================================
   10. ANALYTICS: metrics, tabs, tables, alerts
========================================================== */
[data-testid="stMetric"] {
    padding: 1.1rem 1.2rem;
    background: var(--card); border: 1px solid var(--border);
    border-radius: var(--r-lg); box-shadow: var(--shadow-card);
}
[data-testid="stMetricLabel"] p { color: var(--text-2) !important; font-size: .85rem !important; font-weight: 500 !important; }
[data-testid="stMetricValue"] { color: var(--text) !important; font-weight: 700 !important; letter-spacing: -0.03em; }

[data-baseweb="tab-list"] { gap: .25rem; border-bottom: 1px solid var(--border); }
[data-baseweb="tab"] { color: var(--text-2) !important; font-weight: 550 !important; background: transparent !important; }
[data-baseweb="tab"][aria-selected="true"] { color: var(--text) !important; }
[data-baseweb="tab-highlight"] { background: var(--accent) !important; height: 2px !important; }

[data-testid="stDataFrame"], [data-testid="stTable"] {
    border: 1px solid var(--border); border-radius: var(--r-md); overflow: hidden;
}

[data-testid="stAlert"] {
    background: var(--card) !important; border: 1px solid var(--border) !important;
    border-radius: var(--r-md) !important; color: var(--text) !important;
}
[data-testid="stAlert"] p { color: var(--text) !important; }

[data-testid="stProgress"] > div > div { background: rgba(140,170,205,.18) !important; }
[data-testid="stProgress"] [role="progressbar"] > div { background: var(--accent) !important; }

[data-testid="stSpinner"] p { color: var(--text-2) !important; }

.empty-state {
    text-align: center; padding: 2.5rem 1rem; color: var(--text-2);
    border: 1px dashed var(--border-strong); border-radius: var(--r-lg);
}

/* ==========================================================
   10b. SHARED PAGE COMPONENTS
        (quiz, feedback, results, leaderboard, analysis nav)
========================================================== */
/* Question card (st.container(key="question-card")) */
.st-key-question-card {
    padding: 1.6rem 1.7rem; margin: .4rem 0 1.4rem;
    background: linear-gradient(180deg, rgba(255,255,255,.10), rgba(255,255,255,.04));
    border: 1px solid rgba(255,255,255,.20); border-radius: 18px;
    box-shadow: inset 0 1px 0 rgba(255,255,255,.10), 0 10px 26px rgba(0,0,0,.18);
}
.st-key-question-card [data-testid="stImage"] { display: flex; justify-content: center; margin-top: 1rem; }
.st-key-question-card img { border-radius: 12px; border: 1px solid var(--border-strong); }
.question-text { margin: 0; }

.chip { display: inline-flex; align-items: center; gap: .4rem; }
.quiz-meta { margin-bottom: .6rem; }
.progress { height: 8px; margin: .2rem 0 1.4rem; }
.progress-fill {
    background: linear-gradient(90deg, #0E8FCB, #19A7E0, #83E4FF);
    box-shadow: 0 0 14px rgba(25,167,224,.5);
}

.options-grid { display: grid; grid-template-columns: repeat(2, minmax(0,1fr)); gap: .9rem; margin: 1rem 0 1.2rem; }
.options-grid .option { margin: 0; min-height: 72px; overflow-wrap: anywhere; }

/* Feedback banner: icon + words, so colour is never the only signal */
.result-banner {
    display: flex; align-items: center; gap: 1rem;
    padding: 1.1rem 1.3rem; margin: .2rem 0 1.2rem;
    border-radius: 16px; border: 1px solid var(--border);
}
.result-banner .rb-icon {
    flex: none; width: 46px; height: 46px; display: grid; place-items: center;
    font-size: 1.4rem; font-weight: 800; border-radius: 50%; color: #04121f;
}
.result-banner .rb-title { color: #fff; font-size: 1.25rem; font-weight: 700; }
.result-banner .rb-sub { color: var(--text-2); font-size: .92rem; }
.result-banner.is-correct { background: var(--success-soft); border-color: rgba(63,185,133,.55); }
.result-banner.is-correct .rb-icon { background: var(--success); }
.result-banner.is-incorrect { background: var(--error-soft); border: 1px dashed rgba(229,112,122,.65); }
.result-banner.is-incorrect .rb-icon { background: var(--error); }

/* Stat tiles */
.stat-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: .9rem; margin: 1rem 0 1.3rem; }
.stat-tile {
    position: relative; overflow: hidden;
    padding: 1.1rem 1.15rem; text-align: left;
    background: linear-gradient(180deg, rgba(255,255,255,.10), rgba(255,255,255,.04));
    border: 1px solid rgba(255,255,255,.20); border-radius: 16px;
    box-shadow: inset 0 1px 0 rgba(255,255,255,.10), 0 8px 20px rgba(0,0,0,.16);
    transition: transform .35s var(--ease), border-color .3s, box-shadow .35s var(--ease);
}
.stat-tile::after {
    content: ""; position: absolute; left: 0; bottom: 0; width: 0; height: 2px;
    background: var(--accent); transition: width .4s var(--ease);
}
.stat-tile:hover { transform: translateY(-5px); border-color: rgba(131,228,255,.55);
    box-shadow: inset 0 1px 0 rgba(255,255,255,.16), 0 16px 34px rgba(0,0,0,.28), 0 0 24px rgba(25,167,224,.14); }
.stat-tile:hover::after { width: 100%; }
.stat-icon {
    width: 38px; height: 38px; display: grid; place-items: center; font-size: 1.2rem;
    background: rgba(25,167,224,.16); border: 1px solid rgba(131,228,255,.28);
    border-radius: 11px; margin-bottom: .7rem;
    transition: transform .4s var(--ease);
}
.stat-tile:hover .stat-icon { transform: scale(1.12) rotate(-6deg); }
.stat-value { color: #fff; font-size: 1.5rem; font-weight: 700; letter-spacing: -0.02em; line-height: 1.15; overflow-wrap: anywhere; }
.stat-label { color: var(--text-2); font-size: .82rem; margin-top: .2rem; }

/* Ranking highlight */
.rank-card {
    display: flex; align-items: center; justify-content: center; gap: 1.2rem; flex-wrap: wrap;
    padding: 1.3rem 1.5rem; margin: 1rem 0 1.2rem; text-align: center;
    background: linear-gradient(135deg, rgba(25,167,224,.22), rgba(25,167,224,.06));
    border: 1px solid rgba(131,228,255,.40); border-radius: 18px;
    transition: transform .35s var(--ease), box-shadow .35s var(--ease);
}
.rank-card:hover { transform: translateY(-4px); box-shadow: 0 16px 34px rgba(0,0,0,.28), 0 0 26px rgba(25,167,224,.2); }
.rank-card .rank-num { font-size: 2.6rem; font-weight: 800; color: #fff; letter-spacing: -0.04em; }
.rank-card .rank-text { color: var(--text-2); font-size: .98rem; text-align: left; }
.rank-card .rank-text b { color: #fff; }

.score-ring { box-shadow: 0 0 40px rgba(25,167,224,.22); }
.kv-list { display: grid; grid-template-columns: repeat(2, minmax(0,1fr)); gap: .6rem 1.5rem; margin: .4rem 0 1rem; }
.kv-list div { color: var(--text-2); font-size: .95rem; }
.kv-list b { color: #fff; font-weight: 600; }
.hero-emoji { text-align: center; font-size: 2.6rem; line-height: 1; margin-bottom: .5rem; }

/* Leaderboard: podium */
.podium { display: grid; grid-template-columns: 1fr 1.12fr 1fr; gap: 1rem; align-items: end; margin: 1.2rem 0 1.6rem; }
.podium-card {
    position: relative; text-align: center; padding: 1.3rem 1rem 1.2rem;
    background: linear-gradient(180deg, rgba(255,255,255,.10), rgba(255,255,255,.04));
    border: 1px solid rgba(255,255,255,.20); border-radius: 18px;
    box-shadow: inset 0 1px 0 rgba(255,255,255,.10), 0 8px 22px rgba(0,0,0,.18);
    transition: transform .35s var(--ease), box-shadow .35s var(--ease), border-color .3s;
}
.podium-card:hover { transform: translateY(-7px); box-shadow: 0 18px 38px rgba(0,0,0,.32), 0 0 28px rgba(25,167,224,.16); }
.podium-card.p1 { order: 2; padding-top: 1.7rem; padding-bottom: 1.6rem; border-color: rgba(255,215,120,.55); background: linear-gradient(180deg, rgba(255,215,120,.16), rgba(255,255,255,.04)); }
.podium-card.p2 { order: 1; border-color: rgba(220,228,238,.45); }
.podium-card.p3 { order: 3; border-color: rgba(230,170,120,.45); }
.podium-medal { font-size: 2.3rem; line-height: 1; margin-bottom: .5rem; transition: transform .45s var(--ease); }
.podium-card:hover .podium-medal { transform: scale(1.18) rotate(-8deg); }
.podium-name { color: #fff; font-weight: 650; font-size: 1.02rem; overflow-wrap: anywhere; }
.podium-score { color: var(--accent-hover); font-weight: 700; font-size: 1.35rem; margin-top: .25rem; }
.podium-sub { color: var(--text-2); font-size: .82rem; }

/* Leaderboard: table */
.lb-wrap { overflow-x: auto; border: 1px solid var(--border); border-radius: 16px; background: rgba(7,20,38,.35); }
.lb-table { width: 100%; border-collapse: collapse; font-size: .93rem; }
.lb-table th {
    padding: .85rem 1rem; text-align: left; white-space: nowrap;
    color: var(--text-2); font-weight: 600; font-size: .82rem;
    background: rgba(255,255,255,.06); border-bottom: 1px solid var(--border-strong);
}
.lb-table td { padding: .8rem 1rem; color: var(--text); border-bottom: 1px solid rgba(140,170,205,.14); white-space: nowrap; }
.lb-table tr:last-child td { border-bottom: none; }
.lb-table tbody tr { transition: background .2s, transform .2s var(--ease); }
.lb-table tbody tr:hover { background: rgba(25,167,224,.14); }
.lb-table tr.top-1 td { background: rgba(255,215,120,.10); font-weight: 650; }
.lb-table tr.top-2 td { background: rgba(220,228,238,.08); font-weight: 600; }
.lb-table tr.top-3 td { background: rgba(230,170,120,.09); font-weight: 600; }
.lb-table tbody tr.top-1:hover td, .lb-table tbody tr.top-2:hover td, .lb-table tbody tr.top-3:hover td { background: rgba(25,167,224,.18); }

/* Analysis sub-navigation (st.segmented_control) */
[class*="st-key-analysis_navigation"] [data-baseweb="button-group"] { width: 100%; flex-wrap: wrap; gap: .45rem; }
[data-testid^="stBaseButton-segmented_control"] {
    background: rgba(255,255,255,.07) !important; color: var(--text-2) !important;
    border: 1px solid rgba(255,255,255,.20) !important; border-radius: 12px !important;
    box-shadow: none !important; font-weight: 550 !important;
    transition: background .2s, border-color .2s, transform .25s var(--ease), color .2s !important;
}
[data-testid^="stBaseButton-segmented_control"]:hover {
    background: rgba(255,255,255,.14) !important; color: #fff !important;
    border-color: rgba(131,228,255,.6) !important; transform: translateY(-2px);
}
[data-testid="stBaseButton-segmented_controlActive"] {
    background: rgba(25,167,224,.28) !important; background-image: none !important;
    color: #fff !important; border-color: var(--accent) !important; font-weight: 700 !important;
    box-shadow: 0 0 0 2px rgba(25,167,224,.18) !important;
}
[data-testid^="stBaseButton-segmented_control"]:focus-visible { outline: 2px solid var(--accent) !important; outline-offset: 2px !important; }

@media (max-width: 768px) {
    .podium { grid-template-columns: 1fr; }
    .podium-card.p1 { order: 1; } .podium-card.p2 { order: 2; } .podium-card.p3 { order: 3; }
    .st-key-question-card { padding: 1.2rem 1.1rem; }
}
@media (max-width: 600px) {
    [data-testid="stRadio"] [role="radiogroup"], .options-grid { grid-template-columns: 1fr; }
    .kv-list { grid-template-columns: 1fr; }
}

/* ==========================================================
   10c. READABILITY, HOVER EFFECTS, QUIZ BUTTONS, DEBUG, ANALYSIS NAV
========================================================== */
/* ---- readability for loose text ---------------------------- */
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p {
    color: var(--text-2) !important; opacity: 1 !important;
}
[data-testid="stMarkdownContainer"] p, [data-testid="stMarkdownContainer"] li { color: var(--text-2); }
[data-testid="stMarkdownContainer"] strong { color: #fff; }
hr { border-color: var(--border) !important; opacity: 1 !important; }
.section-title, .page-title, .quiz-title { text-shadow: 0 2px 14px rgba(0,0,0,.35); }
.section-title { display: flex; align-items: center; gap: .6rem; }
.section-title::before {
    content: ""; width: 4px; height: 1.1em; border-radius: 3px;
    background: linear-gradient(180deg, #83E4FF, var(--accent));
    transition: height .3s var(--ease), box-shadow .3s;
}
.section-title:hover::before { height: 1.5em; box-shadow: 0 0 12px rgba(25,167,224,.7); }

/* ---- hover effects, everywhere ----------------------------- */
.chip { transition: transform .25s var(--ease), border-color .25s, background .25s; }
.chip:hover { transform: translateY(-2px); border-color: rgba(131,228,255,.55); }
.st-key-question-card { transition: border-color .3s, box-shadow .35s var(--ease), transform .35s var(--ease); }
.st-key-question-card:hover {
    transform: translateY(-3px); border-color: rgba(131,228,255,.45);
    box-shadow: inset 0 1px 0 rgba(255,255,255,.12), 0 18px 38px rgba(0,0,0,.30), 0 0 28px rgba(25,167,224,.14);
}
.result-banner { transition: transform .3s var(--ease), box-shadow .3s; }
.result-banner:hover { transform: translateY(-3px); box-shadow: 0 14px 30px rgba(0,0,0,.28); }
.result-banner .rb-icon { transition: transform .4s var(--ease); }
.result-banner:hover .rb-icon { transform: scale(1.12) rotate(-8deg); }
.kv-list div {
    padding: .75rem .95rem; background: rgba(255,255,255,.06);
    border: 1px solid var(--border); border-radius: 12px;
    transition: transform .25s var(--ease), border-color .25s, background .25s;
}
.kv-list div:hover { transform: translateY(-3px); border-color: rgba(131,228,255,.5); background: rgba(255,255,255,.10); }
.options-grid .option { transition: transform .3s var(--ease), border-color .25s, box-shadow .3s; }
.options-grid .option:hover { transform: translateY(-4px); box-shadow: 0 14px 28px rgba(0,0,0,.26); }
[data-testid="stMetric"] { transition: transform .3s var(--ease), border-color .3s, box-shadow .3s; }
[data-testid="stMetric"]:hover { transform: translateY(-4px); border-color: rgba(131,228,255,.5); box-shadow: 0 16px 32px rgba(0,0,0,.28); }
[data-testid="stAlert"] { transition: transform .25s var(--ease), border-color .25s; }
[data-testid="stAlert"]:hover { transform: translateY(-2px); border-color: rgba(131,228,255,.45) !important; }
.lb-table td:first-child { transition: box-shadow .2s; }
.lb-table tbody tr:hover td:first-child { box-shadow: inset 4px 0 0 var(--accent); }
.lb-table tbody tr:hover td { color: #fff; }
.empty-state { transition: transform .3s var(--ease), border-color .3s; }
.empty-state:hover { transform: translateY(-3px); border-color: rgba(131,228,255,.55); }

@keyframes prog-flow { from { background-position: 0 0; } to { background-position: 200% 0; } }
.progress-fill { background-size: 200% 100%; animation: prog-flow 3.5s linear infinite; }

/* ---- expanders --------------------------------------------- */
[data-testid="stExpander"] {
    background: rgba(255,255,255,.05); border: 1px solid var(--border) !important;
    border-radius: 14px !important; overflow: hidden;
    transition: border-color .25s, transform .3s var(--ease), box-shadow .3s;
}
[data-testid="stExpander"]:hover { border-color: rgba(131,228,255,.5) !important; transform: translateY(-2px); box-shadow: 0 12px 26px rgba(0,0,0,.22); }
[data-testid="stExpander"] details { border: none !important; background: transparent !important; }
[data-testid="stExpander"] summary { color: #fff !important; font-weight: 600; transition: background .2s; }
[data-testid="stExpander"] summary:hover { background: rgba(25,167,224,.14) !important; }
[data-testid="stExpander"] summary p { color: #fff !important; }

/* ---- difficulty tags --------------------------------------- */
.chip .dot { width: 8px; height: 8px; border-radius: 50%; background: currentColor; box-shadow: 0 0 8px currentColor; }
.chip.diff-easy   { color: #6FE0AE; background: rgba(63,185,133,.16);  border-color: rgba(63,185,133,.55); }
.chip.diff-medium { color: #F2C46C; background: rgba(214,164,69,.16);  border-color: rgba(214,164,69,.60); }
.chip.diff-hard   { color: #FF909A; background: rgba(229,112,122,.16); border-color: rgba(229,112,122,.60); }
.stat-value.diff-easy { color: #6FE0AE; } .stat-value.diff-medium { color: #F2C46C; } .stat-value.diff-hard { color: #FF909A; }

/* ---- "Q1" badge in the question ---------------------------- */
.q-badge {
    display: inline-block; margin-right: .75rem; padding: .12rem .65rem;
    font-size: .8em; font-weight: 800; letter-spacing: .03em; vertical-align: middle;
    color: #04121f; background: linear-gradient(135deg, #83E4FF, #19A7E0);
    border-radius: 10px; box-shadow: 0 4px 14px rgba(25,167,224,.4);
}

/* ---- answer buttons (real buttons, same hover language) ---- */
[class*="st-key-opt_"] button, [class*="st-key-optsel_"] button {
    min-height: 84px !important; padding: 1rem 1.3rem !important;
    border-radius: 16px !important;
}
[class*="st-key-opt_"] button p, [class*="st-key-optsel_"] button p {
    font-size: 1.08rem !important; font-weight: 600 !important; line-height: 1.35; text-align: center;
}
[class*="st-key-optsel_"] button {
    background: linear-gradient(135deg, rgba(25,167,224,.38), rgba(25,167,224,.14)) !important;
    border-color: var(--accent) !important;
    box-shadow: 0 0 0 3px rgba(25,167,224,.22), 0 14px 30px rgba(25,167,224,.22) !important;
}
[class*="st-key-optsel_"] button p::after {
    content: "\2713"; width: 1.5em; height: 1.5em; margin-left: .6rem; opacity: 1;
    display: inline-flex; align-items: center; justify-content: center;
    transform: none; font-size: .8em; font-weight: 800;
    -webkit-text-fill-color: #04121f; color: #04121f;
    background: #83E4FF; border-radius: 50%;
}

/* ---- analysis section navigation (button grid) ------------- */
.st-key-analysis-nav {
    padding: 1rem 1rem .4rem; margin-bottom: .6rem;
    background: rgba(7,20,38,.45); border: 1px solid var(--border); border-radius: 18px;
}
[class*="st-key-anav_"] button, [class*="st-key-anavon_"] button { min-height: 60px !important; border-radius: 14px !important; }
[class*="st-key-anav_"] button p, [class*="st-key-anavon_"] button p { font-size: .92rem !important; line-height: 1.25; text-align: left; }
[class*="st-key-anavon_"] button {
    background: linear-gradient(135deg, rgba(25,167,224,.42), rgba(25,167,224,.14)) !important;
    border-color: var(--accent) !important;
    box-shadow: 0 0 0 2px rgba(25,167,224,.2), 0 10px 24px rgba(25,167,224,.2) !important;
}
[class*="st-key-anavon_"] button p { font-weight: 700 !important; }
[class*="st-key-anavon_"] button p::after { display: none !important; }

/* ---- admin / debug sidebar --------------------------------- */
[data-testid="stSidebar"] {
    background: rgba(6,18,34,.94) !important;
    border-right: 1px solid var(--border-strong);
    backdrop-filter: blur(22px); -webkit-backdrop-filter: blur(22px);
}
[data-testid="stSidebar"] > div:first-child { background: transparent !important; }
[data-testid="stSidebarContent"] { padding: 1rem .9rem 2rem; }
.dbg-head {
    display: flex; align-items: center; gap: .75rem; margin: .3rem 0 1rem;
    padding: .9rem 1rem; border-radius: 16px;
    background: linear-gradient(135deg, rgba(25,167,224,.22), rgba(25,167,224,.05));
    border: 1px solid rgba(131,228,255,.35);
}
.dbg-head .dbg-ico { font-size: 1.5rem; }
.dbg-head .dbg-h1 { color: #fff; font-weight: 700; font-size: 1.02rem; }
.dbg-head .dbg-h2 { color: var(--text-2); font-size: .8rem; }
.dbg-card {
    margin-bottom: .9rem; padding: .9rem 1rem 1rem; border-radius: 16px;
    background: linear-gradient(180deg, rgba(255,255,255,.08), rgba(255,255,255,.03));
    border: 1px solid rgba(255,255,255,.16);
    box-shadow: inset 0 1px 0 rgba(255,255,255,.08);
    transition: transform .3s var(--ease), border-color .25s, box-shadow .3s;
}
.dbg-card:hover { transform: translateY(-3px); border-color: rgba(131,228,255,.45); box-shadow: 0 14px 30px rgba(0,0,0,.3); }
.dbg-title { display: flex; align-items: center; gap: .5rem; margin-bottom: .6rem; color: #fff; font-weight: 650; font-size: .92rem; }
.dbg-row { display: flex; justify-content: space-between; align-items: baseline; gap: .8rem; padding: .38rem .4rem; border-radius: 8px; border-bottom: 1px solid rgba(140,170,205,.12); transition: background .2s; }
.dbg-row:last-child { border-bottom: none; }
.dbg-row:hover { background: rgba(25,167,224,.12); }
.dbg-key { color: var(--text-3); font-size: .78rem; flex: none; }
.dbg-val { color: #fff; font-size: .84rem; font-weight: 550; text-align: right; overflow-wrap: anywhere; }
.dbg-opt { display: flex; align-items: center; gap: .6rem; padding: .45rem .55rem; margin-bottom: .35rem; border-radius: 10px; border: 1px solid var(--border); color: var(--text); font-size: .86rem; transition: transform .2s var(--ease), border-color .2s, background .2s; }
.dbg-opt:hover { transform: translateX(4px); background: rgba(255,255,255,.07); }
.dbg-opt .k { flex: none; width: 24px; height: 24px; display: grid; place-items: center; font-size: .72rem; font-weight: 700; color: var(--text-2); border: 1px solid var(--border-strong); border-radius: 7px; }
.dbg-opt.is-correct { border-color: rgba(63,185,133,.6); background: var(--success-soft); }
.dbg-opt.is-correct .k { background: var(--success); border-color: var(--success); color: #04121f; }
.dbg-opt .tag { margin-left: auto; font-size: .72rem; font-weight: 700; color: #6FE0AE; }
.dbg-bar { margin-bottom: .55rem; }
.dbg-bar .lbl { display: flex; justify-content: space-between; gap: .6rem; color: var(--text); font-size: .8rem; margin-bottom: .22rem; }
.dbg-bar .lbl b { color: #fff; font-weight: 650; font-variant-numeric: tabular-nums; }
.dbg-bar .track { height: 7px; border-radius: 999px; background: rgba(140,170,205,.18); overflow: hidden; }
.dbg-bar .fill { height: 100%; border-radius: 999px; background: linear-gradient(90deg, #0E8FCB, #83E4FF); transition: filter .2s; }
.dbg-bar:hover .fill { filter: brightness(1.25); }
.dbg-bar.is-correct .fill { background: linear-gradient(90deg, #2E9E70, #6FE0AE); }

/* ==========================================================
   11. ACCESSIBILITY
========================================================== */
button:focus-visible, input:focus-visible, [role="option"]:focus-visible,
[role="tab"]:focus-visible, label:focus-within {
    outline: 2px solid var(--accent) !important; outline-offset: 2px !important;
}
.st-key-home-glass input, .st-key-home-glass button { color-scheme: dark; }

/* ==========================================================
   12. RESPONSIVE
========================================================== */
@media (max-width: 768px) {
    [data-testid="stMainBlockContainer"] { padding: 1rem !important; }
    .st-key-home-glass, .st-key-quiz-glass, .st-key-feedback-glass, .st-key-results-glass,
.st-key-leaderboard-glass, .st-key-analysis-glass {
        padding: 1.8rem 1.3rem; border-radius: var(--r-lg) !important;
    }
    .feature-strip { grid-template-columns: 1fr; gap: .7rem; margin: 1.6rem 0 1rem; }
    .feature-item { flex-direction: row; text-align: left; padding: 1rem 1.1rem; gap: 1rem; }
    .feature-icon { flex: none; width: 48px; height: 48px; font-size: 1.5rem; }
    .home-description { font-size: .95rem; margin-bottom: 1.6rem; }
}
@media (max-width: 600px) {
    .st-key-home-glass [data-testid="stHorizontalBlock"] { flex-direction: column !important; gap: .6rem !important; }
    .st-key-home-glass [data-testid="stHorizontalBlock"] > [data-testid="stColumn"],
    .st-key-home-glass [data-testid="stHorizontalBlock"] > [data-testid="column"] {
        width: 100% !important; flex: 1 1 100% !important; min-width: 0 !important;
    }
    .score-ring { --size: 168px; }
}
@media (max-width: 480px) {
    .st-key-home-glass { padding: 1.4rem 1rem; }
    .home-welcome { letter-spacing: -0.03em; }
}

/* ==========================================================
   13. REDUCED MOTION
========================================================== */
@media (prefers-reduced-motion: reduce) {
    *, *::before, *::after { transition: none !important; animation: none !important; }
}
</style>
"""


def apply_styles() -> None:
    """Inject the global stylesheet. Call once per run, from configure_page()."""
    st.markdown(_CSS, unsafe_allow_html=True)