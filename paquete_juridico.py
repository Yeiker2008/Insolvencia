"""
paquete_juridico.py (v18)
Ampliacion retrocompatible de Insolvencia OS:
1. Clientes Persona Natural (C.C., C.E., Pasaporte) y Persona Juridica (NIT + Rep. Legal)
2. 5 categorias de proceso y campos clave compactos (sin saturar el formulario)
3. Paquete Documental y Contratos por expediente con checklist visual
4. Carga inteligente por lotes (PDF, JPG, JPEG, PNG) con:
   - OCR automatico en espanol (Tesseract)
   - Exclusion dinamica del abogado/firma activa
   - Deteccion previa de archivos ya subidos en Drive/paquete_documental
   - Generacion directa del bloque de Reporte Diario tras guardar el lote
5. Exportador de resumen para el Reporte Diario Operativo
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

# Datos base de la abogada titular (editable en cada expediente dentro del expander)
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


def _detectar_abogados_firma_activa(df_meta: pd.DataFrame) -> Tuple[Set[str], Set[str]]:
    """Recoge dinamicamente cedulas y correos de abogados de la firma activa para no confundirlos con clientes."""
    ccs: Set[str] = {_solo_digitos(ABOGADA_DEFAULT["cc"])}
    emails: Set[str] = {ABOGADA_DEFAULT["email"].lower()}

    # 1. Abogados registrados previamente en expedientes_meta de esta firma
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

    # 2. Usuario/firma actualmente autenticado en sesion (multi-firma)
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


def _construir_bloque_reporte(nom: str, rad: str, t_proc: str, docs_lista: List[str], est: str) -> str:
    docs_txt = ", ".join(docs_lista) if docs_lista else "Sin documentos cargados"
    return (
        f"- Cliente: {nom}\n"
        f"  Radicado: {rad}\n"
        f"  Tipo de entregable: {t_proc} ({docs_txt})\n"
        f"  Estado: {est}"
    )


def render_campos_persona_y_proceso() -> Dict[str, str]:
    """Formulario compacto: solo muestra los campos que aplican al tipo de cliente y etapa."""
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
        subcategoria = st.text_input("Trámite conexo (opcional)", placeholder="Ej: alimentos, divorcio", key="pj_subcat")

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
    }


def _crear_archivo_en_memoria(nombre: str, data: bytes):
    """Envuelve bytes en un objeto BytesIO con atributo .name para subir a Drive."""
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
    """Sube varios PDFs o fotos escaneadas (JPG/JPEG/PNG), aplica OCR, detecta repetidos y genera reporte."""
    st.markdown("#### Carga inteligente por lotes (PDFs y fotos escaneadas)")
    st.caption(
        "Sube contratos, anexos, poderes o fotos de CamScanner (`PDF`, `JPG`, `PNG`). "
        "Detecta texto digital o aplica OCR en español, ignora automáticamente al abogado de tu firma, "
        "avisa si algún archivo ya fue subido y genera el reporte diario al finalizar."
    )

    archivos = st.file_uploader(
        "Arrastra o selecciona tus archivos",
        type=["pdf", "jpg", "jpeg", "png"],
        accept_multiple_files=True,
        key="ci_uploader_lote",
    )

    # Si ya se proceso un lote en esta sesion, mostrar el acceso rapido al Reporte Diario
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

    # 1. Exclusion dinamica del abogado/firma activa
    ab_ccs, ab_emails = _detectar_abogados_firma_activa(df_meta)

    with st.spinner("Leyendo documentos (digital / OCR automático)..."):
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

    # 2. Deteccion previa de archivos ya subidos en paquete_documental / Drive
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
            estado_drive = "Ya cargado (se omite)"
        elif len(ya_estan) > 0:
            estado_drive = f"{len(ya_estan)}/{len(archs)} ya en Drive"
        else:
            estado_drive = "Nuevo"

        metodos_unicos = ", ".join(dict.fromkeys(g.get("metodos", ["Digital"])))
        filas_prev.append({
            "Estado": estado_drive,
            "Lectura": metodos_unicos,
            "Cliente": g.get("nombre_cliente") or "(sin nombre)",
            "Documento": f"{g.get('tipo_doc', 'C.C.')} {g.get('documento', '')}",
            "Proceso": g.get("tipo_proceso", ""),
            "Radicado": g.get("radicado", "Sin radicado asignado"),
            "Archivos": f"{len(archs)} ({', '.join(g.get('categorias', []))})",
        })

    cant_ocr = sum(1 for r in resultados if r.get("metodo_lectura") == "OCR")
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Archivos leídos", len(resultados))
    m2.metric("Expedientes únicos", len(identificados))
    m3.metric("Leídos con OCR", cant_ocr)
    m4.metric("Ya estaban en Drive", total_ya_subidos)

    if total_ya_subidos > 0:
        st.info(
            f"Detecté **{total_ya_subidos}** archivo(s) que ya estaban cargados en el expediente. "
            "Se omitirán automáticamente para no duplicar espacio en Drive."
        )

    if filas_prev:
        st.dataframe(pd.DataFrame(filas_prev), use_container_width=True, hide_index=True)

    # Desplegable DINAMICO solo si hubo archivos ilegibles (no fija ningun cliente)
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

    resubir = False
    if total_ya_subidos > 0:
        resubir = st.checkbox(
            "Volver a subir a Drive los archivos que ya existían (crea copia nueva)",
            value=False,
            key="ci_chk_resubir",
        )

    if st.button("Registrar expedientes y subir soportes", type="primary", key="ci_btn_registrar"):
        ceds_existentes = set(_solo_digitos(c) for c in df_cli.get("Cedula", pd.Series(dtype=str)).tolist())
        ceds_meta_existentes = set(_solo_digitos(c) for c in df_meta.get("Cedula", pd.Series(dtype=str)).tolist())

        nuevos_cli = []
        nuevos_meta = []
        nuevos_paq = []
        bloques_reporte = []
        omitidos = 0
        hoy = str(dt.date.today())

        # Reagrupar incorporando asignaciones manuales de archivos sin lectura
        mapa_grupos = {g["documento"]: dict(g) for g in identificados}
        for s in sin_leer:
            dest = asignaciones_manuales.get(s["nombre_archivo"])
            if dest and dest in mapa_grupos:
                mapa_grupos[dest]["archivos"] = list(mapa_grupos[dest]["archivos"]) + [s["nombre_archivo"]]
                mapa_grupos[dest]["categorias"] = list(mapa_grupos[dest]["categorias"]) + [s["categoria_doc"]]

        with st.spinner("Guardando expedientes y subiendo archivos nuevos a Drive..."):
            for doc_id, g in mapa_grupos.items():
                doc_limpio = _doc_key(g.get("tipo_doc", "C.C."), doc_id)
                nom_cli = g.get("nombre_cliente") or f"Cliente {doc_limpio}"
                est_rad = "Con radicado judicial" if g.get("radicado") != "Sin radicado asignado" else "Sin radicado (pre-judicial / contractual)"
                etapa_ini = "En trámite judicial" if est_rad == "Con radicado judicial" else "Contractual"

                # 1. Cliente base (solo si no existe)
                if _solo_digitos(doc_limpio) not in ceds_existentes:
                    fila_cli = {col: "" for col in df_cli.columns} if not df_cli.empty else {}
                    fila_cli.update({
                        "Cedula": doc_limpio,
                        "Nombre": nom_cli,
                        "Email": g.get("email_principal", ""),
                        "Telefono": g.get("telefono", ""),
                        "Estado": "Activo",
                    })
                    nuevos_cli.append(fila_cli)
                    ceds_existentes.add(_solo_digitos(doc_limpio))

                # 2. Metadatos extendidos (solo si no existen)
                if _solo_digitos(doc_limpio) not in ceds_meta_existentes:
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
                        "Tipo_Proceso": g.get("tipo_proceso", TIPOS_PROCESO[0]),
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
                    })
                    ceds_meta_existentes.add(_solo_digitos(doc_limpio))

                # 3. Carpetas Drive (solo si hay al menos un archivo nuevo o se pidio resubir)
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

                # 4. Archivos al paquete documental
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

                # 5. Bloque listo para Reporte Diario
                bloques_reporte.append(
                    _construir_bloque_reporte(
                        nom=nom_cli,
                        rad=g.get("radicado", "Sin radicado asignado"),
                        t_proc=g.get("tipo_proceso", TIPOS_PROCESO[0]),
                        docs_lista=list(dict.fromkeys(g.get("categorias", []))),
                        est="Finalizado y cargado en expediente",
                    )
                )

        if nuevos_cli:
            guardar_tabla_fn(pd.concat([df_cli, pd.DataFrame(nuevos_cli)], ignore_index=True), "clientes")
        if nuevos_meta:
            guardar_tabla_fn(pd.concat([df_meta, pd.DataFrame(nuevos_meta)], ignore_index=True), "expedientes_meta")
        if nuevos_paq:
            guardar_tabla_fn(pd.concat([df_paq, pd.DataFrame(nuevos_paq)], ignore_index=True), "paquete_documental")

        texto_reporte = "\n\n".join(bloques_reporte)
        st.session_state["ci_ultimo_reporte"] = texto_reporte

        msg = (
            f"Listo: {len(nuevos_cli)} cliente(s) nuevo(s), "
            f"{len(nuevos_meta)} ficha(s) de metadatos y {len(nuevos_paq)} documento(s) subidos."
        )
        if omitidos > 0:
            msg += f" ({omitidos} ya estaban en Drive y se omitieron.)"
        st.success(msg)

    # 3. Reporte Diario directo tras la carga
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
        docs_lista = dd["Categoria"].astype(str).tolist() if not dd.empty else []

        bloques.append(_construir_bloque_reporte(nom, rad, t_proc, docs_lista, est))

    st.code("\n\n".join(bloques), language="text")
