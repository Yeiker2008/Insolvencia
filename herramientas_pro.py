"""
herramientas_pro.py
Nuevas herramientas legales de alto valor diferenciadas por plan:
1. Carga masiva de radicados desde CSV/Excel (Profesional+)
2. Calculadora de Prelacion y Propuesta de Pago - Ley 1564 (Profesional+)
3. Detector de expedientes inactivos (+30 / +60 dias sin movimiento) (Profesional+)
4. Generador de mensaje WhatsApp para solicitar desprendible del mes (Todos los planes)
"""

from __future__ import annotations

import datetime as dt
import urllib.parse
import uuid

import pandas as pd
import streamlit as st

from planes_guard import render_bloqueo_plan, tiene_funcion
from rama_judicial import limpiar_radicado


def render_carga_masiva(df_act: pd.DataFrame, guardar_tabla_fn) -> None:
    if not tiene_funcion("carga_masiva"):
        render_bloqueo_plan("Carga masiva de radicados (CSV/Excel)", "Profesional")
        return

    st.markdown("### Carga masiva de radicados")
    st.caption("Sube un CSV o Excel con columnas: `Cedula`, `Radicado`, `Juzgado`, `Tipo` (opcional), `Anotacion` (opcional).")
    archivo = st.file_uploader("Seleccionar archivo CSV o Excel", type=["csv", "xlsx"], key="up_masiva_rad")
    if archivo is not None:
        df_in = pd.read_csv(archivo, dtype=str).fillna("") if archivo.name.endswith(".csv") else pd.read_excel(archivo, dtype=str).fillna("")
        st.dataframe(df_in.head(10), use_container_width=True, hide_index=True)
        if st.button("Importar radicados a vigilancia CPNU", type="primary"):
            nuevos = []
            hoy = dt.date.today().strftime("%Y-%m-%d")
            for _, row in df_in.iterrows():
                rad = limpiar_radicado(row.get("Radicado", ""))
                if len(rad) == 23:
                    nuevos.append({
                        "ID_Act": str(uuid.uuid4())[:8],
                        "Cedula": str(row.get("Cedula", "")),
                        "Fecha": hoy,
                        "Tipo": str(row.get("Tipo", "Carga masiva")),
                        "Juzgado": str(row.get("Juzgado", "")),
                        "Radicado": rad,
                        "Anotacion": str(row.get("Anotacion", "Ingresado por carga masiva.")),
                    })
            if not nuevos:
                st.warning("No se encontraron radicados válidos de 23 dígitos en el archivo.")
            else:
                guardar_tabla_fn(pd.concat([df_act, pd.DataFrame(nuevos)], ignore_index=True), "actuaciones")
                st.success(f"¡{len(nuevos)} radicados agregados a la vigilancia automática CPNU!")
                st.rerun()


def render_prelacion_ley1564() -> None:
    if not tiene_funcion("prelacion_ley1564"):
        render_bloqueo_plan("Calculadora de Prelación (Ley 1564)", "Profesional")
        return

    st.markdown("### Calculadora de Prelación y Propuesta de Pago (Ley 1564)")
    c1, c2 = st.columns(2)
    with c1:
        cuota = st.number_input("Cuota mensual disponible del deudor (COP)", min_value=0, value=1200000, step=100000)
        plazo = st.number_input("Plazo en meses", min_value=1, max_value=120, value=60)
    with c2:
        clase1 = st.number_input("1.ª clase (alimentos, laborales, fiscales)", min_value=0, value=0, step=100000)
        clase3 = st.number_input("3.ª clase (hipotecarios / prendarios)", min_value=0, value=0, step=100000)
        clase5 = st.number_input("5.ª clase (bancos, quirografarios)", min_value=0, value=50000000, step=500000)

    total_deuda = clase1 + clase3 + clase5
    total_ofrecido = cuota * plazo
    pct_cubierto = (total_ofrecido / total_deuda * 100) if total_deuda > 0 else 0
    m1, m2, m3 = st.columns(3)
    m1.metric("Deuda total", f"${total_deuda:,.0f}")
    m2.metric("Total ofrecido", f"${total_ofrecido:,.0f}")
    m3.metric("Cobertura estimada", f"{min(pct_cubierto, 100):.1f}%")

    if total_deuda > 0:
        restante = total_ofrecido
        orden = [("1.ª Clase", clase1), ("3.ª Clase", clase3), ("5.ª Clase", clase5)]
        filas = []
        for nom, val in orden:
            pagado = min(val, restante)
            restante -= pagado
            filas.append({"Clase": nom, "Capital": f"${val:,.0f}", "Cubierto": f"${pagado:,.0f}", "Saldo": f"${max(0, val - pagado):,.0f}"})
        st.dataframe(pd.DataFrame(filas), use_container_width=True, hide_index=True)


def render_alerta_inactividad(df_cli: pd.DataFrame, df_act: pd.DataFrame) -> None:
    if not tiene_funcion("alerta_inactividad"):
        render_bloqueo_plan("Detector de expedientes inactivos (+30/+60 días)", "Profesional")
        return

    st.markdown("### Expedientes sin movimiento reciente")
    dias_umbral = st.slider("Mostrar casos con más de N días sin actuación:", 15, 120, 30, step=5)
    hoy = dt.date.today()
    if df_cli.empty:
        st.info("No hay clientes registrados.")
        return

    filas = []
    for _, cli in df_cli.iterrows():
        if str(cli.get("Estado", "")) != "Activo":
            continue
        cc = str(cli.get("Cedula", ""))
        sub = df_act[df_act["Cedula"].astype(str) == cc] if not df_act.empty else pd.DataFrame()
        if sub.empty:
            filas.append({"Cédula": cc, "Cliente": cli.get("Nombre", cc), "Última actuación": "Sin registros", "Días": "—"})
            continue
        fechas = pd.to_datetime(sub["Fecha"], errors="coerce").dropna()
        if fechas.empty:
            continue
        ultima = fechas.max().date()
        dias = (hoy - ultima).days
        if dias >= dias_umbral:
            filas.append({"Cédula": cc, "Cliente": cli.get("Nombre", cc), "Última actuación": str(ultima), "Días": dias})
    if filas:
        st.dataframe(pd.DataFrame(filas), use_container_width=True, hide_index=True)
    else:
        st.success(f"Todos tus expedientes activos tienen movimiento en los últimos {dias_umbral} días.")


def boton_whatsapp_desprendible(nombre: str, telefono: str, mes_txt: str = "este mes") -> None:
    """Genera boton directo para solicitar el desprendible al cliente por WhatsApp."""
    tel = "".join(ch for ch in str(telefono or "") if ch.isdigit())
    if not tel:
        return
    if not tel.startswith("57"):
        tel = "57" + tel
    msg = f"Hola {nombre}, para mantener al día tu proceso de insolvencia, por favor compártenos el desprendible de pago de {mes_txt} en PDF o foto. ¡Gracias!"
    url = f"https://wa.me/{tel}?text={urllib.parse.quote(msg)}"
    st.link_button("📲 Pedir desprendible por WhatsApp", url, use_container_width=True)
