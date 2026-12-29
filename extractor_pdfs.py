"""
extractor_pdfs.py (v18: OCR gratis Tesseract + PDF/JPG/JPEG/PNG + exclusion dinamica de abogado por firma)
1. Si es PDF digital: lectura instantanea con pypdf.
2. Si es PDF escaneado (ej. CamScanner) o imagen (JPG/PNG): OCR automatico
   en espanol con Tesseract (pypdfium2 + pytesseract + Pillow).
3. Agrupa automaticamente todos los archivos por documento (C.C., C.E., NIT o Pasaporte)
   evitando duplicados y excluyendo dinamicamente los datos del abogado / firma activa.
"""

from __future__ import annotations

import io
import re
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

from pypdf import PdfReader

EMAIL_ABOGADA = "claudiaz.abogada@gmail.com"
CC_ABOGADA = "52996158"


def _solo_digitos(txt: str) -> str:
    return re.sub(r"\D", "", str(txt or ""))


def _normalizar_exclusiones(
    abogados_cc_excluir: Optional[Iterable[str]] = None,
    abogados_email_excluir: Optional[Iterable[str]] = None,
) -> Tuple[Set[str], Set[str]]:
    """Construye los conjuntos normalizados de cedulas y correos de abogados a ignorar."""
    ccs: Set[str] = {CC_ABOGADA}
    emails: Set[str] = {EMAIL_ABOGADA.lower()}
    if abogados_cc_excluir:
        for c in abogados_cc_excluir:
            d = _solo_digitos(c)
            if len(d) >= 5:
                ccs.add(d)
    if abogados_email_excluir:
        for e in abogados_email_excluir:
            em = str(e or "").strip().lower()
            if "@" in em:
                emails.add(em)
    return ccs, emails


def _ocr_imagen(pil_img) -> str:
    try:
        import pytesseract

        return pytesseract.image_to_string(pil_img, lang="spa") or ""
    except Exception:
        try:
            import pytesseract

            return pytesseract.image_to_string(pil_img) or ""
        except Exception:
            return ""


def _extraer_texto(nombre_archivo: str, data: bytes, max_paginas: int = 3) -> Tuple[str, str]:
    """Devuelve (texto_extraido, metodo: 'Digital' | 'OCR' | 'Sin lectura')."""
    nom_low = nombre_archivo.lower()

    # Caso 1: Imagen directa (JPG, JPEG, PNG)
    if nom_low.endswith((".jpg", ".jpeg", ".png")):
        try:
            from PIL import Image

            img = Image.open(io.BytesIO(data))
            txt = _ocr_imagen(img).strip()
            return (txt, "OCR") if len(txt) >= 20 else ("", "Sin lectura")
        except Exception:
            return "", "Sin lectura"

    # Caso 2: PDF (intenta digital primero)
    texto_digital = ""
    try:
        reader = PdfReader(io.BytesIO(data))
        partes = [page.extract_text() or "" for page in reader.pages[:max_paginas]]
        texto_digital = "\n".join(partes).strip()
    except Exception:
        texto_digital = ""

    if len(texto_digital) >= 40:
        return texto_digital, "Digital"

    # Fallback: PDF escaneado -> renderizar con pypdfium2 y aplicar OCR
    try:
        import pypdfium2 as pdfium

        doc = pdfium.PdfDocument(data)
        partes_ocr = []
        for idx in range(min(len(doc), max_paginas)):
            page = doc[idx]
            bitmap = page.render(scale=2)
            pil_img = bitmap.to_pil()
            partes_ocr.append(_ocr_imagen(pil_img))
        txt_ocr = "\n".join(partes_ocr).strip()
        if len(txt_ocr) >= 20:
            return txt_ocr, "OCR"
    except Exception:
        pass

    return "", "Sin lectura"


def _detectar_categoria_doc(nombre_archivo: str, texto_norm: str) -> str:
    nom = nombre_archivo.lower()
    if "pacto arbitral" in nom or "anexo separado" in nom or "pacto arbitral" in texto_norm[:500]:
        return "Anexo pacto arbitral ejecutivo"
    if "contrato marco" in nom or "contrato de mandato" in nom or "contrato" in nom:
        return "Contrato principal"
    if "poder" in nom or "camscanner" in nom or "poder especial" in texto_norm or "otorgo poder" in texto_norm:
        return "Poder judicial"
    return "Otros soportes / anexos"


def _detectar_tipo_proceso(texto_norm: str) -> str:
    if "insolvencia" in texto_norm:
        return "Insolvencia de persona natural no comerciante"
    if "cobro de cartera" in texto_norm or "contrato marco" in texto_norm:
        return "Gestión, recuperación y cobro de cartera empresarial (B2B)"
    if "registro civil" in texto_norm or "notarial" in texto_norm:
        return "Trámites notariales / registrales"
    if "cesación de efectos civiles" in texto_norm or "divorcio" in texto_norm or "sociedad conyugal" in texto_norm:
        return "Derecho de familia — Divorcio / Cesación de efectos civiles"
    if "cuota alimentaria" in texto_norm or "alimentos" in texto_norm:
        return "Derecho de familia — Cuota alimentaria"
    return "Insolvencia de persona natural no comerciante"


def analizar_pdf(
    nombre_archivo: str,
    data: bytes,
    abogados_cc_excluir: Optional[Iterable[str]] = None,
    abogados_email_excluir: Optional[Iterable[str]] = None,
) -> Dict[str, Any]:
    """Analiza un PDF o imagen (JPG/PNG), usando OCR automatico y excluyendo abogados de la firma activa."""
    ccs_excluir, emails_excluir = _normalizar_exclusiones(abogados_cc_excluir, abogados_email_excluir)

    texto, metodo = _extraer_texto(nombre_archivo, data, max_paginas=3)
    texto_plano = re.sub(r"\s+", " ", texto)
    texto_norm = texto_plano.lower()

    cat_doc = _detectar_categoria_doc(nombre_archivo, texto_norm)
    tipo_proceso = _detectar_tipo_proceso(texto_norm)

    rep_nombre = ""
    rep_doc = ""
    tipo_persona = "Persona Natural"
    tipo_doc = "C.C."
    num_doc = ""
    nombre_cliente = ""
    pais_emisor = "Colombia"

    # 1. Persona Juridica (S.A.S. / NIT)
    m_pj = re.search(
        r"([A-ZÁÉÍÓÚÑ][A-ZÁÉÍÓÚÑ0-9\s\.\-&]+S\.A\.S\.?),?\s+sociedad.*?(?:NIT\s*([0-9\.\-]+))",
        texto_plano,
    )
    if m_pj:
        tipo_persona = "Persona Jurídica"
        tipo_doc = "NIT"
        nombre_cliente = m_pj.group(1).strip().strip(",")
        num_doc = _solo_digitos(m_pj.group(2))
        m_rep = re.search(
            r"representada por (?:el señor |la señora )?([A-ZÁÉÍÓÚÑ\s]{5,60}?),.*?cédula de ciudadanía No\.?\s*([0-9\.]+)",
            texto_plano,
            flags=re.IGNORECASE,
        )
        if m_rep:
            rep_nombre = m_rep.group(1).strip().title()
            rep_doc = _solo_digitos(m_rep.group(2))
    else:
        # Pasaporte extranjero
        m_pas = re.search(
            r"([A-ZÁÉÍÓÚÑ\s]{6,60}?),\s+mayor de edad,\s+ciudadan[oa] de (?:los )?([^,]+),\s+identificad[oa] con pasaporte.*?No\.?\s*([A-Z0-9]+)",
            texto_plano,
            flags=re.IGNORECASE,
        )
        if m_pas:
            tipo_doc = "Pasaporte"
            nombre_cliente = m_pas.group(1).strip().title()
            pais_emisor = m_pas.group(2).strip()
            num_doc = m_pas.group(3).strip()
        else:
            # C.C. o C.E. (ignorando dinamicamente los abogados de la firma activa)
            for m in re.finditer(
                r"([A-ZÁÉÍÓÚÑ][A-ZÁÉÍÓÚÑ\s]{5,60}?),\s+mayor de edad,\s+identificad[oa] con (cédula de ciudadanía|cédula de extranjería) No\.?\s*([0-9\.]+)",
                texto_plano,
                flags=re.IGNORECASE,
            ):
                cand_doc = _solo_digitos(m.group(3))
                if cand_doc in ccs_excluir:
                    continue
                nombre_cliente = m.group(1).strip().title()
                tipo_doc = "C.E." if "extranjer" in m.group(2).lower() else "C.C."
                num_doc = cand_doc
                break

            # Fallback OCR para escaneos (ej. poder firmado con solo "C.C. No. ...")
            if not num_doc:
                for m_cc in re.finditer(
                    r"(?:C\.?C\.?|cédula(?:\s+de\s+ciudadanía)?)\s*(?:No\.?|N°|#)?\s*([0-9][0-9\.\s]{6,13}[0-9])",
                    texto_plano,
                    flags=re.IGNORECASE,
                ):
                    cand = _solo_digitos(m_cc.group(1))
                    if len(cand) >= 7 and cand not in ccs_excluir:
                        num_doc = cand
                        break

    # 2. Correos (excluye dinamicamente los de los abogados de la firma activa)
    emails = [
        e.strip(".,;:")
        for e in re.findall(r"[\w\.\+\-]+@[\w\-]+\.[\w\.\-]+", texto_plano)
        if e.strip(".,;:").lower() not in emails_excluir
    ]
    emails_unicos = list(dict.fromkeys(emails))
    email_principal = emails_unicos[0] if emails_unicos else ""
    email_secundario = emails_unicos[1] if len(emails_unicos) > 1 else ""

    # 3. Telefono
    m_tel = re.search(r"(\+?\d[\d\s\(\)\-]{8,18}\d)", texto_plano)
    telefono = m_tel.group(1).strip() if m_tel else ""
    tel_dig = _solo_digitos(telefono)
    if tel_dig == num_doc or tel_dig in ccs_excluir:
        telefono = ""

    # 4. Radicado
    radicado = ""
    m_rad23 = re.search(r"\b(\d{23})\b", texto_plano)
    m_rad_c = re.search(r"radicado No\.?\s*([0-9]{4}\-[0-9]{2,6})", texto_plano, flags=re.IGNORECASE)
    if m_rad23:
        radicado = m_rad23.group(1)
    elif m_rad_c:
        radicado = m_rad_c.group(1)

    # 5. Juzgado
    juzgado = ""
    m_juz = re.search(r"(JUZGADO\s+[A-ZÁÉÍÓÚÑ0-9\s]{5,80}?)(?:,|con fundamento|\.|$)", texto_plano)
    if m_juz:
        juzgado = m_juz.group(1).strip().title()

    return {
        "nombre_archivo": nombre_archivo,
        "categoria_doc": cat_doc,
        "metodo_lectura": metodo,
        "tipo_persona": tipo_persona,
        "tipo_doc": tipo_doc,
        "documento": num_doc,
        "nombre_cliente": nombre_cliente,
        "pais_emisor": pais_emisor,
        "rep_legal_nombre": rep_nombre,
        "rep_legal_doc": rep_doc,
        "email_principal": email_principal,
        "email_secundario": email_secundario,
        "telefono": telefono,
        "tipo_proceso": tipo_proceso,
        "radicado": radicado or "Sin radicado asignado",
        "juzgado": juzgado,
        "sin_texto": not bool(num_doc),
    }


def agrupar_por_expediente(resultados: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Agrupa multiples archivos (PDF/JPG/PNG) del mismo cliente sin duplicarlo."""
    grupos: Dict[str, Dict[str, Any]] = {}
    sin_id: List[Dict[str, Any]] = []

    for r in resultados:
        clave = r.get("documento") or ""
        if not clave:
            sin_id.append(r)
            continue
        if clave not in grupos:
            grupos[clave] = {
                **r,
                "archivos": [r["nombre_archivo"]],
                "categorias": [r["categoria_doc"]],
                "metodos": [r.get("metodo_lectura", "Digital")],
            }
        else:
            g = grupos[clave]
            g["archivos"].append(r["nombre_archivo"])
            g["categorias"].append(r["categoria_doc"])
            g["metodos"].append(r.get("metodo_lectura", "Digital"))
            for campo in (
                "nombre_cliente",
                "email_principal",
                "email_secundario",
                "telefono",
                "juzgado",
                "rep_legal_nombre",
                "rep_legal_doc",
            ):
                if not g.get(campo) and r.get(campo):
                    g[campo] = r[campo]
            if g.get("radicado") == "Sin radicado asignado" and r.get("radicado") != "Sin radicado asignado":
                g["radicado"] = r["radicado"]

    lista = list(grupos.values())
    for s in sin_id:
        lista.append({
            **s,
            "archivos": [s["nombre_archivo"]],
            "categorias": [s["categoria_doc"]],
            "metodos": [s.get("metodo_lectura", "Sin lectura")],
        })
    return lista
