import streamlit as st
from datetime import datetime, date
from typing import List, Tuple, Dict, Any
import plotly.graph_objects as go
import plotly.express as px
import pandas as pd

# Design System Constants
COLOR_BG = "#F6F3EE"
COLOR_CARD = "#FFFFFF"
COLOR_PRIMARY = "#1F4E45"
COLOR_TERRACOTTA = "#C8553D"
COLOR_OCHRE = "#D9A441"
COLOR_TEXT = "#1E2A28"
COLOR_MUTED = "#6B7772"
COLOR_BORDER = "#E4DED3"

PRIORITY_COLORS = {
    "Critical": "#B3392B",
    "High": "#D9822B",
    "Medium": "#D9A441",
    "Low": "#5B8C6E"
}

PALETTE_CHART = [
    "#1F4E45", # Deep Green
    "#C8553D", # Terracotta
    "#D9A441", # Ochre
    "#5B8C6E", # Sage
    "#3E6B5C", # Forest
    "#8B5E3C", # Rust
    "#4B6B82", # Slate Blue
    "#9E8255"  # Sand
]

def apply_caregrid_theme():
    """
    Injects custom typography, sidebar styles, card classes, and hide defaults.
    """
    custom_css = f"""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Fraunces:ital,opsz,wght@0,9..144,500;0,9..144,600;0,9..144,700;1,9..144,600&family=Inter:wght@400;500;600&display=swap');

    html, body, [class*="css"] {{
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
        color: {COLOR_TEXT};
        background-color: {COLOR_BG};
    }}

    /* Global App Container */
    .stApp {{
        background-color: {COLOR_BG};
    }}

    /* Headings in Fraunces */
    h1, h2, h3, .serif-font {{
        font-family: 'Fraunces', Georgia, serif !important;
        font-weight: 600 !important;
        color: {COLOR_PRIMARY} !important;
        letter-spacing: -0.02em;
    }}

    h1 {{
        font-size: 2.1rem !important;
        margin-bottom: 0.25rem !important;
    }}

    h2 {{
        font-size: 1.45rem !important;
        margin-top: 1.5rem !important;
        margin-bottom: 0.75rem !important;
    }}

    h3 {{
        font-size: 1.15rem !important;
    }}

    /* Top Header Cleanup */
    header[data-testid="stHeader"] {{
        background: transparent;
    }}

    #MainMenu, footer, header .stDeployButton {{
        visibility: hidden !important;
        display: none !important;
    }}

    /* Sidebar Styling */
    section[data-testid="stSidebar"] {{
        background-color: {COLOR_PRIMARY} !important;
        border-right: 1px solid {COLOR_BORDER};
    }}

    section[data-testid="stSidebar"] .stMarkdown,
    section[data-testid="stSidebar"] label,
    section[data-testid="stSidebar"] p,
    section[data-testid="stSidebar"] span,
    section[data-testid="stSidebar"] h1,
    section[data-testid="stSidebar"] h2,
    section[data-testid="stSidebar"] h3 {{
        color: #F6F3EE !important;
    }}

    /* Sidebar Navigation Links */
    section[data-testid="stSidebar"] ul[data-testid="stSidebarNavItems"] li a {{
        background-color: transparent !important;
        border-radius: 4px;
        color: #E2DDD5 !important;
        font-size: 0.88rem;
        padding-left: 0.8rem;
        transition: all 0.15s ease;
    }}

    section[data-testid="stSidebar"] ul[data-testid="stSidebarNavItems"] li a:hover {{
        background-color: rgba(255, 255, 255, 0.08) !important;
        color: #FFFFFF !important;
    }}

    section[data-testid="stSidebar"] ul[data-testid="stSidebarNavItems"] li a[aria-current="page"] {{
        background-color: rgba(255, 255, 255, 0.12) !important;
        color: #FFFFFF !important;
        font-weight: 600 !important;
        border-left: 4px solid {COLOR_TERRACOTTA} !important;
    }}

    /* KPI Cards */
    .kpi-card {{
        background-color: {COLOR_CARD};
        border: 1px solid {COLOR_BORDER};
        border-radius: 8px;
        padding: 1.1rem 1.25rem;
        box-shadow: none;
        height: 100%;
        display: flex;
        flex-direction: column;
        justify-content: space-between;
    }}

    .kpi-label {{
        font-size: 0.72rem;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.07em;
        color: {COLOR_MUTED};
        margin-bottom: 0.35rem;
    }}

    .kpi-number {{
        font-family: 'Fraunces', serif;
        font-size: 1.95rem;
        font-weight: 600;
        color: {COLOR_PRIMARY};
        line-height: 1.1;
        margin-bottom: 0.35rem;
    }}

    .kpi-delta {{
        font-size: 0.76rem;
        font-weight: 500;
    }}

    .kpi-delta-positive {{
        color: #5B8C6E;
    }}

    .kpi-delta-negative {{
        color: {COLOR_TERRACOTTA};
    }}

    /* Section Cards */
    .content-box {{
        background-color: {COLOR_CARD};
        border: 1px solid {COLOR_BORDER};
        border-radius: 8px;
        padding: 1.25rem 1.5rem;
        margin-bottom: 1.25rem;
    }}

    /* Flat Badges */
    .badge-pill {{
        display: inline-block;
        padding: 2px 8px;
        border-radius: 4px;
        font-size: 0.73rem;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.04em;
    }}

    .badge-critical {{ background-color: #FBEBE8; color: #B3392B; border: 1px solid #F5C6CB; }}
    .badge-high {{ background-color: #FDF1E6; color: #D9822B; border: 1px solid #FCE1C5; }}
    .badge-medium {{ background-color: #FDF7E7; color: #9A731E; border: 1px solid #FAEBC2; }}
    .badge-low {{ background-color: #EEF5F1; color: #356247; border: 1px solid #D1E5D8; }}

    /* Streamlit Buttons */
    .stButton>button {{
        background-color: {COLOR_PRIMARY};
        color: #FFFFFF;
        border: 1px solid {COLOR_PRIMARY};
        border-radius: 6px;
        font-weight: 500;
        padding: 0.45rem 1rem;
        box-shadow: none !important;
        transition: all 0.15s ease;
    }}

    .stButton>button:hover {{
        background-color: #163B34;
        border-color: #163B34;
        color: #FFFFFF;
    }}

    /* Clean Tables */
    .dataframe {{
        font-size: 0.85rem !important;
        border: 1px solid {COLOR_BORDER} !important;
    }}
    </style>
    """
    st.markdown(custom_css, unsafe_allow_html=True)

def render_kpi_card(label: str, value: str, delta: str, is_positive: bool = True):
    delta_class = "kpi-delta-positive" if is_positive else "kpi-delta-negative"
    html = f"""
    <div class="kpi-card">
        <div class="kpi-label">{label}</div>
        <div class="kpi-number">{value}</div>
        <div class="kpi-delta {delta_class}">{delta}</div>
    </div>
    """
    st.markdown(html, unsafe_allow_html=True)

def render_priority_badge(priority: str) -> str:
    p = str(priority).capitalize()
    cls = f"badge-{p.lower()}"
    return f'<span class="badge-pill {cls}">{p}</span>'

def style_plotly_figure(fig: go.Figure, title: str = "", height: int = 360) -> go.Figure:
    """
    Applies strict calm editorial theme to Plotly figures.
    """
    fig.update_layout(
        title={
            "text": title,
            "font": {"family": "Fraunces, serif", "size": 16, "color": COLOR_PRIMARY},
            "x": 0.0,
            "xanchor": "left"
        } if title else None,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"family": "Inter, sans-serif", "size": 11, "color": COLOR_TEXT},
        margin=dict(l=40, r=20, t=40 if title else 20, b=35),
        height=height,
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1,
            font={"size": 10}
        ),
        xaxis=dict(
            showgrid=True,
            gridcolor=COLOR_BORDER,
            gridwidth=1,
            linecolor=COLOR_BORDER,
            tickfont={"size": 10, "color": COLOR_MUTED}
        ),
        yaxis=dict(
            showgrid=True,
            gridcolor=COLOR_BORDER,
            gridwidth=1,
            linecolor=COLOR_BORDER,
            tickfont={"size": 10, "color": COLOR_MUTED}
        )
    )
    return fig

def render_sidebar_filters() -> Tuple[List[str], date, date, List[str]]:
    """
    Standard global filter bar located in the sidebar for all pages.
    """
    with st.sidebar:
        st.markdown(
            f"""
            <div style="padding: 0.5rem 0 1.25rem 0; border-bottom: 1px solid rgba(255,255,255,0.15); margin-bottom: 1rem;">
                <h2 style="font-family: 'Fraunces', serif; color: #FFFFFF !important; margin: 0; font-size: 1.45rem;">CareGrid</h2>
                <div style="font-size: 0.75rem; color: #D6CEC2; text-transform: uppercase; letter-spacing: 0.06em; margin-top: 2px;">
                    Community Health Intelligence
                </div>
            </div>
            """,
            unsafe_allow_html=True
        )

        st.markdown("<p style='font-size: 0.8rem; font-weight: 600; text-transform: uppercase; letter-spacing: 0.05em; color: #E4DED3; margin-bottom: 0.2rem;'>Global Filters</p>", unsafe_allow_html=True)

        all_zones = [
            "Central Plains", "North Hill", "Riverfront", "East Ridge",
            "Meadowlands", "Southport", "West End", "Harbor Heights"
        ]
        selected_zones = st.multiselect(
            "Operational Zones",
            options=all_zones,
            default=st.session_state.get("filter_zones", all_zones),
            key="filter_zones"
        )
        if not selected_zones:
            selected_zones = all_zones

        # Date range
        default_start = date(2025, 1, 1)
        default_end = date(2025, 12, 31)
        
        date_selection = st.date_input(
            "Observation Window",
            value=st.session_state.get("filter_date_range", (default_start, default_end)),
            min_value=date(2024, 1, 1),
            max_value=date(2026, 12, 31),
            key="filter_date_range"
        )
        
        if isinstance(date_selection, (tuple, list)) and len(date_selection) == 2:
            start_date, end_date = date_selection[0], date_selection[1]
        elif isinstance(date_selection, (tuple, list)) and len(date_selection) == 1:
            start_date = end_date = date_selection[0]
        else:
            start_date, end_date = default_start, default_end

        all_conditions = [
            "Maternal Care", "Chronic Disease", "Respiratory",
            "Seasonal Infection", "Child Nutrition", "Injury"
        ]
        selected_conditions = st.multiselect(
            "Clinical Conditions",
            options=all_conditions,
            default=st.session_state.get("filter_conditions", all_conditions),
            key="filter_conditions"
        )
        if not selected_conditions:
            selected_conditions = all_conditions

        st.markdown(
            """
            <div style="margin-top: 1.5rem; padding-top: 1rem; border-top: 1px solid rgba(255,255,255,0.15); font-size: 0.72rem; color: #B4C4BD;">
                System Seed: 42 • SQLite v3<br>
                PuLP • Random Forest • K-Means (k=4)
            </div>
            """,
            unsafe_allow_html=True
        )

    return selected_zones, start_date, end_date, selected_conditions
