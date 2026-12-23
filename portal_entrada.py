"""
portal_entrada.py
Experiencia de entrada estilo Vercel/Linear para Insolvencia OS:
1. Landing publica (Inicio) + Apartado de Planes y Compra (antes del login)
2. Login minimalista + Recuperacion de contrasena con codigo OTP de 6 digitos al correo
3. Sesion persistente al recargar (F5) con cierre automatico por 10 min de inactividad
"""

from __future__ import annotations

import hashlib
import hmac
import random
import time
from typing import Callable

import streamlit as st

TIMEOUT_INACTIVIDAD_SEG = 10 * 60  # 10 minutos
OTP_EXPIRACION_SEG = 10 * 60       # 10 minutos


def _clave_firma_sesion(mf_mod) -> bytes:
    """Deriva una clave secreta del entorno para firmar tokens de sesion."""
    base = str(mf_mod._secreto("session_secret", "")) or str(mf_mod._secreto("gmail_app_password", "")) or "insolvencia_os_key_2026"
    return hashlib.sha256(base.encode("utf-8")).digest()


def _firmar_token(payload: str, mf_mod) -> str:
    sig = hmac.new(_clave_firma_sesion(mf_mod), payload.encode("utf-8"), hashlib.sha256).hexdigest()[:20]
    return f"{payload}.{sig}"


def _verificar_token(raw: str, mf_mod) -> str | None:
    if not raw or "." not in raw:
        return None
    payload, sig = raw.rsplit(".", 1)
    esperado = hmac.new(_clave_firma_sesion(mf_mod), payload.encode("utf-8"), hashlib.sha256).hexdigest()[:20]
    if hmac.compare_digest(sig, esperado):
        return payload
    return None


def guardar_sesion_en_url(codigo: str, usuario: str, token: str, pagina: str, mf_mod) -> None:
    """Persiste la sesion firmada en query_params para sobrevivir recargas (F5)."""
    ts = int(time.time())
    payload = f"{codigo}|{usuario}|{token}|{ts}"
    st.query_params["s"] = _firmar_token(payload, mf_mod)
    if pagina:
        st.query_params["p"] = pagina


def limpiar_sesion_url() -> None:
    for k in ("s", "p"):
        if k in st.query_params:
            del st.query_params[k]


def restaurar_o_expirar_sesion(mf_mod, leer_tabla_fn, cols_usr: list, cerrar_sesion_fn: Callable) -> None:
    """
    - Si ya esta autenticado: verifica inactividad de 10 minutos y actualiza el timestamp.
    - Si NO esta autenticado (ej. tras presionar F5): intenta restaurar desde query_params.
    """
    ahora = int(time.time())

    if st.session_state.get("autenticado"):
        raw = st.query_params.get("s", "")
        payload = _verificar_token(raw, mf_mod)
        if payload:
            partes = payload.split("|")
            if len(partes) == 4:
                codigo, usuario, tok, ts_str = partes
                try:
                    ultimo = int(ts_str)
                except ValueError:
                    ultimo = ahora
                if ahora - ultimo > TIMEOUT_INACTIVIDAD_SEG:
                    limpiar_sesion_url()
                    cerrar_sesion_fn()
                    st.session_state["timeout_msg"] = "Tu sesión se cerró automáticamente tras 10 minutos de inactividad."
                    st.rerun()
                # Renovar timestamp y mantener pagina actual
                pagina = st.session_state.get("pagina_actual", "Dashboard")
                guardar_sesion_en_url(codigo, usuario, tok, pagina, mf_mod)
        else:
            # Si venia de un login recien hecho y aun no tenia ?s=
            codigo_act = (st.session_state.get("firma_ctx") or {}).get("codigo", "")
            if not codigo_act and st.session_state.get("es_superadmin"):
                codigo_act = mf_mod.codigo_superadmin()
            tok = st.session_state.get("session_token", "")
            usr = st.session_state.get("usuario_actual", "")
            pag = st.session_state.get("pagina_actual", "Dashboard")
            if codigo_act and usr:
                guardar_sesion_en_url(codigo_act, usr, tok or "sa", pag, mf_mod)
        return

    # Intentar restaurar tras F5
    raw = st.query_params.get("s", "")
    if not raw:
        return
    payload = _verificar_token(raw, mf_mod)
    if not payload:
        limpiar_sesion_url()
        return

    partes = payload.split("|")
    if len(partes) != 4:
        limpiar_sesion_url()
        return

    codigo, usuario, tok, ts_str = partes
    try:
        ultimo = int(ts_str)
    except ValueError:
        limpiar_sesion_url()
        return

    if ahora - ultimo > TIMEOUT_INACTIVIDAD_SEG:
        limpiar_sesion_url()
        st.session_state["timeout_msg"] = "Tu sesión se cerró automáticamente tras 10 minutos de inactividad."
        return

    try:
        if codigo == mf_mod.codigo_superadmin():
            st.session_state.update(
                autenticado=True,
                es_superadmin=True,
                usuario_actual=usuario,
                rol_actual="Superadministrador",
                alias_actual="Superadmin",
                firma_ctx={},
                avatar_path="",
                session_token="",
                debe_cambiar_clave=False,
                pagina_actual=st.query_params.get("p", "Dashboard"),
            )
            guardar_sesion_en_url(codigo, usuario, "sa", st.session_state.pagina_actual, mf_mod)
            return

        firma = mf_mod.obtener_firma(codigo=codigo, fresco=False)
        if not firma:
            limpiar_sesion_url()
            return
        st.session_state.firma_ctx = firma
        df_u = leer_tabla_fn("usuarios", cols_usr).astype(object)
        m = df_u["Usuario"].astype(str).str.lower() == usuario.lower()
        if not m.any():
            st.session_state.firma_ctx = {}
            limpiar_sesion_url()
            return
        fila = df_u[m].iloc[0]
        if str(fila.get("Session_Token", "")) != tok:
            st.session_state.firma_ctx = {}
            limpiar_sesion_url()
            return

        pagina = st.query_params.get("p", "Dashboard")
        st.session_state.update(
            autenticado=True,
            es_superadmin=False,
            usuario_actual=str(fila["Usuario"]),
            rol_actual=str(fila["Rol"]),
            alias_actual=str(fila.get("Alias", usuario)) or usuario,
            avatar_path=str(fila.get("Avatar_Path", "")),
            session_token=tok,
            debe_cambiar_clave=str(fila.get("Cambiar_Clave", "")) == "Si",
            pagina_actual=pagina,
        )
        guardar_sesion_en_url(codigo, usuario, tok, pagina, mf_mod)
    except Exception:
        st.session_state.firma_ctx = {}
        limpiar_sesion_url()


def _css_portal_vercel() -> None:
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500&display=swap');

        html, body, .stApp, .stApp *:not(.material-icons):not([data-testid="stIconMaterial"]) {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif !important;
        }
        [data-testid="stAppViewContainer"] {
            background-color: #FFFFFF !important;
            background-image: radial-gradient(#E5E7EB 1px, transparent 1px) !important;
            background-size: 24px 24px !important;
        }
        header[data-testid="stHeader"] { background: transparent !important; }
        .block-container {
            max-width: 1120px !important;
            padding-top: 1.4rem !important;
            padding-bottom: 3rem !important;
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
            font-size: 1.12rem !important;
            line-height: 1.55 !important;
            color: #52525B !important;
            text-align: center;
            margin: 0 auto 28px auto;
            max-width: 640px;
        }
        .v-card {
            background: #FFFFFF;
            border: 1px solid #EAEAEA;
            border-radius: 12px;
            padding: 22px 24px;
            height: 100%;
            box-shadow: 0 1px 2px rgba(0,0,0,0.03);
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
            font-size: 12px;
            color: #71717A;
        }
        /* Botones estilo Vercel: negro puro primario / blanco borde fino secundario */
        .stButton > button, .stDownloadButton > button {
            background: #FFFFFF !important;
            color: #09090B !important;
            border: 1px solid #E4E4E7 !important;
            border-radius: 8px !important;
            font-weight: 500 !important;
            font-size: 0.9rem !important;
            box-shadow: 0 1px 2px rgba(0,0,0,0.03) !important;
        }
        .stButton > button:hover {
            background: #F4F4F5 !important;
            border-color: #A1A1AA !important;
        }
        .stButton > button[kind="primary"], .stFormSubmitButton > button {
            background: #09090B !important;
            color: #FFFFFF !important;
            border: 1px solid #09090B !important;
            font-weight: 600 !important;
        }
        .stButton > button[kind="primary"]:hover, .stFormSubmitButton > button:hover {
            background: #27272A !important;
            border-color: #27272A !important;
        }
        .stTextInput input {
            background: #FFFFFF !important;
            border: 1px solid #E4E4E7 !important;
            border-radius: 8px !important;
            color: #09090B !important;
        }
        .stTextInput input:focus {
            border-color: #09090B !important;
            box-shadow: 0 0 0 3px rgba(9,9,11,0.08) !important;
        }
        [data-testid="stVerticalBlockBorderWrapper"] {
            background: #FFFFFF !important;
            border: 1px solid #EAEAEA !important;
            border-radius: 12px !important;
            padding: 20px 24px !important;
            box-shadow: 0 4px 20px rgba(0,0,0,0.03) !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def _render_navbar() -> None:
    c_brand, c_sp, c1, c2, c3 = st.columns([2.2, 2.0, 1, 1, 1.1])
    with c_brand:
        st.markdown(
            "<div style='padding-top:6px;font-weight:800;font-size:1.15rem;color:#09090B;letter-spacing:-0.03em;'>▲ Insolvencia OS</div>",
            unsafe_allow_html=True,
        )
    with c1:
        if st.button("Inicio", key="nav_pub_inicio", use_container_width=True):
            st.session_state["vista_publica"] = "inicio"
            st.rerun()
    with c2:
        if st.button("Planes", key="nav_pub_planes", use_container_width=True):
            st.session_state["vista_publica"] = "planes"
            st.rerun()
    with c3:
        if st.button("Ingresar", type="primary", key="nav_pub_login", use_container_width=True):
            st.session_state["vista_publica"] = "login"
            st.rerun()
    st.markdown("<div style='height:18px;border-bottom:1px solid #F4F4F5;margin-bottom:28px;'></div>", unsafe_allow_html=True)


def _render_landing() -> None:
    st.markdown(
        """
        <div style="text-align:center;margin-top:16px;">
          <span class="v-badge">⚡ Vigilancia judicial CPNU en automático · Colombia</span>
          <div class="v-hero-title">Control total de tus procesos de insolvencia, antes de las 8:00 a. m.</div>
          <p class="v-hero-sub">
            Centraliza expedientes nuevos y ya radicados, archivo Correspondencia (.xlsm), desprendibles de pago de Fuerzas Armadas y alertas automáticas de la Rama Judicial.
          </p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    _, b1, b2, _ = st.columns([2.2, 1.5, 1.4, 2.2])
    with b1:
        if st.button("Ver planes y precios", type="primary", key="hero_planes", use_container_width=True):
            st.session_state["vista_publica"] = "planes"
            st.rerun()
    with b2:
        if st.button("Iniciar sesión →", key="hero_login", use_container_width=True):
            st.session_state["vista_publica"] = "login"
            st.rerun()

    st.markdown("<div style='height:42px'></div>", unsafe_allow_html=True)
    f1, f2, f3 = st.columns(3)
    with f1:
        st.markdown(
            """<div class="v-card">
            <div class="v-mono">01 / RAMA JUDICIAL</div>
            <h4 style="margin:8px 0 6px;color:#09090B;">Consulta CPNU automática</h4>
            <p style="margin:0;color:#52525B;font-size:14px;line-height:1.5;">
              Revisa tus radicados de 23 dígitos en madrugada y tarde. Exporta el historial completo y descarga autos públicos en un clic.
            </p></div>""",
            unsafe_allow_html=True,
        )
    with f2:
        st.markdown(
            """<div class="v-card">
            <div class="v-mono">02 / EXPEDIENTE 360</div>
            <h4 style="margin:8px 0 6px;color:#09090B;">Correspondencia & Desprendibles</h4>
            <p style="margin:0;color:#52525B;font-size:14px;line-height:1.5;">
              Guarda tu Excel .xlsm intacto en Google Drive y controla los desprendibles mensuales de Fuerzas Armadas según fecha de nómina.
            </p></div>""",
            unsafe_allow_html=True,
        )
    with f3:
        st.markdown(
            """<div class="v-card">
            <div class="v-mono">03 / SEGURIDAD</div>
            <h4 style="margin:8px 0 6px;color:#09090B;">Multi-firma & acceso OTP</h4>
            <p style="margin:0;color:#52525B;font-size:14px;line-height:1.5;">
              Datos aislados por firma, sesión persistente con cierre por 10 min de inactividad y recuperación de contraseña por código OTP.
            </p></div>""",
            unsafe_allow_html=True,
        )


def _render_planes() -> None:
    st.markdown(
        """
        <div style="text-align:center;margin-bottom:26px;">
          <span class="v-badge">Planes transparentes en COP · Sin cláusula de permanencia</span>
          <h2 style="font-size:2.3rem;font-weight:800;letter-spacing:-0.03em;color:#09090B;margin:0;">Elige el plan para tu firma</h2>
        </div>
        """,
        unsafe_allow_html=True,
    )
    anual = st.toggle("Facturación anual (ahorra 17 % · 2 meses gratis)", value=False, key="toggle_anual_pub")

    planes = [
        ("Básico", 149000, "Abogado independiente", ["Hasta 100 procesos", "Hasta 3 usuarios", "Consulta CPNU 2 veces/día", "Correo resumen 8:00 a. m.", "Correspondencia .xlsm en Drive"], False),
        ("Profesional", 349000, "Bufete en crecimiento", ["Hasta 500 procesos", "Hasta 10 usuarios", "Todo lo del plan Básico", "Control Desprendibles FF.MM.", "Exportación completa a Excel"], True),
        ("Firma", 749000, "Firmas de alto volumen", ["Hasta 2.000 procesos", "Usuarios ilimitados", "Todo lo del Profesional", "Acompañamiento carga inicial", "Soporte prioritario"], False),
    ]

    cols = st.columns(3)
    for col, (nombre, precio_mes, sub, feats, destacado) in zip(cols, planes):
        precio = int(precio_mes * 10 / 12) if anual else precio_mes
        clase = "v-card-hi" if destacado else "v-card"
        tag = "<span class='v-badge' style='margin:0 0 8px 0;background:#09090B;color:#FFF;border:none;'>Recomendado</span>" if destacado else ""
        items = "".join(f"<li style='margin:6px 0;color:#3F3F46;font-size:13.5px;'>✓ {f}</li>" for f in feats)
        with col:
            st.markdown(
                f"""
                <div class="{clase}">
                  {tag}
                  <div style="font-weight:700;font-size:1.15rem;color:#09090B;">{nombre}</div>
                  <div style="font-size:13px;color:#71717A;">{sub}</div>
                  <div class="v-price">${precio:,.0f}</div>
                  <div style="font-size:12px;color:#71717A;margin-bottom:14px;">COP / mes + IVA</div>
                  <ul style="list-style:none;padding:0;margin:0 0 18px 0;">{items}</ul>
                </div>
                """,
                unsafe_allow_html=True,
            )
            if st.button(f"Activar {nombre}", type="primary" if destacado else "secondary", key=f"buy_{nombre}", use_container_width=True):
                st.session_state["plan_elegido"] = nombre

    st.markdown("<div style='height:26px'></div>", unsafe_allow_html=True)
    with st.container(border=True):
        st.markdown("**Calculadora rápida de ahorro**")
        c1, c2 = st.columns(2)
        with c1:
            n_proc = st.slider("¿Cuántos procesos manejas?", 10, 1500, 120, step=10, key="calc_proc")
        with c2:
            n_usr = st.slider("¿Cuántas personas en tu equipo?", 1, 25, 3, key="calc_usr")
        horas_mes = round(n_proc * 3 * 22 / 60)
        rec = "Básico" if (n_proc <= 100 and n_usr <= 3) else ("Profesional" if (n_proc <= 500 and n_usr <= 10) else "Firma")
        st.info(f"Plan recomendado: **{rec}** · Ahorro estimado de tiempo manual en Rama Judicial: **{horas_mes} horas al mes**.")

    if st.session_state.get("plan_elegido"):
        with st.container(border=True):
            st.markdown(f"#### Solicitar activación — Plan {st.session_state['plan_elegido']}")
            with st.form("form_lead_compra"):
                lc1, lc2 = st.columns(2)
                with lc1:
                    lnom = st.text_input("Tu nombre completo")
                    lmail = st.text_input("Correo electrónico")
                with lc2:
                    lfirma = st.text_input("Nombre de tu firma")
                    ltel = st.text_input("WhatsApp")
                if st.form_submit_button("Enviar solicitud de activación"):
                    if lnom and lmail:
                        st.success("Solicitud recibida. Te contactaremos para activar tu firma y entregar tu código de acceso.")
                    else:
                        st.error("Ingresa al menos tu nombre y correo.")


def _render_recuperacion_otp(mf_mod, leer_tabla_fn, guardar_tabla_fn, cols_usr: list, enviar_email_fn: Callable) -> None:
    st.markdown("<p style='font-size:13.5px;color:#52525B;margin-bottom:10px;'>Ingresa los datos de tu cuenta. Te enviaremos un código OTP de 6 dígitos al correo para cambiar tu contraseña.</p>", unsafe_allow_html=True)

    with st.form("otp_solicitar"):
        cod = st.text_input("Código de firma", key="otp_cod")
        usr = st.text_input("Usuario", key="otp_usr")
        mail = st.text_input("Correo electrónico donde recibirás el código", key="otp_mail")
        if st.form_submit_button("Enviar código OTP al correo"):
            if not (cod and usr and mail):
                st.error("Completa código de firma, usuario y correo.")
            else:
                firma = mf_mod.obtener_firma(codigo=cod.strip().lower(), fresco=True)
                if not firma:
                    st.error("No se encontró esa firma.")
                else:
                    st.session_state.firma_ctx = firma
                    df_u = leer_tabla_fn("usuarios", cols_usr).astype(object)
                    m = df_u["Usuario"].astype(str).str.lower() == usr.strip().lower()
                    if not m.any():
                        st.session_state.firma_ctx = {}
                        st.error("Usuario no encontrado en esa firma.")
                    else:
                        codigo_otp = f"{random.randint(100000, 999999)}"
                        otp_hash = hashlib.sha256(codigo_otp.encode("utf-8")).hexdigest()
                        st.session_state["otp_pendiente"] = {
                            "codigo": cod.strip().lower(),
                            "usuario": usr.strip(),
                            "email": mail.strip(),
                            "hash": otp_hash,
                            "exp": time.time() + OTP_EXPIRACION_SEG,
                        }
                        html = f"""
                        <div style="font-family:Inter,Arial,sans-serif;max-width:520px;margin:0 auto;padding:24px;border:1px solid #EAEAEA;border-radius:12px;">
                          <h2 style="color:#09090B;margin:0 0 8px;">▲ Insolvencia OS</h2>
                          <p style="color:#52525B;font-size:14px;">Tu código de verificación para restablecer la contraseña es:</p>
                          <div style="font-size:32px;font-weight:800;letter-spacing:6px;color:#09090B;background:#F4F4F5;padding:14px;border-radius:8px;text-align:center;margin:16px 0;">
                            {codigo_otp}
                          </div>
                          <p style="color:#71717A;font-size:12px;">Este código vence en 10 minutos. Si no lo solicitaste, ignora este correo.</p>
                        </div>
                        """
                        ok, msg = enviar_email_fn(mail.strip(), "Código OTP - Recuperación de contraseña | Insolvencia OS", html, f"Tu codigo OTP es: {codigo_otp}")
                        if ok:
                            st.success(f"Código OTP enviado a {mail.strip()}. Revisa tu bandeja o spam.")
                        else:
                            st.error(f"No se pudo enviar el correo: {msg}")

    pend = st.session_state.get("otp_pendiente")
    if pend:
        st.markdown("<div style='height:12px'></div>", unsafe_allow_html=True)
        with st.form("otp_verificar"):
            code_in = st.text_input("Código OTP (6 dígitos)", max_chars=6)
            p1 = st.text_input("Nueva contraseña", type="password")
            p2 = st.text_input("Confirmar nueva contraseña", type="password")
            if st.form_submit_button("Verificar código y cambiar contraseña"):
                if time.time() > pend["exp"]:
                    st.error("El código OTP venció. Solicita uno nuevo.")
                    del st.session_state["otp_pendiente"]
                elif hashlib.sha256(code_in.strip().encode("utf-8")).hexdigest() != pend["hash"]:
                    st.error("El código OTP no coincide.")
                elif len(p1) < 4:
                    st.error("La contraseña debe tener al menos 4 caracteres.")
                elif p1 != p2:
                    st.error("Las contraseñas no coinciden.")
                else:
                    firma = mf_mod.obtener_firma(codigo=pend["codigo"], fresco=True)
                    st.session_state.firma_ctx = firma
                    df_u = leer_tabla_fn("usuarios", cols_usr).astype(object)
                    m = df_u["Usuario"].astype(str).str.lower() == pend["usuario"].lower()
                    if m.any():
                        df_u.loc[m, "Password"] = mf_mod.hash_password(p1)
                        df_u.loc[m, "Cambiar_Clave"] = "No"
                        guardar_tabla_fn(df_u, "usuarios")
                        del st.session_state["otp_pendiente"]
                        st.session_state.firma_ctx = {}
                        st.success("Contraseña actualizada correctamente. Ya puedes iniciar sesión.")
                    else:
                        st.error("No se pudo actualizar el usuario.")


def render_portal_publico(
    procesar_login_fn: Callable,
    mf_mod,
    leer_tabla_fn: Callable,
    guardar_tabla_fn: Callable,
    cols_usr: list,
    enviar_email_fn: Callable,
) -> None:
    _css_portal_vercel()
    if "vista_publica" not in st.session_state:
        st.session_state["vista_publica"] = "inicio"

    _render_navbar()

    if st.session_state.get("timeout_msg"):
        st.warning(st.session_state.pop("timeout_msg"))

    vista = st.session_state["vista_publica"]
    if vista == "inicio":
        _render_landing()
    elif vista == "planes":
        _render_planes()
    else:
        _, mid, _ = st.columns([1.2, 1.8, 1.2])
        with mid:
            if st.session_state.get("kicked"):
                st.error(f"ALERTA: {st.session_state.get('kicked_reason', '')}")
                st.session_state.kicked = False
            st.markdown(
                """
                <div style="text-align:center;margin-bottom:18px;">
                  <div style="font-size:1.65rem;font-weight:800;letter-spacing:-0.03em;color:#09090B;">Iniciar sesión</div>
                  <div style="font-size:13.5px;color:#71717A;">Accede a tu firma en Insolvencia OS</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            with st.container(border=True):
                t_login, t_otp = st.tabs(["Ingresar", "¿Olvidaste tu contraseña?"])
                with t_login:
                    with st.form("login_form_vercel"):
                        codigo_in = st.text_input("Código de firma", placeholder="El que te entregó soporte")
                        user_in = st.text_input("Usuario", placeholder="Tu usuario")
                        pass_in = st.text_input("Contraseña", type="password", placeholder="••••••••")
                        if st.form_submit_button("Entrar a la plataforma"):
                            res = procesar_login_fn(codigo_in, user_in, pass_in)
                            if res == "ok":
                                tok = st.session_state.get("session_token", "") or "sa"
                                guardar_sesion_en_url(
                                    codigo_in.strip().lower(),
                                    st.session_state.get("usuario_actual", user_in.strip()),
                                    tok,
                                    st.session_state.get("pagina_actual", "Dashboard"),
                                    mf_mod,
                                )
                                st.rerun()
                            else:
                                st.error(res)
                    st.caption("Sesión persistente al recargar · Cierre automático por 10 min de inactividad.")
                with t_otp:
                    _render_recuperacion_otp(mf_mod, leer_tabla_fn, guardar_tabla_fn, cols_usr, enviar_email_fn)
