# Nombres y apellidos: Nils Georgia Chavez Vilchez
# Código de matrícula: 2024200493L
# Tema N.º 87: Apalancamiento y rentabilidad de las mineras peruanas: descomposición DuPont
# Fecha de extracción: 2026-11-25
"""
02_scraping_web.py
Vía 2 (scraping / descarga programática): estados financieros trimestrales
INDIVIDUALES de 10 empresas mineras desde el portal de la SMV
(Superintendencia del Mercado de Valores), módulo "Información Financiera".

Cómo funciona el portal (y por qué el código hace lo que hace):
  1. La página de búsqueda es un formulario ASP.NET. Para buscar hay que
     reenviar los campos ocultos (__VIEWSTATE, __EVENTVALIDATION, ...) junto
     con la empresa, el tipo (I = individual), el periodo (T = trimestral),
     el año y el trimestre.
  2. La respuesta trae una tabla (id = MainContent_grdInfoFinanciera) con los
     documentos presentados. Elegimos la fila "Estados Financieros".
  3. Al "hacer clic" en su botón (otro POST), el portal responde con un
     window.open('Frm_DetalleInfoFinanciera.aspx?data=...'). Esa página tiene
     los estados financieros en tablas HTML:
        - grdBalanceGeneral : Estado de Situación Financiera
        - grdEstadoGP       : Estado de Resultados
  4. Guardamos cada página HTML tal cual en datos_crudos/smv_html/ y
     convertimos las dos tablas a un CSV largo, SIN tocar los valores
     (se guardan como texto, tal como aparecen en el portal).

Ética: pausa de PAUSA_SEG segundos entre solicitudes, User-Agent
identificable, solo información pública. El robots.txt de www.smv.gob.pe
redirige (HTTP 301) a gob.pe/smv; el robots.txt de gob.pe no prohíbe /SIMV/.
"""

import re
import time
import logging
from datetime import datetime
from pathlib import Path

import pandas as pd
import requests
from bs4 import BeautifulSoup

# ----------------------------------------------------------------------------
# 1. Parámetros de la consulta (congelados, no dinámicos)
# ----------------------------------------------------------------------------
FECHA_INICIO = "2000-01-01"   # primer trimestre del panel: 2000-T1
FECHA_CORTE = "2025-12-31"    # último trimestre del panel: 2025-T4
CODIGO = "2024200493L"

URL_BUSQUEDA = ("https://www.smv.gob.pe/SIMV/Frm_InformacionFinanciera"
                "?data=A70181B60967D74090DCD93C4920AA1D769614EC12")
URL_BASE = "https://www.smv.gob.pe/SIMV/"
USER_AGENT = "UNCP-FinanzasI-Estudiante/1.0 (proyecto academico, codigo 2024200493L)"
PAUSA_SEG = 1.5               # pausa mínima entre solicitudes (consigna: >= 1 s)
TIPO = "I"                    # I = estados financieros individuales
PERIODO = "T"                 # T = trimestral
USAR_CACHE = True             # si el HTML ya fue descargado, no se vuelve a pedir

# Empresas: código interno de la SMV (value del combo) -> (nombre corto, grupo).
# Los códigos se leyeron del combo "Denominación Social" del propio portal.
# grupo "retirada": empresas que ya no figuran como vigentes; para verlas hay que
# marcar la casilla "Retiradas" del formulario (cbxRetiradas).
# Volcan y El Brocal tienen un código antiguo (retirado) y uno vigente: se usa el
# mismo nombre corto para que formen una sola serie.
EMPRESAS = {
    "50": ("BUENAVENTURA", "vigente"),
    "93832": ("CERRO VERDE", "vigente"),
    "194": ("SOUTHERN PERU", "vigente"),
    "168": ("MINSUR", "vigente"),
    "46703": ("VOLCAN", "vigente"),
    "59": ("NEXA PERU", "vigente"),
    "74": ("NEXA ATACOCHA", "vigente"),
    "255": ("EL BROCAL", "vigente"),
    "300": ("PODEROSA", "vigente"),
    "76984": ("SHOUGANG HIERRO", "vigente"),
    "77": ("SANTA LUISA", "vigente"),
    "61": ("SAN IGNACIO DE MOROCOCHA", "vigente"),
    "14668": ("CORONA", "vigente"),
    "203": ("VOLCAN", "retirada"),
    "20084": ("EL BROCAL", "retirada"),
    "76": ("RAURA", "retirada"),
    "75": ("CONDESTABLE", "retirada"),
    "112759": ("YANACOCHA", "retirada"),
    "112236": ("GOLD FIELDS LA CIMA", "retirada"),
}
TRIM_ROMANO = {"I": 1, "II": 2, "III": 3, "IV": 4}

# ----------------------------------------------------------------------------
# 2. Rutas relativas a la carpeta del proyecto
# ----------------------------------------------------------------------------
RAIZ = Path(__file__).resolve().parent.parent
DIR_CRUDOS = RAIZ / "datos_crudos"
DIR_HTML = DIR_CRUDOS / "smv_html"
DIR_HTML.mkdir(parents=True, exist_ok=True)
ARCHIVO_CRUDO = DIR_CRUDOS / f"datos_crudos_{CODIGO}.csv"
ARCHIVO_INDICE = DIR_CRUDOS / "smv_indice_documentos.csv"

# Log: se agrega (modo "a") al log común del proyecto
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | 02_scraping_web | %(message)s",
    handlers=[logging.FileHandler(RAIZ / "log_ejecucion.txt", encoding="utf-8"),
              logging.StreamHandler()],
)
log = logging.getLogger()

sesion = requests.Session()
sesion.headers["User-Agent"] = USER_AGENT


def pedir(metodo, url, **kwargs):
    """Hace la solicitud con pausa previa, reintentos y registro del código HTTP."""
    for intento in range(1, 4):
        time.sleep(PAUSA_SEG)
        try:
            r = sesion.request(metodo, url, timeout=90, **kwargs)
            if r.status_code == 200:
                return r
            log.info(f"HTTP {r.status_code} en {url[:80]} (intento {intento})")
        except requests.RequestException as e:
            log.info(f"Error de conexión: {e} (intento {intento})")
        time.sleep(5 * intento)
    raise RuntimeError(f"No se pudo descargar {url}")


def campos_formulario(soup):
    """Devuelve los campos ocultos y de texto del formulario ASP.NET."""
    return {i["name"]: i.get("value", "")
            for i in soup.find_all("input")
            if i.get("type") in ("hidden", "text") and i.get("name")}


def formulario_retiradas(soup_inicial):
    """Marca la casilla 'Retiradas': el portal recarga el combo con esas empresas."""
    datos = campos_formulario(soup_inicial)
    datos.update({"__EVENTTARGET": "ctl00$MainContent$cbxRetiradas",
                  "ctl00$MainContent$cbxRetiradas": "on",
                  "ctl00$MainContent$cboDenominacionSocial": "-1",
                  "ctl00$MainContent$cboTipo": TIPO, "ctl00$MainContent$cboPeriodo": PERIODO,
                  "ctl00$MainContent$cboAnio": "-1", "ctl00$MainContent$cboTrimestre": "-1"})
    r = pedir("POST", URL_BUSQUEDA, data=datos)
    return BeautifulSoup(r.text, "lxml")


def buscar(soup_inicial, cod_empresa, anio, retirada=False):
    """POST de búsqueda: todos los trimestres de un año para una empresa."""
    datos = campos_formulario(soup_inicial)
    if retirada:
        datos["ctl00$MainContent$cbxRetiradas"] = "on"
    datos.update({
        "ctl00$MainContent$cboDenominacionSocial": cod_empresa,
        "ctl00$MainContent$cboTipo": TIPO,
        "ctl00$MainContent$cboPeriodo": PERIODO,
        "ctl00$MainContent$cboAnio": str(anio),
        "ctl00$MainContent$cboTrimestre": "-1",        # -1 = TODOS
        "ctl00$MainContent$cbBuscar": "Buscar",
    })
    r = pedir("POST", URL_BUSQUEDA, data=datos)
    return BeautifulSoup(r.text, "lxml"), datos


def leer_grilla(soup):
    """Lee la tabla de documentos y se queda con las filas 'Estados Financieros'.
    Si hay reexpresiones (más de una por trimestre) se queda con la más reciente."""
    tabla = soup.find(id="MainContent_grdInfoFinanciera")
    filas = []
    if tabla is None:
        return filas
    for tr in tabla.find_all("tr")[1:]:
        celdas = [td.get_text(" ", strip=True) for td in tr.find_all("td")]
        boton = tr.find("input", {"type": "image"})
        if len(celdas) >= 5 and celdas[2] == "Estados Financieros" and boton:
            filas.append({"trimestre": TRIM_ROMANO.get(celdas[0]),
                          "expediente": celdas[3],
                          "fecha_presentacion": celdas[4],
                          "boton": boton["name"]})
    df = pd.DataFrame(filas)
    if df.empty:
        return []
    df["fecha_dt"] = pd.to_datetime(df["fecha_presentacion"].str[:10], format="%d/%m/%Y")
    df = df.sort_values("fecha_dt").groupby("trimestre").tail(1)  # la última presentación
    return df.drop(columns="fecha_dt").to_dict("records")


def descargar_detalle(soup_grilla, datos_busqueda, boton):
    """Simula el clic en el botón del documento y descarga la página de detalle."""
    datos = campos_formulario(soup_grilla)
    for k in ("ctl00$MainContent$cboDenominacionSocial", "ctl00$MainContent$cboTipo",
              "ctl00$MainContent$cboPeriodo", "ctl00$MainContent$cboAnio",
              "ctl00$MainContent$cboTrimestre"):
        datos[k] = datos_busqueda[k]
    if "ctl00$MainContent$cbxRetiradas" in datos_busqueda:
        datos["ctl00$MainContent$cbxRetiradas"] = "on"
    datos[boton + ".x"] = "5"     # coordenadas del clic en la imagen
    datos[boton + ".y"] = "5"
    r = pedir("POST", URL_BUSQUEDA, data=datos)
    m = re.search(r"window\.open\('([^']+)'\)", r.text)
    if not m:
        raise RuntimeError("El portal no devolvió el enlace al detalle")
    r2 = pedir("GET", URL_BASE + m.group(1))
    return r2.text, r2.status_code


def tabla_a_filas(soup, id_tabla, nombre_estado):
    """Convierte una tabla del detalle en filas largas (cuenta, columna, valor texto)."""
    tabla = soup.find(id=id_tabla)
    salida = []
    if tabla is None:
        return salida
    trs = tabla.find_all("tr")
    encabezado = [c.get_text(" ", strip=True) for c in trs[0].find_all(["th", "td"])]
    for orden, tr in enumerate(trs[1:], start=1):
        celdas = [c.get_text(" ", strip=True) for c in tr.find_all("td")]
        if len(celdas) < 3:
            continue
        for j in range(2, len(celdas)):          # columnas con valores
            salida.append({"estado": nombre_estado, "orden": orden,
                           "cuenta": celdas[0], "nota": celdas[1],
                           "columna": encabezado[j] if j < len(encabezado) else f"col{j}",
                           "num_columna": j - 1, "valor_texto": celdas[j]})
    return salida


# ----------------------------------------------------------------------------
# 3. Bucle principal: empresa -> año -> trimestre
# ----------------------------------------------------------------------------
def main():
    anio_ini, anio_fin = int(FECHA_INICIO[:4]), int(FECHA_CORTE[:4])
    log.info(f"Inicio scraping SMV {FECHA_INICIO} a {FECHA_CORTE}, {len(EMPRESAS)} empresas")

    registros, indice = [], []
    for cod, (nombre, grupo) in EMPRESAS.items():
        retirada = grupo == "retirada"
        # Sesión nueva por empresa: si el portal falla con una empresa, la sesión
        # ASP.NET queda inválida y las búsquedas siguientes vuelven vacías.
        sesion.cookies.clear()
        soup0, soup_ret = None, None
        for anio in range(anio_ini, anio_fin + 1):
            # Si ya están los 4 HTML del año en caché, no se consulta al portal
            rutas = {t: DIR_HTML / f"smv_{cod}_{anio}_T{t}.html" for t in range(1, 5)}
            if USAR_CACHE and all(p.exists() for p in rutas.values()):
                docs = [{"trimestre": t, "expediente": "", "fecha_presentacion": "",
                         "boton": None} for t in range(1, 5)]
                soup_g, datos_b = None, None
            else:
                if soup0 is None:   # se abre el formulario solo si hace falta consultar
                    r0 = pedir("GET", URL_BUSQUEDA)
                    log.info(f"{nombre}: página de búsqueda SMV HTTP {r0.status_code}")
                    soup0 = BeautifulSoup(r0.text, "lxml")
                    if retirada:    # formulario con el combo de empresas retiradas
                        soup_ret = formulario_retiradas(soup0)
                soup_g, datos_b = buscar(soup_ret if retirada else soup0, cod, anio, retirada)
                docs = leer_grilla(soup_g)
                log.info(f"{nombre} {anio}: {len(docs)} trimestres listados (HTTP 200)")

            for d in docs:
                t = d["trimestre"]
                ruta = rutas[t]
                if not (USAR_CACHE and ruta.exists()):
                    try:
                        html, codigo_http = descargar_detalle(soup_g, datos_b, d["boton"])
                    except RuntimeError as e:
                        log.info(f"  {nombre} {anio}-T{t}: ERROR {e}")
                        continue
                    ruta.write_text(html, encoding="utf-8")
                    log.info(f"  {nombre} {anio}-T{t}: detalle descargado HTTP {codigo_http}")

                # Parseo del HTML guardado (siempre desde el archivo crudo)
                soup_d = BeautifulSoup(ruta.read_text(encoding="utf-8"), "lxml")
                texto = soup_d.get_text(" ")
                unidad = re.search(r"\(\s*EN\s+([^)]+?)\s*\)", texto)
                filas = (tabla_a_filas(soup_d, "grdBalanceGeneral", "situacion_financiera")
                         + tabla_a_filas(soup_d, "grdEstadoGP", "resultados"))
                for f in filas:
                    f.update({"cod_smv": cod, "empresa": nombre, "anio": anio,
                              "trimestre": t, "unidad": unidad.group(1) if unidad else ""})
                registros.extend(filas)
                indice.append({"cod_smv": cod, "empresa": nombre, "anio": anio,
                               "trimestre": t, "expediente": d["expediente"],
                               "fecha_presentacion": d["fecha_presentacion"],
                               "archivo_html": ruta.name, "filas_extraidas": len(filas)})

    # ------------------------------------------------------------------------
    # 4. Guardado del crudo (valores como texto, sin editar)
    # ------------------------------------------------------------------------
    crudo = pd.DataFrame(registros)[["cod_smv", "empresa", "anio", "trimestre", "unidad",
                                     "estado", "orden", "cuenta", "nota", "num_columna",
                                     "columna", "valor_texto"]]
    crudo.to_csv(ARCHIVO_CRUDO, index=False, encoding="utf-8")
    idx = pd.DataFrame(indice)
    # el índice conserva expediente y fecha de la primera descarga si ya existía
    if ARCHIVO_INDICE.exists():
        viejo = pd.read_csv(ARCHIVO_INDICE, dtype=str)
        idx = idx.astype(str).merge(viejo[["cod_smv", "anio", "trimestre", "expediente",
                                           "fecha_presentacion"]],
                                    on=["cod_smv", "anio", "trimestre"], how="left",
                                    suffixes=("", "_ant"))
        for c in ("expediente", "fecha_presentacion"):
            idx[c] = idx[c].where(idx[c] != "", idx[c + "_ant"])
        idx = idx.drop(columns=["expediente_ant", "fecha_presentacion_ant"])
    idx.to_csv(ARCHIVO_INDICE, index=False, encoding="utf-8")
    log.info(f"Crudo SMV guardado: {ARCHIVO_CRUDO.name} ({len(crudo)} filas, "
             f"{len(idx)} empresa-trimestres)")


if __name__ == "__main__":
    main()
