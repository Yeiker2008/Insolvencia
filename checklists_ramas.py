"""
checklists_ramas.py (v21)
Checklists documentales reales por rama juridica en Colombia, con enlaces directos
a portales oficiales gratuitos de consulta (Registraduria, ADRES, RUES, REDAM,
Rama Judicial, Supernotariado, SIMIT, RUNT) y subida integrada a Drive + paquete_documental.
"""

from __future__ import annotations

import datetime as dt
import re
import uuid
from typing import Callable, Dict, List, Optional

import pandas as pd
import streamlit as st

# Cada item: {"id": ..., "label": ..., "consulta_url": ..., "consulta_txt": ..., "categoria_paq": ...}
CHECKLISTS_POR_RAMA: Dict[str, List[Dict[str, str]]] = {
    "Derecho de familia — Cuota alimentaria": [
        {"id": "doc_id", "label": "1. Cédula / documento de identidad del cliente", "consulta_url": "", "consulta_txt": "", "categoria_paq": "Otros soportes / anexos"},
        {"id": "rc_menor", "label": "2. Registro civil de nacimiento del menor (parentesco)", "consulta_url": "https://www.registraduria.gov.co/", "consulta_txt": "Registraduría", "categoria_paq": "Otros soportes / anexos"},
        {"id": "eps", "label": "3. Certificado de afiliación a EPS / salud del menor", "consulta_url": "https://www.adres.gov.co/consulte-su-eps", "consulta_txt": "ADRES / EPS", "categoria_paq": "Otros soportes / anexos"},
        {"id": "ingresos", "label": "4. Prueba de ingresos (desprendibles, cert. laboral o renta)", "consulta_url": "", "consulta_txt": "", "categoria_paq": "Otros soportes / anexos"},
        {"id": "gastos", "label": "5. Soportes de gastos del menor (matrícula, salud, recibos)", "consulta_url": "", "consulta_txt": "", "categoria_paq": "Otros soportes / anexos"},
        {"id": "demanda", "label": "6. Demanda, auto admisorio o acta previa (si existe)", "consulta_url": "https://consultaprocesos.ramajudicial.gov.co/", "consulta_txt": "Rama Judicial", "categoria_paq": "Otros soportes / anexos"},
        {"id": "redam", "label": "7. Consulta REDAM (deudores alimentarios morosos)", "consulta_url": "https://redam.gov.co/", "consulta_txt": "REDAM", "categoria_paq": "Otros soportes / anexos"},
        {"id": "poder", "label": "8. Poder especial / contrato firmado", "consulta_url": "", "consulta_txt": "", "categoria_paq": "Poder judicial"},
    ],
    "Derecho de familia — Divorcio / Cesación de efectos civiles": [
        {"id": "cedulas", "label": "1. Cédulas de ambos cónyuges (o pasaporte si es extranjero)", "consulta_url": "", "consulta_txt": "", "categoria_paq": "Otros soportes / anexos"},
        {"id": "rc_mat", "label": "2. Registro civil de matrimonio (copia auténtica y reciente)", "consulta_url": "https://www.registraduria.gov.co/", "consulta_txt": "Registraduría", "categoria_paq": "Otros soportes / anexos"},
        {"id": "rc_cony", "label": "3. Registros civiles de nacimiento de los cónyuges", "consulta_url": "https://www.registraduria.gov.co/", "consulta_txt": "Registraduría", "categoria_paq": "Otros soportes / anexos"},
        {"id": "rc_hijos", "label": "4. Registros civiles de nacimiento de hijos menores (si aplica)", "consulta_url": "https://www.registraduria.gov.co/", "consulta_txt": "Registraduría", "categoria_paq": "Otros soportes / anexos"},
        {"id": "bienes", "label": "5. Certificados de tradición y libertad / bienes (sociedad conyugal)", "consulta_url": "https://certificados.supernotariado.gov.co/", "consulta_txt": "Supernotariado", "categoria_paq": "Otros soportes / anexos"},
        {"id": "acuerdo", "label": "6. Propuesta de acuerdo / custodia, visitas y alimentos", "consulta_url": "", "consulta_txt": "", "categoria_paq": "Otros soportes / anexos"},
        {"id": "rama", "label": "7. Consulta de procesos en Rama Judicial", "consulta_url": "https://consultaprocesos.ramajudicial.gov.co/", "consulta_txt": "Rama Judicial", "categoria_paq": "Otros soportes / anexos"},
        {"id": "poder", "label": "8. Poder especial / solicitud de conciliación o demanda", "consulta_url": "", "consulta_txt": "", "categoria_paq": "Poder judicial"},
    ],
    "Gestión, recuperación y cobro de cartera empresarial (B2B)": [
        {"id": "rues", "label": "1. Certificado de Cámara de Comercio (Existencia y Rep. Legal)", "consulta_url": "https://www.rues.org.co/", "consulta_txt": "RUES", "categoria_paq": "Otros soportes / anexos"},
        {"id": "cc_rep", "label": "2. Cédula del representante legal", "consulta_url": "", "consulta_txt": "", "categoria_paq": "Otros soportes / anexos"},
        {"id": "titulo", "label": "3. Título valor (pagaré + carta de instrucciones o factura aceptada)", "consulta_url": "", "consulta_txt": "", "categoria_paq": "Otros soportes / anexos"},
        {"id": "entrega", "label": "4. Constancia de entrega / recibo de mercancía o servicio (Art. 773)", "consulta_url": "", "consulta_txt": "", "categoria_paq": "Otros soportes / anexos"},
        {"id": "estado_cta", "label": "5. Estado de cuenta y liquidación de intereses / mora", "consulta_url": "", "consulta_txt": "", "categoria_paq": "Otros soportes / anexos"},
        {"id": "req_pre", "label": "6. Requerimiento escrito de cobro prejurídico (Art. 94 CGP)", "consulta_url": "", "consulta_txt": "", "categoria_paq": "Otros soportes / anexos"},
        {"id": "rama", "label": "7. Consulta Rama Judicial / insolvencia del deudor", "consulta_url": "https://consultaprocesos.ramajudicial.gov.co/", "consulta_txt": "Rama Judicial", "categoria_paq": "Otros soportes / anexos"},
        {"id": "poder", "label": "8. Poder especial / contrato marco B2B", "consulta_url": "", "consulta_txt": "", "categoria_paq": "Contrato principal"},
    ],
    "Trámites notariales / registrales": [
        {"id": "cc", "label": "1. Cédula del solicitante / interesado", "consulta_url": "", "consulta_txt": "", "categoria_paq": "Otros soportes / anexos"},
        {"id": "rc_corr", "label": "2. Registro civil a corregir (copia auténtica)", "consulta_url": "https://www.registraduria.gov.co/", "consulta_txt": "Registraduría", "categoria_paq": "Otros soportes / anexos"},
        {"id": "soporte", "label": "3. Documentos soporte de la corrección (partidas, cédulas padres, actas)", "consulta_url": "", "consulta_txt": "", "categoria_paq": "Otros soportes / anexos"},
        {"id": "solicitud", "label": "4. Solicitud escrita dirigida a Notaría o Registraduría", "consulta_url": "", "consulta_txt": "", "categoria_paq": "Otros soportes / anexos"},
        {"id": "escritura", "label": "5. Escritura pública / comprobante de trámite (si aplica)", "consulta_url": "", "consulta_txt": "", "categoria_paq": "Otros soportes / anexos"},
        {"id": "poder", "label": "6. Poder especial y contrato firmado", "consulta_url": "", "consulta_txt": "", "categoria_paq": "Poder judicial"},
    ],
    "Derecho civil / contractual": [
        {"id": "cc", "label": "1. Cédula / RUT / Cámara de Comercio", "consulta_url": "https://www.rues.org.co/", "consulta_txt": "RUES", "categoria_paq": "Otros soportes / anexos"},
        {"id": "contrato", "label": "2. Contrato o documento base de la obligación", "consulta_url": "", "consulta_txt": "", "categoria_paq": "Contrato principal"},
        {"id": "pruebas", "label": "3. Pruebas de cumplimiento / incumplimiento", "consulta_url": "", "consulta_txt": "", "categoria_paq": "Otros soportes / anexos"},
        {"id": "comun", "label": "4. Requerimientos y comunicaciones previas", "consulta_url": "", "consulta_txt": "", "categoria_paq": "Otros soportes / anexos"},
        {"id": "cuantia", "label": "5. Liquidación de perjuicios o cuantía", "consulta_url": "", "consulta_txt": "", "categoria_paq": "Otros soportes / anexos"},
        {"id": "rama", "label": "6. Consulta de procesos en Rama Judicial", "consulta_url": "https://consultaprocesos.ramajudicial.gov.co/", "consulta_txt": "Rama Judicial", "categoria_paq": "Otros soportes / anexos"},
        {"id": "poder", "label": "7. Poder especial / demanda", "consulta_url": "", "consulta_txt": "", "categoria_paq": "Poder judicial"},
    ],
    "Derecho laboral / prestaciones sociales": [
        {"id": "cc", "label": "1. Cédula del trabajador / cliente", "consulta_url": "", "consulta_txt": "", "categoria_paq": "Otros soportes / anexos"},
        {"id": "contrato", "label": "2. Contrato de trabajo o pruebas de la relación laboral", "consulta_url": "", "consulta_txt": "", "categoria_paq": "Contrato principal"},
        {"id": "nomina", "label": "3. Desprendibles de nómina / comprobantes de pago", "consulta_url": "", "consulta_txt": "", "categoria_paq": "Otros soportes / anexos"},
        {"id": "carta", "label": "4. Carta de terminación, renuncia o llamado a descargos", "consulta_url": "", "consulta_txt": "", "categoria_paq": "Otros soportes / anexos"},
        {"id": "liquidacion", "label": "5. Liquidación final o reclamación laboral previa", "consulta_url": "", "consulta_txt": "", "categoria_paq": "Otros soportes / anexos"},
        {"id": "seg_soc", "label": "6. Historia laboral / afiliación EPS y pensión", "consulta_url": "https://www.adres.gov.co/consulte-su-eps", "consulta_txt": "ADRES / EPS", "categoria_paq": "Otros soportes / anexos"},
        {"id": "poder", "label": "7. Poder especial firmado", "consulta_url": "", "consulta_txt": "", "categoria_paq": "Poder judicial"},
    ],
    "Derecho penal / administrativo / constitucional": [
        {"id": "cc", "label": "1. Cédula del accionante / poderdante", "consulta_url": "", "consulta_txt": "", "categoria_paq": "Otros soportes / anexos"},
        {"id": "acto", "label": "2. Acto administrativo, denuncia o providencia base", "consulta_url": "", "consulta_txt": "", "categoria_paq": "Otros soportes / anexos"},
        {"id": "pruebas", "label": "3. Pruebas documentales y anexos del caso", "consulta_url": "", "consulta_txt": "", "categoria_paq": "Otros soportes / anexos"},
        {"id": "peticion", "label": "4. Derecho de petición o reclamación previa (si aplica)", "consulta_url": "", "consulta_txt": "", "categoria_paq": "Otros soportes / anexos"},
        {"id": "rama", "label": "5. Consulta Rama Judicial", "consulta_url": "https://consultaprocesos.ramajudicial.gov.co/", "consulta_txt": "Rama Judicial", "categoria_paq": "Otros soportes / anexos"},
        {"id": "poder", "label": "6. Poder especial / contrato", "consulta_url": "", "consulta_txt": "", "categoria_paq": "Poder judicial"},
    ],
    "Otro proceso jurídico": [
        {"id": "cc", "label": "1. Documento de identidad", "consulta_url": "", "consulta_txt": "", "categoria_paq": "Otros soportes / anexos"},
        {"id": "contrato", "label": "2. Contrato o mandato firmado", "consulta_url": "", "consulta_txt": "", "categoria_paq": "Contrato principal"},
        {"id": "poder", "label": "3. Poder especial", "consulta_url": "", "consulta_txt": "", "categoria_paq": "Poder judicial"},
        {"id": "pruebas", "label": "4. Pruebas y soportes principales", "consulta_url": "", "consulta_txt": "", "categoria_paq": "Otros soportes / anexos"},
        {"id": "comun", "label": "5. Comunicaciones o requerimientos previos", "consulta_url": "", "consulta_txt": "", "categoria_paq": "Otros soportes / anexos"},
        {"id": "rama", "label": "6. Consulta Rama Judicial", "consulta_url": "https://consultaprocesos.ramajudicial.gov.co/", "consulta_txt": "Rama Judicial", "categoria_paq": "Otros soportes / anexos"},
    ],
}


def _solo_digitos(txt: object) -> str:
    return re.sub(r"\D", "", str(txt or ""))


def obtener_checklist_rama(tipo_proceso: str) -> List[Dict[str, str]]:
    if tipo_proceso in CHECKLISTS_POR_RAMA:
        return CHECKLISTS_POR_RAMA[tipo_proceso]
    tp_low = str(tipo_proceso or "").lower()
    for clave, items in CHECKLISTS_POR_RAMA.items():
        if clave.lower() in tp_low or tp_low in clave.lower():
            return items
    return CHECKLISTS_POR_RAMA["Otro proceso jurídico"]


def render_fase1_adaptativa(
    cc: str,
    nom: str,
    leer_tabla_fn,
    guardar_tabla_fn,
    obtener_id_subcarpeta_fn: Optional[Callable] = None,
    subir_drive_fn: Optional[Callable] = None,
    crear_subcarpeta_fn: Optional[Callable] = None,
) -> None:
    """Reemplaza la Fase 1 de Insolvencia cuando el expediente pertenece a otra rama juridica."""
    from paquete_juridico import leer_meta_seguro, leer_paquete_seguro

    df_meta = leer_meta_seguro(leer_tabla_fn)
    df_paq = leer_paquete_seguro(leer_tabla_fn)

    cc_dig = _solo_digitos(cc)
    mask_m = df_meta["Cedula"].astype(str).apply(_solo_digitos) == cc_dig if not df_meta.empty else pd.Series(dtype=bool)
    tipo_proc = str(df_meta[mask_m].iloc[0].get("Tipo_Proceso") or "Otro proceso jurídico") if mask_m.any() else "Otro proceso jurídico"

    items = obtener_checklist_rama(tipo_proc)
    docs_cli = df_paq[df_paq["Cedula"].astype(str).apply(_solo_digitos) == cc_dig] if not df_paq.empty else pd.DataFrame()
    subtipos_cargados = set(docs_cli["Subtipo"].astype(str).tolist()) if not docs_cli.empty else set()
    nombres_cargados = set(docs_cli["Nombre_Archivo"].astype(str).tolist()) if not docs_cli.empty else set()

    cargados = sum(1 for it in items if f"fase1:{it['id']}" in subtipos_cargados)
    st.markdown(f"#### Fase 1: Recolección Documental — {tipo_proc} ({cargados}/{len(items)})")
    st.caption(
        "Lista y enlaces oficiales ajustados automáticamente a esta rama (no pide Datacrédito, RUNT ni SIMIT porque no es Insolvencia)."
    )

    cols = st.columns(2)
    for idx, it in enumerate(items):
        with cols[idx % 2]:
            ya_esta = f"fase1:{it['id']}" in subtipos_cargados
            icono = "✅" if ya_esta else "📁"
            cab = f"{icono} **{it['label']}**"
            if it.get("consulta_url"):
                cab += f" · [Consultar {it['consulta_txt']} ↗]({it['consulta_url']})"
            st.markdown(cab)
            arch = st.file_uploader(
                f"Subir {it['label']}",
                type=["pdf", "jpg", "jpeg", "png", "docx", "xlsx"],
                key=f"f1_rama_{cc}_{it['id']}",
                label_visibility="collapsed",
            )
            if arch is not None and arch.name not in nombres_cargados:
                drive_id = ""
                if obtener_id_subcarpeta_fn and subir_drive_fn:
                    try:
                        fid = obtener_id_subcarpeta_fn(str(cc), nom, "Paquete_Documental") or ""
                        if not fid and crear_subcarpeta_fn:
                            fid = crear_subcarpeta_fn(str(cc), nom, "Paquete_Documental") or ""
                        if fid and subir_drive_fn(arch, f"{it['id']}_{arch.name}", fid):
                            drive_id = fid
                    except Exception:
                        pass
                nuevo = pd.DataFrame([{
                    "ID": str(uuid.uuid4())[:8],
                    "Cedula": str(cc),
                    "Categoria": it.get("categoria_paq", "Otros soportes / anexos"),
                    "Subtipo": f"fase1:{it['id']}",
                    "Estado_Firma": "Firmado",
                    "Fecha_Firma": str(dt.date.today()),
                    "Drive_File_ID": drive_id,
                    "Nombre_Archivo": arch.name,
                    "Notas": it["label"],
                }])
                guardar_tabla_fn(pd.concat([df_paq, nuevo], ignore_index=True), "paquete_documental")
                st.success(f"Guardado: {arch.name}")
                st.rerun()
