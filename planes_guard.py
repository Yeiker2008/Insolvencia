"""
planes_guard.py (v14)
Control REAL de permisos y topes de cupo por plan:
- Basico ($69.900):      100 procesos | 3 usuarios
- Profesional ($189.000): 500 procesos | 10 usuarios
- Firma ($399.000):      ILIMITADOS procesos | ILIMITADOS usuarios
"""

from __future__ import annotations

import streamlit as st

WHATSAPP_NUMERO = "573113775432"

PLANES_CONFIG = {
    "basico": {
        "nombre": "Básico",
        "precio": 69900,
        "max_procesos": 100,
        "max_usuarios": 3,
        "barridos_dia": 1,
        "desprendibles": False,
        "export_excel_pdf": False,
        "carga_masiva": False,
        "prelacion_ley1564": False,
        "alerta_inactividad": False,
        "finanzas_completo": False,
        "auditoria_logs": False,
        "resumen_semanal": False,
    },
    "profesional": {
        "nombre": "Profesional",
        "precio": 189000,
        "max_procesos": 500,
        "max_usuarios": 10,
        "barridos_dia": 3,
        "desprendibles": True,
        "export_excel_pdf": True,
        "carga_masiva": True,
        "prelacion_ley1564": True,
        "alerta_inactividad": True,
        "finanzas_completo": False,
        "auditoria_logs": False,
        "resumen_semanal": False,
    },
    "firma": {
        "nombre": "Firma",
        "precio": 399000,
        "max_procesos": 999999,  # Ilimitados
        "max_usuarios": 999999,  # Ilimitados
        "barridos_dia": 3,
        "desprendibles": True,
        "export_excel_pdf": True,
        "carga_masiva": True,
        "prelacion_ley1564": True,
        "alerta_inactividad": True,
        "finanzas_completo": True,
        "auditoria_logs": True,
        "resumen_semanal": True,
    },
}


def normalizar_plan(nombre_plan: str | None) -> str:
    txt = str(nombre_plan or "Firma").strip().lower()
    if "basi" in txt or "bási" in txt:
        return "basico"
    if "pro" in txt:
        return "profesional"
    return "firma"


def obtener_config_plan(firma_ctx: dict | None = None) -> dict:
    ctx = firma_ctx if firma_ctx is not None else (st.session_state.get("firma_ctx") or {})
    return PLANES_CONFIG[normalizar_plan(ctx.get("plan"))]


def tiene_funcion(clave_funcion: str, firma_ctx: dict | None = None) -> bool:
    if st.session_state.get("es_superadmin"):
        return True
    return bool(obtener_config_plan(firma_ctx).get(clave_funcion, False))


def puede_crear_proceso(total_actual: int) -> bool:
    if st.session_state.get("es_superadmin"):
        return True
    return total_actual < obtener_config_plan()["max_procesos"]


def puede_crear_usuario(total_actual: int) -> bool:
    if st.session_state.get("es_superadmin"):
        return True
    return total_actual < obtener_config_plan()["max_usuarios"]


def mostrar_barra_cupo(actual: int, tipo: str = "procesos") -> None:
    """Muestra visualmente el cupo usado y sugiere subir de plan al acercarse al limite."""
    cfg = obtener_config_plan()
    tope = cfg["max_procesos"] if tipo == "procesos" else cfg["max_usuarios"]
    if tope >= 999999:
        st.caption(f"Plan **{cfg['nombre']}** · {actual} {tipo} registrados (cupo **ilimitado**)")
        return
    pct = min(1.0, actual / max(1, tope))
    st.progress(pct, text=f"Plan {cfg['nombre']}: {actual} / {tope} {tipo} usados")
    if pct >= 0.85:
        prox = "Profesional" if cfg["nombre"] == "Básico" else "Firma (Ilimitado)"
        st.warning(f"Estás cerca del tope de {tope} {tipo}. Sube a **Plan {prox}** para seguir creciendo sin bloqueos.")


def render_bloqueo_plan(titulo_funcion: str, plan_requerido: str) -> None:
    cfg = obtener_config_plan()
    msg = (
        f"Hola,%20mi%20firma%20esta%20en%20Plan%20{cfg['nombre']}%20y%20quiero%20subir%20a%20"
        f"{plan_requerido}%20para%20activar%20{titulo_funcion}."
    )
    with st.container(border=True):
        st.markdown(f"### 🔒 {titulo_funcion}")
        st.markdown(
            f"Tu firma está en **Plan {cfg['nombre']}**. Esta función se activa desde el **Plan {plan_requerido}**."
        )
        st.link_button(
            f"Activar Plan {plan_requerido} por WhatsApp",
            f"https://wa.me/{WHATSAPP_NUMERO}?text={msg}",
            use_container_width=True,
        )
