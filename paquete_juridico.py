"""
paquete_juridico.py (v19)
Ampliacion retrocompatible de Insolvencia OS:
1. 9 ramas juridicas (insolvencia, cartera B2B, familia, civil, contractual,
   laboral/prestaciones, notarial/registral, penal/administrativo/constitucional, otro)
2. Control completo de Honorarios (fijo, por etapas, cuota de exito %, forma de pago,
   abonado/pagado y saldo pendiente)
3. Vista adaptativa dentro de la ficha de cada expediente (muestra deudas/acreedores
   SOLO en Insolvencia, cartera en B2B, y vista acorde al proceso en las demas ramas)
4. Carga inteligente por lotes (PDF, JPG, JPEG, PNG) con OCR Tesseract, exclusion
   dinamica del abogado, anti-duplicados en Drive, ACTUALIZACION de honorarios en
   expedientes ya subidos y Reporte Diario directo
"""

from __future__ import annotations

import datetime as dt
import io
import re
import uuid
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

import pandas as pd
import streamlit as st

from extractor_pdfs import agrupar_por_expediente, analizar_pdf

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
    "Modalidad_Honorarios",
    "Valor_Honorarios",
    "Porcentaje_Exito",
    "Forma_Pago",
    "Honorarios_Pagados",
    "Detalle_Proceso",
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
    "Derecho civil / contractual",
    "Derecho laboral / prestaciones sociales",
    "Trámites notariales / registrales",
    "Derecho penal / administrativo / constitucional",
    "Otro proceso jurídico",
]

MODALIDADES_HONORARIOS = ["Fijo", "Por etapas", "Cuota de éxito (%)", "Por definir"]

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

ABOGADA_DEFAULT = {
    "nombre": "Claudia Patricia Díaz Moreno",
    "cc": "52.996.158",
    "tp": "396.523",
    "email": "claudiaz.abogada@gmail.com",
}


def _solo_digitos(txt: Any) -> str:
    return re.sub(r"\D", "", str(txt or ""))


def _doc_key(tipo_doc: str, num_doc: str) -> str:
    return _solo_digitos(num_doc) if tipo_doc != "Pasaporte" else str(num_doc).strip()


def _a_entero(val: Any) -> int:
    d = _solo_digitos(val)
    return int(d) if d else 0


def _fmt_cop(val: Any) -> str:
    n = _a_entero(val)
    return f"${n:,}".replace(",", ".") if n > 0 else "—"


def _es_insolvencia(tipo_proceso: str) -> bool:
    return "insolvencia" in str(tipo_proceso or "").lower()


def _es_cartera_b2b(tipo_proceso: str) -> bool:
    tp = str(tipo_proceso or "").lower()
    return "cartera" in tp or "b2b" in tp


def _resumen_honorarios_corto(mod: str, val: str, pct: str, forma: str) -> str:
    if mod == "Cuota de éxito (%)" and pct:
        return f"{pct} éxito"
    if _a_entero(val) > 0:
        base = _fmt_cop(val)
        return f"{base} ({mod})" if mod == "Por etapas" else base
    if forma:
        return forma
    return "Por definir"


def _detectar_abogados_firma_activa(df_meta: pd.DataFrame) -> Tuple[Set[str], Set[str]]:
    ccs: Set[str] = {_solo_digitos(ABOGADA_DEFAULT["cc"])}
    emails: Set[str] = {ABOGADA_DEFAULT["email"].lower()}

    if not df_meta.empty:
        if "Abogado_CC" in df_meta.columns:
            for c in df_meta["Abogado_CC"].dropna().tolist():
                d = _solo_digitos(c)
                if len(d) >= 5:
                    ccs.add(d)
        if "Abogado_Email" in df_meta.columns:
            for e in df_meta["Abogado_Email"].dropna().tolist():
                em = str(e).strip().lower()
                if "@" in em:
                    emails.add(em)

    for k in ("usuario_email", "correo_usuario", "email_usuario", "user_email", "abogado_email"):
        val = st.session_state.get(k)
        if isinstance(val, str) and "@" in val:
            emails.add(val.strip().lower())
    for k in ("usuario_cc", "abogado_cc", "cedula_usuario", "pj_ab_cc"):
        val = st.session_state.get(k)
        if val:
            d = _solo_digitos(val)
            if len(d) >= 5:
                ccs.add(d)
    pj_mail = st.session_state.get("pj_ab_mail")
    if isinstance(pj_mail, str) and "@" in pj_mail:
        emails.add(pj_mail.strip().lower())

    return ccs, emails


def _asegurar_columnas(df: pd.DataFrame, cols: List[str]) -> pd.DataFrame:
    df_out = df.copy() if df is not None else pd.DataFrame(columns=cols)
    for c in cols:
        if c not in df_out.columns:
            df_out[c] = ""
    return df_out.fillna("")


def leer_meta_seguro(leer_tabla_fn) -> pd.DataFrame:
    try:
        df = leer_tabla_fn("expedientes_meta", COLS_META)
        return _asegurar_columnas(df, COLS_META)
    except Exception:
        return pd.DataFrame(columns=COLS_META)


def leer_paquete_seguro(leer_tabla_fn) -> pd.DataFrame:
    try:
        df = leer_tabla_fn("paquete_documental", COLS_PAQUETE)
        return _asegurar_columnas(df, COLS_PAQUETE)
    except Exception:
        return pd.DataFrame(columns=COLS_PAQUETE)


def _construir_bloque_reporte(nom: str, rad: str, t_proc: str, docs_lista: List[str], est: str, hon_txt: str = "") -> str:
    docs_txt = ", ".join(docs_lista) if docs_lista else "Sin documentos cargados"
    linea_hon = f"\n  Honorarios: {hon_txt}" if hon_txt and hon_txt != "Por definir" else ""
    return (
        f"- Cliente: {nom}\n"
        f"  Radicado: {rad}\n"
        f"  Tipo de entregable: {t_proc} ({docs_txt}){linea_hon}\n"
        f"  Estado: {est}"
    )


def render_campos_persona_y_proceso() -> Dict[str, str]:
    """Formulario compacto adaptado al tipo de cliente, rama juridica y honorarios."""
    st.markdown("#### Clasificación del cliente y proceso")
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

    pais_emisor = "Colombia"
    f_exp = ""
    f_ven = ""
    rep_nom = ""
    rep_doc = ""
    mail_sec = ""

    if tipo_persona == "Persona Natural":
        d1, d2 = st.columns([1, 1.6])
        with d1:
            tipo_doc = st.selectbox("Tipo de documento", ["C.C.", "C.E.", "Pasaporte"], key="pj_tdoc")
        with d2:
            if tipo_doc in ("C.E.", "Pasaporte"):
                pais_emisor = st.text_input("País emisor", value="Estados Unidos" if tipo_doc == "Pasaporte" else "Colombia", key="pj_pais")
            else:
                mail_sec = st.text_input("Correo secundario (opcional)", key="pj_mail_sec")
        if tipo_doc == "Pasaporte":
            p1, p2, p3 = st.columns(3)
            with p1:
                f_exp = str(st.date_input("Expedición pasaporte", value=dt.date(2019, 12, 10), key="pj_fexp"))
            with p2:
                f_ven = str(st.date_input("Vencimiento pasaporte", value=dt.date(2029, 12, 9), key="pj_fven"))
            with p3:
                mail_sec = st.text_input("Correo secundario (opcional)", key="pj_mail_sec_pas")
    else:
        tipo_doc = "NIT"
        j1, j2, j3 = st.columns(3)
        with j1:
            rep_nom = st.text_input("Representante legal", key="pj_rep_nom")
        with j2:
            rep_doc = st.text_input("Cédula rep. legal", key="pj_rep_doc")
        with j3:
            mail_sec = st.text_input("Correo secundario (opcional)", key="pj_mail_sec_pj")

    dir1, dir2, dir3 = st.columns([1.4, 1, 1.2])
    with dir1:
        direccion = st.text_input("Dirección / domicilio (opcional)", key="pj_dir")
    with dir2:
        ciudad = st.text_input("Ciudad / depto (opcional)", key="pj_ciudad")
    with dir3:
        subcategoria = st.text_input("Trámite / detalle conexo (opcional)", placeholder="Ej: contraparte, notaría, pretensión", key="pj_subcat")

    st.markdown("#### Estado procesal")
    e1, e2, e3 = st.columns(3)
    with e1:
        estado_rad = st.selectbox(
            "Estado de radicación",
            ["Sin radicado (pre-judicial / contractual)", "Con radicado judicial"],
            key="pj_est_rad",
        )
    with e2:
        etapa = st.selectbox("Etapa actual", ETAPAS_EXP, index=0, key="pj_etapa")
    with e3:
        est_rep = st.selectbox("Estado reporte operativo", ESTADOS_REPORTE, index=0, key="pj_est_rep")

    num_rad = ""
    juzgado = ""
    if estado_rad == "Con radicado judicial":
        r1, r2 = st.columns(2)
        with r1:
            num_rad = st.text_input("Número de radicado", placeholder="Ej: 2025-019 o 23 dígitos", key="pj_num_rad")
        with r2:
            juzgado = st.text_input("Juzgado / entidad", key="pj_juzgado")

    with st.expander("💰 Honorarios pactados (opcional)", expanded=False):
        h1, h2, h3 = st.columns([1.1, 1.1, 1])
        with h1:
            mod_hon = st.selectbox("Modalidad", MODALIDADES_HONORARIOS, index=0, key="pj_mod_hon")
        with h2:
            if mod_hon == "Cuota de éxito (%)":
                val_hon = ""
                pct_ex = st.text_input("% sobre recaudo", placeholder="Ej: 25%", key="pj_pct_ex")
            else:
                val_hon = st.text_input("Valor pactado (COP)", placeholder="Ej: 6000000", key="pj_val_hon")
                pct_ex = ""
        with h3:
            hon_pag = st.text_input("Ya pagado / abonado", value="0", key="pj_hon_pag")
        forma_pago = st.text_input("Forma de pago", placeholder="Ej: 12 cuotas mensuales de $500.000", key="pj_forma_pago")

    with st.expander(f"Abogado responsable: {ABOGADA_DEFAULT['nombre']} (clic para cambiar)", expanded=False):
        a1, a2, a3, a4 = st.columns([1.6, 1, 0.9, 1.5])
        with a1:
            ab_nom = st.text_input("Nombre", value=ABOGADA_DEFAULT["nombre"], key="pj_ab_nom")
        with a2:
            ab_cc = st.text_input("Cédula", value=ABOGADA_DEFAULT["cc"], key="pj_ab_cc")
        with a3:
            ab_tp = st.text_input("T.P.", value=ABOGADA_DEFAULT["tp"], key="pj_ab_tp")
        with a4:
            ab_mail = st.text_input("Correo", value=ABOGADA_DEFAULT["email"], key="pj_ab_mail")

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
        "Modalidad_Honorarios": mod_hon,
        "Valor_Honorarios": _solo_digitos(val_hon),
        "Porcentaje_Exito": pct_ex.strip(),
        "Forma_Pago": forma_pago.strip(),
        "Honorarios_Pagados": _solo_digitos(hon_pag),
        "Detalle_Proceso": "",
    }


def _crear_archivo_en_memoria(nombre: str, data: bytes):
    buf = io.BytesIO(data)
    buf.name = nombre
    return buf


def render_carga_inteligente_pdfs(
    df_cli: pd.DataFrame,
    leer_tabla_fn,
    guardar_tabla_fn,
    estructurar_carpetas_fn: Optional[Callable] = None,
    obtener_id_subcarpeta_fn: Optional[Callable] = None,
    subir_drive_fn: Optional[Callable] = None,
    crear_subcarpeta_fn: Optional[Callable] = None,
) -> None:
    """Sube PDFs o fotos (JPG/JPEG/PNG), extrae cliente + rama + honorarios y actualiza expedientes ya subidos."""
    st.markdown("#### Carga inteligente por lotes (PDFs y fotos escaneadas)")
    st.caption(
        "Sube contratos, anexos, poderes o fotos (`PDF`, `JPG`, `PNG`). "
        "Lee **rama del derecho**, **honorarios pactados** y **forma de pago** automáticamente. "
        "Si un expediente ya existe, puedes **actualizarle los honorarios y la rama** sin duplicar archivos en Drive."
    )

    archivos = st.file_uploader(
        "Arrastra o selecciona tus archivos",
        type=["pdf", "jpg", "jpeg", "png"],
        accept_multiple_files=True,
        key="ci_uploader_lote",
    )

    if not archivos:
        ultimo_rep = st.session_state.get("ci_ultimo_reporte", "")
        if ultimo_rep:
            with st.expander("📋 Último Reporte Diario generado (listo para copiar)", expanded=True):
                st.code(ultimo_rep, language="text")
                if st.button("Limpiar resumen", key="ci_btn_limpiar_rep"):
                    st.session_state["ci_ultimo_reporte"] = ""
                    st.rerun()
        return

    df_meta = leer_meta_seguro(leer_tabla_fn)
    df_paq = leer_paquete_seguro(leer_tabla_fn)

    ab_ccs, ab_emails = _detectar_abogados_firma_activa(df_meta)

    with st.spinner("Leyendo documentos, ramas y honorarios (digital / OCR)..."):
        blobs: Dict[str, bytes] = {}
        resultados: List[Dict[str, Any]] = []
        for f in archivos:
            data = f.getvalue()
            blobs[f.name] = data
            resultados.append(
                analizar_pdf(
                    f.name,
                    data,
                    abogados_cc_excluir=ab_ccs,
                    abogados_email_excluir=ab_emails,
                )
            )

    grupos = agrupar_por_expediente(resultados)
    identificados = [g for g in grupos if not g.get("sin_texto")]
    sin_leer = [g for g in grupos if g.get("sin_texto")]

    paq_existentes = set(
        (str(r.get("Cedula", "")).strip(), str(r.get("Nombre_Archivo", "")).strip())
        for _, r in df_paq.iterrows()
    ) if not df_paq.empty else set()

    total_ya_subidos = 0
    filas_prev = []
    for g in identificados:
        doc_limpio = _doc_key(g.get("tipo_doc", "C.C."), g.get("documento", ""))
        archs = g.get("archivos", [])
        ya_estan = [a for a in archs if (doc_limpio, a) in paq_existentes]
        total_ya_subidos += len(ya_estan)
        if len(ya_estan) == len(archs) and len(archs) > 0:
            estado_drive = "Ya cargado (actualiza datos)"
        elif len(ya_estan) > 0:
            estado_drive = f"{len(ya_estan)}/{len(archs)} ya en Drive"
        else:
            estado_drive = "Nuevo"

        hon_txt = _resumen_honorarios_corto(
            g.get("modalidad_honorarios", "Por definir"),
            g.get("valor_honorarios", ""),
            g.get("porcentaje_exito", ""),
            g.get("forma_pago", ""),
        )
        metodos_unicos = ", ".join(dict.fromkeys(g.get("metodos", ["Digital"])))
        filas_prev.append({
            "Estado": estado_drive,
            "Lectura": metodos_unicos,
            "Cliente": g.get("nombre_cliente") or "(sin nombre)",
            "Documento": f"{g.get('tipo_doc', 'C.C.')} {g.get('documento', '')}",
            "Rama / Proceso": g.get("tipo_proceso", ""),
            "Honorarios": hon_txt,
            "Forma de pago": g.get("forma_pago", ""),
        })

    cant_ocr = sum(1 for r in resultados if r.get("metodo_lectura") == "OCR")
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Archivos leídos", len(resultados))
    m2.metric("Expedientes únicos", len(identificados))
    m3.metric("Leídos con OCR", cant_ocr)
    m4.metric("Ya estaban en Drive", total_ya_subidos)

    if total_ya_subidos > 0:
        st.info(
            f"Detecté **{total_ya_subidos}** archivo(s) que ya estaban cargados. "
            "No se duplicarán en Drive, pero sí puedes **actualizar sus honorarios y rama** con el botón de abajo."
        )

    if filas_prev:
        st.dataframe(pd.DataFrame(filas_prev), use_container_width=True, hide_index=True)

    asignaciones_manuales: Dict[str, str] = {}
    if sin_leer:
        st.warning(
            f"{len(sin_leer)} archivo(s) no dejaron leer el número de documento ni con OCR. "
            "Puedes asignarlo a uno de los expedientes detectados en este lote u omitirlo."
        )
        opciones_dinamicas = ["Omitir por ahora"] + [
            f"{g['documento']} — {g.get('nombre_cliente') or g['documento']}" for g in identificados
        ]
        for idx, s in enumerate(sin_leer):
            eleccion = st.selectbox(
                f"Asignar `{s['nombre_archivo']}` ({s.get('categoria_doc', 'Otros soportes / anexos')})",
                opciones_dinamicas,
                key=f"ci_asig_{idx}_{s['nombre_archivo']}",
            )
            if eleccion != "Omitir por ahora":
                asignaciones_manuales[s["nombre_archivo"]] = eleccion.split(" — ", 1)[0].strip()

    if not identificados:
        st.info("No se pudo extraer ningún documento de identificación válido de los archivos subidos.")
        return

    c_opt1, c_opt2 = st.columns(2)
    actualizar_existentes = c_opt1.checkbox(
        "Actualizar honorarios y rama en expedientes ya registrados",
        value=True,
        key="ci_chk_upd_meta",
    )
    resubir = False
    if total_ya_subidos > 0:
        resubir = c_opt2.checkbox(
            "Volver a subir a Drive archivos ya existentes",
            value=False,
            key="ci_chk_resubir",
        )

    if st.button("Registrar / actualizar expedientes y honorarios", type="primary", key="ci_btn_registrar"):
        ceds_existentes = set(_solo_digitos(c) for c in df_cli.get("Cedula", pd.Series(dtype=str)).tolist())
        df_meta = _asegurar_columnas(df_meta, COLS_META)
        mapa_meta_idx = {
            _solo_digitos(row.get("Cedula", "")): idx for idx, row in df_meta.iterrows()
        }

        nuevos_cli = []
        nuevos_meta = []
        actualizados_meta = 0
        nuevos_paq = []
        bloques_reporte = []
        omitidos = 0
        hoy = str(dt.date.today())

        mapa_grupos = {g["documento"]: dict(g) for g in identificados}
        for s in sin_leer:
            dest = asignaciones_manuales.get(s["nombre_archivo"])
            if dest and dest in mapa_grupos:
                mapa_grupos[dest]["archivos"] = list(mapa_grupos[dest]["archivos"]) + [s["nombre_archivo"]]
                mapa_grupos[dest]["categorias"] = list(mapa_grupos[dest]["categorias"]) + [s["categoria_doc"]]

        with st.spinner("Guardando expedientes, honorarios y soportes nuevos..."):
            for doc_id, g in mapa_grupos.items():
                doc_limpio = _doc_key(g.get("tipo_doc", "C.C."), doc_id)
                doc_dig = _solo_digitos(doc_limpio)
                nom_cli = g.get("nombre_cliente") or f"Cliente {doc_limpio}"
                est_rad = "Con radicado judicial" if g.get("radicado") != "Sin radicado asignado" else "Sin radicado (pre-judicial / contractual)"
                etapa_ini = "En trámite judicial" if est_rad == "Con radicado judicial" else "Contractual"

                # 1. Cliente base (solo si no existe)
                if doc_dig not in ceds_existentes:
                    fila_cli = {col: "" for col in df_cli.columns} if not df_cli.empty else {}
                    fila_cli.update({
                        "Cedula": doc_limpio,
                        "Nombre": nom_cli,
                        "Email": g.get("email_principal", ""),
                        "Telefono": g.get("telefono", ""),
                        "Estado": "Activo",
                        "Senal": "0",
                    })
                    for col_num in ("Deuda", "Honorarios", "Pagado", "Cuota", "Score"):
                        if col_num in fila_cli and not str(fila_cli[col_num]).strip():
                            fila_cli[col_num] = "0"
                    nuevos_cli.append(fila_cli)
                    ceds_existentes.add(doc_dig)

                # 2. Metadatos + Honorarios (crear o actualizar existente)
                hon_fields = {
                    "Tipo_Proceso": g.get("tipo_proceso", TIPOS_PROCESO[-1]),
                    "Modalidad_Honorarios": g.get("modalidad_honorarios", "Por definir"),
                    "Valor_Honorarios": g.get("valor_honorarios", ""),
                    "Porcentaje_Exito": g.get("porcentaje_exito", ""),
                    "Forma_Pago": g.get("forma_pago", ""),
                }
                if doc_dig in mapa_meta_idx:
                    if actualizar_existentes:
                        idx_m = mapa_meta_idx[doc_dig]
                        df_meta.at[idx_m, "Tipo_Proceso"] = hon_fields["Tipo_Proceso"]
                        if hon_fields["Modalidad_Honorarios"] != "Por definir":
                            df_meta.at[idx_m, "Modalidad_Honorarios"] = hon_fields["Modalidad_Honorarios"]
                        for k_h in ("Valor_Honorarios", "Porcentaje_Exito", "Forma_Pago"):
                            if hon_fields[k_h]:
                                df_meta.at[idx_m, k_h] = hon_fields[k_h]
                        if g.get("radicado") != "Sin radicado asignado":
                            df_meta.at[idx_m, "Numero_Radicado"] = g["radicado"]
                            df_meta.at[idx_m, "Estado_Radicacion"] = "Con radicado judicial"
                        if g.get("juzgado"):
                            df_meta.at[idx_m, "Juzgado_Entidad"] = g["juzgado"]
                        actualizados_meta += 1
                else:
                    nuevos_meta.append({
                        "Cedula": doc_limpio,
                        "Tipo_Persona": g.get("tipo_persona", "Persona Natural"),
                        "Tipo_Doc": g.get("tipo_doc", "C.C."),
                        "Pais_Emisor": g.get("pais_emisor", "Colombia"),
                        "F_Expedicion": "",
                        "F_Vencimiento": "",
                        "Direccion": "",
                        "Ciudad_Depto": "",
                        "Email_Secundario": g.get("email_secundario", ""),
                        "Rep_Legal_Nombre": g.get("rep_legal_nombre", ""),
                        "Rep_Legal_Doc": g.get("rep_legal_doc", ""),
                        "Tipo_Proceso": hon_fields["Tipo_Proceso"],
                        "Subcategoria": "",
                        "Estado_Radicacion": est_rad,
                        "Numero_Radicado": g.get("radicado", "Sin radicado asignado"),
                        "Juzgado_Entidad": g.get("juzgado", ""),
                        "Etapa_Actual": etapa_ini,
                        "Abogado_Nombre": st.session_state.get("pj_ab_nom") or ABOGADA_DEFAULT["nombre"],
                        "Abogado_CC": st.session_state.get("pj_ab_cc") or ABOGADA_DEFAULT["cc"],
                        "Abogado_TP": st.session_state.get("pj_ab_tp") or ABOGADA_DEFAULT["tp"],
                        "Abogado_Email": st.session_state.get("pj_ab_mail") or ABOGADA_DEFAULT["email"],
                        "Estado_Reporte": "Finalizado y cargado en expediente",
                        "Modalidad_Honorarios": hon_fields["Modalidad_Honorarios"],
                        "Valor_Honorarios": hon_fields["Valor_Honorarios"],
                        "Porcentaje_Exito": hon_fields["Porcentaje_Exito"],
                        "Forma_Pago": hon_fields["Forma_Pago"],
                        "Honorarios_Pagados": "0",
                        "Detalle_Proceso": "",
                    })
                    mapa_meta_idx[doc_dig] = -1

                # 3. Archivos nuevos a Drive
                archs_g = list(zip(g.get("archivos", []), g.get("categorias", [])))
                archs_pendientes = archs_g if resubir else [
                    (na, ca) for na, ca in archs_g if (doc_limpio, na) not in paq_existentes
                ]
                omitidos += len(archs_g) - len(archs_pendientes)

                fid_paq = ""
                if archs_pendientes:
                    if estructurar_carpetas_fn:
                        try:
                            estructurar_carpetas_fn(doc_limpio, nom_cli)
                        except Exception:
                            pass
                    if obtener_id_subcarpeta_fn:
                        try:
                            fid_paq = obtener_id_subcarpeta_fn(doc_limpio, nom_cli, "Paquete_Documental") or ""
                            if not fid_paq and crear_subcarpeta_fn:
                                fid_paq = crear_subcarpeta_fn(doc_limpio, nom_cli, "Paquete_Documental") or ""
                        except Exception:
                            fid_paq = ""

                for nom_arch, cat_arch in archs_pendientes:
                    drive_id = ""
                    if fid_paq and subir_drive_fn and nom_arch in blobs:
                        try:
                            archivo_mem = _crear_archivo_en_memoria(nom_arch, blobs[nom_arch])
                            if subir_drive_fn(archivo_mem, f"{cat_arch[:15]}_{nom_arch}", fid_paq):
                                drive_id = fid_paq
                        except Exception:
                            pass
                    nuevos_paq.append({
                        "ID": str(uuid.uuid4())[:8],
                        "Cedula": doc_limpio,
                        "Categoria": cat_arch,
                        "Subtipo": "Carga inteligente",
                        "Estado_Firma": "Firmado",
                        "Fecha_Firma": hoy,
                        "Drive_File_ID": drive_id,
                        "Nombre_Archivo": nom_arch,
                        "Notas": "",
                    })
                    paq_existentes.add((doc_limpio, nom_arch))

                hon_res = _resumen_honorarios_corto(
                    hon_fields["Modalidad_Honorarios"],
                    hon_fields["Valor_Honorarios"],
                    hon_fields["Porcentaje_Exito"],
                    hon_fields["Forma_Pago"],
                )
                bloques_reporte.append(
                    _construir_bloque_reporte(
                        nom=nom_cli,
                        rad=g.get("radicado", "Sin radicado asignado"),
                        t_proc=hon_fields["Tipo_Proceso"],
                        docs_lista=list(dict.fromkeys(g.get("categorias", []))),
                        est="Finalizado y cargado en expediente",
                        hon_txt=hon_res,
                    )
                )

        if nuevos_cli:
            guardar_tabla_fn(pd.concat([df_cli, pd.DataFrame(nuevos_cli)], ignore_index=True), "clientes")
        if nuevos_meta or actualizados_meta > 0:
            df_meta_final = pd.concat([df_meta, pd.DataFrame(nuevos_meta)], ignore_index=True) if nuevos_meta else df_meta
            guardar_tabla_fn(df_meta_final, "expedientes_meta")
        if nuevos_paq:
            guardar_tabla_fn(pd.concat([df_paq, pd.DataFrame(nuevos_paq)], ignore_index=True), "paquete_documental")

        st.session_state["ci_ultimo_reporte"] = "\n\n".join(bloques_reporte)

        msg = (
            f"Listo: {len(nuevos_cli)} nuevo(s), {actualizados_meta} actualizado(s) con honorarios/rama "
            f"y {len(nuevos_paq)} documento(s) subidos."
        )
        if omitidos > 0:
            msg += f" ({omitidos} ya estaban en Drive y no se duplicaron.)"
        st.success(msg)

    if st.session_state.get("ci_ultimo_reporte"):
        st.markdown("#### 📋 Reporte Diario listo para copiar (WhatsApp / correo)")
        st.code(st.session_state["ci_ultimo_reporte"], language="text")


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
    """Vista adaptativa por rama juridica + Control de Honorarios + Paquete Documental."""
    df_meta = leer_meta_seguro(leer_tabla_fn)
    df_paq = leer_paquete_seguro(leer_tabla_fn)

    mask_meta = df_meta["Cedula"].astype(str).apply(_solo_digitos) == _solo_digitos(cc) if not df_meta.empty else pd.Series(dtype=bool)
    meta_cli = df_meta[mask_meta] if not df_meta.empty else pd.DataFrame()
    docs_cli = df_paq[df_paq["Cedula"].astype(str).apply(_solo_digitos) == _solo_digitos(cc)] if not df_paq.empty else pd.DataFrame()

    m0 = meta_cli.iloc[0].to_dict() if not meta_cli.empty else {}
    tipo_proc = str(m0.get("Tipo_Proceso") or "Insolvencia de persona natural no comerciante")
    etapa_act = str(m0.get("Etapa_Actual") or "Contractual")
    rad_act = str(m0.get("Numero_Radicado") or "Sin radicado asignado")
    juz_act = str(m0.get("Juzgado_Entidad") or "")

    # 1. Encabezado adaptativo acorde a la rama (no habla de acreedores si es familia/civil/notaria)
    st.markdown(f"**{tipo_proc}** · Etapa: `{etapa_act}` · Radicado: `{rad_act}`")
    if _es_insolvencia(tipo_proc):
        st.caption("Modo Insolvencia: este expediente sí usa el módulo de **Acreedores / Deudas**.")
    elif _es_cartera_b2b(tipo_proc):
        st.caption("Modo Cobro de Cartera B2B: enfocado en **deudores, recaudo y comisión %** (sin deudas personales).")
    else:
        info_extra = f" · Entidad/Juzgado: **{juz_act}**" if juz_act else ""
        st.caption(f"Modo **{tipo_proc.split('—')[0].strip()}**: enfocado en trámite, etapas, documentos y honorarios{info_extra}.")

    if str(m0.get("Tipo_Persona", "")) == "Persona Jurídica":
        st.caption(f"Persona Jurídica · Rep. Legal: **{m0.get('Rep_Legal_Nombre', '')}** ({m0.get('Rep_Legal_Doc', '')})")
    elif str(m0.get("Tipo_Doc", "")) == "Pasaporte":
        st.caption(f"Extranjero · Pasaporte ({m0.get('Pais_Emisor', '')}) · Vigencia: {m0.get('F_Expedicion', '')} → {m0.get('F_Vencimiento', '')}")

    # 2. Tarjeta de Honorarios del expediente + editor rapido
    mod_h = str(m0.get("Modalidad_Honorarios") or "Por definir")
    val_h = _a_entero(m0.get("Valor_Honorarios"))
    pct_h = str(m0.get("Porcentaje_Exito") or "")
    pag_h = _a_entero(m0.get("Honorarios_Pagados"))
    forma_h = str(m0.get("Forma_Pago") or "")
    saldo_h = max(0, val_h - pag_h) if val_h > 0 else 0

    h1, h2, h3, h4 = st.columns(4)
    h1.metric("Modalidad", mod_h)
    h2.metric("Pactado", pct_h if mod_h == "Cuota de éxito (%)" and pct_h else _fmt_cop(val_h))
    h3.metric("Pagado / Abonado", _fmt_cop(pag_h) if pag_h > 0 else "$0")
    h4.metric("Saldo pendiente", "Según recaudo" if mod_h == "Cuota de éxito (%)" else _fmt_cop(saldo_h))
    if forma_h:
        st.caption(f"Forma de pago: **{forma_h}**")

    with st.expander("Editar rama, radicado y honorarios de este expediente", expanded=False):
        with st.form(f"form_hon_{cc}"):
            eh1, eh2 = st.columns(2)
            idx_tp = TIPOS_PROCESO.index(tipo_proc) if tipo_proc in TIPOS_PROCESO else len(TIPOS_PROCESO) - 1
            nuevo_tp = eh1.selectbox("Rama / tipo de proceso", TIPOS_PROCESO, index=idx_tp)
            idx_et = ETAPAS_EXP.index(etapa_act) if etapa_act in ETAPAS_EXP else 0
            nueva_et = eh2.selectbox("Etapa actual", ETAPAS_EXP, index=idx_et)

            er1, er2 = st.columns(2)
            nuevo_rad = er1.text_input("Radicado", value=rad_act)
            nuevo_juz = er2.text_input("Juzgado / notaría / entidad", value=juz_act)

            em1, em2, em3 = st.columns(3)
            idx_mh = MODALIDADES_HONORARIOS.index(mod_h) if mod_h in MODALIDADES_HONORARIOS else 3
            n_mod = em1.selectbox("Modalidad honorarios", MODALIDADES_HONORARIOS, index=idx_mh)
            n_val = em2.text_input("Valor pactado (COP)", value=str(val_h) if val_h > 0 else "")
            n_pag = em3.text_input("Pagado / abonado (COP)", value=str(pag_h) if pag_h > 0 else "0")

            ef1, ef2 = st.columns([1, 2])
            n_pct = ef1.text_input("% éxito (si aplica)", value=pct_h, placeholder="Ej: 25%")
            n_forma = ef2.text_input("Forma de pago", value=forma_h, placeholder="Ej: 12 cuotas de $500.000")
            n_det = st.text_input("Notas / detalle específico de la rama", value=str(m0.get("Detalle_Proceso") or ""))

            if st.form_submit_button("Guardar cambios del expediente"):
                campos_upd = {
                    "Tipo_Proceso": nuevo_tp,
                    "Etapa_Actual": nueva_et,
                    "Numero_Radicado": nuevo_rad.strip() or "Sin radicado asignado",
                    "Juzgado_Entidad": nuevo_juz.strip(),
                    "Modalidad_Honorarios": n_mod,
                    "Valor_Honorarios": _solo_digitos(n_val),
                    "Porcentaje_Exito": n_pct.strip(),
                    "Forma_Pago": n_forma.strip(),
                    "Honorarios_Pagados": _solo_digitos(n_pag),
                    "Detalle_Proceso": n_det.strip(),
                }
                if not meta_cli.empty:
                    idx_row = meta_cli.index[0]
                    for k_u, v_u in campos_upd.items():
                        df_meta.at[idx_row, k_u] = v_u
                else:
                    fila_nueva = {c: "" for c in COLS_META}
                    fila_nueva["Cedula"] = str(cc)
                    fila_nueva.update(campos_upd)
                    df_meta = pd.concat([df_meta, pd.DataFrame([fila_nueva])], ignore_index=True)
                guardar_tabla_fn(df_meta, "expedientes_meta")
                st.success("Expediente y honorarios actualizados.")
                st.rerun()

    # 3. Checklist visual del paquete documental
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
    """Vista rapida 'Exportar resumen para reporte' con texto listo para copiar (incluye honorarios)."""
    st.markdown("### Exportar resumen para Reporte Diario Operativo")
    df_meta = leer_meta_seguro(leer_tabla_fn)
    df_paq = leer_paquete_seguro(leer_tabla_fn)

    if df_activos.empty:
        st.info("No hay expedientes activos.")
        return

    tipos_disp = ["Todos"] + sorted(set(t for t in df_meta["Tipo_Proceso"].astype(str).tolist() if t)) if not df_meta.empty else ["Todos"]
    filtro_tipo = st.selectbox("Filtrar por rama / proceso", tipos_disp, key="exp_filtro_tipo")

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
        t_proc = str(mm.iloc[0].get("Tipo_Proceso", "Otro proceso jurídico")) if not mm.empty else "Otro proceso jurídico"
        est = str(mm.iloc[0].get("Estado_Reporte", "En proceso")) if not mm.empty else "En proceso"
        hon_txt = ""
        if not mm.empty:
            hon_txt = _resumen_honorarios_corto(
                str(mm.iloc[0].get("Modalidad_Honorarios", "Por definir")),
                str(mm.iloc[0].get("Valor_Honorarios", "")),
                str(mm.iloc[0].get("Porcentaje_Exito", "")),
                str(mm.iloc[0].get("Forma_Pago", "")),
            )
        docs_lista = dd["Categoria"].astype(str).tolist() if not dd.empty else []

        bloques.append(_construir_bloque_reporte(nom, rad, t_proc, docs_lista, est, hon_txt))

    st.code("\n\n".join(bloques), language="text")


def es_expediente_insolvencia(cc: str, leer_tabla_fn) -> bool:
    """Devuelve True si el expediente es de Insolvencia PNNC o aun no tiene rama registrada."""
    df_meta = leer_meta_seguro(leer_tabla_fn)
    if df_meta.empty:
        return True
    mask = df_meta["Cedula"].astype(str).apply(_solo_digitos) == _solo_digitos(cc)
    if not mask.any():
        return True
    tp = str(df_meta[mask].iloc[0].get("Tipo_Proceso") or "").strip()
    if not tp:
        return True
    return _es_insolvencia(tp)


def render_resumen_ficha360_adaptativo(cc: str, nom: str, leer_tabla_fn, guardar_tabla_fn, num_actuaciones: int = 0) -> None:
    """Resumen principal de Ficha 360 para expedientes NO-Insolvencia (sin Deudas/Acreedores)."""
    df_meta = leer_meta_seguro(leer_tabla_fn)
    df_paq = leer_paquete_seguro(leer_tabla_fn)

    mask = df_meta["Cedula"].astype(str).apply(_solo_digitos) == _solo_digitos(cc) if not df_meta.empty else pd.Series(dtype=bool)
    meta_cli = df_meta[mask] if not df_meta.empty else pd.DataFrame()
    docs_cli = df_paq[df_paq["Cedula"].astype(str).apply(_solo_digitos) == _solo_digitos(cc)] if not df_paq.empty else pd.DataFrame()

    m0 = meta_cli.iloc[0].to_dict() if not meta_cli.empty else {}
    tipo_proc = str(m0.get("Tipo_Proceso") or "Otro proceso jurídico")
    etapa_act = str(m0.get("Etapa_Actual") or "Contractual")
    rad_act = str(m0.get("Numero_Radicado") or "Sin radicado asignado")
    juz_act = str(m0.get("Juzgado_Entidad") or "")
    mod_h = str(m0.get("Modalidad_Honorarios") or "Por definir")
    val_h = _a_entero(m0.get("Valor_Honorarios"))
    pct_h = str(m0.get("Porcentaje_Exito") or "")
    pag_h = _a_entero(m0.get("Honorarios_Pagados"))
    forma_h = str(m0.get("Forma_Pago") or "")
    saldo_h = max(0, val_h - pag_h) if val_h > 0 else 0

    st.info(f"📁 **{tipo_proc}** · Etapa: **`{etapa_act}`** · Radicado: **`{rad_act}`**" + (f" · Entidad: **{juz_act}**" if juz_act else ""))

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Honorarios pactados", pct_h if mod_h == "Cuota de éxito (%)" and pct_h else _fmt_cop(val_h))
    k2.metric("Saldo pendiente", "Según recaudo" if mod_h == "Cuota de éxito (%)" else _fmt_cop(saldo_h))
    k3.metric("Documentos cargados", len(docs_cli))
    k4.metric("Actuaciones", int(num_actuaciones))

    if forma_h:
        st.caption(f"Modalidad: **{mod_h}** · Forma de pago: **{forma_h}** · Abonado: **{_fmt_cop(pag_h) if pag_h > 0 else '$0'}**")
    if str(m0.get("Tipo_Persona", "")) == "Persona Jurídica":
        st.caption(f"Persona Jurídica · Rep. Legal: **{m0.get('Rep_Legal_Nombre', '')}** ({m0.get('Rep_Legal_Doc', '')})")
    elif str(m0.get("Tipo_Doc", "")) == "Pasaporte":
        st.caption(f"Extranjero · Pasaporte ({m0.get('Pais_Emisor', '')})")

    with st.expander("Editar rama, radicado y honorarios de este expediente", expanded=False):
        with st.form(f"form_res_hon_{cc}"):
            eh1, eh2 = st.columns(2)
            idx_tp = TIPOS_PROCESO.index(tipo_proc) if tipo_proc in TIPOS_PROCESO else len(TIPOS_PROCESO) - 1
            nuevo_tp = eh1.selectbox("Rama / tipo de proceso", TIPOS_PROCESO, index=idx_tp)
            idx_et = ETAPAS_EXP.index(etapa_act) if etapa_act in ETAPAS_EXP else 0
            nueva_et = eh2.selectbox("Etapa actual", ETAPAS_EXP, index=idx_et)

            er1, er2 = st.columns(2)
            nuevo_rad = er1.text_input("Radicado", value=rad_act)
            nuevo_juz = er2.text_input("Juzgado / notaría / entidad", value=juz_act)

            em1, em2, em3 = st.columns(3)
            idx_mh = MODALIDADES_HONORARIOS.index(mod_h) if mod_h in MODALIDADES_HONORARIOS else 3
            n_mod = em1.selectbox("Modalidad honorarios", MODALIDADES_HONORARIOS, index=idx_mh)
            n_val = em2.text_input("Valor pactado (COP)", value=str(val_h) if val_h > 0 else "")
            n_pag = em3.text_input("Pagado / abonado (COP)", value=str(pag_h) if pag_h > 0 else "0")

            ef1, ef2 = st.columns([1, 2])
            n_pct = ef1.text_input("% éxito (si aplica)", value=pct_h, placeholder="Ej: 25%")
            n_forma = ef2.text_input("Forma de pago", value=forma_h, placeholder="Ej: 12 cuotas de $500.000")

            if st.form_submit_button("Guardar cambios"):
                campos_upd = {
                    "Tipo_Proceso": nuevo_tp,
                    "Etapa_Actual": nueva_et,
                    "Numero_Radicado": nuevo_rad.strip() or "Sin radicado asignado",
                    "Juzgado_Entidad": nuevo_juz.strip(),
                    "Modalidad_Honorarios": n_mod,
                    "Valor_Honorarios": _solo_digitos(n_val),
                    "Porcentaje_Exito": n_pct.strip(),
                    "Forma_Pago": n_forma.strip(),
                    "Honorarios_Pagados": _solo_digitos(n_pag),
                }
                if not meta_cli.empty:
                    idx_row = meta_cli.index[0]
                    for k_u, v_u in campos_upd.items():
                        df_meta.at[idx_row, k_u] = v_u
                else:
                    fila_nueva = {c: "" for c in COLS_META}
                    fila_nueva["Cedula"] = str(cc)
                    fila_nueva.update(campos_upd)
                    df_meta = pd.concat([df_meta, pd.DataFrame([fila_nueva])], ignore_index=True)
                guardar_tabla_fn(df_meta, "expedientes_meta")
                st.success("Expediente actualizado.")
                st.rerun()
