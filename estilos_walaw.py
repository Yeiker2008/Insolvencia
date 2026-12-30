"""
estilos_walaw.py
Sistema de diseno unificado Vercel / Linear (monocromatico de lujo) para TODA la app:
- Fondo blanco con dot-grid sutil
- Barra superior interna limpia (sin bloque azul-y-dorado viejo)
- Banner de bienvenida negro carbon #09090B limpio (sin manchas amarillas)
- KPI cards minimalistas con tipografia Inter + JetBrains Mono
- Cajas de texto estilo Google / YouTube / Facebook
- Campo OTP visual de 6 digitos con espaciado tipo cuadritos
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
            padding-top: 1.2rem !important;
            padding-bottom: 3rem !important;
            max-width: 1160px !important;
        }

        /* ---- REEMPLAZA ESTILOS VIEJOS DEL PANEL INTERNO (topbar, hero, KPIs) ---- */
        html body .stApp .topbar,
        html body .stApp [class*="topbar"] {
            background: #FFFFFF !important;
            border: 1px solid #EAEAEA !important;
            border-radius: 14px !important;
            box-shadow: 0 1px 3px rgba(0, 0, 0, 0.04) !important;
            color: #09090B !important;
        }
        html body .stApp .topbar *,
        html body .stApp [class*="topbar"] * {
            color: #09090B !important;
        }
        html body .stApp .topbar .logo,
        html body .stApp .topbar [class*="brand-ico"],
        html body .stApp .seal {
            background: #09090B !important;
            color: #FFFFFF !important;
            border-radius: 10px !important;
        }

        /* Banner de bienvenida ('Buenas tardes, Yeiker') */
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

        /* KPI cards minimalistas (quita circulos pastel viejos) */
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
        html body .stApp .kpi .bar,
        html body .stApp .kpi [class*="prog"] > div {
            background: #09090B !important;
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

        /* Titulos */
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

        /* Tarjetas hairline */
        html body .stApp [data-testid="stVerticalBlockBorderWrapper"] {
            background: #FFFFFF !important;
            border: 1px solid #EAEAEA !important;
            border-radius: 14px !important;
            box-shadow: 0 1px 2px rgba(0, 0, 0, 0.03) !important;
            padding: 18px 22px !important;
        }

        /* Inputs estilo Google / YouTube / Facebook */
        html body .stApp .stTextInput input,
        html body .stApp .stTextArea textarea,
        html body .stApp .stNumberInput input,
        html body .stApp .stSelectbox div[data-baseweb="select"] > div {
            background-color: #FFFFFF !important;
            border: 1px solid #D4D4D8 !important;
            border-radius: 10px !important;
            color: #09090B !important;
            font-size: 0.94rem !important;
            padding: 0.56rem 0.9rem !important;
            box-shadow: none !important;
            transition: border-color 0.15s ease, box-shadow 0.15s ease !important;
        }
        html body .stApp .stTextInput input::placeholder,
        html body .stApp .stTextArea textarea::placeholder {
            color: #A1A1AA !important;
        }
        html body .stApp .stTextInput input:hover,
        html body .stApp .stTextArea textarea:hover {
            border-color: #71717A !important;
        }
        html body .stApp .stTextInput input:focus,
        html body .stApp .stTextArea textarea:focus {
            border-color: #09090B !important;
            box-shadow: 0 0 0 3px rgba(9, 9, 11, 0.08) !important;
        }

        /* Botones secundarios: blanco limpio */
        html body .stApp .stButton > button,
        html body .stApp .stDownloadButton > button,
        html body .stApp .stLinkButton > a {
            background: #FFFFFF !important;
            color: #09090B !important;
            border: 1px solid #E4E4E7 !important;
            border-radius: 9px !important;
            font-weight: 500 !important;
            font-size: 0.88rem !important;
            padding: 0.5rem 0.95rem !important;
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

        /* Botones primarios: negro puro */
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
        html body .stApp .stButton > button[kind="primary"]:hover,
        html body .stApp .stDownloadButton > button[kind="primary"]:hover,
        html body .stApp .stFormSubmitButton > button:hover {
            background: #27272A !important;
            border-color: #27272A !important;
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
        .v-hero-wrap {
            width: 100%;
            text-align: center;
            padding: 12px 0 6px 0;
        }
        .v-hero-title {
            font-size: 3.1rem !important;
            line-height: 1.08 !important;
            font-weight: 800 !important;
            letter-spacing: -0.04em !important;
            color: #09090B !important;
            text-align: center !important;
            margin: 0 auto 14px auto !important;
            max-width: 820px !important;
        }
        .v-hero-sub {
            font-size: 1.08rem !important;
            line-height: 1.6 !important;
            color: #52525B !important;
            text-align: center !important;
            margin: 0 auto 24px auto !important;
            max-width: 660px !important;
        }
        .v-section-title {
            font-size: 2rem !important;
            font-weight: 800 !important;
            letter-spacing: -0.03em !important;
            color: #09090B !important;
            text-align: center !important;
            margin: 48px auto 8px auto !important;
        }
        .v-section-sub {
            font-size: 0.98rem !important;
            color: #71717A !important;
            text-align: center !important;
            margin: 0 auto 28px auto !important;
            max-width: 620px !important;
        }
        .v-card {
            background: #FFFFFF;
            border: 1px solid #EAEAEA;
            border-radius: 14px;
            padding: 22px 24px;
            height: 100%;
            box-shadow: 0 1px 2px rgba(0,0,0,0.025);
        }
        .v-card-hi {
            background: #FFFFFF;
            border: 1.5px solid #09090B;
            border-radius: 14px;
            padding: 22px 24px;
            height: 100%;
            box-shadow: 0 12px 32px rgba(0,0,0,0.07);
        }
        .v-stat-box {
            background: #FFFFFF;
            border: 1px solid #EAEAEA;
            border-radius: 12px;
            padding: 18px 16px;
            text-align: center;
        }
        .v-stat-num {
            font-size: 1.8rem;
            font-weight: 800;
            letter-spacing: -0.03em;
            color: #09090B;
        }
        .v-stat-lbl {
            font-size: 12px;
            color: #71717A;
            margin-top: 2px;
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
            letter-spacing: 0.04em;
        }
        .v-footer {
            margin-top: 56px;
            padding: 28px 0 10px 0;
            border-top: 1px solid #EAEAEA;
            color: #71717A;
            font-size: 13px;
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
        
/* === v21.1 Fix buscador visible + estetica uniforme === */
input[placeholder*="Buscar"],
input[aria-label*="Buscar"] {
    background-color: #1E293B !important;
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
    caret-color: #FFFFFF !important;
    border: 1.5px solid rgba(255, 255, 255, 0.35) !important;
    border-radius: 10px !important;
    padding: 8px 12px !important;
}
input[placeholder*="Buscar"]::placeholder,
input[aria-label*="Buscar"]::placeholder {
    color: rgba(255, 255, 255, 0.72) !important;
    -webkit-text-fill-color: rgba(255, 255, 255, 0.72) !important;
}
[data-testid="stFileUploaderDropzone"] {
    background-color: #FFFFFF !important;
    border: 1px dashed #CBD5E1 !important;
    border-radius: 12px !important;
}

</style>
        """,
        unsafe_allow_html=True,
    )
