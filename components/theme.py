"""Editorial ledger stylesheet shared by the operator pages."""
import streamlit as st

import debug_view

# Shared surface and type tokens
NAVY = "#F7F6F2"
SLATE = "#FFFFFF"
SLATE_HI = "#F7F6F2"
BRASS = "#111214"
BRASS_DIM = "#D6D3CB"
BONE = "#111214"
BONE_DIM = "#52555A"
EVIDENCE = "#111214"
INK = "#111214"

MONO = 'ui-monospace, "SF Mono", "Fira Code", "Cascadia Code", "Roboto Mono", Menlo, Consolas, monospace'
# system-ui first, not a webfont name that is probably not installed: the
# platform UI face is the one hinted and spaced for screen reading on that
# platform, and it needs no network round-trip to arrive.
SANS = ('system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, '
        '"Helvetica Neue", Arial, sans-serif')

_CSS = f"""
:root {{
  --np-navy: {NAVY};
  --np-slate: {SLATE};
  --np-slate-hi: {SLATE_HI};
  --np-brass: {BRASS};
  --np-brass-dim: {BRASS_DIM};
  --np-bone: {BONE};
  --np-bone-dim: {BONE_DIM};
  --np-evidence: {EVIDENCE};
  --np-ink: {INK};
  --np-mono: {MONO};
  --np-sans: {SANS};
  --np-hairline: #D6D3CB;

  --np-t-eyebrow: 0.875rem;
  --np-t-small:   0.9375rem;
  --np-t-body:    1rem;
  --np-t-lead:    1.125rem;
  --np-t-h3:      1.375rem;
  --np-t-h2:      1.625rem;
  --np-t-h1:      2rem;
  --np-t-display: clamp(1.875rem, 3.2vw, 2.875rem);
}}


[data-testid="stAppViewContainer"] {{
  background: var(--np-navy);
  color: var(--np-bone);
}}
[data-testid="stHeader"] {{ background: transparent; height: 1.5rem !important; }}
.block-container, [data-testid="stMainBlockContainer"], [data-testid="block-container"] {{
  padding-top: 1.5rem !important;
  padding-bottom: 2.5rem !important;
}}
[data-testid="stAppViewContainer"] .stMarkdown,
[data-testid="stAppViewContainer"] p,
[data-testid="stAppViewContainer"] li {{
  font-family: var(--np-sans);
  font-size: var(--np-t-body);
  line-height: 1.65;
  color: var(--np-bone);
}}


h1, h2, h3, h4 {{
  font-family: var(--np-sans) !important;
  font-weight: 620 !important;
  color: var(--np-brass) !important;
}}
h1 {{
  font-size: var(--np-t-h1) !important;
  line-height: 1.18 !important;
  letter-spacing: -0.012em;
}}
h2 {{
  font-size: var(--np-t-h2) !important;
  line-height: 1.24 !important;
  letter-spacing: -0.006em;
}}
h3 {{
  font-size: var(--np-t-h3) !important;
  line-height: 1.3 !important;
  letter-spacing: 0;
}}
h4 {{
  font-size: var(--np-t-lead) !important;
  line-height: 1.38 !important;
  letter-spacing: 0.004em;
  color: var(--np-bone) !important;
}}

h5, h6 {{
  font-family: var(--np-sans) !important;
  font-weight: 600 !important;
  font-size: var(--np-t-lead) !important;
  line-height: 1.4 !important;
  letter-spacing: 0;
  color: var(--np-bone) !important;
}}

/* Streamlit dims the caption wrapper even when its text color is explicit. */
[data-testid="stCaptionContainer"] {{ opacity: 1; }}
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p {{
  font-family: var(--np-sans) !important;
  font-size: var(--np-t-small) !important;
  letter-spacing: 0;
  color: var(--np-bone-dim) !important;
  line-height: 1.6;
}}

code, kbd, pre, [data-testid="stCode"] {{
  font-family: var(--np-mono) !important;
  font-size: var(--np-t-small) !important;
}}
a, a:visited {{ color: var(--np-brass); text-decoration: underline; }}
a:hover {{ text-decoration: underline; }}
hr {{ border: 0; height: 1px; background: var(--np-hairline); }}

.np-masthead {{
  margin: 0 0 1.25rem;
  padding: clamp(1.2rem, 3vw, 2.25rem);
  background: var(--np-ink);
  color: var(--np-slate);
  border-radius: 6px;
}}
.np-masthead .np-headline {{
  font-family: var(--np-sans);
  font-weight: 630;
  font-size: var(--np-t-display);
  line-height: 1.06;
  letter-spacing: -.04em;
  color: var(--np-slate);
}}
.np-masthead .np-standfirst {{
  font-family: var(--np-sans);
  font-size: var(--np-t-small);
  letter-spacing: .01em;
  color: var(--np-hairline);
  margin-top: .55rem;
}}
.np-masthead .np-standfirst b {{ color: var(--np-slate); font-weight: 400; }}
.np-rule {{
  height: 1px; width: 100%;
  background: var(--np-hairline);
  margin: 12px 0 18px;
}}

[data-testid="stSidebar"] {{
  background: var(--np-slate);
  border-right: 1px solid var(--np-hairline);
}}

[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {{
  font-family: var(--np-sans) !important;
  font-size: var(--np-t-eyebrow) !important;
  font-weight: 600 !important;
  letter-spacing: .06em;
  text-transform: uppercase;
  color: var(--np-brass) !important;
}}

[data-testid="stSidebar"] [data-testid="stExpander"] [data-testid="stCaptionContainer"] p {{
  font-family: var(--np-sans) !important;
  font-size: var(--np-t-small) !important;
  letter-spacing: 0;
  text-transform: none;
  color: var(--np-bone-dim) !important;
}}
[data-testid="stSidebar"] hr {{ margin: .75rem 0; }}
[data-testid="stSidebar"] [role="radiogroup"] > label {{
  padding: .35rem .5rem;
  border-inline-start: 2px solid transparent;
}}
[data-testid="stSidebar"] [role="radiogroup"] > label:has(input:checked),
[data-testid="stSidebar"] [data-testid="stPageLink"] a[aria-current="page"] {{
  background: var(--np-navy);
  border-inline-start: 2px solid var(--np-bone);
}}
[data-testid="stSidebarHeader"]:not(:has(img)) {{
  min-height: 3rem !important;
}}
[data-testid="stSidebarNav"], [data-testid="stSidebar"] [data-testid="stPageLink"] a {{
  font-family: var(--np-sans);
  font-size: var(--np-t-body);
}}
[data-testid="stSidebar"] [data-testid="stPageLink"] a:hover {{
  background: var(--np-navy);
}}

[data-testid="stSidebarHeader"] {{
  position: relative !important;
  height: auto !important;
  min-height: 9.5rem !important;
  padding: 1.25rem 3rem 0.5rem 1rem !important;
  display: flex !important;
  align-items: center !important;
  justify-content: center !important;
}}

[data-testid="stSidebarHeader"] img,
[data-testid="stLogo"], [data-testid="stLogo"] img,
[data-testid="stSidebarLogo"], [data-testid="stSidebarLogo"] img,
[data-testid="stLogoLink"] img {{
  max-height: 7.5rem !important;
  height: 7.5rem !important;
  width: auto !important;
  max-width: 100% !important;
  object-fit: contain !important;
}}

[data-testid="stSidebarHeader"] [data-testid="stSidebarCollapseButton"] {{
  position: absolute !important;
  top: 0.5rem !important;
  right: 0.5rem !important;
  margin: 0 !important;
  z-index: 2 !important;
}}

[data-testid="stSidebarHeader"] [data-testid="stLogoSpacer"] {{
  pointer-events: none !important;
}}
[data-testid="stSidebar"] [data-testid="stRadio"] label p,
[data-testid="stSidebar"] [data-testid="stPageLink"] a span {{
  font-size: var(--np-t-body) !important;
}}

[data-testid="stSidebar"] p, [data-testid="stSidebar"] li {{
  font-size: var(--np-t-small);
  line-height: 1.5;
}}

[data-testid="stSidebar"] [data-testid="stRadio"] [data-testid="stWidgetLabel"] p {{
  font-family: var(--np-sans) !important;
  font-size: var(--np-t-eyebrow) !important;
  font-weight: 600 !important;
  letter-spacing: .06em;
  text-transform: uppercase;
  color: var(--np-brass) !important;
}}

[data-testid="stSidebar"] [data-testid="stRadio"] [data-testid="stCaptionContainer"] p {{
  font-family: var(--np-sans) !important;
  font-size: var(--np-t-eyebrow) !important;
  font-weight: 500 !important;
  letter-spacing: .04em;
  text-transform: none;
  color: var(--np-bone-dim) !important;
}}

[data-testid="stVerticalBlockBorderWrapper"]:has(> div > [data-testid="stVerticalBlock"]) {{
  border-radius: 6px;
}}
[data-testid="stExpander"] {{
  border: 1px solid var(--np-hairline) !important;
  border-radius: 6px !important;
  background: var(--np-slate);
}}
[data-testid="stExpander"] summary {{
  font-family: var(--np-sans);
  font-weight: 600;
  letter-spacing: 0;
  font-size: var(--np-t-small) !important;
  color: var(--np-brass);
}}
[data-testid="stMetric"] {{
  border: 1px solid var(--np-hairline);
  border-radius: 6px;
  background: var(--np-slate);
  padding: 12px 14px;
}}
[data-testid="stMetricValue"] {{
  font-family: var(--np-mono);
  color: var(--np-brass);
  font-size: var(--np-t-h2) !important;
  line-height: 1.15;
  font-variant-numeric: tabular-nums;
}}
[data-testid="stMetricLabel"] p {{
  font-family: var(--np-sans) !important;
  font-size: var(--np-t-eyebrow) !important;
  font-weight: 500 !important;
  letter-spacing: .02em;
  color: var(--np-bone-dim) !important;
}}


.stButton > button, .stDownloadButton > button, .stFormSubmitButton > button {{
  font-family: var(--np-sans);
  letter-spacing: .01em;
  font-size: var(--np-t-body);
  font-weight: 600;
  border-radius: 6px;
  border: 1px solid var(--np-brass-dim);
  transition: border-color .18s ease, background .18s ease;
  padding: 0.45rem 0.85rem;
}}
.stButton > button:hover, .stDownloadButton > button:hover,
.stFormSubmitButton > button:hover {{
  border-color: var(--np-brass);
  background: var(--np-navy);
}}

[data-testid="stBaseButton-primary"],
[data-testid="stBaseButton-primaryFormSubmit"] {{
  color: #FFFFFF !important;
}}
[data-testid="stBaseButton-primary"] *,
[data-testid="stBaseButton-primaryFormSubmit"] * {{
  color: inherit !important;
}}

[data-testid="stBaseButton-primary"]:hover,
[data-testid="stBaseButton-primary"]:focus,
[data-testid="stBaseButton-primary"]:active,
[data-testid="stBaseButton-primaryFormSubmit"]:hover,
[data-testid="stBaseButton-primaryFormSubmit"]:focus,
[data-testid="stBaseButton-primaryFormSubmit"]:active {{
  background: var(--np-brass) !important;
  border-color: var(--np-bone) !important;
  color: #FFFFFF !important;
}}
[data-testid="stTextInput"] [data-baseweb="input"],
[data-testid="stTextArea"] [data-baseweb="textarea"],
[data-testid="stSelectbox"] [data-baseweb="select"] > div {{
  background-color: var(--np-slate);
  border: 1px solid var(--np-hairline);
  border-radius: 6px;
}}
[data-testid="stTextInput"] [data-baseweb="input"]:focus-within,
[data-testid="stTextArea"] [data-baseweb="textarea"]:focus-within,
[data-testid="stSelectbox"] [data-baseweb="select"]:focus-within > div {{
  border-color: var(--np-ink);
  outline: 1px solid var(--np-ink);
}}
[data-testid="stTextInput"] input, [data-testid="stNumberInput"] input,
[data-testid="stTextArea"] textarea, [data-testid="stDateInput"] input {{
  border-radius: 6px;
  font-family: var(--np-sans);
  font-size: var(--np-t-body);
}}

[data-testid="stTextInput"] label p, [data-testid="stSelectbox"] label p,
[data-testid="stTextArea"] label p, [data-testid="stDateInput"] label p,
[data-testid="stNumberInput"] label p, [data-testid="stRadio"] label p,
[data-testid="stToggle"] label p, [data-testid="stFileUploader"] label p,
[data-testid="stSlider"] label p, [data-testid="stMultiSelect"] label p {{
  font-family: var(--np-sans) !important;
  font-size: var(--np-t-small) !important;
  font-weight: 500 !important;
  letter-spacing: .01em;
  color: var(--np-bone) !important;
}}



[data-testid="stAlert"] {{ border-radius: 6px; border-left-width: 3px; }}

.np-clock {{
  font-family: var(--np-mono);
  font-variant-numeric: tabular-nums;
  letter-spacing: 0;
  color: var(--np-evidence);
}}

[data-testid="stDataFrame"], [data-testid="stTable"] {{
  border: 1px solid var(--np-hairline);
  border-radius: 6px;
}}
[data-testid="stTable"] td, [data-testid="stTable"] th {{
  font-family: var(--np-sans);
  font-size: var(--np-t-body);
  font-variant-numeric: tabular-nums;
}}
[data-testid="stTable"] th {{
  font-family: var(--np-sans);
  font-size: var(--np-t-eyebrow);
  font-weight: 600;
  letter-spacing: .02em;
  color: var(--np-bone-dim);
}}

[data-testid="stForm"], [data-testid="stVerticalBlock"][data-border="true"],
[data-testid="stAlertContainer"] {{
  background: var(--np-slate);
  border: 1px solid var(--np-hairline);
  border-radius: 6px;
  color: var(--np-bone);
}}
.ledger-status {{
  display: inline-block;
  border: 1px solid currentColor;
  border-radius: 1em;
  padding: .08em .65em;
  font: 600 var(--np-t-small) var(--np-sans);
}}
.ledger-verified {{ color: #2B4C3F; }}
.ledger-unverified {{ color: #6E2B2B; }}
[data-testid="stElementContainer"]:not(:has(.ledger-status, [data-testid="stCaptionContainer"])),
[data-testid="stSidebarNav"], [data-testid="stSidebar"] [data-testid="stPageLink"] {{
  filter: grayscale(1);
}}
:focus-visible {{ outline: 2px solid var(--np-bone); outline-offset: 2px; }}

@media (prefers-reduced-motion: reduce) {{
  * {{ transition-duration: .12s !important; animation-duration: .01ms !important; }}
}}
"""

def css() -> str:
    """The stylesheet as a string. Exposed so a test can assert against it
    without needing a Streamlit runtime."""
    return _CSS

def inject() -> None:
    """Apply the stylesheet. Called once per script run.

    A no-op under SOVEREIGN_ENGINE_DEBUG_UNSTYLE: debug_view exists to strip
    styling so a broken layout can be inspected, and injecting this
    afterwards would put it straight back.

    Deliberately unguarded otherwise. Streamlit rebuilds the DOM on every
    rerun, so a "only inject once per session" guard would style the first
    render and leave every one after it bare -- the style block has to be
    re-emitted each run, and app.py and each pages/ script are separate
    runs that each call this exactly once.
    """
    if debug_view.enabled():
        return
    st.markdown(f"<style>{_CSS}</style>", unsafe_allow_html=True)

def masthead(headline: str, standfirst: str = "") -> None:
    """The one headline block, drawn the way the deck's slide 1 draws it.

    Written as markup rather than st.title because the headline is
    lowercase by design and Streamlit's heading styles are the wrong
    scale for it -- and because the standfirst underneath is the deck's
    mono .label, which has no Streamlit equivalent.
    """
    sub = f'<div class="np-standfirst">{standfirst}</div>' if standfirst else ""
    st.markdown(
        f'<div class="np-masthead"><div class="np-headline">{headline}</div>'
        f'{sub}</div><div class="np-rule"></div>',
        unsafe_allow_html=True,
    )
