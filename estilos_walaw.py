"""
estilos_walaw.py
Sistema de diseno unificado estilo Vercel / Linear para TODA la app (publica, login e interna):
- Fondo blanco con cuadricula de puntos sutil (dot-grid)
- Tipografia Inter + JetBrains Mono
- Botones secundarios blancos con borde fino #E4E4E7 / primarios en negro puro #09090B
- Cajas de texto limpias estilo Google / YouTube / Facebook
"""

from __future__ import annotations

import streamlit as st


def aplicar_tema_walaw() -> None:
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500&display=swap');

        html, body, .stApp, .stApp *:not(.material-icons):not([data-testid="stIconMaterial"]) {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif !important;
        }

        html body [data-testid="stAppViewContainer"],
        html body .stApp {
            background-color: #FFFFFF !important;
            background-image: radial-gradient(#E5E7EB 1px, transparent 1px) !important;
            background-size: 24px 24px !important;
            color: #09090B !important;
        }

        html body header[data-testid="stHeader"] {
            background: transparent !important;
        }

        html body .block-container {
            padding-top: 1.4rem !important;
            padding-bottom: 3rem !important;
            max-width: 1140px !important;
        }

        /* Limpia barras viejas */
        .module-card, .module-card-gold, .module-card-blue {
            border-top: none !important;
            box-shadow: none !important;
            background: transparent !important;
            padding: 0 !important;
            min-height: 0 !important;
            margin: 0 !important;
        }

        html body .stApp h1 {
            color: #09090B !important;
            font-weight: 800 !important;
            letter-spacing: -0.03em !important;
            font-size: 1.95rem !important;
        }
        html body .stApp h2,
        html body .stApp h3,
        html body .stApp h4 {
            color: #09090B !important;
            font-weight: 700 !important;
            letter-spacing: -0.02em !important;
        }

        /* Tarjetas blancas hairline */
        html body .stApp [data-testid="stVerticalBlockBorderWrapper"] {
            background: #FFFFFF !important;
            border: 1px solid #EAEAEA !important;
            border-radius: 12px !important;
            box-shadow: 0 1px 2px rgba(0, 0, 0, 0.03) !important;
            padding: 18px 22px !important;
        }

        /* Cajas de texto estilo Google / YouTube / Facebook */
        html body .stApp .stTextInput input,
        html body .stApp .stTextArea textarea,
        html body .stApp .stNumberInput input,
        html body .stApp .stSelectbox div[data-baseweb="select"] > div {
            background-color: #FFFFFF !important;
            border: 1px solid #D4D4D8 !important;
            border-radius: 10px !important;
            color: #09090B !important;
            font-size: 0.94rem !important;
            padding: 0.55rem 0.85rem !important;
            box-shadow: none !important;
            transition: border-color 0.15s ease, box-shadow 0.15s ease !important;
        }
        html body .stApp .stTextInput input::placeholder,
        html body .stApp .stTextArea textarea::placeholder {
            color: #A1A1AA !important;
        }
        html body .stApp .stTextInput input:hover,
        html body .stApp .stTextArea textarea:hover {
            border-color: #A1A1AA !important;
        }
        html body .stApp .stTextInput input:focus,
        html body .stApp .stTextArea textarea:focus {
            border-color: #09090B !important;
            box-shadow: 0 0 0 3px rgba(9, 9, 11, 0.08) !important;
        }

        /* BOTONES SECUNDARIOS: blanco limpio con borde fino #E4E4E7 */
        html body .stApp .stButton > button,
        html body .stApp .stDownloadButton > button,
        html body .stApp .stLinkButton > a {
            background: #FFFFFF !important;
            background-color: #FFFFFF !important;
            color: #09090B !important;
            border: 1px solid #E4E4E7 !important;
            border-radius: 8px !important;
            font-weight: 500 !important;
            font-size: 0.88rem !important;
            padding: 0.48rem 0.95rem !important;
            box-shadow: 0 1px 2px rgba(0, 0, 0, 0.03) !important;
            transition: all 0.15s ease !important;
        }
        html body .stApp .stButton > button *,
        html body .stApp .stDownloadButton > button *,
        html body .stApp .stLinkButton > a * {
            color: #09090B !important;
        }
        html body .stApp .stButton > button:hover,
        html body .stApp .stDownloadButton > button:hover,
        html body .stApp .stLinkButton > a:hover {
            background: #F4F4F5 !important;
            background-color: #F4F4F5 !important;
            border-color: #A1A1AA !important;
        }

        /* BOTONES PRIMARIOS: negro puro #09090B */
        html body .stApp .stButton > button[kind="primary"],
        html body .stApp .stDownloadButton > button[kind="primary"],
        html body .stApp .stFormSubmitButton > button {
            background: #09090B !important;
            background-color: #09090B !important;
            color: #FFFFFF !important;
            border: 1px solid #09090B !important;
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
            background: #27272A !important;
            background-color: #27272A !important;
            border-color: #27272A !important;
        }

        html body .stApp .stButton > button:disabled {
            background: #FAFAFA !important;
            color: #A1A1AA !important;
            border-color: #EAEAEA !important;
            box-shadow: none !important;
        }

        /* Tabs minimalistas */
        html body .stApp .stTabs [data-baseweb="tab-list"] {
            gap: 6px !important;
            border-bottom: 1px solid #EAEAEA !important;
        }
        html body .stApp .stTabs [data-baseweb="tab"] {
            color: #52525B !important;
            font-weight: 500 !important;
        }
        html body .stApp .stTabs [aria-selected="true"] {
            color: #09090B !important;
            font-weight: 600 !important;
            border-bottom: 2px solid #09090B !important;
        }

        /* Metricas */
        html body .stApp [data-testid="stMetric"] {
            background: #FFFFFF !important;
            border: 1px solid #EAEAEA !important;
            border-radius: 12px !important;
            padding: 14px 16px !important;
        }

        /* Tarjetas internas reutilizables */
        .walaw-card {
            background: #FFFFFF !important;
            border: 1px solid #EAEAEA !important;
            border-radius: 12px !important;
            padding: 14px 18px !important;
            margin-bottom: 8px !important;
        }
        .walaw-hero {
            background: #09090B !important;
            color: #FFFFFF !important;
            border-radius: 14px !important;
            padding: 20px 24px !important;
            margin-bottom: 16px !important;
        }
        .walaw-hero h2 { color: #FFFFFF !important; margin: 0 0 4px 0; font-size: 1.25rem; }
        .walaw-hero p { color: #A1A1AA !important; margin: 0; font-size: 0.9rem; }
        .walaw-fecha {
            display: inline-block;
            background: #F4F4F5;
            color: #09090B;
            font-family: 'JetBrains Mono', monospace !important;
            font-size: 11.5px;
            font-weight: 500;
            padding: 3px 9px;
            border-radius: 6px;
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
            color: #A1A1AA;
            font-size: 11.5px;
            margin-top: 6px;
        }
        .v-badge {
            display: inline-block;
            background: #F4F4F5;
            border: 1px solid #E4E4E7;
            color: #18181B;
            font-size: 12px;
            font-weight: 500;
            padding: 4px 12px;
            border-radius: 999px;
            margin-bottom: 16px;
        }
        .v-hero-title {
            font-size: 3.1rem !important;
            line-height: 1.08 !important;
            font-weight: 800 !important;
            letter-spacing: -0.04em !important;
            color: #09090B !important;
            text-align: center;
            margin: 0 auto 16px auto;
            max-width: 820px;
        }
        .v-hero-sub {
            font-size: 1.08rem !important;
            line-height: 1.55 !important;
            color: #52525B !important;
            text-align: center;
            margin: 0 auto 28px auto;
            max-width: 680px;
        }
        .v-card {
            background: #FFFFFF;
            border: 1px solid #EAEAEA;
            border-radius: 12px;
            padding: 22px 24px;
            height: 100%;
            box-shadow: 0 1px 2px rgba(0,0,0,0.025);
        }
        .v-card-hi {
            background: #FFFFFF;
            border: 1.5px solid #09090B;
            border-radius: 12px;
            padding: 22px 24px;
            height: 100%;
            box-shadow: 0 10px 30px rgba(0,0,0,0.06);
        }
        .v-price {
            font-size: 2.15rem;
            font-weight: 800;
            letter-spacing: -0.03em;
            color: #09090B;
            margin: 8px 0 2px 0;
        }
        .v-mono {
            font-family: 'JetBrains Mono', monospace !important;
            font-size: 11.5px;
            color: #71717A;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )
