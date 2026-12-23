"""
estilos_walaw.py (v10)
- Corrige el cajon de busqueda en la barra superior (visible, fondo #F4F4F5, texto negro)
- Reglas @media para celular (responsive real: titulos mas chicos, menos padding, navbar compacta)
- Estetica Vercel / Linear monocromatica limpia en toda la app
"""

from __future__ import annotations

import streamlit as st


def aplicar_tema_walaw() -> None:
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500;600&display=swap');

        html, body, .stApp, .stApp *:not(.material-icons):not([data-testid="stIconMaterial"]) {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif !important;
        }

        html body [data-testid="stAppViewContainer"],
        html body .stApp {
            background-color: #FFFFFF !important;
            background-image: radial-gradient(#E4E4E7 1px, transparent 1px) !important;
            background-size: 24px 24px !important;
            color: #09090B !important;
        }

        html body header[data-testid="stHeader"] { background: transparent !important; }

        html body .block-container {
            padding-top: 1.1rem !important;
            padding-bottom: 3rem !important;
            max-width: 1160px !important;
        }

        /* ---- BARRA SUPERIOR INTERNA + BUSCADOR VISIBLE ---- */
        html body .stApp .topbar,
        html body .stApp [class*="topbar"] {
            background: #FFFFFF !important;
            border: 1px solid #EAEAEA !important;
            border-radius: 14px !important;
            box-shadow: 0 1px 3px rgba(0, 0, 0, 0.04) !important;
            color: #09090B !important;
        }
        html body .stApp .topbar .logo,
        html body .stApp .topbar [class*="brand-ico"],
        html body .stApp .seal {
            background: #09090B !important;
            color: #FFFFFF !important;
            border-radius: 10px !important;
        }
        /* Arregla el cajon de busqueda invisible dentro de la barra superior */
        html body .stApp .stTextInput > div,
        html body .stApp .stTextInput > div > div {
            background: #FFFFFF !important;
            border: none !important;
            box-shadow: none !important;
        }
        html body .stApp .stTextInput input {
            background-color: #F4F4F5 !important;
            border: 1px solid #D4D4D8 !important;
            border-radius: 10px !important;
            color: #09090B !important;
            caret-color: #09090B !important;
            font-size: 0.94rem !important;
            padding: 0.56rem 0.9rem !important;
            box-shadow: none !important;
            min-height: 40px !important;
        }
        html body .stApp .stTextInput input::placeholder {
            color: #71717A !important;
            opacity: 1 !important;
        }
        html body .stApp .stTextInput input:focus {
            background-color: #FFFFFF !important;
            border-color: #09090B !important;
            box-shadow: 0 0 0 3px rgba(9, 9, 11, 0.08) !important;
        }

        html body .stApp .stTextArea textarea,
        html body .stApp .stNumberInput input,
        html body .stApp .stSelectbox div[data-baseweb="select"] > div {
            background-color: #FFFFFF !important;
            border: 1px solid #D4D4D8 !important;
            border-radius: 10px !important;
            color: #09090B !important;
            font-size: 0.94rem !important;
        }

        /* Banner de bienvenida */
        html body .stApp .hero,
        html body .stApp .dash-hero,
        html body .stApp [class*="hero-card"],
        html body .stApp [class*="welcome"] {
            background: radial-gradient(600px 240px at 90% 10%, rgba(255,255,255,0.12), transparent 60%), #09090B !important;
            border: 1px solid #27272A !important;
            border-radius: 16px !important;
            box-shadow: 0 10px 30px rgba(0, 0, 0, 0.08) !important;
        }
        html body .stApp .hero *,
        html body .stApp .dash-hero *,
        html body .stApp [class*="hero-card"] *,
        html body .stApp [class*="welcome"] * {
            color: #FFFFFF !important;
        }

        /* KPI cards minimalistas */
        html body .stApp .kpi,
        html body .stApp .kpi-card,
        html body .stApp [class*="stat-card"] {
            background: #FFFFFF !important;
            border: 1px solid #EAEAEA !important;
            border-radius: 14px !important;
            box-shadow: 0 1px 2px rgba(0, 0, 0, 0.03) !important;
            overflow: hidden !important;
        }
        html body .stApp .kpi::before,
        html body .stApp .kpi::after,
        html body .stApp .kpi-card::before,
        html body .stApp .kpi-card::after {
            display: none !important;
            content: none !important;
        }

        [data-testid="stForm"] {
            border-top: 1px solid #EAEAEA !important;
            border-radius: 12px !important;
            box-shadow: none !important;
        }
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
            letter-spacing: -0.035em !important;
            font-size: 2rem !important;
        }
        html body .stApp h2, html body .stApp h3, html body .stApp h4 {
            color: #09090B !important;
            font-weight: 700 !important;
            letter-spacing: -0.02em !important;
        }

        html body .stApp [data-testid="stVerticalBlockBorderWrapper"] {
            background: #FFFFFF !important;
            border: 1px solid #EAEAEA !important;
            border-radius: 14px !important;
            box-shadow: 0 1px 2px rgba(0, 0, 0, 0.03) !important;
            padding: 18px 22px !important;
        }

        /* Botones */
        html body .stApp .stButton > button,
        html body .stApp .stDownloadButton > button,
        html body .stApp .stLinkButton > a {
            background: #FFFFFF !important;
            color: #09090B !important;
            border: 1px solid #E4E4E7 !important;
            border-radius: 9px !important;
            font-weight: 500 !important;
            font-size: 0.87rem !important;
            padding: 0.46rem 0.9rem !important;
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
            border-color: #A1A1AA !important;
        }
        html body .stApp .stButton > button[kind="primary"],
        html body .stApp .stDownloadButton > button[kind="primary"],
        html body .stApp .stFormSubmitButton > button {
            background: #09090B !important;
            color: #FFFFFF !important;
            border: 1px solid #09090B !important;
            font-weight: 600 !important;
        }
        html body .stApp .stButton > button[kind="primary"] *,
        html body .stApp .stDownloadButton > button[kind="primary"] *,
        html body .stApp .stFormSubmitButton > button * {
            color: #FFFFFF !important;
        }
        html body .stApp .stButton > button:disabled {
            background: #FAFAFA !important;
            color: #A1A1AA !important;
            border-color: #EAEAEA !important;
            box-shadow: none !important;
        }

        /* Tabs */
        html body .stApp .stTabs [data-baseweb="tab-list"] {
            gap: 8px !important;
            border-bottom: 1px solid #EAEAEA !important;
            overflow-x: auto !important;
            flex-wrap: nowrap !important;
        }
        html body .stApp .stTabs [aria-selected="true"] {
            color: #09090B !important;
            font-weight: 600 !important;
            border-bottom: 2px solid #09090B !important;
        }

        /* Clases de portal publico */
        .v-badge {
            display: inline-block;
            background: #F4F4F5;
            border: 1px solid #E4E4E7;
            color: #18181B;
            font-size: 12px;
            font-weight: 500;
            padding: 4px 12px;
            border-radius: 999px;
            margin-bottom: 14px;
        }
        .v-hero-wrap { width: 100%; text-align: center; padding: 10px 0 4px 0; }
        .v-hero-title {
            font-size: 3rem !important;
            line-height: 1.08 !important;
            font-weight: 800 !important;
            letter-spacing: -0.04em !important;
            color: #09090B !important;
            text-align: center !important;
            margin: 0 auto 14px auto !important;
            max-width: 820px !important;
        }
        .v-hero-sub {
            font-size: 1.06rem !important;
            line-height: 1.6 !important;
            color: #52525B !important;
            text-align: center !important;
            margin: 0 auto 24px auto !important;
            max-width: 660px !important;
        }
        .v-section-title {
            font-size: 1.9rem !important;
            font-weight: 800 !important;
            letter-spacing: -0.03em !important;
            color: #09090B !important;
            text-align: center !important;
            margin: 44px auto 8px auto !important;
        }
        .v-section-sub {
            font-size: 0.96rem !important;
            color: #71717A !important;
            text-align: center !important;
            margin: 0 auto 24px auto !important;
            max-width: 620px !important;
        }
        .v-card {
            background: #FFFFFF;
            border: 1px solid #EAEAEA;
            border-radius: 14px;
            padding: 20px 22px;
            height: 100%;
            box-shadow: 0 1px 2px rgba(0,0,0,0.025);
        }
        .v-card-hi {
            background: #FFFFFF;
            border: 1.5px solid #09090B;
            border-radius: 14px;
            padding: 20px 22px;
            height: 100%;
            box-shadow: 0 12px 32px rgba(0,0,0,0.07);
        }
        .v-stat-box {
            background: #FFFFFF;
            border: 1px solid #EAEAEA;
            border-radius: 12px;
            padding: 16px 12px;
            text-align: center;
            margin-bottom: 10px;
        }
        .v-stat-num { font-size: 1.65rem; font-weight: 800; letter-spacing: -0.03em; color: #09090B; }
        .v-stat-lbl { font-size: 12px; color: #71717A; margin-top: 2px; }
        .v-price { font-size: 2.1rem; font-weight: 800; letter-spacing: -0.03em; color: #09090B; margin: 8px 0 2px 0; }
        .v-mono { font-family: 'JetBrains Mono', monospace !important; font-size: 11px; color: #71717A; letter-spacing: 0.04em; }
        .v-table { width: 100%; border-collapse: collapse; background: #FFF; border: 1px solid #EAEAEA; border-radius: 12px; overflow: hidden; font-size: 13.5px; }
        .v-table th { background: #F4F4F5; color: #09090B; font-weight: 700; padding: 11px 12px; text-align: left; border-bottom: 1px solid #EAEAEA; }
        .v-table td { padding: 10px 12px; border-bottom: 1px solid #F4F4F5; color: #3F3F46; }
        .v-footer {
            margin-top: 48px;
            padding: 24px 0 8px 0;
            border-top: 1px solid #EAEAEA;
            color: #71717A;
            font-size: 12.5px;
            text-align: center;
        }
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
            padding: 18px 22px !important;
            margin-bottom: 14px !important;
        }
        .walaw-hero h2 { color: #FFFFFF !important; margin: 0 0 4px 0; font-size: 1.2rem; }
        .walaw-hero p { color: #A1A1AA !important; margin: 0; font-size: 0.88rem; }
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
        .walaw-nodoc { color: #A1A1AA; font-size: 11.5px; margin-top: 6px; }

        /* ---- RESPONSIVE MOVIL (celulares < 768px) ---- */
        @media (max-width: 768px) {
            html body .block-container {
                padding-left: 0.75rem !important;
                padding-right: 0.75rem !important;
                padding-top: 0.6rem !important;
            }
            .v-hero-title { font-size: 1.85rem !important; line-height: 1.15 !important; }
            .v-hero-sub { font-size: 0.94rem !important; }
            .v-section-title { font-size: 1.45rem !important; margin-top: 32px !important; }
            .v-card, .v-card-hi { padding: 14px 16px !important; margin-bottom: 10px !important; }
            .v-table { font-size: 12px !important; display: block !important; overflow-x: auto !important; }
            /* Compacta botones en fila en movil */
            html body .stApp [data-testid="stHorizontalBlock"] {
                gap: 0.35rem !important;
            }
            html body .stApp .stButton > button,
            html body .stApp .stDownloadButton > button,
            html body .stApp .stLinkButton > a {
                font-size: 0.8rem !important;
                padding: 0.38rem 0.55rem !important;
            }
            html body .stApp h1 { font-size: 1.45rem !important; }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )
