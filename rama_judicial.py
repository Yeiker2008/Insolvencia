"""
rama_judicial.py
Modulo para consultar procesos automaticamente en la Consulta de Procesos
Nacional Unificada (CPNU) de la Rama Judicial de Colombia (API v2).

Incluye:
- Busqueda por radicado de 23 digitos
- Historial de actuaciones con paginacion completa (multiples paginas)
- Listado y descarga de documentos adjuntos por actuacion
"""

from __future__ import annotations

import random
import re
import time
from typing import Any, Dict, List, Optional

import requests

CPNU_BASE_URL = "https://consultaprocesos.ramajudicial.gov.co:448/api/v2"

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "es-CO,es;q=0.9,en;q=0.8",
    "Origin": "https://consultaprocesos.ramajudicial.gov.co",
    "Referer": "https://consultaprocesos.ramajudicial.gov.co/",
}


def limpiar_radicado(radicado: str) -> str:
    """Deja unicamente los digitos del numero de radicacion."""
    return re.sub(r"\D", "", str(radicado or ""))


def _get_json(
    url: str,
    params: Optional[Dict[str, Any]] = None,
    timeout: int = 15,
    max_reintentos: int = 2,
) -> Dict[str, Any]:
    """Ejecuta GET con reintentos y manejo de caidas (502/503/504)."""
    ultimo_error = ""
    for intento in range(1, max_reintentos + 1):
        try:
            resp = requests.get(
                url,
                params=params,
                headers=DEFAULT_HEADERS,
                timeout=timeout,
            )
            if resp.status_code == 200:
                return {"ok": True, "data": resp.json(), "status": 200}

            if resp.status_code in (429, 500, 502, 503, 504):
                ultimo_error = f"HTTP {resp.status_code} en CPNU"
            else:
                return {
                    "ok": False,
                    "data": None,
                    "status": resp.status_code,
                    "error": f"HTTP {resp.status_code}",
                }
        except requests.Timeout:
            ultimo_error = "Tiempo de espera agotado (timeout)"
        except requests.RequestException as exc:
            ultimo_error = f"Error de conexion: {exc}"
        except ValueError:
            ultimo_error = "Respuesta invalida (no JSON)"

        if intento < max_reintentos:
            espera = (1.5 ** intento) + random.uniform(0.2, 0.8)
            time.sleep(espera)

    return {"ok": False, "data": None, "status": 0, "error": ultimo_error}


def consultar_proceso_cpnu(
    radicado: str,
    max_reintentos: int = 2,
    timeout: int = 15,
) -> Dict[str, Any]:
    """Busca un proceso por su numero de radicacion de 23 digitos."""
    rad = limpiar_radicado(radicado)
    if len(rad) != 23:
        return {
            "estado": "radicado_invalido",
            "radicado": rad,
            "error": f"El radicado debe tener 23 digitos (tiene {len(rad)}).",
            "proceso": None,
        }

    url = f"{CPNU_BASE_URL}/Procesos/Consulta/NumeroRadicacion"
    params = {
        "numero": rad,
        "SoloActivos": "false",
        "pagina": 1,
    }
    res = _get_json(url, params=params, timeout=timeout, max_reintentos=max_reintentos)
    if not res["ok"]:
        return {
            "estado": "no_consultado",
            "radicado": rad,
            "error": res.get("error", "No fue posible consultar CPNU"),
            "proceso": None,
        }

    procesos = (res["data"] or {}).get("procesos") or []
    if not procesos:
        return {
            "estado": "no_encontrado",
            "radicado": rad,
            "error": "No se encontraron procesos para este radicado.",
            "proceso": None,
        }

    return {
        "estado": "ok",
        "radicado": rad,
        "error": "",
        "proceso": procesos[0],
        "total_coincidencias": len(procesos),
    }


def obtener_actuaciones_cpnu(
    id_proceso: int | str,
    max_reintentos: int = 2,
    timeout: int = 15,
    todas_las_paginas: bool = True,
    max_paginas: int = 10,
) -> Dict[str, Any]:
    """Obtiene el historial completo de actuaciones usando paginacion de CPNU."""
    url = f"{CPNU_BASE_URL}/Proceso/Actuaciones/{id_proceso}"
    res = _get_json(url, params={"pagina": 1}, timeout=timeout, max_reintentos=max_reintentos)
    if not res["ok"]:
        return {
            "estado": "no_consultado",
            "error": res.get("error", "No fue posible obtener actuaciones"),
            "actuaciones": [],
        }

    data = res["data"] or {}
    actuaciones: List[Dict[str, Any]] = list(data.get("actuaciones") or [])
    paginacion = data.get("paginacion") or {}
    cant_paginas = int(paginacion.get("cantidadPaginas") or 1)

    if todas_las_paginas and cant_paginas > 1:
        limite = min(cant_paginas, max_paginas)
        for pag in range(2, limite + 1):
            time.sleep(0.15)
            r_pag = _get_json(url, params={"pagina": pag}, timeout=timeout, max_reintentos=1)
            if r_pag["ok"]:
                lote = (r_pag["data"] or {}).get("actuaciones") or []
                if not lote:
                    break
                actuaciones.extend(lote)

    return {
        "estado": "ok",
        "error": "",
        "actuaciones": actuaciones,
        "total_paginas": cant_paginas,
    }


def obtener_documentos_actuacion(
    id_reg_actuacion: int | str,
    max_reintentos: int = 2,
    timeout: int = 12,
) -> List[Dict[str, Any]]:
    """Lista los documentos publicos asociados a una actuacion de CPNU."""
    url = f"{CPNU_BASE_URL}/Proceso/DocumentosActuacion/{id_reg_actuacion}"
    res = _get_json(url, timeout=timeout, max_reintentos=max_reintentos)
    if not res["ok"]:
        return []
    data = res.get("data")
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        return data.get("documentos") or []
    return []


def descargar_documento_cpnu(
    id_reg_documento: int | str,
    timeout: int = 30,
) -> bytes:
    """Descarga el contenido binario (PDF/archivo) de un documento de CPNU."""
    url = f"{CPNU_BASE_URL}/Descarga/Documento/{id_reg_documento}"
    try:
        resp = requests.get(url, headers=DEFAULT_HEADERS, timeout=timeout)
        if resp.status_code == 200 and resp.content:
            return resp.content
    except requests.RequestException:
        pass
    return b""


def revisar_radicado_completo(
    radicado: str,
    id_proceso_guardado: Optional[int | str] = None,
    pausa_segundos: float = 0.25,
    max_reintentos: int = 2,
    timeout: int = 15,
    todas_las_paginas: bool = True,
) -> Dict[str, Any]:
    """Revisa un proceso completo trayendo todas sus paginas de actuaciones."""
    rad = limpiar_radicado(radicado)
    id_proc = id_proceso_guardado
    despacho = ""

    if not id_proc:
        busca = consultar_proceso_cpnu(rad, max_reintentos=max_reintentos, timeout=timeout)
        if busca["estado"] != "ok":
            return {
                "estado": busca["estado"],
                "radicado": rad,
                "id_proceso": None,
                "despacho": "",
                "ultima_actuacion": None,
                "actuaciones": [],
                "error": busca.get("error", ""),
            }
        proc = busca["proceso"]
        id_proc = proc.get("idProceso")
        despacho = proc.get("despacho") or ""
        if pausa_segundos > 0:
            time.sleep(pausa_segundos)

    acts_res = obtener_actuaciones_cpnu(
        id_proc,
        max_reintentos=max_reintentos,
        timeout=timeout,
        todas_las_paginas=todas_las_paginas,
    )
    if acts_res["estado"] != "ok":
        return {
            "estado": "no_consultado",
            "radicado": rad,
            "id_proceso": id_proc,
            "despacho": despacho,
            "ultima_actuacion": None,
            "actuaciones": [],
            "error": acts_res.get("error", ""),
        }

    acts = acts_res["actuaciones"]
    ultima = acts[0] if acts else None
    return {
        "estado": "ok",
        "radicado": rad,
        "id_proceso": id_proc,
        "despacho": despacho,
        "ultima_actuacion": ultima,
        "actuaciones": acts,
        "error": "",
    }
