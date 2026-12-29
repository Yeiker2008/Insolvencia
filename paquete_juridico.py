"""
paquete_juridico.py
Ampliacion retrocompatible de Insolvencia OS para soportar:
1. Clientes Persona Natural (C.C., C.E., Pasaporte con pais y fechas) y Persona Juridica (NIT + Rep. Legal)
2. 5 categorias de proceso (Insolvencia PNNC, Cartera B2B, Cuota alimentaria, Divorcio/Cesacion, Notarial/Registral)
3. Campos clave por expediente (pre-judicial o con radicado judicial, juzgado/entidad, etapa, abogado, estado reporte)
4. Paquete Documental y Contratos por expediente con checklist visual (Contrato / Pacto Arbitral / Poder / Soportes)
5. Exportador de resumen para el Reporte Diario Operativo
"""

from __future__ import annotations

import datetime as dt
import uuid
from typing import Callable, Dict, List, Optional

import pandas as pd
import streamlit as st

COLS_META = [
    "Cedula",
    "Tipo_Persona",
    "Tipo_Doc",
    "Pais_Emisor",
    "F_Expedicion",
    "F_Vencimiento",
    "Direccion",
    "Ciudad_Depto",
    "Email_Secundario",
    "Rep_Legal_Nombre",
    "Rep_Legal_Doc",
    "Tipo_Proceso",
    "Subcategoria",
    "Estado_Radicacion",
    "Numero_Radicado",
    "Juzgado_Entidad",
    "Etapa_Actual",
    "Abogado_Nombre",
    "Abogado_CC",
    "Abogado_TP",
    "Abogado_Email",
    "Estado_Reporte",
]

COLS_PAQUETE = [
    "ID",
    "Cedula",
    "Categoria",
    "Subtipo",
    "Estado_Firma",
    "Fecha_Firma",
    "Drive_File_ID",
    "Nombre_Archivo",
    "Notas",
]

TIPOS_PROCESO = [
    "Insolvencia de persona natural no comerciante",
    "Gestión, recuperación y cobro de cartera empresarial (B2B)",
    "Derecho de familia — Cuota alimentaria",
    "Derecho de familia — Divorcio / Cesación de efectos civiles",
    "Trámites notariales / registrales",
]

ETAPAS_EXP = [
    "Contractual",
    "Pre-judicial",
    "Conciliación",
    "En trámite judicial",
    "Finalizado",
]

ESTADOS_REPORTE = [
    "Pendiente de cargue",
    "En proceso",
    "Finalizado y cargado en expediente",
]

CATEGORIAS_DOC = [
    "Contrato principal",
    "Anexo pacto arbitral ejecutivo",
    "Poder judicial",
    "Otros soportes / anexos",
]

ESTADOS_FIRMA = ["Borrador", "Pendiente de firma", "Firmado"]

# Datos base de la abogada titular (editable en cada expediente)
ABOGADA_DEFAULT = {
    "nombre": "Claudia Patricia Díaz Moreno",
    "cc": "52.996.158",
    "tp": "396.523",
    "email": "claudiaz.abogada@gmail.com",
}


def leer_meta_seguro(leer_tabla_fn) -> pd.DataFrame:
    try:
        return leer_tabla_fn("expedientes_meta", COLS_META).fillna("")
    except Exception:
        return pd.DataFrame(columns=COLS_META)


def leer_paquete_seguro(leer_tabla_fn) -> pd.DataFrame:
    try:
        return leer_tabla_fn("paquete_documental", COLS_PAQUETE).fillna("")
    except Exception:
        return pd.DataFrame(columns=COLS_PAQUETE)


def render_campos_persona_y_proceso() -> Dict[str, str]:
    """Renderiza los campos extendidos (Persona Natural/Juridica + Proceso + Campos clave) en Nuevo."""
    st.markdown("#### Clasificación del cliente y tipo de proceso")
    c_tp, c_proc = st.columns([1.2, 2.2])
    with c_tp:
        tipo_persona = st.radio(
            "Tipo de cliente",
            ["Persona Natural", "Persona Jurídica"],
            horizontal=True,
            key="pj_tipo_persona",
        )
    with c_proc:
        tipo_proceso = st.selectbox("Categoría del proceso", TIPOS_PROCESO, key="pj_tipo_proceso")

    subcategoria = st.text_input(
        "Subcategoría / trámite conexo (opcional)",
        placeholder="Ej: Conciliación de alimentos, corrección registro civil, liquidación sociedad conyugal",
        key="pj_subcat",
    )

    pais_emisor = "Colombia"
    f_exp = ""
    f_ven = ""
    rep_nom = ""
    rep_doc = ""

    if tipo_persona == "Persona Natural":
        d1, d2, d3 = st.columns([1, 1, 1])
        with d1:
            tipo_doc = st.selectbox("Tipo de documento", ["C.C.", "C.E.", "Pasaporte"], key="pj_tdoc")
        with d2:
            pais_emisor = st.text_input("País emisor", value="Colombia", key="pj_pais")
        with d3:
            mail_sec = st.text_input("Correo secundario (opcional)", key="pj_mail_sec")
        if tipo_doc == "Pasaporte":
            p1, p2 = st.columns(2)
            with p1:
                f_exp = str(st.date_input("Fecha de expedición (pasaporte)", value=dt.date(2019, 12, 10), key="pj_fexp"))
            with p2:
                f_ven = str(st.date_input("Fecha de vencimiento (pasaporte)", value=dt.date(2029, 12, 9), key="pj_fven"))
    else:
        tipo_doc = "NIT"
        j1, j2, j3 = st.columns(3)
        with j1:
            rep_nom = st.text_input("Representante legal (nombre)", key="pj_rep_nom")
        with j2:
            rep_doc = st.text_input("Documento representante legal", key="pj_rep_doc")
        with j3:
            mail_sec = st.text_input("Correo secundario (opcional)", key="pj_mail_sec_pj")

    dir1, dir2 = st.columns(2)
    with dir1:
        direccion = st.text_input("Dirección / domicilio", key="pj_dir")
    with dir2:
        ciudad = st.text_input("Ciudad / departamento", key="pj_ciudad")

    st.markdown("#### Estado procesal y abogado responsable")
    e1, e2, e3 = st.columns(3)
    with e1:
        estado_rad = st.selectbox(
            "Estado de radicación",
            ["Sin radicado (pre-judicial / contractual)", "Con radicado judicial"],
            key="pj_est_rad",
        )
    with e2:
        num_rad = st.text_input("Número de radicado (si ya existe)", placeholder="Sin radicado asignado", key="pj_num_rad")
    with e3:
        etapa = st.selectbox("Etapa actual", ETAPAS_EXP, index=0, key="pj_etapa")

    f1, f2 = st.columns(2)
    with f1:
        juzgado = st.text_input("Juzgado / notaría / entidad (opcional)", key="pj_juzgado")
    with f2:
        est_rep = st.selectbox("Estado reporte operativo", ESTADOS_REPORTE, index=0, key="pj_est_rep")

    a1, a2, a3, a4 = st.columns([1.6, 1, 0.9, 1.5])
    with a1:
        ab_nom = st.text_input("Abogado responsable", value=ABOGADA_DEFAULT["nombre"], key="pj_ab_nom")
    with a2:
        ab_cc = st.text_input("Cédula abogado", value=ABOGADA_DEFAULT["cc"], key="pj_ab_cc")
    with a3:
        ab_tp = st.text_input("T.P.", value=ABOGADA_DEFAULT["tp"], key="pj_ab_tp")
    with a4:
        ab_mail = st.text_input("Correo abogado", value=ABOGADA_DEFAULT["email"], key="pj_ab_mail")

    return {
        "Tipo_Persona": tipo_persona,
        "Tipo_Doc": tipo_doc,
        "Pais_Emisor": pais_emisor.strip(),
        "F_Expedicion": f_exp,
        "F_Vencimiento": f_ven,
        "Direccion": direccion.strip(),
        "Ciudad_Depto": ciudad.strip(),
        "Email_Secundario": mail_sec.strip(),
        "Rep_Legal_Nombre": rep_nom.strip(),
        "Rep_Legal_Doc": rep_doc.strip(),
        "Tipo_Proceso": tipo_proceso,
        "Subcategoria": subcategoria.strip(),
        "Estado_Radicacion": estado_rad,
        "Numero_Radicado": num_rad.strip() or "Sin radicado asignado",
        "Juzgado_Entidad": juzgado.strip(),
        "Etapa_Actual": etapa,
        "Abogado_Nombre": ab_nom.strip(),
        "Abogado_CC": ab_cc.strip(),
        "Abogado_TP": ab_tp.strip(),
        "Abogado_Email": ab_mail.strip(),
        "Estado_Reporte": est_rep,
    }


def render_paquete_documental_ficha(
    cc: str,
    nom: str,
    leer_tabla_fn,
    guardar_tabla_fn,
    obtener_id_subcarpeta_fn: Optional[Callable] = None,
    subir_drive_fn: Optional[Callable] = None,
    crear_subcarpeta_fn: Optional[Callable] = None,
    descargar_drive_fn: Optional[Callable] = None,
) -> None:
    """Checklist visual + subida y control de Contratos, Pacto Arbitral, Poder y Soportes."""
    df_meta = leer_meta_seguro(leer_tabla_fn)
    df_paq = leer_paquete_seguro(leer_tabla_fn)

    meta_cli = df_meta[df_meta["Cedula"].astype(str) == str(cc)] if not df_meta.empty else pd.DataFrame()
    docs_cli = df_paq[df_paq["Cedula"].astype(str) == str(cc)] if not df_paq.empty else pd.DataFrame()

    if not meta_cli.empty:
        m0 = meta_cli.iloc[0]
        st.markdown(
            f"**{m0.get('Tipo_Proceso', 'Insolvencia')}** · Etapa: `{m0.get('Etapa_Actual', 'Pre-judicial')}` · "
            f"Radicado: `{m0.get('Numero_Radicado', 'Sin radicado asignado')}` · "
            f"Reporte: `{m0.get('Estado_Reporte', 'Pendiente de cargue')}`"
        )
        if str(m0.get("Tipo_Persona", "")) == "Persona Jurídica":
            st.caption(f"Persona Jurídica · Rep. Legal: **{m0.get('Rep_Legal_Nombre', '')}** ({m0.get('Rep_Legal_Doc', '')})")
        elif str(m0.get("Tipo_Doc", "")) == "Pasaporte":
            st.caption(f"Extranjero · Pasaporte ({m0.get('Pais_Emisor', '')}) · Vigencia: {m0.get('F_Expedicion', '')} → {m0.get('F_Vencimiento', '')}")

    # Checklist visual obligatorio
    cats_presentes = set(docs_cli["Categoria"].astype(str).tolist()) if not docs_cli.empty else set()
    c1, c2, c3 = st.columns(3)
    c1.markdown(f"**Contrato principal:** {'✔ Cargado' if 'Contrato principal' in cats_presentes else '✘ Pendiente'}")
    c2.markdown(f"**Anexo pacto arbitral:** {'✔ Cargado' if 'Anexo pacto arbitral ejecutivo' in cats_presentes else '✘ Pendiente'}")
    c3.markdown(f"**Poder judicial:** {'✔ Cargado' if 'Poder judicial' in cats_presentes else '✘ Pendiente'}")

    st.markdown("#### Subir documento al paquete")
    with st.form(f"form_paq_{cc}"):
        p1, p2, p3 = st.columns(3)
        with p1:
            cat = st.selectbox("Tipo de documento", CATEGORIAS_DOC)
        with p2:
            subtipo = st.text_input("Subtipo / detalle", placeholder="Ej: Mandato PN, Marco B2B, Poder Ley 2213")
        with p3:
            est_firma = st.selectbox("Estado de firma", ESTADOS_FIRMA, index=2)
        fecha_firma = st.date_input("Fecha documento / firma", value=dt.date.today())
        archivo = st.file_uploader("Archivo PDF o imagen", type=["pdf", "jpg", "jpeg", "png"])
        if st.form_submit_button("Guardar en Paquete Documental"):
            if archivo is None:
                st.warning("Selecciona un archivo primero.")
            else:
                drive_id = ""
                if obtener_id_subcarpeta_fn and subir_drive_fn:
                    fid = obtener_id_subcarpeta_fn(str(cc), nom, "Paquete_Documental")
                    if not fid and crear_subcarpeta_fn:
                        fid = crear_subcarpeta_fn(str(cc), nom, "Paquete_Documental")
                    if fid:
                        ok = subir_drive_fn(archivo, f"{cat[:15]}_{archivo.name}", fid)
                        if ok:
                            drive_id = fid
                nuevo = pd.DataFrame([{
                    "ID": str(uuid.uuid4())[:8],
                    "Cedula": str(cc),
                    "Categoria": cat,
                    "Subtipo": subtipo.strip(),
                    "Estado_Firma": est_firma,
                    "Fecha_Firma": str(fecha_firma),
                    "Drive_File_ID": drive_id,
                    "Nombre_Archivo": archivo.name,
                    "Notas": "",
                }])
                guardar_tabla_fn(pd.concat([df_paq, nuevo], ignore_index=True), "paquete_documental")
                st.success(f"Documento agregado: {archivo.name}")
                st.rerun()

    if not docs_cli.empty:
        st.markdown("#### Documentos registrados en este expediente")
        st.dataframe(
            docs_cli[["Categoria", "Subtipo", "Estado_Firma", "Fecha_Firma", "Nombre_Archivo"]],
            use_container_width=True,
            hide_index=True,
        )


def render_exportador_reporte_diario(df_activos: pd.DataFrame, leer_tabla_fn) -> None:
    """Vista rapida 'Exportar resumen para reporte' con texto listo para copiar."""
    st.markdown("### Exportar resumen para Reporte Diario Operativo")
    df_meta = leer_meta_seguro(leer_tabla_fn)
    df_paq = leer_paquete_seguro(leer_tabla_fn)

    if df_activos.empty:
        st.info("No hay expedientes activos.")
        return

    # Filtro por tipo de proceso
    tipos_disp = ["Todos"] + sorted(set(df_meta["Tipo_Proceso"].astype(str).tolist())) if not df_meta.empty else ["Todos"]
    filtro_tipo = st.selectbox("Filtrar por tipo de proceso", tipos_disp, key="exp_filtro_tipo")

    opciones = []
    for _, r in df_activos.iterrows():
        cc = str(r.get("Cedula", ""))
        nom = str(r.get("Nombre", cc))
        if filtro_tipo != "Todos" and not df_meta.empty:
            mm = df_meta[df_meta["Cedula"].astype(str) == cc]
            if mm.empty or str(mm.iloc[0].get("Tipo_Proceso", "")) != filtro_tipo:
                continue
        opciones.append(f"{cc} - {nom}")

    seleccion = st.multiselect("Selecciona uno o varios expedientes", opciones, default=opciones[:6], key="exp_sel_multi")
    if not seleccion:
        st.caption("Selecciona al menos un expediente para generar el texto.")
        return

    bloques: List[str] = []
    for item in seleccion:
        cc, nom = item.split(" - ", 1)
        mm = df_meta[df_meta["Cedula"].astype(str) == cc] if not df_meta.empty else pd.DataFrame()
        dd = df_paq[df_paq["Cedula"].astype(str) == cc] if not df_paq.empty else pd.DataFrame()

        rad = str(mm.iloc[0].get("Numero_Radicado", "Sin radicado judicial")) if not mm.empty else "Sin radicado judicial"
        t_proc = str(mm.iloc[0].get("Tipo_Proceso", "Insolvencia de persona natural no comerciante")) if not mm.empty else "Insolvencia de persona natural no comerciante"
        est = str(mm.iloc[0].get("Estado_Reporte", "En proceso")) if not mm.empty else "En proceso"
        docs_txt = ", ".join(dd["Categoria"].astype(str).tolist()) if not dd.empty else "Sin documentos cargados"

        bloques.append(
            f"- Cliente: {nom}\n"
            f"  Radicado: {rad}\n"
            f"  Tipo de entregable: {t_proc} ({docs_txt})\n"
            f"  Estado: {est}"
        )

    texto_final = "\n\n".join(bloques)
    st.code(texto_final, language="text")
