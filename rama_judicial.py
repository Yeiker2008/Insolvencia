"""
rama_judicial.py
Modulo para consultar procesos automaticamente en la Consulta de Procesos
Nacional Unificada (CPNU) de la Rama Judicial de Colombia (API v2).

Funciones principales:
- limpiar_radicado(radicado)
- consultar_proceso_cpnu(radicado, max_reintentos=3)
- obtener_actuaciones_cpnu(id_proceso, max_reintentos=3)
- revisar_radicado_completo(radicado, id_proceso_guardado=None)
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
    timeout: int = 20,
    max_reintentos: int = 3,
) -> Dict[str, Any]:
    """Ejecuta GET con reintentos, backoff y manejo de caidas (502/503/504)."""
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
            espera = (2 ** intento) + random.uniform(0.5, 2.0)
            time.sleep(espera)

    return {"ok": False, "data": None, "status": 0, "error": ultimo_error}


def consultar_proceso_cpnu(
    radicado: str,
    max_reintentos: int = 3,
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
    res = _get_json(url, params=params, max_reintentos=max_reintentos)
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
    max_reintentos: int = 3,
) -> Dict[str, Any]:
    """Obtiene el historial de actuaciones usando el idProceso interno de CPNU."""
    url = f"{CPNU_BASE_URL}/Proceso/Actuaciones/{id_proceso}"
    params = {"pagina": 1}
    res = _get_json(url, params=params, max_reintentos=max_reintentos)
    if not res["ok"]:
        return {
            "estado": "no_consultado",
            "error": res.get("error", "No fue posible obtener actuaciones"),
            "actuaciones": [],
        }

    actuaciones: List[Dict[str, Any]] = (res["data"] or {}).get("actuaciones") or []
    return {
        "estado": "ok",
        "error": "",
        "actuaciones": actuaciones,
    }


def revisar_radicado_completo(
    radicado: str,
    id_proceso_guardado: Optional[int | str] = None,
    pausa_segundos: float = 2.0,
) -> Dict[str, Any]:
    """
    Revisa un proceso completo:
    - Si ya tienes id_proceso_guardado, consulta directo las actuaciones (mas rapido).
    - Si no, busca primero por radicado de 23 digitos y luego trae actuaciones.
    Retorna estado: 'ok', 'no_consultado', 'no_encontrado' o 'radicado_invalido'.
    """
    rad = limpiar_radicado(radicado)
    id_proc = id_proceso_guardado
    despacho = ""

    if not id_proc:
        busca = consultar_proceso_cpnu(rad)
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
        time.sleep(pausa_segundos + random.uniform(0.3, 1.5))

    acts_res = obtener_actuaciones_cpnu(id_proc)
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
