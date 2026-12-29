"""
nuevos_modulos.py
Modulos integrados con Google Drive para tu app.py:
1. render_selector_tipo_ingreso() -> Divide 'Nuevo' en Caso Nuevo (Viabilidad) vs Ya Radicado (Control)
2. render_modulo_correspondencia() -> Subir, listar y descargar Excel (.xlsm) directo en Google Drive
3. render_modulo_desprendibles()   -> Control mensual de desprendibles FF.MM. directo en Google Drive
4. render_resultado_cpnu_cards()   -> Tarjetas limpias CPNU + paginacion + exporte historial + descarga PDFs
"""

from __future__ import annotations

from planes_guard import tiene_funcion, render_bloqueo_plan

import datetime as dt
import io
import math
from html import escape
from pathlib import Path
from typing import Callable, Optional

import pandas as pd
import streamlit as st

from rama_judicial import descargar_documento_cpnu, obtener_documentos_actuacion

CARPETA_CORRESPONDENCIA = Path("boveda_local/correspondencia")
CARPETA_DESPRENDIBLES = Path("boveda_local/desprendibles")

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
            padding: 14px 18px;
            box-shadow: 0 2px 8px rgba(15, 39, 68, 0.04);
            margin-bottom: 10px;
        }
        .walaw-hero {
            background: linear-gradient(135deg, #0F2744 0%, #1B3B64 100%);
            color: #FFFFFF;
            border-radius: 14px;
            padding: 20px 24px;
            margin-bottom: 16px;
        }
        .walaw-hero h2 { color: #FFFFFF !important; margin: 0 0 4px 0; font-size: 21px; }
        .walaw-hero p { color: #CBD5E1 !important; margin: 0; font-size: 14px; }
        .walaw-fecha {
            display: inline-block;
            background: #EEF2FF;
            color: #0F2744;
            font-size: 12px;
            font-weight: 600;
            padding: 2px 9px;
            border-radius: 999px;
            margin-right: 8px;
        }
        .walaw-doc-badge {
            display: inline-block;
            background: #ECFDF5;
            color: #065F46;
            font-size: 11px;
            font-weight: 600;
            padding: 2px 8px;
            border-radius: 999px;
            margin-left: 6px;
        }
        .walaw-nodoc {
            color: #9CA3AF;
            font-size: 11.5px;
            margin-top: 6px;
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
          <h2>{escape(titulo)}</h2>
          <p>{escape(subtitulo)}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _limpiar_texto_cpnu(val) -> str:
    txt = str(val or "").strip()
    if txt.lower() in ("none", "null", "nan"):
        return ""
    return txt


def _generar_bytes_historial(df_hist: pd.DataFrame) -> tuple[bytes, str, str]:
    """Intenta exportar a Excel (.xlsx); si no esta openpyxl, exporta a CSV."""
    try:
        buf = io.BytesIO()
        with pd.ExcelWriter(buf, engine="openpyxl") as writer:
            df_hist.to_excel(writer, index=False, sheet_name="Actuaciones")
        return (
            buf.getvalue(),
            "xlsx",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
    except Exception:
        return (
            df_hist.to_csv(index=False).encode("utf-8-sig"),
            "csv",
            "text/csv",
        )


def render_resultado_cpnu_cards(res_cpnu: dict, por_pagina: int = 10) -> None:
    """Tarjetas limpias CPNU con paginacion, exporte de historial y descarga de PDFs."""
    inyectar_estilos_walaw()
    rad = _limpiar_texto_cpnu(res_cpnu.get("radicado"))
    id_proc = _limpiar_texto_cpnu(res_cpnu.get("id_proceso"))
    despacho = _limpiar_texto_cpnu(res_cpnu.get("despacho"))

    st.success(f"Proceso encontrado (ID CPNU: {id_proc}) · {despacho}")

    acts = res_cpnu.get("actuaciones") or []
    if not acts:
        st.info("El proceso no registra actuaciones públicas todavía.")
        return

    # Tabla para exportar historial completo
    filas_export = [
        {
            "Radicado": rad,
            "Despacho": despacho,
            "Fecha": _limpiar_texto_cpnu(a.get("fechaActuacion"))[:10],
            "Actuacion": _limpiar_texto_cpnu(a.get("actuacion")),
            "Anotacion": _limpiar_texto_cpnu(a.get("anotacion")),
            "Con_Documento_CPNU": "Si" if a.get("conDocumentos") else "No",
        }
        for a in acts
    ]
    df_export = pd.DataFrame(filas_export)
    data_exp, ext_exp, mime_exp = _generar_bytes_historial(df_export)

    b1, b2 = st.columns([1.6, 1.8])
    with b1:
        st.download_button(
            f"⬇️ Exportar historial ({len(acts)} actuaciones .{ext_exp})",
            data=data_exp,
            file_name=f"historial_{rad or id_proc}.{ext_exp}",
            mime=mime_exp,
            use_container_width=True,
        )
    with b2:
        st.link_button(
            "📰 Ver estados en Publicaciones Procesales",
            "https://publicacionesprocesales.ramajudicial.gov.co/",
            use_container_width=True,
        )

    # Paginacion interactiva
    total = len(acts)
    total_paginas = max(1, math.ceil(total / por_pagina))
    clave_pag = f"cpnu_pag_{id_proc}"
    if clave_pag not in st.session_state:
        st.session_state[clave_pag] = 1
    pag_actual = min(max(1, st.session_state[clave_pag]), total_paginas)

    if total_paginas > 1:
        p1, p2, p3 = st.columns([1, 2, 1])
        with p1:
            if st.button("◀ Anterior", disabled=(pag_actual <= 1), key=f"prev_{id_proc}", use_container_width=True):
                st.session_state[clave_pag] = pag_actual - 1
                st.rerun()
        with p2:
            st.markdown(
                f"<div style='text-align:center;padding-top:6px;color:#374151;font-size:13.5px;'>Página <b>{pag_actual}</b> de <b>{total_paginas}</b> · Total: <b>{total}</b> actuaciones</div>",
                unsafe_allow_html=True,
            )
        with p3:
            if st.button("Siguiente ▶", disabled=(pag_actual >= total_paginas), key=f"next_{id_proc}", use_container_width=True):
                st.session_state[clave_pag] = pag_actual + 1
                st.rerun()
    else:
        st.caption(f"Mostrando las {total} actuaciones registradas en CPNU:")

    inicio = (pag_actual - 1) * por_pagina
    fin = inicio + por_pagina
    lote = acts[inicio:fin]

    for idx, a in enumerate(lote, start=inicio):
        fecha = _limpiar_texto_cpnu(a.get("fechaActuacion"))[:10]
        actuacion = _limpiar_texto_cpnu(a.get("actuacion")) or "Actuación"
        anotacion = _limpiar_texto_cpnu(a.get("anotacion"))
        tiene_docs = bool(a.get("conDocumentos"))
        id_reg_act = a.get("idRegActuacion")

        badge_doc = "<span class='walaw-doc-badge'>📎 Con documento</span>" if tiene_docs else ""
        html_anot = (
            f"<p style='margin:6px 0 0;color:#374151;font-size:13.5px;line-height:1.45;'>{escape(anotacion)}</p>"
            if anotacion
            else ""
        )
        html_nodoc = (
            "" if tiene_docs else "<div class='walaw-nodoc'>Sin archivo PDF adjunto en CPNU</div>"
        )
        st.markdown(
            f"""
            <div class="walaw-card">
              <div>
                <span class="walaw-fecha">{escape(fecha)}</span>
                <strong style="color:#0F2744;font-size:14.5px;">{escape(actuacion)}</strong>
                {badge_doc}
              </div>
              {html_anot}
              {html_nodoc}
            </div>
            """,
            unsafe_allow_html=True,
        )

        if tiene_docs and id_reg_act:
            clave_docs = f"cpnu_docs_{id_reg_act}"
            c1, c2 = st.columns([1.4, 3])
            with c1:
                if st.button("📎 Ver archivos", key=f"btn_docs_{id_reg_act}_{idx}"):
                    with st.spinner("Buscando archivos en Rama Judicial..."):
                        st.session_state[clave_docs] = obtener_documentos_actuacion(id_reg_act)
            if clave_docs in st.session_state:
                docs = st.session_state[clave_docs]
                with c2:
                    if not docs:
                        st.caption("La Rama Judicial no devolvió archivos descargables para esta actuación.")
                    for d_idx, doc in enumerate(docs):
                        id_doc = doc.get("idRegDocumento")
                        nom_doc = _limpiar_texto_cpnu(doc.get("nombre")) or f"documento_{id_doc}.pdf"
                        if id_doc:
                            clave_bin = f"cpnu_bin_{id_doc}"
                            if st.button(f"Preparar descarga: {nom_doc}", key=f"prep_{id_doc}_{d_idx}"):
                                with st.spinner(f"Descargando {nom_doc}..."):
                                    st.session_state[clave_bin] = descargar_documento_cpnu(id_doc)
                            if clave_bin in st.session_state and st.session_state[clave_bin]:
                                st.download_button(
                                    f"⬇️ Guardar {nom_doc}",
                                    data=st.session_state[clave_bin],
                                    file_name=nom_doc,
                                    mime="application/pdf",
                                    key=f"dl_cpnu_{id_doc}_{d_idx}",
                                )


def render_selector_tipo_ingreso() -> str:
    opcion = st.radio(
        "¿Qué tipo de expediente vas a registrar?",
        options=[
            "Caso nuevo (Estudio y Viabilidad)",
            "Ya radicado (Control y Seguimiento)",
        ],
        horizontal=True,
        key="tipo_ingreso_expediente",
    )
    return "ya_radicado" if "Ya radicado" in opcion else "viabilidad"


def render_campos_ya_radicado() -> dict:
    st.markdown("#### Datos del proceso ya radicado")
    c1, c2 = st.columns(2)
    with c1:
        radicado = st.text_input(
            "Número de radicado (23 dígitos)",
            placeholder="Ej: 11001400300120260012300",
            key="yr_radicado",
        )
        juzgado = st.text_input(
            "Juzgado / Despacho",
            placeholder="Ej: Juzgado 12 Civil Municipal de Bogotá",
            key="yr_juzgado",
        )
    with c2:
        fecha_rad = st.date_input("Fecha de radicación", value=dt.date.today(), key="yr_fecha")
        etapa = st.selectbox(
            "Etapa actual del proceso",
            [
                "Admitido",
                "En negociación de deudas",
                "Audiencia programada",
                "Acuerdo firmado",
                "Incumplimiento / Liquidación",
                "Otro",
            ],
            key="yr_etapa",
        )
    ultima_anotacion = st.text_area(
        "Última actuación conocida (opcional)",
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


def _resolver_folder_drive(
    cc: str,
    nom: str,
    nombre_subcarpeta: str,
    obtener_id_fn: Optional[Callable],
    crear_subcarpeta_fn: Optional[Callable] = None,
) -> Optional[str]:
    if obtener_id_fn is None:
        return None
    folder_id = obtener_id_fn(str(cc), nom, nombre_subcarpeta)
    if not folder_id and crear_subcarpeta_fn is not None:
        folder_id = crear_subcarpeta_fn(str(cc), nom, nombre_subcarpeta)
    return folder_id


def render_modulo_correspondencia(
    cedula: str,
    nombre: str,
    obtener_id_subcarpeta_fn: Optional[Callable] = None,
    subir_drive_fn: Optional[Callable] = None,
    listar_drive_fn: Optional[Callable] = None,
    descargar_drive_fn: Optional[Callable] = None,
    crear_subcarpeta_fn: Optional[Callable] = None,
) -> None:
    render_banner_walaw(
        "Correspondencia (.xlsm)",
        f"Estudio, datos y cuentas de {nombre} ({cedula}). Conectado a Google Drive sin alterar tus macros.",
    )

    folder_id = _resolver_folder_drive(
        cedula, nombre, "Correspondencia", obtener_id_subcarpeta_fn, crear_subcarpeta_fn
    )
    usando_drive = bool(folder_id and subir_drive_fn and listar_drive_fn and descargar_drive_fn)

    if not usando_drive:
        st.caption("Modo local temporal (no se encontró subcarpeta 'Correspondencia' en Drive).")

    archivo = st.file_uploader(
        "Sube el archivo Excel (.xlsm o .xlsx)",
        type=["xlsm", "xlsx"],
        key=f"up_corr_{cedula}",
    )

    if archivo is not None:
        if st.button("Guardar en Correspondencia", type="primary", key=f"btn_corr_{cedula}"):
            marca = dt.datetime.now().strftime("%Y%m%d_%H%M")
            nombre_limpio = f"{marca}_{archivo.name}"
            if usando_drive:
                ok = subir_drive_fn(archivo, nombre_limpio, folder_id)
                if ok:
                    st.success(f"Guardado en Google Drive: {nombre_limpio}")
                    st.rerun()
                else:
                    st.error("No se pudo subir el archivo a Google Drive. Intenta de nuevo.")
            else:
                carpeta_cli = CARPETA_CORRESPONDENCIA / f"{cedula}"
                carpeta_cli.mkdir(parents=True, exist_ok=True)
                (carpeta_cli / nombre_limpio).write_bytes(archivo.getbuffer())
                st.success(f"Archivo guardado localmente: {nombre_limpio}")
                st.rerun()

    if usando_drive:
        archivos = sorted(listar_drive_fn(folder_id), key=lambda x: x.get("name", ""), reverse=True)
        if not archivos:
            st.info("Todavía no hay archivos de Correspondencia guardados en Drive para este cliente.")
            return
        st.markdown("#### Versiones guardadas en Google Drive")
        for item in archivos:
            fid = item["id"]
            fname = item["name"]
            c1, c2 = st.columns([4, 1.5])
            with c1:
                st.write(f"📊 **{fname}**")
            with c2:
                clave_bin = f"corr_bin_{fid}"
                if clave_bin not in st.session_state:
                    if st.button("Descargar", key=f"prep_corr_{fid}", use_container_width=True):
                        with st.spinner("Descargando de Drive..."):
                            st.session_state[clave_bin] = descargar_drive_fn(fid)
                        st.rerun()
                else:
                    st.download_button(
                        "⬇️ Guardar",
                        data=st.session_state[clave_bin],
                        file_name=fname,
                        mime="application/vnd.ms-excel.sheet.macroEnabled.12",
                        key=f"dl_corr_{fid}",
                        use_container_width=True,
                    )
    else:
        carpeta_cli = CARPETA_CORRESPONDENCIA / f"{cedula}"
        archivos = sorted(carpeta_cli.glob("*.xls*"), reverse=True) if carpeta_cli.exists() else []
        if not archivos:
            st.info("Todavía no hay archivos de Correspondencia guardados para este cliente.")
            return
        st.markdown("#### Versiones guardadas")
        for f in archivos:
            c1, c2 = st.columns([4, 1.2])
            with c1:
                peso_kb = round(f.stat().st_size / 1024, 1)
                st.write(f"📊 **{f.name}** ({peso_kb} KB)")
            with c2:
                st.download_button(
                    "Descargar",
                    data=f.read_bytes(),
                    file_name=f.name,
                    mime="application/vnd.ms-excel.sheet.macroEnabled.12",
                    key=f"dl_local_{f.name}",
                )


def render_modulo_desprendibles(
    cedula: str,
    nombre: str,
    fuerza: str = "Ejército Nacional",
    obtener_id_subcarpeta_fn: Optional[Callable] = None,
    subir_drive_fn: Optional[Callable] = None,
    listar_drive_fn: Optional[Callable] = None,
    descargar_drive_fn: Optional[Callable] = None,
    crear_subcarpeta_fn: Optional[Callable] = None,
) -> None:
    if not tiene_funcion("desprendibles"):
        render_bloqueo_plan("Control de Desprendibles FF.MM.", "Profesional")
        return

    hoy = dt.date.today()
    fecha_est = FECHAS_PAGO_ACTIVOS_2026.get(hoy.month, "24 al 26 del mes")

    render_banner_walaw(
        "Desprendibles de Pago",
        f"{nombre} ({fuerza}) · Pago habitual activos este mes: {fecha_est}.",
    )

    if "Retirado" in fuerza or "Pensionado" in fuerza:
        st.info("Pensionados (CASUR / CREMIL) manejan calendarios escalonados; valida la fecha exacta en su entidad.")

    folder_id = _resolver_folder_drive(
        cedula, nombre, "Desprendibles", obtener_id_subcarpeta_fn, crear_subcarpeta_fn
    )
    usando_drive = bool(folder_id and subir_drive_fn and listar_drive_fn and descargar_drive_fn)

    c1, c2 = st.columns([1.2, 2.8])
    with c1:
        periodo = st.text_input("Periodo (YYYY-MM)", value=hoy.strftime("%Y-%m"), key=f"per_{cedula}")
    with c2:
        archivo = st.file_uploader(
            "Subir desprendible (PDF, JPG o PNG)",
            type=["pdf", "jpg", "jpeg", "png"],
            key=f"up_desp_{cedula}",
        )

    if st.button("Registrar desprendible", type="primary", key=f"btn_desp_{cedula}"):
        if archivo is None:
            st.warning("Adjunta primero el archivo del desprendible.")
        else:
            nombre_limpio = f"{periodo}_{archivo.name}"
            if usando_drive:
                ok = subir_drive_fn(archivo, nombre_limpio, folder_id)
                if ok:
                    st.success(f"Desprendible {periodo} guardado en Google Drive.")
                    st.rerun()
                else:
                    st.error("No se pudo subir el desprendible a Google Drive.")
            else:
                carpeta = CARPETA_DESPRENDIBLES / str(cedula) / periodo
                carpeta.mkdir(parents=True, exist_ok=True)
                (carpeta / nombre_limpio).write_bytes(archivo.getbuffer())
                st.success(f"Desprendible {periodo} guardado localmente.")
                st.rerun()

    if usando_drive:
        archivos = sorted(listar_drive_fn(folder_id), key=lambda x: x.get("name", ""), reverse=True)
        if not archivos:
            st.info("Aún no hay desprendibles subidos en Google Drive para este cliente.")
            return
        st.markdown("#### Desprendibles guardados en Google Drive")
        for item in archivos:
            fid = item["id"]
            fname = item["name"]
            c1, c2 = st.columns([4, 1.5])
            with c1:
                st.write(f"🧾 **{fname}**")
            with c2:
                clave_bin = f"desp_bin_{fid}"
                if clave_bin not in st.session_state:
                    if st.button("Descargar", key=f"prep_desp_{fid}", use_container_width=True):
                        with st.spinner("Descargando de Drive..."):
                            st.session_state[clave_bin] = descargar_drive_fn(fid)
                        st.rerun()
                else:
                    st.download_button(
                        "⬇️ Guardar",
                        data=st.session_state[clave_bin],
                        file_name=fname,
                        key=f"dl_desp_{fid}",
                        use_container_width=True,
                    )
    else:
        st.caption("Modo local temporal (no se encontró subcarpeta 'Desprendibles' en Drive).")
