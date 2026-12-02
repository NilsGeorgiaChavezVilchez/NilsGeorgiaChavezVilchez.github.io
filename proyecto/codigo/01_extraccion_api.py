# Nombres y apellidos: Nils Georgia Chavez Vilchez
# Código de matrícula: 2024200493L
# Tema N.º 87: Apalancamiento y rentabilidad de las mineras peruanas: descomposición DuPont
# Fecha de extracción: 2026-11-25
"""
01_extraccion_api.py
Vía 1 (API):
  (a) BCRPData, API REST pública del Banco Central de Reserva del Perú:
      precio del cobre, precio del oro y tipo de cambio (series mensuales).
  (b) Yahoo Finance mediante la librería yfinance: precios de cierre diarios
      de las acciones de las mineras que cotizan (BVL con sufijo .LM, o NYSE).

Ninguna de las dos fuentes requiere clave. Los archivos crudos se guardan tal
como llegan (el JSON del BCRP sin modificar y los precios de Yahoo en CSV).
"""

import json
import time
import logging
from datetime import datetime
from pathlib import Path

import pandas as pd
import requests
import yfinance as yf

# ----------------------------------------------------------------------------
# 1. Parámetros congelados de la consulta
# ----------------------------------------------------------------------------
FECHA_INICIO = "2000-01-01"
FECHA_CORTE = "2025-12-31"
USER_AGENT = "UNCP-FinanzasI-Estudiante/1.0 (proyecto academico, codigo 2024200493L)"

# Protección de la evidencia: si el crudo entregado ya existe, una nueva ejecución NO lo
# sobrescribe; la descarga nueva se guarda con fecha y hora en el nombre. Yahoo Finance
# puede recalcular los precios ajustados pasados (dividendos), por eso una descarga puede diferir.
# Para reemplazar los crudos a propósito, poner PROTEGER_CRUDOS = False.
PROTEGER_CRUDOS = True
SELLO = datetime.now().strftime("%Y%m%d_%H%M")

# Series del BCRP (frecuencia mensual)
SERIES_BCRP = {
    "PN01652XM": "cobre_ctvs_usd_lb",   # Cobre LME, ¢US$ por libra (promedio del mes)
    "PN01654XM": "oro_usd_oz",          # Oro LME, US$ por onza troy (promedio del mes)
    "PN01207PM": "tc_soles_usd",        # Tipo de cambio interbancario promedio, S/ por US$
}
# Endpoint: /api/{codigo}/json/{inicio AAAA-M}/{fin AAAA-M}
# Se pide UNA serie por solicitud para que no haya confusión en el orden de las columnas.
inicio_bcrp = f"{FECHA_INICIO[:4]}-{int(FECHA_INICIO[5:7])}"
fin_bcrp = f"{FECHA_CORTE[:4]}-{int(FECHA_CORTE[5:7])}"
URL_BCRP = "https://estadisticas.bcrp.gob.pe/estadisticas/series/api/{codigo}/json/{inicio}/{fin}"

# Tickers de Yahoo Finance de las mineras del panel (las que cotizan).
# Poderosa, Shougang Hierro y las demás mineras del panel no tienen cotización en Yahoo Finance.
# Southern Peru (sucursal) no cotiza: se usa su matriz Southern Copper (SCCO).
TICKERS = {
    "BUENAVENTURA": "BVN.LM",
    "CERRO VERDE": "CVERDEC1.LM",
    "SOUTHERN PERU": "SCCO",
    "MINSUR": "MINSURI1.LM",
    "VOLCAN": "VOLCABC1.LM",
    "NEXA PERU": "NEXAPEC1.LM",
    "NEXA ATACOCHA": "ATACOBC1.LM",
    "EL BROCAL": "BROCALI1.LM",
    "CORONA": "CORAREI1.LM",
}

# ----------------------------------------------------------------------------
# 2. Rutas relativas y log
# ----------------------------------------------------------------------------
RAIZ = Path(__file__).resolve().parent.parent
DIR_CRUDOS = RAIZ / "datos_crudos"
DIR_CRUDOS.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | 01_extraccion_api | %(message)s",
    handlers=[logging.FileHandler(RAIZ / "log_ejecucion.txt", encoding="utf-8"),
              logging.StreamHandler()],
)
log = logging.getLogger()


def ruta_salida(nombre):
    """Devuelve la ruta donde guardar un crudo sin pisar el archivo entregado."""
    ruta = DIR_CRUDOS / nombre
    if PROTEGER_CRUDOS and ruta.exists():
        ruta = DIR_CRUDOS / f"{ruta.stem}_reejecucion_{SELLO}{ruta.suffix}"
        log.info(f"{nombre} ya existe (crudo entregado): la descarga nueva se guarda como {ruta.name}")
    return ruta


# ----------------------------------------------------------------------------
# 3. BCRPData
# ----------------------------------------------------------------------------
def pedir_serie_bcrp(codigo):
    """Consulta una serie del BCRP con reintentos. Devuelve el JSON tal cual."""
    url = URL_BCRP.format(codigo=codigo, inicio=inicio_bcrp, fin=fin_bcrp)
    for intento in range(1, 4):
        try:
            r = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=60)
            log.info(f"BCRP {codigo}: HTTP {r.status_code} - {url}")
            if r.status_code == 200:
                return r.json()
        except requests.RequestException as e:
            log.info(f"BCRP {codigo}: error de conexión {e} (intento {intento})")
        time.sleep(5 * intento)
    raise RuntimeError(f"No se pudo descargar la serie {codigo} del BCRP")


def extraer_bcrp():
    """Descarga las 3 series, guarda las respuestas JSON y un CSV crudo largo."""
    respuestas, filas = {}, []
    for codigo in SERIES_BCRP:
        datos = pedir_serie_bcrp(codigo)
        respuestas[codigo] = datos
        nombre = datos["config"]["series"][0]["name"]
        for p in datos["periods"]:
            # valor tal como llega (texto); "n.d." significa dato no disponible
            filas.append({"codigo_serie": codigo, "nombre_serie": nombre,
                          "periodo": p["name"], "valor": p["values"][0]})
        log.info(f"BCRP {codigo}: {len(datos['periods'])} meses - {nombre}")
        time.sleep(1)

    # (a) respuestas originales, sin tocar
    ruta_salida("api_bcrp_crudo.json").write_text(
        json.dumps(respuestas, ensure_ascii=False, indent=1), encoding="utf-8")
    # (b) la misma información en tabla larga
    df = pd.DataFrame(filas)
    ruta = ruta_salida("api_bcrp_crudo.csv")
    df.to_csv(ruta, index=False, encoding="utf-8")
    log.info(f"BCRP: {len(df)} filas guardadas en {ruta.name}")
    return df


# ----------------------------------------------------------------------------
# 4. Yahoo Finance (yfinance)
# ----------------------------------------------------------------------------
def extraer_yfinance():
    """Descarga precios diarios ajustados de cada ticker y los guarda en formato largo."""
    # yfinance trata 'end' como exclusivo: se suma un día a la fecha de corte
    fin = (pd.Timestamp(FECHA_CORTE) + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
    tablas = []
    for empresa, ticker in TICKERS.items():
        try:
            h = yf.Ticker(ticker).history(start=FECHA_INICIO, end=fin,
                                          interval="1d", auto_adjust=True)
        except Exception as e:  # la librería puede lanzar varios tipos de error
            log.info(f"yfinance {ticker}: error {e}")
            continue
        if h.empty:
            log.info(f"yfinance {ticker}: sin datos")
            continue
        h = h.reset_index()[["Date", "Close", "Volume"]]
        h["Date"] = h["Date"].dt.strftime("%Y-%m-%d")
        h.insert(0, "ticker", ticker)
        h.insert(0, "empresa", empresa)
        tablas.append(h)
        log.info(f"yfinance {ticker}: {len(h)} filas diarias (respuesta OK)")
        time.sleep(1)
    df = pd.concat(tablas, ignore_index=True)
    ruta = ruta_salida("api_yfinance_crudo.csv")
    df.to_csv(ruta, index=False, encoding="utf-8")
    log.info(f"yfinance: total {len(df)} filas guardadas en {ruta.name}")
    return df


if __name__ == "__main__":
    log.info(f"Inicio extracción API ({FECHA_INICIO} a {FECHA_CORTE})")
    extraer_bcrp()
    extraer_yfinance()
    log.info("Fin extracción API")
