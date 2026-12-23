"""
estilos_walaw.py
Override global estilo Walaw con alta especificidad para ganarle al CSS anterior
de app.py: tipografia Inter en toda la app, fondo #F8FAFC, tarjetas blancas limpias
y botones secundarios en blanco outline (solo primarios en azul marino #0F2744).
"""

from __future__ import annotations

import streamlit as st


def aplicar_tema_walaw() -> None:
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

        html, body, .stApp, .stApp *:not(.material-icons):not([data-testid="stIconMaterial"]) {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif !important;
        }

        html body .stApp {
            background-color: #F8FAFC !important;
            color: #0F172A !important;
        }

        html body .block-container {
            padding-top: 1.5rem !important;
            padding-bottom: 3rem !important;
            max-width: 1180px !important;
        }

        /* Quita la barra dorada vacia de module-card-gold */
        .module-card, .module-card-gold, .module-card-blue {
            border-top: none !important;
            box-shadow: none !important;
            background: transparent !important;
            padding: 0 !important;
            min-height: 0 !important;
            margin: 0 !important;
        }

        /* Titulos modernos sin serif */
        html body .stApp h1,
        html body .stApp h2,
        html body .stApp h3,
        html body .stApp h4,
        html body .stApp [class*="hero"] *,
        html body .stApp [class*="kpi"] * {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif !important;
            letter-spacing: -0.02em !important;
        }

        html body .stApp h1 {
            color: #0F2744 !important;
            font-weight: 700 !important;
            font-size: 1.9rem !important;
        }

        /* Contenedores blancos limpios */
        html body .stApp [data-testid="stVerticalBlockBorderWrapper"] {
            background: #FFFFFF !important;
            border: 1px solid #E2E8F0 !important;
            border-radius: 14px !important;
            box-shadow: 0 1px 3px rgba(15, 39, 68, 0.04) !important;
            padding: 18px 22px !important;
        }

        /* Inputs limpios */
        html body .stApp .stTextInput input,
        html body .stApp .stTextArea textarea,
        html body .stApp .stSelectbox div[data-baseweb="select"] {
            background-color: #FFFFFF !important;
            border: 1px solid #CBD5E1 !important;
            border-radius: 10px !important;
            color: #0F172A !important;
        }
        html body .stApp .stTextInput input:focus,
        html body .stApp .stTextArea textarea:focus {
            border-color: #0F2744 !important;
            box-shadow: 0 0 0 3px rgba(15, 39, 68, 0.08) !important;
        }

        /* BOTONES SECUNDARIOS: blancos outline (estilo Walaw) */
        html body .stApp .stButton > button,
        html body .stApp .stDownloadButton > button,
        html body .stApp .stLinkButton > a {
            background: #FFFFFF !important;
            background-color: #FFFFFF !important;
            color: #0F2744 !important;
            border: 1px solid #CBD5E1 !important;
            border-radius: 10px !important;
            font-weight: 500 !important;
            font-size: 0.87rem !important;
            padding: 0.48rem 0.95rem !important;
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04) !important;
            transition: all 0.15s ease !important;
        }
        html body .stApp .stButton > button:hover,
        html body .stApp .stDownloadButton > button:hover,
        html body .stApp .stLinkButton > a:hover {
            background: #F1F5F9 !important;
            background-color: #F1F5F9 !important;
            border-color: #0F2744 !important;
            color: #0F2744 !important;
        }

        /* BOTONES PRIMARIOS: solo estos van en azul marino solido */
        html body .stApp .stButton > button[kind="primary"],
        html body .stApp .stDownloadButton > button[kind="primary"],
        html body .stApp .stFormSubmitButton > button {
            background: #0F2744 !important;
            background-color: #0F2744 !important;
            color: #FFFFFF !important;
            border: 1px solid #0F2744 !important;
            font-weight: 600 !important;
        }
        html body .stApp .stButton > button[kind="primary"] *,
        html body .stApp .stDownloadButton > button[kind="primary"] *,
        html body .stApp .stFormSubmitButton > button * {
            color: #FFFFFF !important;
        }
        html body .stApp .stButton > button[kind="primary"]:hover,
        html body .stApp .stDownloadButton > button[kind="primary"]:hover,
        html body .stApp .stFormSubmitButton > button:hover {
            background: #1B3B64 !important;
            background-color: #1B3B64 !important;
            border-color: #1B3B64 !important;
        }

        /* Deshabilitados */
        html body .stApp .stButton > button:disabled {
            background: #F8FAFC !important;
            color: #94A3B8 !important;
            border-color: #E2E8F0 !important;
            box-shadow: none !important;
        }

        /* Tabs limpias */
        html body .stApp .stTabs [data-baseweb="tab-list"] {
            gap: 6px !important;
            border-bottom: 1px solid #E2E8F0 !important;
        }
        html body .stApp .stTabs [aria-selected="true"] {
            color: #0F2744 !important;
            font-weight: 600 !important;
            border-bottom: 2px solid #0F2744 !important;
        }

        /* Tarjetas personalizadas de actuaciones */
        .walaw-card {
            background: #FFFFFF !important;
            border: 1px solid #E2E8F0 !important;
            border-radius: 12px !important;
            padding: 14px 18px !important;
            margin-bottom: 8px !important;
            box-shadow: 0 1px 2px rgba(15, 39, 68, 0.03) !important;
        }
        .walaw-hero {
            background: linear-gradient(135deg, #0F2744 0%, #1B3B64 100%) !important;
            color: #FFFFFF !important;
            border-radius: 14px !important;
            padding: 20px 24px !important;
            margin-bottom: 16px !important;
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
