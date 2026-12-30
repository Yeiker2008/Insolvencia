"""
extractor_pdfs.py (v19)
Extractor inteligente por lotes (PDF digital + OCR Tesseract para escaneos/JPG/PNG):
- Exclusion dinamica del abogado/firma activa
- Categorias juridicas ampliadas (insolvencia, cartera B2B, familia, civil, contractual,
  laboral/prestaciones, notarial/registral, penal/administrativo/constitucional)
- Extraccion automatica de honorarios (fijos, por etapas, cuota de exito % y forma de pago)
- Agrupacion sin duplicados por documento (C.C., C.E., NIT o Pasaporte)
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


def _extraer_texto(nombre_archivo: str, data: bytes, max_paginas: int = 12) -> Tuple[str, str]:
    """Lee PDF completo (hasta max_paginas para capturar clausula de honorarios) o imagen con OCR."""
    nom_low = nombre_archivo.lower()

    if nom_low.endswith((".jpg", ".jpeg", ".png")):
        try:
            from PIL import Image

            img = Image.open(io.BytesIO(data))
            txt = _ocr_imagen(img).strip()
            return (txt, "OCR") if len(txt) >= 20 else ("", "Sin lectura")
        except Exception:
            return "", "Sin lectura"

    texto_digital = ""
    try:
        reader = PdfReader(io.BytesIO(data))
        partes = [page.extract_text() or "" for page in reader.pages[:max_paginas]]
        texto_digital = "\n".join(partes).strip()
    except Exception:
        texto_digital = ""

    if len(texto_digital) >= 40:
        return texto_digital, "Digital"

    # PDF escaneado: OCR en las primeras 3 paginas para mantener velocidad
    try:
        import pypdfium2 as pdfium

        doc = pdfium.PdfDocument(data)
        partes_ocr = []
        for idx in range(min(len(doc), 3)):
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
    cab = texto_norm[:3500]
    if "insolvencia de persona natural" in cab or "negociación de deudas" in cab:
        return "Insolvencia de persona natural no comerciante"
    if "cobro de cartera" in cab or "contrato marco" in cab or "recuperación de cartera" in cab:
        return "Gestión, recuperación y cobro de cartera empresarial (B2B)"
    if "registro civil" in cab or "trámite notarial" in cab or "escritura pública" in cab:
        return "Trámites notariales / registrales"
    if "cesación de efectos civiles" in cab or "divorcio" in cab or "sociedad conyugal" in cab:
        return "Derecho de familia — Divorcio / Cesación de efectos civiles"
    if "cuota alimentaria" in cab or "fijación de cuota de alimentos" in cab or "alimentos" in cab:
        return "Derecho de familia — Cuota alimentaria"
    if "prestaciones sociales" in cab or "derecho laboral" in cab or "despido" in cab or "indemnización laboral" in cab:
        return "Derecho laboral / prestaciones sociales"
    if "responsabilidad civil" in cab or "incumplimiento contractual" in cab or "proceso civil" in cab or "reivindicatorio" in cab or "ejecutivo" in cab:
        return "Derecho civil / contractual"
    if "tutela" in cab or "derecho penal" in cab or "administrativo" in cab or "nulidad y restablecimiento" in cab:
        return "Derecho penal / administrativo / constitucional"
    return "Otro proceso jurídico"


def _limpiar_monto(txt: str) -> str:
    dig = re.sub(r"[^\d]", "", str(txt or ""))
    return dig if dig and int(dig) >= 10000 else ""


def _fmt_cop(dig: str) -> str:
    if not dig:
        return ""
    try:
        return f"${int(dig):,}".replace(",", ".")
    except Exception:
        return f"${dig}"


def _extraer_honorarios(texto_plano: str) -> Dict[str, str]:
    """Extrae modalidad, valor total COP, porcentaje de exito y forma de pago de la clausula de honorarios."""
    res = {
        "modalidad_honorarios": "Por definir",
        "valor_honorarios": "",
        "porcentaje_exito": "",
        "forma_pago": "",
    }
    m_sec = re.search(
        r"(?:SEGUNDA|TERCERA|CUARTA|QUINTA)\.\s+HONORARIOS\s+PROFESIONALES[^\n]{0,40}(.{0,4500})",
        texto_plano,
        flags=re.IGNORECASE,
    )
    if not m_sec:
        return res
    bloque = m_sec.group(1)

    # 1. Caso porcentaje / cuota de exito
    m_pct = re.search(
        r"(?:equivalentes al|porcentaje del?)\s+[A-Za-záéíóúñ\s]+\(\s*(\d{1,2})\s*%\s*\)",
        bloque,
        flags=re.IGNORECASE,
    )
    if m_pct:
        pct = m_pct.group(1)
        res["modalidad_honorarios"] = "Cuota de éxito (%)"
        res["porcentaje_exito"] = f"{pct}%"
        res["forma_pago"] = f"{pct}% sobre valores efectivamente recuperados"
        return res

    # 2. Caso por etapas (ej. 1. Honorarios ... 2. Honorarios ...)
    m_etapa1 = re.search(r"1\.\s+Honorarios[^$]{0,600}\$\s*([\d\.]+)", bloque, flags=re.IGNORECASE)
    m_etapa2 = re.search(r"2\.\s+Honorarios[^$]{0,600}\$\s*([\d\.]+)", bloque, flags=re.IGNORECASE)
    if m_etapa1 and m_etapa2:
        v1 = _limpiar_monto(m_etapa1.group(1))
        v2 = _limpiar_monto(m_etapa2.group(1))
        if v1 and v2:
            res["modalidad_honorarios"] = "Por etapas"
            res["valor_honorarios"] = v1
            res["forma_pago"] = f"Etapa 1: {_fmt_cop(v1)} | Etapa 2 (eventual): {_fmt_cop(v2)}"
            return res

    # 3. Caso honorarios fijos
    m_fijo = re.search(
        r"(?:suma\s+(?:total\s+)?de|honorarios\s+profesionales\s+fijos[^$]{0,120})\s*[^$]{0,140}\$\s*([\d\.]+)",
        bloque,
        flags=re.IGNORECASE,
    )
    if not m_fijo:
        m_fijo = re.search(r"\$\s*([\d]{1,3}(?:\.[\d]{3}){2,3})", bloque)
    if m_fijo:
        val = _limpiar_monto(m_fijo.group(1))
        if val:
            res["modalidad_honorarios"] = "Fijo"
            res["valor_honorarios"] = val

            m_nc = re.search(
                r"(?:en|mediante)\s+(?:[a-záéíóúñ]+\s+)?\((\d{1,2})\)\s+cuotas\s+mensuales[^$]{0,120}\$\s*([\d\.]+)",
                bloque,
                flags=re.IGNORECASE,
            )
            if m_nc:
                n_c = m_nc.group(1)
                v_c = _limpiar_monto(m_nc.group(2))
                res["forma_pago"] = f"{n_c} cuotas mensuales de {_fmt_cop(v_c)}" if v_c else f"{n_c} cuotas mensuales"
            else:
                m_cm = re.search(r"cuotas\s+mensuales\s+sucesivas\s+de[^$]{0,100}\$\s*([\d\.]+)", bloque, flags=re.IGNORECASE)
                if not m_cm:
                    m_cm = re.search(r"\$\s*([\d\.]+)\)?\s*(?:M/CTE|COP)?\s*mensuales", bloque, flags=re.IGNORECASE)
                if m_cm:
                    v_c = _limpiar_monto(m_cm.group(1))
                    if v_c:
                        res["forma_pago"] = f"Cuotas mensuales de {_fmt_cop(v_c)}"
    return res


def analizar_pdf(
    nombre_archivo: str,
    data: bytes,
    abogados_cc_excluir: Optional[Iterable[str]] = None,
    abogados_email_excluir: Optional[Iterable[str]] = None,
) -> Dict[str, Any]:
    """Analiza un PDF o imagen (JPG/PNG), usando OCR automatico y extrayendo cliente, proceso y honorarios."""
    ccs_excluir, emails_excluir = _normalizar_exclusiones(abogados_cc_excluir, abogados_email_excluir)

    texto, metodo = _extraer_texto(nombre_archivo, data, max_paginas=12)
    texto_plano = re.sub(r"\s+", " ", texto)
    texto_norm = texto_plano.lower()

    cat_doc = _detectar_categoria_doc(nombre_archivo, texto_norm)
    tipo_proceso = _detectar_tipo_proceso(texto_norm)
    hon = _extraer_honorarios(texto_plano) if cat_doc == "Contrato principal" else {
        "modalidad_honorarios": "Por definir",
        "valor_honorarios": "",
        "porcentaje_exito": "",
        "forma_pago": "",
    }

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
        "modalidad_honorarios": hon["modalidad_honorarios"],
        "valor_honorarios": hon["valor_honorarios"],
        "porcentaje_exito": hon["porcentaje_exito"],
        "forma_pago": hon["forma_pago"],
        "sin_texto": not bool(num_doc),
    }


def agrupar_por_expediente(resultados: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Agrupa multiples archivos (PDF/JPG/PNG) del mismo cliente sin duplicarlo y fusiona honorarios."""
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
                "valor_honorarios",
                "porcentaje_exito",
                "forma_pago",
            ):
                if not g.get(campo) and r.get(campo):
                    g[campo] = r[campo]
            if g.get("modalidad_honorarios") == "Por definir" and r.get("modalidad_honorarios") != "Por definir":
                g["modalidad_honorarios"] = r["modalidad_honorarios"]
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
