"""
alertas_diarias.py (Multi-firma SaaS)
Recorre TODAS las firmas registradas en tu hoja de control de Google Sheets:
- Lee automaticamente los correos de cada firma (hoja 'usuarios')
- Lee automaticamente los radicados de 23 digitos de cada firma (hoja 'actuaciones')
- Lunes a viernes: consulta CPNU y envia reporte detallado con novedades,
  estado de cada proceso y cualquier 'No consultado' si la Rama no respondio.
- Sabado y domingo: envia reporte de control indicando que hoy es fin de semana
  y la Rama Judicial no labora.
- NO usa ALERTAS_EMAIL_DESTINO fijo: cualquier firma nueva entra automaticamente.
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

import gspread
import requests
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials

from rama_judicial import limpiar_radicado, revisar_radicado_completo

ESTADO_CACHE_PATH = Path("estado_rama_cache.json")
DIAS_ES = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]


def ahora_colombia() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc).replace(tzinfo=None) - dt.timedelta(hours=5)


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


def conectar_google() -> tuple[gspread.Client, Credentials]:
    client_id = os.environ.get("GOOGLE_CLIENT_ID", "").strip()
    client_secret = os.environ.get("GOOGLE_CLIENT_SECRET", "").strip()
    refresh_token = os.environ.get("GOOGLE_REFRESH_TOKEN", "").strip()
    if not (client_id and client_secret and refresh_token):
        raise RuntimeError(
            "Faltan secrets GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET o GOOGLE_REFRESH_TOKEN en GitHub."
        )
    creds = Credentials(
        token=None,
        refresh_token=refresh_token,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=client_id,
        client_secret=client_secret,
        scopes=[
            "https://spreadsheets.google.com/feeds",
            "https://www.googleapis.com/auth/drive",
        ],
    )
    creds.refresh(Request())
    gc = gspread.authorize(creds)
    return gc, creds


def buscar_control_sheet_id(creds: Credentials) -> str:
    fijo = os.environ.get("CONTROL_SHEET_ID", "").strip()
    if fijo:
        return fijo
    # Busca la hoja de control por nombre en Google Drive
    headers = {"Authorization": f"Bearer {creds.token}"}
    q = "mimeType='application/vnd.google-apps.spreadsheet' and name contains 'Control' and trashed=false"
    r = requests.get(
        f"https://www.googleapis.com/drive/v3/files?q={requests.utils.quote(q)}&fields=files(id,name)&pageSize=20",
        headers=headers,
        timeout=20,
    ).json()
    gc_tmp = gspread.authorize(creds)
    candidatos = sorted(r.get("files", []), key=lambda x: (0 if "insolvencia" in x.get("name", "").lower() else 1))
    for f in candidatos:
        try:
            ss_tmp = gc_tmp.open_by_key(f["id"])
            if "firmas" in [w.title.lower() for w in ss_tmp.worksheets()]:
                print(f"Hoja de control Insolvencia encontrada: {f['name']} ({f['id']})")
                return f["id"]
        except Exception:
            continue
    return ""


def _campo(fila: Dict[str, Any], *claves: str) -> str:
    mapa = {str(k).strip().lower(): v for k, v in fila.items()}
    for c in claves:
        val = mapa.get(c.lower())
        if val is not None and str(val).strip():
            return str(val).strip()
    return ""


def obtener_firmas_activas(gc: gspread.Client, control_id: str) -> List[Dict[str, str]]:
    ss = gc.open_by_key(control_id)
    ws = ss.worksheet("firmas")
    filas = ws.get_all_records()
    activas = []
    for f in filas:
        estado = _campo(f, "Estado", "estado").lower()
        if estado in ("suspendida", "inactiva", "vencida", "bloqueada"):
            continue
        sheet_id = _campo(f, "Sheet_ID", "sheet_id", "Spreadsheet_ID", "spreadsheet_id", "id_sheet")
        if not sheet_id:
            continue
        activas.append(
            {
                "codigo": _campo(f, "Codigo", "codigo") or sheet_id[:6],
                "nombre": _campo(f, "Nombre", "nombre", "Firma", "firma") or "Firma",
                "sheet_id": sheet_id,
            }
        )
    return activas


def leer_datos_firma(gc: gspread.Client, sheet_id: str) -> tuple[List[str], List[Dict[str, str]]]:
    ss = gc.open_by_key(sheet_id)

    # 1. Correos destino de la firma (todos los correos validos de la hoja 'usuarios')
    correos_verif: set[str] = set()
    correos_todos: set[str] = set()
    try:
        for u in ss.worksheet("usuarios").get_all_records():
            mail = _campo(u, "Email", "email", "Correo", "correo").lower()
            verif = _campo(u, "Email_Verificado", "email_verificado").lower()
            if "@" in mail:
                correos_todos.add(mail)
                if verif == "si":
                    correos_verif.add(mail)
    except Exception as exc:
        print(f"  [WARN] No se pudo leer 'usuarios': {exc}")
    destinos = sorted(correos_verif or correos_todos)

    # 2. Mapa Cedula -> Nombre
    mapa_cli: Dict[str, str] = {}
    try:
        for c in ss.worksheet("clientes").get_all_records():
            cc = _campo(c, "Cedula", "cedula")
            nom = _campo(c, "Nombre", "nombre")
            if cc:
                mapa_cli[cc] = nom or cc
    except Exception:
        pass

    # 3. Radicados unicos de 23 digitos en 'actuaciones'
    vistos: set[str] = set()
    radicados: List[Dict[str, str]] = []
    try:
        for a in ss.worksheet("actuaciones").get_all_records():
            rad = limpiar_radicado(_campo(a, "Radicado", "radicado"))
            if len(rad) == 23 and rad not in vistos:
                vistos.add(rad)
                cc = _campo(a, "Cedula", "cedula")
                radicados.append(
                    {
                        "radicado": rad,
                        "cliente": mapa_cli.get(cc, cc or "Cliente"),
                        "juzgado": _campo(a, "Juzgado", "juzgado"),
                    }
                )
    except Exception as exc:
        print(f"  [WARN] No se pudo leer 'actuaciones': {exc}")

    return destinos, radicados


def construir_html(
    firma_nombre: str,
    fecha_txt: str,
    es_finde: bool,
    dia_nombre: str,
    total_radicados: int,
    novedades: List[Dict[str, Any]],
    no_consultados: List[Dict[str, Any]],
    sin_novedad: int,
) -> str:
    if es_finde:
        cuerpo = f"""
        <div style="background:#F4F4F5;border:1px solid #E4E4E7;border-radius:10px;padding:16px 18px;margin-bottom:16px;">
          <strong style="color:#09090B;font-size:15px;">Hoy es {dia_nombre} — la Rama Judicial no atiende</strong>
          <p style="margin:6px 0 0;color:#52525B;font-size:13.5px;line-height:1.55;">
            Los despachos judiciales no publican actuaciones los fines de semana. Este reporte confirma que tu servicio de vigilancia está activo y monitoreando <strong>{total_radicados}</strong> proceso(s) para el próximo día hábil (8:30 a. m.).
          </p>
        </div>
        """
    else:
        bloque_nov = ""
        if novedades:
            tarjetas = "".join(
                f"""<div style="border:1px solid #EAEAEA;border-radius:10px;padding:12px 14px;margin-bottom:10px;background:#FAFAFA;">
                  <div style="font-size:11.5px;color:#71717A;margin-bottom:4px;">
                    <span style="background:#09090B;color:#FFFFFF;padding:2px 7px;border-radius:999px;font-size:10.5px;font-weight:700;margin-right:6px;">{x.get('etiqueta', 'Nueva')}</span>
                    <strong>{x['fecha']}</strong>
                  </div>
                  <div style="font-size:14px;font-weight:700;color:#09090B;margin-bottom:2px;">{x['actuacion']}</div>
                  <div style="font-size:12.5px;color:#52525B;line-height:1.45;margin-bottom:6px;">{x['anotacion']}</div>
                  <div style="font-size:11.5px;color:#71717A;font-family:monospace;word-break:break-all;">{x['cliente']} · {x['radicado']}</div>
                </div>"""
                for x in novedades
            )
            bloque_nov = f"""
            <h3 style="color:#09090B;margin:18px 0 8px;font-size:15px;">Novedades y recordatorios ({len(novedades)})</h3>
            {tarjetas}
            """
        else:
            bloque_nov = """
            <div style="background:#ECFDF5;border:1px solid #A7F3D0;border-radius:10px;padding:12px 14px;color:#065F46;font-size:13.5px;">
              Sin movimientos nuevos en este barrido. Todos los procesos revisados siguen sin cambio desde la última consulta.
            </div>
            """

        bloque_caidos = ""
        if no_consultados:
            items = "".join(
                f"<li style='margin:4px 0;font-size:12.5px;'><strong>{x['cliente']}</strong> — {x['radicado']} ({x['error']})</li>"
                for x in no_consultados
            )
            bloque_caidos = f"""
            <div style="margin-top:16px;padding:12px 14px;background:#FEF3C7;border-left:4px solid #D97706;border-radius:8px;color:#78350F;">
              <strong>No consultados ({len(no_consultados)})</strong> — la Rama Judicial no respondió:
              <ul style="margin:6px 0 0;padding-left:18px;">{items}</ul>
            </div>
            """

        resumen_kpi = f"""
        <table style="width:100%;border-collapse:separate;border-spacing:8px 0;margin:0 -8px 16px;">
          <tr>
            <td style="background:#F4F4F5;border-radius:8px;padding:10px;text-align:center;">
              <div style="font-size:20px;font-weight:800;color:#09090B;">{total_radicados}</div>
              <div style="font-size:11px;color:#71717A;">Vigilados</div>
            </td>
            <td style="background:#F4F4F5;border-radius:8px;padding:10px;text-align:center;">
              <div style="font-size:20px;font-weight:800;color:#09090B;">{len(novedades)}</div>
              <div style="font-size:11px;color:#71717A;">Con novedad</div>
            </td>
            <td style="background:#F4F4F5;border-radius:8px;padding:10px;text-align:center;">
              <div style="font-size:20px;font-weight:800;color:#09090B;">{sin_novedad}</div>
              <div style="font-size:11px;color:#71717A;">Sin cambio</div>
            </td>
            <td style="background:#F4F4F5;border-radius:8px;padding:10px;text-align:center;">
              <div style="font-size:20px;font-weight:800;color:#09090B;">{len(no_consultados)}</div>
              <div style="font-size:11px;color:#71717A;">No consultados</div>
            </td>
          </tr>
        </table>
        """
        cuerpo = resumen_kpi + bloque_nov + bloque_caidos

    return f"""
    <div style="background:#F4F4F5;padding:24px 14px;font-family:Inter,Arial,Helvetica,sans-serif;">
      <div style="max-width:640px;margin:0 auto;background:#FFFFFF;border:1px solid #EAEAEA;border-radius:14px;overflow:hidden;">
        <div style="background:#09090B;color:#FFFFFF;padding:18px 24px;">
          <div style="font-size:18px;font-weight:800;">▲ Insolvencia OS · Reporte de Control</div>
          <div style="font-size:12.5px;color:#A1A1AA;margin-top:2px;">{firma_nombre} · {fecha_txt}</div>
        </div>
        <div style="padding:20px 24px;">
          {cuerpo}
          <p style="margin:22px 0 0;font-size:11px;color:#A1A1AA;border-top:1px solid #F4F4F5;padding-top:12px;">
            Reporte automático de vigilancia judicial (CPNU). No reemplaza la revisión oficial del expediente ni de los estados del despacho.
          </p>
        </div>
      </div>
    </div>
    """


def enviar_correo(destinos: List[str], asunto: str, html: str) -> bool:
    usuario = os.environ.get("GMAIL_USUARIO", "").strip()
    password = os.environ.get("GMAIL_APP_PASSWORD", "").strip()
    if not (usuario and password and destinos):
        print("  [WARN] Falta GMAIL_USUARIO, GMAIL_APP_PASSWORD o correos destino.")
        return False

    msg = MIMEMultipart("alternative")
    msg["Subject"] = asunto
    msg["From"] = f"Insolvencia OS <{usuario}>"
    msg["To"] = ", ".join(destinos)
    msg.attach(MIMEText(html, "html", "utf-8"))

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
        server.login(usuario, password)
        server.sendmail(usuario, destinos, msg.as_string())
    return True


def main() -> None:
    hoy = ahora_colombia()
    es_finde = hoy.weekday() >= 5
    dia_nombre = DIAS_ES[hoy.weekday()]
    fecha_txt = f"{dia_nombre.capitalize()} {hoy.strftime('%d/%m/%Y · %I:%M %p')} COT"
    print(f"=== Iniciando reporte multi-firma ({fecha_txt}) ===")

    gc, creds = conectar_google()
    control_id = buscar_control_sheet_id(creds)
    if not control_id:
        raise RuntimeError("No se encontro la hoja de control de firmas. Define CONTROL_SHEET_ID en GitHub Secrets.")

    firmas = obtener_firmas_activas(gc, control_id)
    print(f"Firmas activas encontradas: {len(firmas)}")
    cache = cargar_cache()

    for firma in firmas:
        cod = firma["codigo"]
        nom = firma["nombre"]
        print(f"\n-> Firma: {nom} ({cod})")
        destinos, radicados = leer_datos_firma(gc, firma["sheet_id"])
        print(f"   Correos destino: {len(destinos)} | Radicados 23 digitos: {len(radicados)}")

        if not destinos:
            print("   [SKIP] Esta firma aun no tiene correos registrados en 'usuarios'.")
            continue

        novedades: List[Dict[str, Any]] = []
        no_consultados: List[Dict[str, Any]] = []
        sin_novedad = 0

        if not es_finde:
            for item in radicados:
                rad = item["radicado"]
                k_cache = f"{cod}|{rad}"
                prev = cache.get(k_cache, {})
                res = revisar_radicado_completo(rad, id_proceso_guardado=prev.get("id_proceso"), pausa_segundos=0.4)

                if res["estado"] == "no_consultado":
                    no_consultados.append(
                        {"cliente": item["cliente"], "radicado": rad, "error": res.get("error", "Sin respuesta")}
                    )
                    continue

                if res["estado"] == "ok" and res.get("ultima_actuacion"):
                    ult = res["ultima_actuacion"]
                    id_ult = str(ult.get("idRegActuacion") or ult.get("fechaActuacion") or "")
                    dia_hoy = hoy.strftime("%Y-%m-%d")
                    datos_act = {
                        "cliente": item["cliente"],
                        "radicado": rad,
                        "actuacion": ult.get("actuacion", "Actuación"),
                        "anotacion": str(ult.get("anotacion") or "").replace("None", ""),
                        "fecha": str(ult.get("fechaActuacion", ""))[:10],
                    }
                    if id_ult and id_ult != str(prev.get("ultima_actuacion_id", "")):
                        datos_act["etiqueta"] = "Nueva"
                        novedades.append(datos_act)
                        cache[k_cache] = {
                            "id_proceso": res.get("id_proceso"),
                            "ultima_actuacion_id": id_ult,
                            "veces_avisada": 1,
                            "ultimo_dia_aviso": dia_hoy,
                            "ultima_revision": hoy.isoformat(),
                        }
                    elif int(prev.get("veces_avisada", 2)) < 2 and str(prev.get("ultimo_dia_aviso", "")) != dia_hoy:
                        datos_act["etiqueta"] = "Recordatorio 2/2"
                        novedades.append(datos_act)
                        cache[k_cache] = {
                            "id_proceso": res.get("id_proceso"),
                            "ultima_actuacion_id": id_ult,
                            "veces_avisada": 2,
                            "ultimo_dia_aviso": dia_hoy,
                            "ultima_revision": hoy.isoformat(),
                        }
                    else:
                        sin_novedad += 1
                        cache[k_cache] = {
                            "id_proceso": res.get("id_proceso"),
                            "ultima_actuacion_id": id_ult,
                            "veces_avisada": int(prev.get("veces_avisada", 2)),
                            "ultimo_dia_aviso": str(prev.get("ultimo_dia_aviso", dia_hoy)),
                            "ultima_revision": hoy.isoformat(),
                        }
                else:
                    sin_novedad += 1

        html = construir_html(
            firma_nombre=nom,
            fecha_txt=fecha_txt,
            es_finde=es_finde,
            dia_nombre=dia_nombre,
            total_radicados=len(radicados),
            novedades=novedades,
            no_consultados=no_consultados,
            sin_novedad=sin_novedad,
        )
        asunto = (
            f"Insolvencia OS · Reporte de fin de semana ({nom})"
            if es_finde
            else f"Insolvencia OS · {len(novedades)} novedad(es) | {len(radicados)} procesos ({nom})"
        )
        if enviar_correo(destinos, asunto, html):
            print(f"   [OK] Reporte enviado a {destinos}")

    guardar_cache(cache)
    print("\n=== Proceso multi-firma finalizado ===")


if __name__ == "__main__":
    main()
