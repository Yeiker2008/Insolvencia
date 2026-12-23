"""
portal_entrada.py (v9)
- FAQ amplias y convincentes (respuestas detalladas para generar confianza real)
- Seccion 'Nosotros' completa (historia, mision, vision, como funcionamos, Ley 1581)
- Tabla comparativa 'Sin Insolvencia OS vs Con Insolvencia OS' (iniciativa de producto)
- Aviso de correo SOLO si NO esta verificado (cero tarjeta pegada en todas las subpaginas)
- Gestion completa de correo principal, cambio con OTP y correo de respaldo dentro de Admin/Usuarios
- Recuperacion OTP eligiendo entre Correo principal o Correo de respaldo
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
WHATSAPP_NUMERO = "573113775432"
WHATSAPP_DISPLAY = "311 377 5432"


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


def _html_correo_otp(codigo_otp: str, motivo: str, usuario: str = "") -> str:
    digitos_html = "".join(
        f"""<td style="padding:0 4px;">
              <div style="width:42px;height:52px;line-height:52px;text-align:center;font-family:'JetBrains Mono',Courier,monospace;font-size:26px;font-weight:700;color:#09090B;background:#F4F4F5;border:1.5px solid #D4D4D8;border-radius:10px;">
                {d}
              </div>
            </td>"""
        for d in str(codigo_otp)
    )
    saludo = f"Hola <strong>{usuario}</strong>," if usuario else "Hola,"
    return f"""
    <div style="background:#F4F4F5;padding:32px 16px;font-family:Inter,Arial,Helvetica,sans-serif;">
      <div style="max-width:540px;margin:0 auto;background:#FFFFFF;border:1px solid #EAEAEA;border-radius:16px;overflow:hidden;">
        <div style="background:#09090B;padding:20px 28px;color:#FFFFFF;">
          <div style="font-size:18px;font-weight:800;letter-spacing:-0.02em;">▲ Insolvencia OS</div>
          <div style="font-size:12px;color:#A1A1AA;margin-top:2px;">Centro de Seguridad de la Cuenta</div>
        </div>
        <div style="padding:28px;">
          <p style="margin:0 0 10px;font-size:15px;color:#09090B;">{saludo}</p>
          <p style="margin:0 0 20px;font-size:14px;color:#52525B;line-height:1.55;">
            Recibimos una solicitud para <strong>{motivo}</strong>. Ingresa el siguiente código de verificación de un solo uso dentro de la plataforma:
          </p>
          <table align="center" cellpadding="0" cellspacing="0" style="margin:18px auto 22px;">
            <tr>{digitos_html}</tr>
          </table>
          <p style="text-align:center;font-size:12.5px;color:#71717A;margin:0 0 22px;">
            Este código expira en <strong>10 minutos</strong> y solo puede usarse una vez.
          </p>
          <div style="background:#FEF2F2;border:1px solid #FECACA;border-left:4px solid #DC2626;border-radius:10px;padding:12px 14px;margin-bottom:18px;">
            <div style="font-size:12.5px;font-weight:700;color:#991B1B;margin-bottom:3px;">
              Aviso importante de seguridad
            </div>
            <div style="font-size:12px;color:#7F1D1D;line-height:1.45;">
              No compartas este código con nadie. El equipo de <strong>Insolvencia OS nunca</strong> te pedirá este código por WhatsApp, llamada telefónica ni redes sociales.
            </div>
          </div>
          <p style="font-size:12.5px;color:#71717A;line-height:1.5;margin:0;">
            Si no realizaste esta solicitud, puedes ignorar este mensaje con tranquilidad: tu cuenta y tu contraseña siguen protegidas.
          </p>
        </div>
        <div style="background:#FAFAFA;border-top:1px solid #EAEAEA;padding:14px 28px;font-size:11.5px;color:#71717A;text-align:center;">
          Insolvencia OS · Soporte oficial WhatsApp: {WHATSAPP_DISPLAY}
        </div>
      </div>
    </div>
    """


def _campo_otp_estilizado(label: str, key: str) -> str:
    st.markdown(
        """
        <style>
        div[data-testid="stTextInput"] input[aria-label*="Código OTP"] {
            font-family: 'JetBrains Mono', monospace !important;
            font-size: 1.5rem !important;
            font-weight: 700 !important;
            letter-spacing: 0.65rem !important;
            text-align: center !important;
            padding: 0.7rem 0.9rem !important;
            border: 1.5px solid #09090B !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )
    return st.text_input(label, max_chars=6, placeholder="000000", key=key)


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


def render_panel_seguridad_correo(leer_tabla_fn, guardar_tabla_fn, cols_usr: list, enviar_email_fn: Callable, solo_si_falta: bool = False) -> None:
    """
    - Si solo_si_falta=True (para Dashboard): SOLO aparece si la cuenta NO tiene correo verificado.
    - Si solo_si_falta=False (para Admin / Usuarios): muestra gestion completa de correo principal
      (cambio con OTP), correo de respaldo y Plan actual ('Firma').
    """
    if not st.session_state.get("autenticado") or st.session_state.get("es_superadmin"):
        return

    usuario = str(st.session_state.get("usuario_actual", ""))
    firma_ctx = st.session_state.get("firma_ctx") or {}
    plan_actual = str(firma_ctx.get("plan") or "Firma")

    try:
        df_u = leer_tabla_fn("usuarios", cols_usr).astype(object)
        for col in ("Email", "Email_Verificado", "Email_Respaldo"):
            if col not in df_u.columns:
                df_u[col] = ""
        m = df_u["Usuario"].astype(str).str.lower() == usuario.lower()
        if not m.any():
            return
        correo_actual = str(df_u.loc[m, "Email"].iloc[0] or "").strip()
        respaldo_actual = str(df_u.loc[m, "Email_Respaldo"].iloc[0] or "").strip()
        verificado = str(df_u.loc[m, "Email_Verificado"].iloc[0] or "").strip() == "Si"
    except Exception:
        return

    if solo_si_falta:
        if verificado and correo_actual:
            return
        st.warning(f"Activa tu correo de verificación · Plan actual: **{plan_actual}**. Ve a **Admin → Usuarios** para registrar y verificar tu correo principal y de respaldo.")
        return

    # Vista completa (solo en Admin / Usuarios)
    with st.container(border=True):
        estado_txt = f"✓ Verificado ({correo_actual})" if (verificado and correo_actual) else "Pendiente de verificación"
        st.markdown(f"### Mi Plan y Seguridad de Correo")
        c1, c2, c3 = st.columns(3)
        c1.metric("Plan actual", plan_actual)
        c2.metric("Correo principal", estado_txt)
        c3.metric("Correo de respaldo", respaldo_actual or "Sin registrar")

        t1, t2 = st.tabs(["Cambiar / Verificar correo principal", "Correo de respaldo"])
        with t1:
            canales = ["Enviar OTP al nuevo correo"]
            if verificado and correo_actual:
                canales.append(f"Autorizar con correo actual ({correo_actual})")
            if respaldo_actual:
                canales.append(f"Autorizar con correo de respaldo ({respaldo_actual})")

            with st.form("form_verify_mail_admin"):
                email_in = st.text_input("Correo electrónico principal", value=correo_actual, placeholder="tu@correo.com")
                canal_sel = st.selectbox("¿Dónde deseas recibir el código OTP?", canales) if len(canales) > 1 else canales[0]
                if st.form_submit_button("Enviar código OTP"):
                    if "@" not in email_in:
                        st.error("Ingresa un correo válido.")
                    else:
                        destino = email_in.strip()
                        if "actual" in canal_sel and correo_actual:
                            destino = correo_actual
                        elif "respaldo" in canal_sel and respaldo_actual:
                            destino = respaldo_actual

                        code = f"{random.randint(100000, 999999)}"
                        st.session_state["verify_mail_otp"] = {
                            "email_nuevo": email_in.strip(),
                            "destino_otp": destino,
                            "hash": hashlib.sha256(code.encode("utf-8")).hexdigest(),
                            "exp": time.time() + OTP_EXPIRACION_SEG,
                        }
                        html = _html_correo_otp(code, f"confirmar el correo {email_in.strip()} en Insolvencia OS", usuario)
                        ok, msg = enviar_email_fn(destino, "Código OTP de seguridad | Insolvencia OS", html, f"Tu código OTP es: {code}. No lo compartas con nadie.")
                        if ok:
                            st.success(f"Código OTP enviado a {destino}. Revisa bandeja de entrada o spam.")
                        else:
                            st.error(f"Error enviando correo: {msg}")

            pend = st.session_state.get("verify_mail_otp")
            if pend:
                with st.form("form_confirm_mail_admin"):
                    c_in = _campo_otp_estilizado("Código OTP (6 dígitos)", "otp_verify_admin")
                    if st.form_submit_button("Confirmar y guardar correo principal"):
                        if time.time() > pend["exp"]:
                            st.error("El código venció. Solicita uno nuevo.")
                            del st.session_state["verify_mail_otp"]
                        elif hashlib.sha256(c_in.strip().encode("utf-8")).hexdigest() != pend["hash"]:
                            st.error("Código incorrecto.")
                        else:
                            df_u.loc[m, "Email"] = pend["email_nuevo"]
                            df_u.loc[m, "Email_Verificado"] = "Si"
                            guardar_tabla_fn(df_u, "usuarios")
                            del st.session_state["verify_mail_otp"]
                            st.success(f"Correo principal actualizado y verificado: {pend['email_nuevo']}")
                            st.rerun()

        with t2:
            st.caption("El correo de respaldo te permite recuperar tu cuenta o cambiar tu correo principal si alguna vez pierdes acceso al primero.")
            with st.form("form_backup_mail_admin"):
                resp_in = st.text_input("Correo electrónico de respaldo", value=respaldo_actual, placeholder="respaldo@correo.com")
                if st.form_submit_button("Guardar correo de respaldo"):
                    if "@" not in resp_in:
                        st.error("Ingresa un correo de respaldo válido.")
                    else:
                        df_u.loc[m, "Email_Respaldo"] = resp_in.strip()
                        guardar_tabla_fn(df_u, "usuarios")
                        st.success("Correo de respaldo guardado correctamente.")
                        st.rerun()


def render_aviso_verificacion_correo(leer_tabla_fn, guardar_tabla_fn, cols_usr: list, enviar_email_fn: Callable) -> None:
    """Wrapper compatible: en Dashboard solo avisa si falta verificar el correo."""
    render_panel_seguridad_correo(leer_tabla_fn, guardar_tabla_fn, cols_usr, enviar_email_fn, solo_si_falta=True)


def _render_navbar() -> None:
    c_brand, c_sp, c1, c2, c3, c4 = st.columns([2.2, 1.1, 0.9, 1.0, 0.9, 1.1])
    with c_brand:
        st.markdown(
            "<div style='padding-top:6px;font-weight:800;font-size:1.15rem;color:#09090B;letter-spacing:-0.03em;'>▲ Insolvencia OS</div>",
            unsafe_allow_html=True,
        )
    vista = st.session_state.get("vista_publica", "inicio")
    with c1:
        if st.button("Inicio", type="primary" if vista == "inicio" else "secondary", key="nav_pub_inicio", use_container_width=True):
            st.session_state["vista_publica"] = "inicio"
            st.rerun()
    with c2:
        if st.button("Nosotros", type="primary" if vista == "nosotros" else "secondary", key="nav_pub_nosotros", use_container_width=True):
            st.session_state["vista_publica"] = "nosotros"
            st.rerun()
    with c3:
        if st.button("Planes", type="primary" if vista == "planes" else "secondary", key="nav_pub_planes", use_container_width=True):
            st.session_state["vista_publica"] = "planes"
            st.rerun()
    with c4:
        if st.button("Ingresar", type="primary" if vista == "login" else "secondary", key="nav_pub_login", use_container_width=True):
            st.session_state["vista_publica"] = "login"
            st.rerun()
    st.markdown("<div style='height:12px;border-bottom:1px solid #EAEAEA;margin-bottom:26px;'></div>", unsafe_allow_html=True)


def _render_footer() -> None:
    st.markdown(
        f"""
        <div class="v-footer">
          <strong>▲ Insolvencia OS</strong> · Plataforma jurídica para gestión de insolvencia y vigilancia judicial en Colombia.<br>
          Estado del motor CPNU: <strong style="color:#065F46;">● Operativo</strong> (barridos 8:30 a. m., 12:30 p. m. y 5:30 p. m. L-V) · Soporte WhatsApp: <strong>{WHATSAPP_DISPLAY}</strong><br>
          <span style="font-size:11.5px;color:#A1A1AA;">Los datos judiciales provienen de la consulta pública oficial CPNU y no reemplazan la revisión del expediente ni de los estados del despacho.</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_landing() -> None:
    st.markdown(
        """
        <div class="v-hero-wrap">
          <span class="v-badge">● Sistema activo · Vigilancia judicial CPNU en Colombia</span>
          <div class="v-hero-title">Control total de tus procesos de insolvencia, antes de las 8:00 a. m.</div>
          <p class="v-hero-sub">
            Centraliza expedientes nuevos y ya radicados, archivo Correspondencia (.xlsm), desprendibles de pago de Fuerzas Armadas, vencimientos, acreedores, finanzas y alertas automáticas de la Rama Judicial.
          </p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    _, b1, b2, _ = st.columns([2.0, 1.5, 1.4, 2.0])
    with b1:
        if st.button("Ver planes y precios", type="primary", key="hero_planes", use_container_width=True):
            st.session_state["vista_publica"] = "planes"
            st.rerun()
    with b2:
        st.link_button("Hablar por WhatsApp", f"https://wa.me/{WHATSAPP_NUMERO}?text=Hola,%20quiero%20conocer%20Insolvencia%20OS", use_container_width=True)

    st.markdown("<div style='height:34px'></div>", unsafe_allow_html=True)
    s1, s2, s3, s4 = st.columns(4)
    for col, num, lbl in [
        (s1, "3× / día", "Barridos automáticos CPNU"),
        (s2, "< 8:00 a. m.", "Resumen diario en tu correo"),
        (s3, "100 %", "Datos aislados por firma"),
        (s4, "24 / 7", "Bóveda segura en Google Drive"),
    ]:
        col.markdown(f"<div class='v-stat-box'><div class='v-stat-num'>{num}</div><div class='v-stat-lbl'>{lbl}</div></div>", unsafe_allow_html=True)

    # Demo interactiva en vivo sin registro (gancho principal de conversion)
    st.markdown("<div class='v-section-title'>Pruébalo en vivo ahora mismo</div><div class='v-section-sub'>Consulta cualquier radicado real de 23 dígitos en la Rama Judicial sin crear cuenta.</div>", unsafe_allow_html=True)
    with st.container(border=True):
        dc1, dc2 = st.columns([3.2, 1.2])
        with dc1:
            rad_demo = st.text_input(
                "Radicado de 23 dígitos (ejemplo real listo)",
                value="11001418900720260156000",
                key="demo_rad_pub",
            )
        with dc2:
            st.markdown("<div style='height:28px'></div>", unsafe_allow_html=True)
            buscar_demo = st.button("Consultar proceso", type="primary", key="btn_demo_pub", use_container_width=True)
        if buscar_demo:
            try:
                from rama_judicial import revisar_radicado_completo
                with st.spinner("Consultando Rama Judicial en vivo..."):
                    st.session_state["demo_cpnu_res"] = revisar_radicado_completo(rad_demo, pausa_segundos=0.1, max_reintentos=2, timeout=12)
            except Exception as exc:
                st.warning(f"No fue posible conectar en este momento ({exc}).")
        dres = st.session_state.get("demo_cpnu_res")
        if dres:
            if dres.get("estado") == "ok":
                acts_d = dres.get("actuaciones") or []
                st.success(f"Encontrado · {dres.get('despacho', '')} · Total actuaciones: {len(acts_d)}")
                for a in acts_d[:3]:
                    f_a = str(a.get("fechaActuacion", ""))[:10]
                    t_a = str(a.get("actuacion", ""))
                    st.markdown(f"<div class='walaw-card'><span class='walaw-fecha'>{f_a}</span><strong>{t_a}</strong></div>", unsafe_allow_html=True)
                st.caption("Para ver el historial completo, descargar PDFs y activar alertas automáticas, elige un plan.")
            elif dres.get("estado") == "no_consultado":
                st.warning("La Rama Judicial no respondió en este momento. Intenta en unos minutos.")
            else:
                st.error(dres.get("error", "No se encontraron resultados."))

    # Comparativa antes vs despues (idea de producto)
    st.markdown("<div class='v-section-title'>Antes vs. Con Insolvencia OS</div><div class='v-section-sub'>La diferencia real en tiempo, orden y tranquilidad para tu firma.</div>", unsafe_allow_html=True)
    c_ant, c_des = st.columns(2)
    with c_ant:
        st.markdown(
            """<div class="v-card" style="border-color:#FECACA;background:#FEF2F2;">
            <div class="v-mono" style="color:#991B1B;">SIN PLATAFORMA</div>
            <ul style="margin:10px 0 0;padding-left:18px;color:#7F1D1D;font-size:13.8px;line-height:1.7;">
              <li>Entrar radicado por radicado a la Rama Judicial cada mañana.</li>
              <li>Riesgo de pasar por alto autos, fijaciones o términos.</li>
              <li>Archivos .xlsm y desprendibles regados en chats y computadores.</li>
              <li>Sin separación clara entre casos en viabilidad y ya radicados.</li>
            </ul></div>""",
            unsafe_allow_html=True,
        )
    with c_des:
        st.markdown(
            """<div class="v-card" style="border-color:#A7F3D0;background:#ECFDF5;">
            <div class="v-mono" style="color:#065F46;">CON INSOLVENCIA OS</div>
            <ul style="margin:10px 0 0;padding-left:18px;color:#064E3B;font-size:13.8px;line-height:1.7;">
              <li>Consulta automática 2 veces al día con aviso honesto si la Rama cae.</li>
              <li>Resumen limpio antes de las 8:00 a. m. solo cuando hay novedades.</li>
              <li>Correspondencia (.xlsm) y desprendibles FF.MM. ordenados en Drive.</li>
              <li>Control total de cartera, acreedores, vencimientos y multi-usuario.</li>
            </ul></div>""",
            unsafe_allow_html=True,
        )

    # 3 pasos
    st.markdown("<div class='v-section-title'>Cómo funciona en 3 pasos</div><div class='v-section-sub'>Sin instalaciones complicadas ni tareas repetitivas.</div>", unsafe_allow_html=True)
    p1, p2, p3 = st.columns(3)
    for col, n, tit, desc in [
        (p1, "PASO 01", "Registra el expediente", "Elige si es un caso nuevo (viabilidad) o uno ya radicado (control de 23 dígitos). Sube su Excel .xlsm y desprendibles."),
        (p2, "PASO 02", "Vigilamos por ti", "Consultamos CPNU a las 8:30 a. m., 12:30 p. m. y 5:30 p. m. (lunes a viernes) con reintentos automáticos si la página de la Rama se cae."),
        (p3, "PASO 03", "Recibe solo novedades", "Si el juzgado publicó algo nuevo, te llega un resumen limpio antes de las 8:00 a. m. con acceso directo al expediente."),
    ]:
        col.markdown(f"<div class='v-card'><div class='v-mono'>{n}</div><h4 style='margin:8px 0 6px;'>{tit}</h4><p style='margin:0;color:#52525B;font-size:13.8px;line-height:1.5;'>{desc}</p></div>", unsafe_allow_html=True)

    # 6 modulos
    st.markdown("<div class='v-section-title'>Todo tu despacho en una sola plataforma</div><div class='v-section-sub'>Diseñada específicamente para el día a día de los procesos de insolvencia en Colombia.</div>", unsafe_allow_html=True)
    modulos = [
        ("01 / RAMA JUDICIAL", "Consulta CPNU automática", "Pagina todo el historial del proceso, exporta a Excel/CSV y descarga autos PDF públicos en un clic."),
        ("02 / EXPEDIENTES", "Viabilidad y Ya Radicado", "Separa casos nuevos (estudio y correos) de procesos ya radicados (control y etapa procesal)."),
        ("03 / CORRESPONDENCIA", "Excel .xlsm sin dañar macros", "Sube, versiona y descarga tus archivos de estudio y cuentas directo en Google Drive."),
        ("04 / FUERZAS ARMADAS", "Desprendibles de pago", "Control mensual con calendario de nómina 2026 (activos día 22–27 y pensionados CASUR/CREMIL)."),
        ("05 / OPERACIÓN", "Kanban, Agenda y Memoriales", "Tablero visual de fases, audiencias, alertas de vencimientos, acreedores y simulador."),
        ("06 / SEGURIDAD", "Multi-firma, OTP y sesión 10 min", "Aislamiento por firma, códigos OTP bancarios, correo de respaldo y sesión persistente al recargar."),
    ]
    for i in range(0, len(modulos), 3):
        cols = st.columns(3)
        for col, (tag, tit, desc) in zip(cols, modulos[i : i + 3]):
            col.markdown(
                f"<div class='v-card' style='margin-bottom:16px;'><div class='v-mono'>{tag}</div><h4 style='margin:8px 0 6px;'>{tit}</h4><p style='margin:0;color:#52525B;font-size:13.8px;line-height:1.5;'>{desc}</p></div>",
                unsafe_allow_html=True,
            )

    # Hoja de ruta (lo que viene)
    st.markdown("<div class='v-section-title'>Próximamente en Insolvencia OS</div><div class='v-section-sub'>Seguimos construyendo funciones nuevas cada mes para tu firma.</div>", unsafe_allow_html=True)
    r1, r2, r3, r4 = st.columns(4)
    for col, tag, tit in [
        (r1, "Q1 2027", "Portal del cliente para subir desprendibles"),
        (r2, "Q1 2027", "Alertas automáticas por WhatsApp"),
        (r3, "Q2 2027", "Integración con SAMAI (Consejo de Estado)"),
        (r4, "Q2 2027", "Carga masiva de radicados desde Excel"),
    ]:
        col.markdown(f"<div class='v-card' style='padding:14px 16px;'><div class='v-mono'>{tag}</div><div style='font-weight:600;font-size:13.5px;color:#09090B;margin-top:6px;'>{tit}</div></div>", unsafe_allow_html=True)

    # FAQ amplias y convincentes
    st.markdown("<div class='v-section-title'>Preguntas frecuentes</div><div class='v-section-sub'>Resolvemos las dudas más comunes antes de activar tu firma.</div>", unsafe_allow_html=True)
    faqs = [
        (
            "¿Qué pasa si la página de la Rama Judicial se cae durante la revisión?",
            "La Consulta de Procesos Nacional Unificada (CPNU) suele presentar intermitencias y errores temporales. Por eso nuestro motor realiza los barridos en horarios de menor congestión (8:30 a. m., 12:30 p. m. y 5:30 p. m., L-V) e incorpora reintentos automáticos con pausas inteligentes. Si aun así un despacho no responde, el proceso queda marcado explícitamente como 'No consultado' en tu reporte diario, para que nunca confundas una caída del portal con ausencia de movimientos judiciales."
        ),
        (
            "¿Mis archivos Excel de Correspondencia (.xlsm) pierden sus macros al subirlos?",
            "No. La plataforma almacena tu archivo .xlsm exactamente tal como lo subes dentro de la subcarpeta 'Correspondencia' en tu Google Drive, sin abrirlo ni reescribir sus celdas. De esa forma tus macros VBA, fórmulas de liquidación y formatos quedan 100 % intactos. Además cada carga guarda fecha y hora para mantener un historial de versiones fácil de descargar cuando necesites trabajar en Excel."
        ),
        (
            "¿Cómo funciona el control de desprendibles de pago para Fuerzas Armadas?",
            "Insolvencia OS incluye el calendario de nómina 2026 del Ministerio de Defensa / DGCPTN para personal activo (Ejército, Armada, Fuerza Aeroespacial y Policía), cuyo pago habitual ocurre entre los días 22 y 27 de cada mes. A partir del día 26 el sistema te recuerda solicitar y subir el desprendible mensual en PDF o imagen. Para retirados y pensionados (CASUR y CREMIL), el módulo también permite llevar el control mensual teniendo en cuenta sus calendarios escalonados."
        ),
        (
            "¿Qué tan seguros están los datos de mis clientes y cómo funciona el aislamiento multi-firma?",
            "Cada firma trabaja con su propio código de acceso y su espacio independiente en Google Sheets y Google Drive, de modo que ningún usuario de otra firma puede ver tus expedientes, acreedores ni documentos. Las contraseñas se almacenan encriptadas (hash), existe sesión única por usuario con cierre automático tras 10 minutos de inactividad, y los cambios sensibles (como restablecer clave o cambiar correo) requieren verificación mediante código OTP de un solo uso."
        ),
        (
            "¿Qué sucede si olvido mi contraseña o pierdo acceso a mi correo principal?",
            "Desde la pantalla de ingreso puedes entrar a la pestaña '¿Olvidaste tu contraseña?' y solicitar un código OTP de 6 dígitos que vence en 10 minutos. Además, dentro de Admin → Usuarios puedes registrar un correo de respaldo: si algún día pierdes acceso al correo principal, podrás recibir el código de verificación en el correo de respaldo para recuperar tu cuenta o actualizar el correo principal sin quedarte por fuera."
        ),
        (
            "¿Cómo activo un plan o paso de un plan pequeño a uno más grande?",
            f"Puedes revisar los planes en la pestaña 'Planes', usar la calculadora según tu número de procesos y equipo, y escribirnos directamente por WhatsApp al {WHATSAPP_DISPLAY}. La activación es rápida: configuramos tu firma, te entregamos tu código de acceso y puedes subir tanto casos nuevos (viabilidad) como expedientes ya radicados desde el primer día, sin cláusulas de permanencia."
        ),
    ]
    for preg, resp in faqs:
        with st.expander(preg):
            st.markdown(f"<p style='color:#3F3F46;font-size:14px;line-height:1.65;margin:4px 0 8px;'>{resp}</p>", unsafe_allow_html=True)

    _render_footer()


def _render_nosotros() -> None:
    st.markdown(
        """
        <div class="v-hero-wrap">
          <span class="v-badge">Sobre nosotros · Tecnología jurídica colombiana</span>
          <div class="v-hero-title" style="font-size:2.6rem !important;">Nacimos en Colombia para que las firmas de insolvencia trabajen con orden, velocidad y tranquilidad</div>
          <p class="v-hero-sub">
            Combinamos experiencia práctica en gestión de expedientes de insolvencia y Fuerza Pública con ingeniería de software moderna.
          </p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    c1, c2 = st.columns(2)
    with c1:
        st.markdown(
            """<div class='v-card' style='margin-bottom:16px;'>
            <div class='v-mono'>QUIÉNES SOMOS Y DÓNDE NACIMOS</div>
            <h4 style='margin:8px 0 8px;'>De un problema real a un sistema completo</h4>
            <p style='color:#52525B;font-size:14px;line-height:1.65;margin:0;'>
              Insolvencia OS nació en Colombia al ver cómo abogados y equipos dedicados a procesos de insolvencia —especialmente con clientes activos y retirados de las Fuerzas Armadas— perdían horas valiosas revisando manualmente la Rama Judicial, buscando archivos .xlsm en carpetas sueltas y controlando desprendibles de nómina en hojas separadas. Decidimos construir un centro de mando hecho a la medida de esa realidad jurídica.
            </p></div>""",
            unsafe_allow_html=True,
        )
        st.markdown(
            """<div class='v-card'>
            <div class='v-mono'>MISIÓN</div>
            <h4 style='margin:8px 0 8px;'>Devolverle horas estratégicas al abogado</h4>
            <p style='color:#52525B;font-size:14px;line-height:1.65;margin:0;'>
              Automatizar las tareas repetitivas de seguimiento judicial, archivo documental y control mensual para que cada firma dedique su energía a lo que realmente importa: estructurar acuerdos sólidos, cumplir términos y brindar una atención impecable a cada cliente.
            </p></div>""",
            unsafe_allow_html=True,
        )
    with c2:
        st.markdown(
            """<div class='v-card' style='margin-bottom:16px;'>
            <div class='v-mono'>VISIÓN</div>
            <h4 style='margin:8px 0 8px;'>El estándar operativo para insolvencia en Colombia</h4>
            <p style='color:#52525B;font-size:14px;line-height:1.65;margin:0;'>
              Queremos ser la plataforma de referencia para firmas jurídicas y gestores de insolvencia en todo el país, evolucionando constantemente con nuevas fuentes judiciales oficiales, automatización inteligente de documentos y portales claros para que el cliente final también consulte su avance con total transparencia.
            </p></div>""",
            unsafe_allow_html=True,
        )
        st.markdown(
            f"""<div class='v-card'>
            <div class='v-mono'>CÓMO FUNCIONAMOS Y SEGURIDAD</div>
            <h4 style='margin:8px 0 8px;'>Transparencia, respaldo y soporte cercano</h4>
            <p style='color:#52525B;font-size:14px;line-height:1.65;margin:0;'>
              Operamos sobre fuentes públicas oficiales (CPNU de la Rama Judicial), almacenamiento estructurado por firma en Google Drive y protección de acceso con OTP e inactividad de 10 minutos, alineados con buenas prácticas de tratamiento de datos (Ley 1581 de 2012). Y cuando necesitas ayuda, hablas directo con nuestro equipo en el <strong>{WHATSAPP_DISPLAY}</strong>.
            </p></div>""",
            unsafe_allow_html=True,
        )
    _render_footer()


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
            st.link_button(
                f"Activar {nombre} por WhatsApp",
                f"https://wa.me/{WHATSAPP_NUMERO}?text=Hola,%20quiero%20activar%20el%20plan%20{nombre}%20de%20Insolvencia%20OS",
                use_container_width=True,
            )

    st.markdown("<div class='v-section-title' style='font-size:1.55rem !important;margin-top:34px !important;'>Comparativa detallada de planes</div>", unsafe_allow_html=True)
    st.markdown(
        """
        <table class="v-table">
          <thead>
            <tr>
              <th>Característica</th>
              <th>Básico ($149.000)</th>
              <th>Profesional ($349.000)</th>
              <th>Firma ($749.000)</th>
            </tr>
          </thead>
          <tbody>
            <tr><td>Procesos vigilados</td><td>Hasta 100</td><td>Hasta 500</td><td>Hasta 2.000</td></tr>
            <tr><td>Usuarios del equipo</td><td>Hasta 3</td><td>Hasta 10</td><td>Ilimitados</td></tr>
            <tr><td>Consulta automática CPNU</td><td>1× al día (4:00 a. m.)</td><td>3× al día (8:30, 12:30, 5:30)</td><td>2× al día + prioridad</td></tr>
            <tr><td>Resumen diario antes de 8 a. m.</td><td>✓</td><td>✓</td><td>✓</td></tr>
            <tr><td>Correspondencia (.xlsm) en Drive</td><td>✓</td><td>✓</td><td>✓</td></tr>
            <tr><td>Control Desprendibles FF.MM.</td><td>—</td><td>✓</td><td>✓</td></tr>
            <tr><td>Kanban, Agenda y Vencimientos</td><td>Básico</td><td>Completo</td><td>Completo</td></tr>
            <tr><td>Exportar historial / PDFs CPNU</td><td>CSV</td><td>Excel + PDFs</td><td>Excel + PDFs</td></tr>
            <tr><td>Finanzas, Cartera y Auditoría</td><td>—</td><td>Cartera</td><td>Completo + Logs</td></tr>
            <tr><td>Correo respaldo y OTP bancario</td><td>✓</td><td>✓</td><td>✓</td></tr>
            <tr><td>Soporte y carga inicial</td><td>Correo</td><td>WhatsApp</td><td>Prioritario 1 a 1</td></tr>
          </tbody>
        </table>
        """,
        unsafe_allow_html=True,
    )

    st.markdown("<div style='height:24px'></div>", unsafe_allow_html=True)
    with st.container(border=True):
        st.markdown("**Calculadora de plan y ahorro de tiempo**")
        c1, c2 = st.columns(2)
        with c1:
            n_proc = st.slider("¿Cuántos procesos manejas?", 10, 1500, 120, step=10, key="calc_proc")
        with c2:
            n_usr = st.slider("¿Cuántas personas en tu equipo?", 1, 25, 3, key="calc_usr")
        horas_totales = round(n_proc * 3 * 22 / 60) + (n_usr * 6)
        if n_proc <= 100 and n_usr <= 3:
            rec, p_base = "Básico", 149000
        elif n_proc <= 500 and n_usr <= 10:
            rec, p_base = "Profesional", 349000
        else:
            rec, p_base = "Firma", 749000
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Plan sugerido", rec)
        m2.metric("Ahorro mensual", f"{horas_totales} h")
        m3.metric("Costo / proceso", f"${round(p_base / max(1, n_proc)):,.0f}")
        m4.metric("Ahorro anual (17%)", f"${p_base * 2:,.0f}")
    _render_footer()


def _render_recuperacion_otp(mf_mod, leer_tabla_fn, guardar_tabla_fn, cols_usr: list, enviar_email_fn: Callable) -> None:
    st.markdown("<p style='font-size:13.5px;color:#52525B;margin-bottom:10px;'>Si no tienes acceso a tu correo principal, puedes recibir el código OTP en tu correo de respaldo registrado.</p>", unsafe_allow_html=True)
    with st.form("otp_solicitar"):
        cod = st.text_input("Código de firma", key="otp_cod")
        usr = st.text_input("Usuario", key="otp_usr")
        mail = st.text_input("Correo principal o de respaldo registrado", key="otp_mail")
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
                        fila = df_u[m].iloc[0]
                        c_pri = str(fila.get("Email", "") or "").strip().lower()
                        c_res = str(fila.get("Email_Respaldo", "") or "").strip().lower()
                        m_in = mail.strip().lower()
                        if (c_pri or c_res) and m_in not in (c_pri, c_res):
                            st.session_state.firma_ctx = {}
                            st.error("Ese correo no coincide con el principal ni con el de respaldo de esta cuenta.")
                        else:
                            codigo_otp = f"{random.randint(100000, 999999)}"
                            st.session_state["otp_pendiente"] = {
                                "codigo": cod.strip().lower(),
                                "usuario": usr.strip(),
                                "email": mail.strip(),
                                "hash": hashlib.sha256(codigo_otp.encode("utf-8")).hexdigest(),
                                "exp": time.time() + OTP_EXPIRACION_SEG,
                            }
                            html = _html_correo_otp(codigo_otp, "restablecer la contraseña de tu cuenta", usr.strip())
                            ok, msg = enviar_email_fn(mail.strip(), "Código OTP - Recuperación | Insolvencia OS", html, f"Tu código OTP es: {codigo_otp}. No lo compartas con nadie.")
                            if ok:
                                st.success(f"Código OTP enviado a {mail.strip()}. Revisa tu bandeja o spam.")
                            else:
                                st.error(f"No se pudo enviar el correo: {msg}")

    pend = st.session_state.get("otp_pendiente")
    if pend:
        st.markdown("<div style='height:10px'></div>", unsafe_allow_html=True)
        with st.form("otp_verificar"):
            code_in = _campo_otp_estilizado("Código OTP (6 dígitos)", "otp_rec_input")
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
    elif vista == "nosotros":
        _render_nosotros()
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
                  <div style="font-size:1.75rem;font-weight:800;letter-spacing:-0.03em;color:#09090B;">Iniciar sesión</div>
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
        _render_footer()
