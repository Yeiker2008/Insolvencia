"""
nuevos_modulos.py
Modulos listos para conectar en tu app.py existente sin reescribir todo:
1. render_selector_tipo_ingreso() -> Divide 'Nuevo' en Caso Nuevo (Viabilidad) vs Ya Radicado (Control)
2. render_modulo_correspondencia() -> Subir, guardar, listar y descargar Excel .xlsm (sin tocar macros)
3. render_modulo_desprendibles()   -> Control mensual de desprendibles Fuerzas Armadas (fechas 2026)
4. render_banner_walaw()           -> Encabezado limpio estilo Walaw para la entrada de la app
"""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from typing import Callable, Optional

import pandas as pd
import streamlit as st

CARPETA_CORRESPONDENCIA = Path("boveda_local/correspondencia")
CARPETA_DESPRENDIBLES = Path("boveda_local/desprendibles")
CONTROL_DESPRENDIBLES_JSON = Path("boveda_local/control_desprendibles.json")

# Fechas de pago nomina personal activo FF.MM. / Policia (Circular No. C20251113000451 - 2026)
FECHAS_PAGO_ACTIVOS_2026 = {
    1: "26 de enero",
    2: "24 de febrero",
    3: "25 de marzo",
    4: "24 de abril",
    5: "26 de mayo",
    6: "24 de junio",
    7: "27 de julio",
    8: "25 de agosto",
    9: "24 de septiembre",
    10: "26 de octubre",
    11: "24 de noviembre",
    12: "22 de diciembre",
}


def inyectar_estilos_walaw() -> None:
    """Aplica estilos CSS limpios inspirados en Walaw (blanco + azul marino)."""
    st.markdown(
        """
        <style>
        .walaw-card {
            background: #FFFFFF;
            border: 1px solid #E5E7EB;
            border-radius: 12px;
            padding: 18px 20px;
            box-shadow: 0 2px 10px rgba(15, 39, 68, 0.05);
            margin-bottom: 14px;
        }
        .walaw-hero {
            background: linear-gradient(135deg, #0F2744 0%, #1B3B64 100%);
            color: #FFFFFF;
            border-radius: 14px;
            padding: 26px 28px;
            margin-bottom: 20px;
        }
        .walaw-hero h2 { color: #FFFFFF !important; margin: 0 0 6px 0; }
        .walaw-hero p { color: #CBD5E1 !important; margin: 0; font-size: 15px; }
        .walaw-badge {
            display: inline-block;
            background: #E0E7FF;
            color: #0F2744;
            padding: 3px 10px;
            border-radius: 999px;
            font-size: 12px;
            font-weight: 600;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_banner_walaw(titulo: str, subtitulo: str) -> None:
    inyectar_estilos_walaw()
    st.markdown(
        f"""
        <div class="walaw-hero">
          <h2>{titulo}</h2>
          <p>{subtitulo}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_selector_tipo_ingreso() -> str:
    """
    Muestra el selector principal para dividir la creacion de personas:
    - 'viabilidad': flujo tradicional (correos, estudio de viabilidad, honorarios)
    - 'ya_radicado': control y seguimiento directo (radicado 23 digitos, juzgado, etapa)
    """
    opcion = st.radio(
        "¿Que tipo de expediente vas a registrar?",
        options=[
            "Caso nuevo (Estudio y Viabilidad)",
            "Ya radicado (Control y Seguimiento)",
        ],
        horizontal=True,
        key="tipo_ingreso_expediente",
    )
    return "ya_radicado" if "Ya radicado" in opcion else "viabilidad"


def render_campos_ya_radicado() -> dict:
    """Campos adicionales cuando el expediente ya esta radicado."""
    st.markdown("#### Datos del proceso ya radicado")
    c1, c2 = st.columns(2)
    with c1:
        radicado = st.text_input(
            "Numero de radicado (23 digitos)",
            placeholder="Ej: 11001400300120260012300",
            key="yr_radicado",
        )
        juzgado = st.text_input(
            "Juzgado / Despacho",
            placeholder="Ej: Juzgado 12 Civil Municipal de Bogota",
            key="yr_juzgado",
        )
    with c2:
        fecha_rad = st.date_input("Fecha de radicacion", value=dt.date.today(), key="yr_fecha")
        etapa = st.selectbox(
            "Etapa actual del proceso",
            [
                "Admitido",
                "En negociacion de deudas",
                "Audiencia programada",
                "Acuerdo firmado",
                "Incumplimiento / Liquidacion",
                "Otro",
            ],
            key="yr_etapa",
        )
    ultima_anotacion = st.text_area(
        "Ultima actuacion conocida (opcional)",
        placeholder="Ej: Auto admisorio notificado el 15/11/2026",
        key="yr_anotacion",
    )
    return {
        "radicado": radicado.strip(),
        "juzgado": juzgado.strip(),
        "fecha_radicacion": str(fecha_rad),
        "etapa": etapa,
        "ultima_anotacion": ultima_anotacion.strip(),
    }


def render_modulo_correspondencia(
    cedula: str,
    nombre: str,
    subir_a_drive_fn: Optional[Callable[[Path, str, str], None]] = None,
) -> None:
    """
    Modulo Correspondencia:
    Permite subir, guardar, listar y descargar archivos Excel (.xlsm / .xlsx)
    sin modificarlos para que las macros VBA permanezcan intactas.
    """
    render_banner_walaw(
        "Correspondencia (.xlsm)",
        f"Archivo de estudio, datos y cuentas para {nombre} ({cedula}). Las macros se conservan intactas.",
    )

    carpeta_cli = CARPETA_CORRESPONDENCIA / f"{cedula}"
    carpeta_cli.mkdir(parents=True, exist_ok=True)

    archivo = st.file_uploader(
        "Sube el archivo Excel (.xlsm o .xlsx)",
        type=["xlsm", "xlsx"],
        key=f"up_corr_{cedula}",
    )

    if archivo is not None:
        if st.button("Guardar en Correspondencia", type="primary", key=f"btn_corr_{cedula}"):
            marca = dt.datetime.now().strftime("%Y%m%d_%H%M")
            nombre_limpio = f"{marca}_{archivo.name}"
            destino = carpeta_cli / nombre_limpio
            destino.write_bytes(archivo.getbuffer())

            if subir_a_drive_fn is not None:
                try:
                    subir_a_drive_fn(destino, str(cedula), nombre)
                except Exception as exc:
                    st.warning(f"Guardado local OK, pero fallo Drive: {exc}")

            st.success(f"Archivo guardado: {nombre_limpio}")
            st.rerun()

    archivos = sorted(carpeta_cli.glob("*.xls*"), reverse=True)
    if not archivos:
        st.info("Todavia no hay archivos de Correspondencia guardados para este cliente.")
        return

    st.markdown("#### Versiones guardadas")
    for f in archivos:
        c1, c2 = st.columns([4, 1])
        with c1:
            peso_kb = round(f.stat().st_size / 1024, 1)
            st.write(f"📄 **{f.name}** ({peso_kb} KB)")
        with c2:
            st.download_button(
                "Descargar",
                data=f.read_bytes(),
                file_name=f.name,
                mime="application/vnd.ms-excel.sheet.macroEnabled.12",
                key=f"dl_{f.name}",
            )


def _cargar_control_desprendibles() -> dict:
    if CONTROL_DESPRENDIBLES_JSON.exists():
        try:
            return json.loads(CONTROL_DESPRENDIBLES_JSON.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def _guardar_control_desprendibles(data: dict) -> None:
    CONTROL_DESPRENDIBLES_JSON.parent.mkdir(parents=True, exist_ok=True)
    CONTROL_DESPRENDIBLES_JSON.write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def render_modulo_desprendibles(
    cedula: str,
    nombre: str,
    fuerza: str = "Ejercito Nacional",
) -> None:
    """
    Control mensual de desprendibles de pago (Fuerzas Armadas de Colombia).
    Muestra la fecha estimada de pago del mes y permite subir PDF/imagen.
    """
    hoy = dt.date.today()
    fecha_est = FECHAS_PAGO_ACTIVOS_2026.get(hoy.month, "24 al 26 del mes")

    render_banner_walaw(
        "Desprendibles de Pago",
        f"{nombre} ({fuerza}) · Pago habitual activos este mes: {fecha_est}.",
    )

    if "Retirado" in fuerza or "Pensionado" in fuerza:
        st.info("Pensionados (CASUR / CREMIL) manejan calendarios escalonados; valida la fecha exacta en su entidad.")

    c1, c2, c3 = st.columns(3)
    with c1:
        periodo = st.text_input("Periodo (YYYY-MM)", value=hoy.strftime("%Y-%m"), key=f"per_{cedula}")
    with c2:
        ingreso_neto = st.number_input("Ingreso neto (COP)", min_value=0, step=50000, key=f"ing_{cedula}")
    with c3:
        descuentos = st.number_input("Descuentos libranza/embargo (COP)", min_value=0, step=50000, key=f"desc_{cedula}")

    archivo = st.file_uploader(
        "Subir desprendible (PDF, JPG o PNG)",
        type=["pdf", "jpg", "jpeg", "png"],
        key=f"up_desp_{cedula}",
    )

    if st.button("Registrar desprendible", type="primary", key=f"btn_desp_{cedula}"):
        if archivo is None:
            st.warning("Adjunta primero el archivo del desprendible.")
        else:
            carpeta = CARPETA_DESPRENDIBLES / str(cedula) / periodo
            carpeta.mkdir(parents=True, exist_ok=True)
            destino = carpeta / archivo.name
            destino.write_bytes(archivo.getbuffer())

            control = _cargar_control_desprendibles()
            control.setdefault(str(cedula), {})[periodo] = {
                "archivo": str(destino),
                "nombre_archivo": archivo.name,
                "ingreso_neto": ingreso_neto,
                "descuentos": descuentos,
                "estado": "Subido",
                "fecha_registro": str(hoy),
            }
            _guardar_control_desprendibles(control)
            st.success(f"Desprendible {periodo} registrado.")
            st.rerun()

    control = _cargar_control_desprendibles().get(str(cedula), {})
    if control:
        st.markdown("#### Historial mensual")
        filas = [
            {
                "Periodo": p,
                "Estado": info.get("estado", "Subido"),
                "Ingreso neto": f"${info.get('ingreso_neto', 0):,.0f}",
                "Descuentos": f"${info.get('descuentos', 0):,.0f}",
                "Archivo": info.get("nombre_archivo", ""),
                "Registrado": info.get("fecha_registro", ""),
            }
            for p, info in sorted(control.items(), reverse=True)
        ]
        st.dataframe(pd.DataFrame(filas), use_container_width=True, hide_index=True)
    else:
        st.info("Aun no hay desprendibles registrados para este cliente.")
