"""
portal_entrada.py
Experiencia publica + login + sesion persistente (10 min) + OTP + verificacion de correo en perfil.
Usa el mismo sistema visual unificado de estilos_walaw.py (estilo Vercel / Linear).
"""

from __future__ import annotations

import hashlib
import hmac
import random
import time
from typing import Callable

import streamlit as st

from estilos_walaw import aplicar_tema_walaw

TIMEOUT_INACTIVIDAD_SEG = 10 * 60
OTP_EXPIRACION_SEG = 10 * 60


def _clave_firma_sesion(mf_mod) -> bytes:
    base = (
        str(mf_mod._secreto("session_secret", ""))
        or str(mf_mod._secreto("gmail_app_password", ""))
        or "insolvencia_os_key_2026"
    )
    return hashlib.sha256(base.encode("utf-8")).digest()


def _firmar_token(payload: str, mf_mod) -> str:
    sig = hmac.new(_clave_firma_sesion(mf_mod), payload.encode("utf-8"), hashlib.sha256).hexdigest()[:20]
    return f"{payload}.{sig}"


def _verificar_token(raw: str, mf_mod) -> str | None:
    if not raw or "." not in raw:
        return None
    payload, sig = raw.rsplit(".", 1)
    esperado = hmac.new(_clave_firma_sesion(mf_mod), payload.encode("utf-8"), hashlib.sha256).hexdigest()[:20]
    return payload if hmac.compare_digest(sig, esperado) else None


def guardar_sesion_en_url(codigo: str, usuario: str, token: str, pagina: str, mf_mod) -> None:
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
                guardar_sesion_en_url(codigo, usuario, tok, st.session_state.get("pagina_actual", "Dashboard"), mf_mod)
        else:
            codigo_act = (st.session_state.get("firma_ctx") or {}).get("codigo", "")
            if not codigo_act and st.session_state.get("es_superadmin"):
                codigo_act = mf_mod.codigo_superadmin()
            tok = st.session_state.get("session_token", "")
            usr = st.session_state.get("usuario_actual", "")
            if codigo_act and usr:
                guardar_sesion_en_url(codigo_act, usr, tok or "sa", st.session_state.get("pagina_actual", "Dashboard"), mf_mod)
        return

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
                autenticado=True, es_superadmin=True, usuario_actual=usuario,
                rol_actual="Superadministrador", alias_actual="Superadmin",
                firma_ctx={}, avatar_path="", session_token="", debe_cambiar_clave=False,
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
        if not m.any() or str(df_u[m].iloc[0].get("Session_Token", "")) != tok:
            st.session_state.firma_ctx = {}
            limpiar_sesion_url()
            return
        fila = df_u[m].iloc[0]
        pagina = st.query_params.get("p", "Dashboard")
        st.session_state.update(
            autenticado=True, es_superadmin=False, usuario_actual=str(fila["Usuario"]),
            rol_actual=str(fila["Rol"]), alias_actual=str(fila.get("Alias", usuario)) or usuario,
            avatar_path=str(fila.get("Avatar_Path", "")), session_token=tok,
            debe_cambiar_clave=str(fila.get("Cambiar_Clave", "")) == "Si", pagina_actual=pagina,
        )
        guardar_sesion_en_url(codigo, usuario, tok, pagina, mf_mod)
    except Exception:
        st.session_state.firma_ctx = {}
        limpiar_sesion_url()


def render_aviso_verificacion_correo(leer_tabla_fn, guardar_tabla_fn, cols_usr: list, enviar_email_fn: Callable) -> None:
    """
    Muestra aviso discreto si la cuenta no tiene correo verificado, permite agregarlo
    y verificarlo con codigo OTP de 6 digitos. Tambien muestra el Plan actual (Firma).
    """
    if not st.session_state.get("autenticado") or st.session_state.get("es_superadmin"):
        return

    usuario = str(st.session_state.get("usuario_actual", ""))
    firma_ctx = st.session_state.get("firma_ctx") or {}
    plan_actual = str(firma_ctx.get("plan") or "Firma")

    try:
        df_u = leer_tabla_fn("usuarios", cols_usr).astype(object)
        for col in ("Email", "Email_Verificado"):
            if col not in df_u.columns:
                df_u[col] = ""
        m = df_u["Usuario"].astype(str).str.lower() == usuario.lower()
        if not m.any():
            return
        correo_actual = str(df_u.loc[m, "Email"].iloc[0] or "").strip()
        verificado = str(df_u.loc[m, "Email_Verificado"].iloc[0] or "").strip() == "Si"
    except Exception:
        return

    if verificado and correo_actual:
        return

    with st.container(border=True):
        c1, c2 = st.columns([3.5, 1.2])
        with c1:
            st.markdown(
                f"**Activa tu correo de verificación** · Plan actual: `{plan_actual}`  \n"
                "<span style='color:#52525B;font-size:13px;'>Tu cuenta aún no tiene un correo verificado. Agrégalo para recibir alertas y usar recuperación OTP.</span>",
                unsafe_allow_html=True,
            )
        with c2:
            if st.button("Verificar correo", key="btn_open_verify_mail", use_container_width=True):
                st.session_state["mostrar_verify_mail"] = not st.session_state.get("mostrar_verify_mail", False)

        if st.session_state.get("mostrar_verify_mail"):
            with st.form("form_verify_mail"):
                email_in = st.text_input("Tu correo electrónico", value=correo_actual, placeholder="tu@correo.com")
                if st.form_submit_button("Enviar código de verificación"):
                    if "@" not in email_in:
                        st.error("Ingresa un correo válido.")
                    else:
                        code = f"{random.randint(100000, 999999)}"
                        st.session_state["verify_mail_otp"] = {
                            "email": email_in.strip(),
                            "hash": hashlib.sha256(code.encode("utf-8")).hexdigest(),
                            "exp": time.time() + OTP_EXPIRACION_SEG,
                        }
                        html = f"""
                        <div style="font-family:Inter,Arial,sans-serif;max-width:520px;margin:0 auto;padding:24px;border:1px solid #EAEAEA;border-radius:12px;">
                          <h2 style="color:#09090B;margin:0 0 8px;">▲ Insolvencia OS</h2>
                          <p style="color:#52525B;">Tu código para verificar este correo es:</p>
                          <div style="font-size:32px;font-weight:800;letter-spacing:6px;color:#09090B;background:#F4F4F5;padding:14px;border-radius:8px;text-align:center;">{code}</div>
                          <p style="color:#71717A;font-size:12px;margin-top:12px;">Vence en 10 minutos.</p>
                        </div>
                        """
                        ok, msg = enviar_email_fn(email_in.strip(), "Verifica tu correo | Insolvencia OS", html, f"Codigo: {code}")
                        if ok:
                            st.success(f"Código enviado a {email_in.strip()}.")
                        else:
                            st.error(f"Error enviando correo: {msg}")

            pend = st.session_state.get("verify_mail_otp")
            if pend:
                with st.form("form_confirm_mail"):
                    c_in = st.text_input("Ingresa el código OTP de 6 dígitos", max_chars=6)
                    if st.form_submit_button("Confirmar y verificar correo"):
                        if time.time() > pend["exp"]:
                            st.error("El código venció. Solicita uno nuevo.")
                            del st.session_state["verify_mail_otp"]
                        elif hashlib.sha256(c_in.strip().encode("utf-8")).hexdigest() != pend["hash"]:
                            st.error("Código incorrecto.")
                        else:
                            df_u.loc[m, "Email"] = pend["email"]
                            df_u.loc[m, "Email_Verificado"] = "Si"
                            guardar_tabla_fn(df_u, "usuarios")
                            del st.session_state["verify_mail_otp"]
                            st.session_state["mostrar_verify_mail"] = False
                            st.success("¡Correo verificado y guardado en tu perfil!")
                            st.rerun()


def _render_navbar() -> None:
    c_brand, c_sp, c1, c2, c3 = st.columns([2.2, 2.0, 1, 1, 1.1])
    with c_brand:
        st.markdown(
            "<div style='padding-top:6px;font-weight:800;font-size:1.15rem;color:#09090B;letter-spacing:-0.03em;'>▲ Insolvencia OS</div>",
            unsafe_allow_html=True,
        )
    vista = st.session_state.get("vista_publica", "inicio")
    with c1:
        if st.button("Inicio", type="secondary" if vista != "inicio" else "primary", key="nav_pub_inicio", use_container_width=True):
            st.session_state["vista_publica"] = "inicio"
            st.rerun()
    with c2:
        if st.button("Planes", type="secondary" if vista != "planes" else "primary", key="nav_pub_planes", use_container_width=True):
            st.session_state["vista_publica"] = "planes"
            st.rerun()
    with c3:
        if st.button("Ingresar", type="primary" if vista == "login" else "secondary", key="nav_pub_login", use_container_width=True):
            st.session_state["vista_publica"] = "login"
            st.rerun()
    st.markdown("<div style='height:14px;border-bottom:1px solid #EAEAEA;margin-bottom:28px;'></div>", unsafe_allow_html=True)


def _render_landing() -> None:
    st.markdown(
        """
        <div style="text-align:center;margin-top:12px;">
          <span class="v-badge">⚡ Vigilancia judicial CPNU en automático · Colombia</span>
          <div class="v-hero-title">Control total de tus procesos de insolvencia, antes de las 8:00 a. m.</div>
          <p class="v-hero-sub">
            Centraliza expedientes nuevos y ya radicados, archivo Correspondencia (.xlsm), desprendibles de pago de Fuerzas Armadas, vencimientos, acreedores, finanzas y alertas automáticas de la Rama Judicial.
          </p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    _, b1, b2, _ = st.columns([2.1, 1.5, 1.4, 2.1])
    with b1:
        if st.button("Ver planes y precios", type="primary", key="hero_planes", use_container_width=True):
            st.session_state["vista_publica"] = "planes"
            st.rerun()
    with b2:
        if st.button("Iniciar sesión →", type="secondary", key="hero_login", use_container_width=True):
            st.session_state["vista_publica"] = "login"
            st.rerun()

    st.markdown("<div style='height:42px'></div>", unsafe_allow_html=True)
    modulos = [
        ("01 / RAMA JUDICIAL", "Consulta CPNU automática", "Revisa radicados de 23 dígitos en madrugada y tarde, pagina todo el historial, exporta a Excel y descarga PDFs públicos."),
        ("02 / EXPEDIENTES", "Viabilidad y Ya Radicado", "Separa casos nuevos (estudio y correos) de procesos ya radicados (control, etapa procesal y seguimiento directo)."),
        ("03 / CORRESPONDENCIA", "Excel .xlsm sin dañar macros", "Sube, organiza y descarga tus archivos de estudio y cuentas directo desde Google Drive con control de versiones."),
        ("04 / FUERZAS ARMADAS", "Desprendibles de pago", "Control mensual ligado al calendario de nómina (activos día 22–27 y pensionados CASUR/CREMIL) guardado en Drive."),
        ("05 / OPERACIÓN", "Kanban, Agenda y Memoriales", "Tablero visual de fases, audiencias, alertas de vencimientos, inventario de acreedores y simulador financiero."),
        ("06 / SEGURIDAD", "Multi-firma, OTP y sesión 10 min", "Datos aislados por firma, recuperación de contraseña por código OTP al correo y sesión persistente al recargar."),
    ]
    for i in range(0, len(modulos), 3):
        cols = st.columns(3)
        for col, (tag, tit, desc) in zip(cols, modulos[i : i + 3]):
            with col:
                st.markdown(
                    f"""<div class="v-card" style="margin-bottom:16px;">
                    <div class="v-mono">{tag}</div>
                    <h4 style="margin:8px 0 6px;color:#09090B;">{tit}</h4>
                    <p style="margin:0;color:#52525B;font-size:13.8px;line-height:1.5;">{desc}</p>
                    </div>""",
                    unsafe_allow_html=True,
                )


def _render_planes() -> None:
    st.markdown(
        """
        <div style="text-align:center;margin-bottom:24px;">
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
            if st.button(f"Elegir {nombre}", type="primary" if destacado else "secondary", key=f"buy_{nombre}", use_container_width=True):
                st.session_state["plan_elegido"] = nombre

    st.markdown("<div style='height:24px'></div>", unsafe_allow_html=True)
    with st.container(border=True):
        st.markdown("**Calculadora de plan y ahorro de tiempo**")
        c1, c2 = st.columns(2)
        with c1:
            n_proc = st.slider("¿Cuántos procesos manejas?", 10, 1500, 120, step=10, key="calc_proc")
        with c2:
            n_usr = st.slider("¿Cuántas personas en tu equipo?", 1, 25, 3, key="calc_usr")

        # Calculo dinamico que si responde a procesos Y trabajadores
        horas_rama = round(n_proc * 3 * 22 / 60)
        horas_equipo = n_usr * 6
        horas_totales = horas_rama + horas_equipo

        if n_proc <= 100 and n_usr <= 3:
            rec, p_base = "Básico", 149000
        elif n_proc <= 500 and n_usr <= 10:
            rec, p_base = "Profesional", 349000
        else:
            rec, p_base = "Firma", 749000

        costo_x_proc = round(p_base / max(1, n_proc))
        ahorro_anual = p_base * 2

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Plan sugerido", rec)
        m2.metric("Ahorro mensual", f"{horas_totales} h")
        m3.metric("Costo / proceso", f"${costo_x_proc:,.0f}")
        m4.metric("Ahorro anual (17%)", f"${ahorro_anual:,.0f}")

    if st.session_state.get("plan_elegido"):
        plan_sel = st.session_state["plan_elegido"]
        with st.container(border=True):
            st.markdown(f"#### Activación inmediata — Plan **{plan_sel}**")
            st.caption("Haz clic abajo para abrir la activación directa y recibir tu código de firma.")
            st.link_button(
                f"Continuar activación de Plan {plan_sel} por WhatsApp",
                f"https://wa.me/573000000000?text=Hola,%20quiero%20activar%20el%20plan%20{plan_sel}%20de%20Insolvencia%20OS",
                use_container_width=True,
            )


def _render_recuperacion_otp(mf_mod, leer_tabla_fn, guardar_tabla_fn, cols_usr: list, enviar_email_fn: Callable) -> None:
    st.markdown("<p style='font-size:13.5px;color:#52525B;margin-bottom:10px;'>Ingresa los datos de tu cuenta. Te enviaremos un código OTP de 6 dígitos al correo para cambiar tu contraseña.</p>", unsafe_allow_html=True)
    with st.form("otp_solicitar"):
        cod = st.text_input("Código de firma", key="otp_cod")
        usr = st.text_input("Usuario", key="otp_usr")
        mail = st.text_input("Correo electrónico", key="otp_mail")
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
                        st.session_state["otp_pendiente"] = {
                            "codigo": cod.strip().lower(),
                            "usuario": usr.strip(),
                            "email": mail.strip(),
                            "hash": hashlib.sha256(codigo_otp.encode("utf-8")).hexdigest(),
                            "exp": time.time() + OTP_EXPIRACION_SEG,
                        }
                        html = f"""
                        <div style="font-family:Inter,Arial,sans-serif;max-width:520px;margin:0 auto;padding:24px;border:1px solid #EAEAEA;border-radius:12px;">
                          <h2 style="color:#09090B;margin:0 0 8px;">▲ Insolvencia OS</h2>
                          <p style="color:#52525B;font-size:14px;">Tu código OTP para restablecer la contraseña es:</p>
                          <div style="font-size:32px;font-weight:800;letter-spacing:6px;color:#09090B;background:#F4F4F5;padding:14px;border-radius:8px;text-align:center;margin:16px 0;">{codigo_otp}</div>
                          <p style="color:#71717A;font-size:12px;">Este código vence en 10 minutos.</p>
                        </div>
                        """
                        ok, msg = enviar_email_fn(mail.strip(), "Código OTP - Recuperación | Insolvencia OS", html, f"Codigo OTP: {codigo_otp}")
                        if ok:
                            st.success(f"Código OTP enviado a {mail.strip()}. Revisa tu bandeja o spam.")
                        else:
                            st.error(f"No se pudo enviar el correo: {msg}")

    pend = st.session_state.get("otp_pendiente")
    if pend:
        st.markdown("<div style='height:10px'></div>", unsafe_allow_html=True)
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
    aplicar_tema_walaw()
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
