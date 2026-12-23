"""
estilos_walaw.py
Sistema de diseno global inspirado en Walaw (blanco limpio, azul marino #0F2744,
tipografia Inter, botones outline para acciones secundarias y tarjetas suaves).
"""

from __future__ import annotations

import streamlit as st


def aplicar_tema_walaw() -> None:
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

        html, body, [class*="css"] {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif !important;
        }
        .stApp {
            background-color: #F8FAFC !important;
            color: #0F172A !important;
        }
        .block-container {
            padding-top: 2rem !important;
            padding-bottom: 3rem !important;
            max-width: 1180px !important;
        }
        h1 {
            color: #0F2744 !important;
            font-weight: 700 !important;
            letter-spacing: -0.025em !important;
            font-size: 1.95rem !important;
            margin-bottom: 0.25rem !important;
        }
        h2, h3, h4 {
            color: #0F2744 !important;
            font-weight: 600 !important;
            letter-spacing: -0.015em !important;
        }
        [data-testid="stVerticalBlockBorderWrapper"] {
            background: #FFFFFF !important;
            border: 1px solid #E2E8F0 !important;
            border-radius: 14px !important;
            box-shadow: 0 1px 3px rgba(15, 39, 68, 0.04), 0 4px 14px rgba(15, 39, 68, 0.03) !important;
            padding: 18px 22px !important;
        }
        .card-title {
            color: #0F2744 !important;
            font-size: 0.78rem !important;
            font-weight: 700 !important;
            text-transform: uppercase !important;
            letter-spacing: 0.06em !important;
            margin-bottom: 12px !important;
        }
        .stTextInput input, .stTextArea textarea, .stSelectbox div[data-baseweb="select"] {
            background-color: #FFFFFF !important;
            border: 1px solid #CBD5E1 !important;
            border-radius: 10px !important;
            color: #0F172A !important;
            font-size: 0.94rem !important;
        }
        .stTextInput input:focus, .stTextArea textarea:focus {
            border-color: #0F2744 !important;
            box-shadow: 0 0 0 3px rgba(15, 39, 68, 0.08) !important;
        }
        .stButton > button,
        .stDownloadButton > button,
        .stLinkButton > a {
            background-color: #FFFFFF !important;
            color: #0F2744 !important;
            border: 1px solid #CBD5E1 !important;
            border-radius: 10px !important;
            font-weight: 500 !important;
            font-size: 0.87rem !important;
            padding: 0.46rem 0.95rem !important;
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04) !important;
            transition: all 0.15s ease !important;
        }
        .stButton > button:hover,
        .stDownloadButton > button:hover,
        .stLinkButton > a:hover {
            background-color: #F1F5F9 !important;
            border-color: #0F2744 !important;
            color: #0F2744 !important;
        }
        .stButton > button[kind="primary"],
        .stDownloadButton > button[kind="primary"],
        .stFormSubmitButton > button {
            background-color: #0F2744 !important;
            color: #FFFFFF !important;
            border: 1px solid #0F2744 !important;
            font-weight: 600 !important;
        }
        .stButton > button[kind="primary"]:hover,
        .stDownloadButton > button[kind="primary"]:hover,
        .stFormSubmitButton > button:hover {
            background-color: #1B3B64 !important;
            border-color: #1B3B64 !important;
            color: #FFFFFF !important;
        }
        .stButton > button:disabled {
            background-color: #F8FAFC !important;
            color: #94A3B8 !important;
            border-color: #E2E8F0 !important;
            box-shadow: none !important;
        }
        .stTabs [data-baseweb="tab-list"] {
            gap: 6px;
            border-bottom: 1px solid #E2E8F0;
            padding-bottom: 4px;
        }
        .stTabs [data-baseweb="tab"] {
            border-radius: 8px 8px 0 0 !important;
            padding: 8px 14px !important;
            font-weight: 500 !important;
            color: #475569 !important;
        }
        .stTabs [aria-selected="true"] {
            color: #0F2744 !important;
            font-weight: 600 !important;
            border-bottom: 2px solid #0F2744 !important;
        }
        [data-testid="stMetric"] {
            background: #FFFFFF !important;
            border: 1px solid #E2E8F0 !important;
            border-radius: 12px !important;
            padding: 14px 16px !important;
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.03) !important;
        }
        section[data-testid="stSidebar"] {
            background-color: #FFFFFF !important;
            border-right: 1px solid #E2E8F0 !important;
        }
        .stAlert {
            border-radius: 10px !important;
            border: 1px solid #E2E8F0 !important;
        }
        .walaw-card {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 12px;
            padding: 14px 18px;
            margin-bottom: 8px;
            transition: border-color 0.15s ease, box-shadow 0.15s ease;
        }
        .walaw-card:hover {
            border-color: #CBD5E1;
            box-shadow: 0 3px 10px rgba(15, 39, 68, 0.05);
        }
        .walaw-hero {
            background: linear-gradient(135deg, #0F2744 0%, #1B3B64 100%);
            color: #FFFFFF;
            border-radius: 14px;
            padding: 20px 24px;
            margin-bottom: 16px;
        }
        .walaw-hero h2 { color: #FFFFFF !important; margin: 0 0 4px 0; font-size: 1.25rem; }
        .walaw-hero p { color: #CBD5E1 !important; margin: 0; font-size: 0.9rem; }
        .walaw-fecha {
            display: inline-block;
            background: #F1F5F9;
            color: #0F2744;
            font-size: 12px;
            font-weight: 600;
            padding: 3px 10px;
            border-radius: 999px;
            margin-right: 8px;
        }
        .walaw-doc-badge {
            display: inline-block;
            background: #ECFDF5;
            color: #065F46;
            border: 1px solid #A7F3D0;
            font-size: 11px;
            font-weight: 600;
            padding: 2px 9px;
            border-radius: 999px;
            margin-left: 6px;
        }
        .walaw-nodoc {
            color: #94A3B8;
            font-size: 11.5px;
            margin-top: 6px;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )
