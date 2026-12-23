"""
alertas_diarias.py
Script diario para GitHub Actions:
1. Lee los procesos con radicado de 23 digitos desde db_actuaciones.csv / db_clientes.csv
2. Consulta la API v2 de CPNU (Rama Judicial) con reintentos y pausas
3. Detecta novedades nuevas y procesos 'no_consultado' (si la Rama estuvo caida)
4. Revisa si hoy es fecha de pago de Fuerzas Armadas (dia 26+) para recordar desprendibles
5. Envia un correo HTML limpio estilo Walaw antes de las 8:00 a. m. via Gmail SMTP
"""

from __future__ import annotations

import datetime as dt
import json
import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd

from rama_judicial import limpiar_radicado, revisar_radicado_completo

ESTADO_CACHE_PATH = Path("estado_rama_cache.json")
ACTUACIONES_CSV = Path("db_actuaciones.csv")
CLIENTES_CSV = Path("db_clientes.csv")


def cargar_cache() -> Dict[str, Any]:
    if ESTADO_CACHE_PATH.exists():
        try:
            return json.loads(ESTADO_CACHE_PATH.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def guardar_cache(cache: Dict[str, Any]) -> None:
    ESTADO_CACHE_PATH.write_text(
        json.dumps(cache, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def obtener_radicados_a_vigilar() -> List[Dict[str, str]]:
    """Extrae radicados unicos de 23 digitos desde los CSV del repositorio."""
    if not ACTUACIONES_CSV.exists():
        return []

    df_act = pd.read_csv(ACTUACIONES_CSV, dtype=str).fillna("")
    if "Radicado" not in df_act.columns:
        return []

    mapa_clientes: Dict[str, str] = {}
    if CLIENTES_CSV.exists():
        df_cli = pd.read_csv(CLIENTES_CSV, dtype=str).fillna("")
        if "Cedula" in df_cli.columns and "Nombre" in df_cli.columns:
            mapa_clientes = dict(zip(df_cli["Cedula"], df_cli["Nombre"]))

    vistos = set()
    lista: List[Dict[str, str]] = []
    for _, row in df_act.iterrows():
        rad = limpiar_radicado(row.get("Radicado", ""))
        if len(rad) == 23 and rad not in vistos:
            vistos.add(rad)
            cc = str(row.get("Cedula", ""))
            lista.append(
                {
                    "radicado": rad,
                    "cedula": cc,
                    "cliente": mapa_clientes.get(cc, cc or "Sin nombre"),
                    "juzgado": str(row.get("Juzgado", "")),
                }
            )
    return lista


def construir_html_resumen(
    novedades: List[Dict[str, Any]],
    no_consultados: List[Dict[str, Any]],
    recordar_desprendibles: bool,
) -> str:
    fecha_hoy = dt.datetime.now().strftime("%d/%m/%Y")

    filas_nov = ""
    for item in novedades:
        filas_nov += f"""
        <tr>
          <td style="padding:10px;border-bottom:1px solid #E5E7EB;">
            <strong style="color:#0F2744;">{item['cliente']}</strong><br>
            <span style="font-size:12px;color:#6B7280;">{item['radicado']}</span>
          </td>
          <td style="padding:10px;border-bottom:1px solid #E5E7EB;font-size:13px;">
            <strong>{item['actuacion']}</strong><br>
            <span style="color:#4B5563;">{item['anotacion']}</span>
          </td>
          <td style="padding:10px;border-bottom:1px solid #E5E7EB;font-size:12px;color:#374151;white-space:nowrap;">
            {item['fecha']}
          </td>
        </tr>
        """

    bloque_nov = ""
    if novedades:
        bloque_nov = f"""
        <h3 style="color:#0F2744;margin:20px 0 8px;">Novedades encontradas ({len(novedades)})</h3>
        <table style="width:100%;border-collapse:collapse;background:#FFFFFF;border:1px solid #E5E7EB;border-radius:8px;">
          <thead>
            <tr style="background:#F4F6FA;text-align:left;font-size:12px;color:#374151;">
              <th style="padding:8px 10px;">Cliente / Radicado</th>
              <th style="padding:8px 10px;">Actuacion</th>
              <th style="padding:8px 10px;">Fecha</th>
            </tr>
          </thead>
          <tbody>{filas_nov}</tbody>
        </table>
        """

    bloque_caidos = ""
    if no_consultados:
        items = "".join(
            f"<li style='margin:4px 0;font-size:13px;'><strong>{x['cliente']}</strong> — {x['radicado']} ({x['error']})</li>"
            for x in no_consultados
        )
        bloque_caidos = f"""
        <div style="margin-top:20px;padding:12px 14px;background:#FEF3C7;border-left:4px solid #D97706;border-radius:6px;">
          <strong style="color:#92400E;">No consultados hoy ({len(no_consultados)})</strong>
          <p style="margin:4px 0 6px;font-size:12px;color:#78350F;">
            La Rama Judicial no respondio para estos radicados. No asumimos que esten sin movimientos:
          </p>
          <ul style="margin:0;padding-left:18px;color:#78350F;">{items}</ul>
        </div>
        """

    bloque_desp = ""
    if recordar_desprendibles:
        bloque_desp = """
        <div style="margin-top:20px;padding:12px 14px;background:#EFF6FF;border-left:4px solid #0F2744;border-radius:6px;">
          <strong style="color:#0F2744;">Recordatorio: Desprendibles de pago (Fuerzas Armadas)</strong>
          <p style="margin:4px 0 0;font-size:13px;color:#1E3A8A;">
            Ya paso la fecha habitual de pago mensual (22 al 27). Recuerda solicitar y subir los desprendibles del mes en la app.
          </p>
        </div>
        """

    return f"""
    <div style="font-family:Arial,Helvetica,sans-serif;max-width:680px;margin:0 auto;background:#F8FAFC;padding:24px;">
      <div style="background:#0F2744;color:#FFFFFF;padding:18px 22px;border-radius:10px 10px 0 0;">
        <h2 style="margin:0;font-size:20px;">Resumen Diario de Procesos</h2>
        <p style="margin:4px 0 0;font-size:13px;color:#CBD5E1;">Consulta CPNU Rama Judicial · {fecha_hoy}</p>
      </div>
      <div style="background:#FFFFFF;padding:20px 22px;border:1px solid #E5E7EB;border-top:none;border-radius:0 0 10px 10px;">
        {bloque_nov}
        {bloque_caidos}
        {bloque_desp}
        <p style="margin-top:24px;font-size:11px;color:#9CA3AF;">
          Este reporte proviene de la Consulta de Procesos Nacional Unificada (CPNU) y no reemplaza la revision oficial del expediente ni de los estados del despacho.
        </p>
      </div>
    </div>
    """


def enviar_correo(asunto: str, html: str) -> bool:
    usuario = os.environ.get("GMAIL_USUARIO", "")
    password = os.environ.get("GMAIL_APP_PASSWORD", "")
    destino = os.environ.get("ALERTAS_EMAIL_DESTINO", "") or usuario
    if not (usuario and password and destino):
        print("Faltan variables GMAIL_USUARIO / GMAIL_APP_PASSWORD / ALERTAS_EMAIL_DESTINO.")
        return False

    msg = MIMEMultipart("alternative")
    msg["Subject"] = asunto
    msg["From"] = f"Insolvencia OS <{usuario}>"
    msg["To"] = destino
    msg.attach(MIMEText(html, "html", "utf-8"))

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
        server.login(usuario, password)
        server.sendmail(usuario, [destino], msg.as_string())
    return True


def main() -> None:
    hoy = dt.datetime.now()
    radicados = obtener_radicados_a_vigilar()
    print(f"Radicados de 23 digitos a revisar: {len(radicados)}")

    cache = cargar_cache()
    novedades: List[Dict[str, Any]] = []
    no_consultados: List[Dict[str, Any]] = []

    for item in radicados:
        rad = item["radicado"]
        prev = cache.get(rad, {})
        res = revisar_radicado_completo(
            rad,
            id_proceso_guardado=prev.get("id_proceso"),
        )

        if res["estado"] == "no_consultado":
            no_consultados.append(
                {
                    "cliente": item["cliente"],
                    "radicado": rad,
                    "error": res.get("error", "Sin respuesta"),
                }
            )
            continue

        if res["estado"] == "ok" and res.get("ultima_actuacion"):
            ult = res["ultima_actuacion"]
            id_ult = str(ult.get("idRegActuacion") or ult.get("fechaActuacion") or "")
            if id_ult and id_ult != str(prev.get("ultima_actuacion_id", "")):
                novedades.append(
                    {
                        "cliente": item["cliente"],
                        "radicado": rad,
                        "actuacion": ult.get("actuacion", "Actuacion"),
                        "anotacion": ult.get("anotacion", ""),
                        "fecha": str(ult.get("fechaActuacion", ""))[:10],
                    }
                )
            cache[rad] = {
                "id_proceso": res.get("id_proceso"),
                "despacho": res.get("despacho") or prev.get("despacho", ""),
                "ultima_actuacion_id": id_ult,
                "ultima_revision": hoy.isoformat(),
            }

    guardar_cache(cache)

    recordar_desprendibles = hoy.day == 26
    if novedades or no_consultados or recordar_desprendibles:
        html = construir_html_resumen(novedades, no_consultados, recordar_desprendibles)
        asunto = f"Insolvencia OS · {len(novedades)} novedad(es) | {len(no_consultados)} sin consultar"
        if enviar_correo(asunto, html):
            print("Correo enviado correctamente.")
    else:
        print("Sin novedades hoy; no se envia correo (estilo Walaw).")


if __name__ == "__main__":
    main()
