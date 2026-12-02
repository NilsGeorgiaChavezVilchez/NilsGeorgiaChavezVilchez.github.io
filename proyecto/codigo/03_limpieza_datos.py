# Nombres y apellidos: Nils Georgia Chavez Vilchez
# Código de matrícula: 2024200493L
# Tema N.º 87: Apalancamiento y rentabilidad de las mineras peruanas: descomposición DuPont
# Fecha de extracción: 2026-11-25
"""
03_limpieza_datos.py
Depura los tres crudos, los armoniza a frecuencia TRIMESTRAL y los une por la
llave común (empresa, anio, trimestre):

  datos_crudos_2024200493L.csv  (SMV, scraping)  -> cuentas contables por empresa-trimestre
  api_bcrp_crudo.csv            (BCRP, API)      -> cobre, oro y tipo de cambio (mensual -> trimestral)
  api_yfinance_crudo.csv        (Yahoo, API)     -> precio diario -> retorno trimestral de la acción

Luego calcula el ROE, sus tres componentes DuPont y las variables del modelo,
trata faltantes y valores extremos, y guarda datos_procesados_2024200493L.csv.

Versión 2 (2026-11-29). Mejoras, sin tocar los datos crudos ni las 29 columnas originales:
  - Separa el PASIVO TOTAL de la DEUDA FINANCIERA (préstamos, sobregiros, bonos y otros
    pasivos financieros que devengan interés). La razón pasivo/patrimonio se mantiene como
    regresor de H1; deuda financiera/patrimonio se agrega como medida complementaria.
  - Extrae gastos financieros, utilidad operativa (EBIT) y utilidad antes de impuestos (EBT)
    para la descomposición DuPont de cinco factores (solo complementaria).
  - Calcula saldos PROMEDIO (cierre del trimestre y del trimestre anterior) y el ROE/ROA con
    saldos promedio, para comparar con la versión de cierre (la principal).
  - Verifica que la columna "Específico" (trimestral) sea coherente con la "Acumulada" del
    año (suma de trimestres = acumulado) y guarda el control en datos_procesados/.
  - Marca patrimonio negativo, cambios de moneda de presentación y valores atípicos, y usa
    logaritmos seguros (solo de valores positivos).
"""

import re
import logging
from pathlib import Path

import numpy as np
import pandas as pd

FECHA_INICIO = "2000-01-01"
FECHA_CORTE = "2025-12-31"
CODIGO = "2024200493L"

RAIZ = Path(__file__).resolve().parent.parent
DIR_CRUDOS = RAIZ / "datos_crudos"
DIR_PROC = RAIZ / "datos_procesados"
DIR_PROC.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | 03_limpieza_datos | %(message)s",
    handlers=[logging.FileHandler(RAIZ / "log_ejecucion.txt", encoding="utf-8"),
              logging.StreamHandler()],
)
log = logging.getLogger()

# Cuentas que se toman de la SMV. El nombre de las cuentas cambió con los años
# (plan contable antiguo hasta 2010, NIIF desde 2011, formato actual desde 2016),
# por eso cada variable tiene una LISTA de patrones en orden de prioridad:
# se usa el primero que aparezca en el estado de esa empresa-trimestre.
CUENTAS = {
    "activos": ("situacion_financiera", [r"^total (de )?activos?$"]),
    "pasivos": ("situacion_financiera", [r"^total (de )?pasivos?$"]),
    "patrimonio": ("situacion_financiera", [r"^total patrimonio( neto)?$"]),
    "ingresos": ("resultados", [r"^total de ingresos de actividades ordinarias$",   # 2011-2015
                                r"^ingresos de actividades ordinarias$",            # 2016-2025
                                r"^ventas netas \(ingresos operacionales\)$"]),    # 2000-2010
    "utilidad_neta": ("resultados", [r"^(utilidad|ganancia) \(p[ée]rdida\) neta del ejercicio$"]),
    # --- Nuevas cuentas (versión 2), para la DuPont de cinco factores ---
    "ebit": ("resultados", [r"^utilidad operativa$",                                   # 2000-2010
                            r"^ganancia \(p[ée]rdida\) operativa$",                     # NIIF
                            r"^ganancia \(p[ée]rdida\) por actividades de operaci[oó]n$"]),
    "ebt": ("resultados", [r"^resultado antes de participaciones y del impuesto a la renta$",
                           r"^resultados? antes de (gastos|partidas) extraordinari[ao]s, participaciones y del impuesto a la renta$",
                           r"^ganancia \(p[ée]rdida\) antes de impuestos$",
                           r"^resultado antes de impuesto a las ganancias$"]),
    "gastos_financieros": ("resultados", [r"^gastos financieros$"]),
}

# Deuda financiera = pasivos que devengan interés. A diferencia de las cuentas anteriores,
# aquí se SUMAN todas las líneas que coinciden (p. ej. "Otros pasivos financieros" aparece
# dos veces en el formato NIIF: corriente y no corriente). Cada formato usa sus propios nombres:
#   2000-2002: sobregiros y pagarés bancarios + parte corriente de deudas LP + deudas LP
#   2003-2005: sobregiros bancarios + préstamos bancarios + parte corriente de deudas LP + deudas LP
#   2006-2010: sobregiros bancarios + obligaciones financieras (corriente y no corriente)
#   2011-2025: otros pasivos financieros (corriente y no corriente; incluye arrendamientos NIIF 16)
DEUDA_FINANCIERA = [r"^otros pasivos financieros$", r"^obligaciones financieras$",
                    r"^sobregiros bancarios$", r"^sobregiros y pagar[ée]s bancarios$",
                    r"^pr[ée]stamos bancarios$", r"^deudas a largo plazo$",
                    r"^parte corriente de las deudas a largo plazo$"]


def log_seguro(x):
    """Logaritmo natural solo de valores positivos; cero o negativo -> NaN (no -inf)."""
    x = pd.to_numeric(x, errors="coerce")
    return np.log(x.where(x > 0))


def texto_a_numero(valor):
    """Convierte '1,234' -> 1234 y '(5,678)' -> -5678 (los paréntesis son negativos)."""
    if pd.isna(valor):
        return np.nan
    v = str(valor).strip().replace(",", "")
    if v in ("", "-"):
        return np.nan
    negativo = v.startswith("(") and v.endswith(")")
    v = v.strip("()")
    try:
        numero = float(v)
    except ValueError:
        return np.nan
    return -numero if negativo else numero


# ----------------------------------------------------------------------------
# 1. SMV: de formato largo (una fila por cuenta) a una fila por empresa-trimestre
# ----------------------------------------------------------------------------
smv = pd.read_csv(DIR_CRUDOS / f"datos_crudos_{CODIGO}.csv", dtype={"cod_smv": str})
log.info(f"SMV crudo leído: {len(smv)} filas")

# Columna 1 = periodo actual: saldo al cierre (balance) o flujo "Específico" del trimestre (resultados)
smv = smv[smv["num_columna"] == 1].copy()
smv["cuenta_norm"] = (smv["cuenta"].str.lower()
                      .str.replace(r"\s+", " ", regex=True).str.strip())

partes = []
for variable, (estado, patrones) in CUENTAS.items():
    sel = smv[smv["estado"] == estado].copy()
    # prioridad = posición del primer patrón que coincide (99 = ninguno)
    sel["prioridad"] = 99
    for k, patron in reversed(list(enumerate(patrones))):
        sel.loc[sel["cuenta_norm"].str.match(patron), "prioridad"] = k
    sel = sel[sel["prioridad"] < 99]
    # por empresa-trimestre: el patrón de mayor prioridad y, si se repite, la primera fila
    sel = (sel.sort_values(["prioridad", "orden"])
              .groupby(["cod_smv", "anio", "trimestre"]).head(1))
    sel = sel[["cod_smv", "empresa", "anio", "trimestre", "unidad", "valor_texto"]].copy()
    sel[variable] = sel["valor_texto"].map(texto_a_numero)
    partes.append(sel.drop(columns="valor_texto").set_index(
        ["cod_smv", "empresa", "anio", "trimestre", "unidad"]))
panel = pd.concat(partes, axis=1).reset_index()

# Deuda financiera: suma de las líneas que coinciden en el balance de cada empresa-trimestre
bal = smv[smv["estado"] == "situacion_financiera"].copy()
bal = bal[bal["cuenta_norm"].str.match("|".join(DEUDA_FINANCIERA))]
bal["monto"] = bal["valor_texto"].map(texto_a_numero)
deuda = (bal.groupby(["cod_smv", "anio", "trimestre"])["monto"].sum(min_count=1)
            .rename("deuda_financiera").reset_index())
panel = panel.merge(deuda, on=["cod_smv", "anio", "trimestre"], how="left")
# Los gastos financieros se publican con signo negativo (entre paréntesis): se usa su valor absoluto
panel["gastos_financieros"] = panel["gastos_financieros"].abs()
log.info(f"Deuda financiera identificada en {int(panel['deuda_financiera'].notna().sum())} de "
         f"{len(panel)} empresa-trimestres; EBIT en {int(panel['ebit'].notna().sum())}; "
         f"EBT en {int(panel['ebt'].notna().sum())}")

# Control trimestral vs acumulado: en el Estado de Resultados la columna 1 es el flujo
# "Específico" del trimestre y la columna 3 el "Acumulado" del 1 de enero al cierre. Si los
# datos son trimestrales, la suma de los trimestres específicos del año debe igualar al acumulado.
smv_all = pd.read_csv(DIR_CRUDOS / f"datos_crudos_{CODIGO}.csv", dtype={"cod_smv": str})
smv_all = smv_all[(smv_all["estado"] == "resultados") & smv_all["num_columna"].isin([1, 3])].copy()
smv_all["cuenta_norm"] = (smv_all["cuenta"].str.lower()
                          .str.replace(r"\s+", " ", regex=True).str.strip())
control = []
for variable in ["ingresos", "utilidad_neta"]:
    patrones = CUENTAS[variable][1]
    sel = smv_all.copy()
    sel["prioridad"] = 99
    for k, patron in reversed(list(enumerate(patrones))):
        sel.loc[sel["cuenta_norm"].str.match(patron), "prioridad"] = k
    sel = sel[sel["prioridad"] < 99]
    sel = (sel.sort_values(["prioridad", "orden"])
              .groupby(["cod_smv", "anio", "trimestre", "num_columna"]).head(1))
    sel["v"] = sel["valor_texto"].map(texto_a_numero)
    w = sel.pivot_table(index=["cod_smv", "empresa", "anio", "trimestre"], columns="num_columna",
                        values="v", aggfunc="first").reset_index()
    w.columns.name = None
    w = w.rename(columns={1: "especifico", 3: "acumulado"}).sort_values(["cod_smv", "anio", "trimestre"])
    # suma acumulada de los trimestres específicos del mismo año (solo si no falta ninguno)
    w["n_trim"] = w.groupby(["cod_smv", "anio"]).cumcount() + 1
    w["suma_especificos"] = w.groupby(["cod_smv", "anio"])["especifico"].cumsum()
    w["completo"] = w["n_trim"] == w["trimestre"]
    w["diferencia"] = w["suma_especificos"] - w["acumulado"]
    w["coincide"] = (w["diferencia"].abs() <= np.maximum(1.0, 0.005 * w["acumulado"].abs()))
    # Una diferencia que se repite igual en los trimestres siguientes del año es el arrastre de
    # una reexpresión de un trimestre anterior (la empresa corrigió el acumulado), no un error nuevo.
    dif_prev = w.groupby(["cod_smv", "anio"])["diferencia"].shift(1)
    w["nueva_discrepancia"] = (~w["coincide"]) & ~np.isclose(w["diferencia"], dif_prev.fillna(1e18), atol=1)
    # Señal de error grave: un trimestre 2-4 cuyo valor "Específico" es igual al "Acumulado"
    # (sería un dato acumulado cargado como trimestral)
    w["especifico_igual_acumulado"] = ((w["trimestre"] > 1) & np.isclose(w["especifico"], w["acumulado"])
                                       & (w["especifico"] != 0))
    w["variable"] = variable
    control.append(w)
control = pd.concat(control)
control.to_csv(DIR_PROC / "control_trimestral_vs_acumulado.csv", index=False, sep=";", encoding="utf-8")
comp = control[control["completo"]]
for variable, g in comp.groupby("variable"):
    log.info(f"Control trimestral vs acumulado ({variable}): {int(g['coincide'].sum())} de {len(g)} "
             f"empresa-trimestres coinciden ({100 * g['coincide'].mean():.1f} %); discrepancias nuevas "
             f"(reexpresiones) = {int(g['nueva_discrepancia'].sum())}, mediana "
             f"{100 * (g.loc[g['nueva_discrepancia'], 'diferencia'].abs() / g.loc[g['nueva_discrepancia'], 'acumulado'].abs()).median():.2f} % "
             f"del acumulado; trimestres con Específico = Acumulado: {int(g['especifico_igual_acumulado'].sum())}")

# Volcan y El Brocal aparecen con un código antiguo y uno vigente. Si un mismo
# trimestre figura con los dos códigos, se conserva el del código vigente.
CODIGOS_ANTIGUOS = {"203", "20084"}
panel["es_antiguo"] = panel["cod_smv"].isin(CODIGOS_ANTIGUOS)
n_antes = len(panel)
panel = (panel.sort_values("es_antiguo")
              .drop_duplicates(["empresa", "anio", "trimestre"], keep="first")
              .drop(columns="es_antiguo"))
log.info(f"Trimestres duplicados por cambio de código SMV eliminados: {n_antes - len(panel)}")

# Moneda de presentación según el encabezado del estado financiero
panel["moneda"] = np.where(panel["unidad"].str.upper().str.contains("DOLAR|DÓLAR"), "USD", "PEN")
log.info(f"SMV: {len(panel)} empresa-trimestres; monedas: {panel['moneda'].value_counts().to_dict()}")

# ----------------------------------------------------------------------------
# 2. BCRP: mensual -> trimestral (promedio de los 3 meses)
# ----------------------------------------------------------------------------
MESES = {"Ene": 1, "Feb": 2, "Mar": 3, "Abr": 4, "May": 5, "Jun": 6,
         "Jul": 7, "Ago": 8, "Sep": 9, "Set": 9, "Oct": 10, "Nov": 11, "Dic": 12}
NOMBRES_BCRP = {"PN01652XM": "cobre", "PN01654XM": "oro", "PN01207PM": "tc"}

bcrp = pd.read_csv(DIR_CRUDOS / "api_bcrp_crudo.csv")
bcrp["valor"] = pd.to_numeric(bcrp["valor"], errors="coerce")       # "n.d." -> NaN
bcrp["anio"] = bcrp["periodo"].str[-4:].astype(int)
bcrp["mes"] = bcrp["periodo"].str[:3].map(MESES)
bcrp["trimestre"] = (bcrp["mes"] - 1) // 3 + 1
bcrp["serie"] = bcrp["codigo_serie"].map(NOMBRES_BCRP)
macro = (bcrp.pivot_table(index=["anio", "trimestre"], columns="serie",
                          values="valor", aggfunc="mean").reset_index())
macro.columns.name = None
macro["cobre"] = macro["cobre"] / 100        # ¢US$/lb -> US$/lb
macro = macro.rename(columns={"cobre": "precio_cobre", "oro": "precio_oro",
                              "tc": "tipo_cambio"})
log.info(f"BCRP: {len(macro)} trimestres armonizados")

# ----------------------------------------------------------------------------
# 3. Yahoo Finance: precio de cierre del último día del trimestre -> retorno trimestral
# ----------------------------------------------------------------------------
yfd = pd.read_csv(DIR_CRUDOS / "api_yfinance_crudo.csv", parse_dates=["Date"])
yfd = yfd.sort_values(["empresa", "Date"])
yfd["anio"] = yfd["Date"].dt.year
yfd["trimestre"] = yfd["Date"].dt.quarter
cierre = yfd.groupby(["empresa", "anio", "trimestre"])["Close"].last().reset_index()
cierre["retorno_accion"] = cierre.groupby("empresa")["Close"].pct_change() * 100
cierre = cierre.rename(columns={"Close": "precio_accion"})
log.info(f"yfinance: {len(cierre)} empresa-trimestres con precio de cierre")

# ----------------------------------------------------------------------------
# 4. Unión por la llave común
# ----------------------------------------------------------------------------
df = panel.merge(macro, on=["anio", "trimestre"], how="left")
df = df.merge(cierre, on=["empresa", "anio", "trimestre"], how="left")
df["periodo"] = df["anio"].astype(str) + "T" + df["trimestre"].astype(str)
df = df[(df["anio"] >= int(FECHA_INICIO[:4])) & (df["anio"] <= int(FECHA_CORTE[:4]))]

# ----------------------------------------------------------------------------
# 5. Variables del estudio
# ----------------------------------------------------------------------------
# Activos en millones de US$ (los estados en soles se convierten con el TC del trimestre)
factor_usd = np.where(df["moneda"] == "USD", 1.0, 1.0 / df["tipo_cambio"])
df["activos_musd"] = df["activos"] / 1000 * factor_usd
df["ln_activos"] = log_seguro(df["activos_musd"])

# DuPont (trimestral, en porcentaje): ROE = margen x rotación x multiplicador
df["roe"] = df["utilidad_neta"] / df["patrimonio"] * 100
df["roa"] = df["utilidad_neta"] / df["activos"] * 100
df["margen_neto"] = df["utilidad_neta"] / df["ingresos"] * 100
df["rotacion"] = df["ingresos"] / df["activos"]
df["multiplicador"] = df["activos"] / df["patrimonio"]
df["apalancamiento"] = df["pasivos"] / df["patrimonio"]          # deuda / patrimonio
df["ln_cobre"] = log_seguro(df["precio_cobre"])
df["ln_oro"] = log_seguro(df["precio_oro"])

# --- Versión 2: deuda financiera y DuPont de cinco factores ---
df["deuda_fin_patrimonio"] = df["deuda_financiera"] / df["patrimonio"]   # deuda con costo / patrimonio
df["deuda_fin_activos"] = df["deuda_financiera"] / df["activos"]         # deuda con costo / activos
df["pasivo_sin_costo_activos"] = (df["pasivos"] - df["deuda_financiera"]) / df["activos"]
# DuPont de cinco factores: ROE = (UN/EBT) x (EBT/EBIT) x (EBIT/Ventas) x (Ventas/Activos) x (Activos/Patrimonio)
# Solo se define cuando EBT > 0 y EBIT > 0 (con pérdidas las razones cambian de signo y no se
# interpretan como "carga"); fuera de ese caso quedan vacías.
ok5 = (df["ebt"] > 0) & (df["ebit"] > 0) & (df["ingresos"] > 0) & (df["patrimonio"] > 0)
df["carga_tributaria"] = (df["utilidad_neta"] / df["ebt"]).where(ok5)
df["carga_intereses"] = (df["ebt"] / df["ebit"]).where(ok5)
df["margen_operativo"] = (df["ebit"] / df["ingresos"] * 100).where(ok5)

# Saldos promedio: (cierre del trimestre + cierre del trimestre anterior) / 2, solo si el
# trimestre anterior existe, es consecutivo y está en la misma moneda.
df["t_idx"] = df["anio"] * 4 + df["trimestre"]
df = df.sort_values(["empresa", "t_idx"])
g = df.groupby("empresa")
consec = (g["t_idx"].diff() == 1) & (g["moneda"].shift(1) == df["moneda"])
df["cambio_moneda"] = ((g["moneda"].shift(1) != df["moneda"]) & g["moneda"].shift(1).notna()).astype(int)
for v in ["activos", "patrimonio"]:
    df[v + "_prom"] = ((df[v] + g[v].shift(1)) / 2).where(consec)
df["roe_prom"] = (df["utilidad_neta"] / df["patrimonio_prom"] * 100).where(
    (df["patrimonio_prom"] > 0) & (df["patrimonio"] > 0))
df["roa_prom"] = (df["utilidad_neta"] / df["activos_prom"] * 100).where(df["activos_prom"] > 0)
log.info(f"Cambios de moneda de presentación dentro de una empresa: {int(df['cambio_moneda'].sum())}")

# ----------------------------------------------------------------------------
# 6. Faltantes y valores extremos
# ----------------------------------------------------------------------------
n0 = len(df)
faltan = df[["activos", "pasivos", "patrimonio", "ingresos", "utilidad_neta"]].isna().any(axis=1)
log.info(f"Observaciones con alguna cuenta faltante (se eliminan): {int(faltan.sum())}")
df = df[~faltan]
# Con patrimonio negativo el ROE y el multiplicador no tienen interpretación económica:
# la fila se conserva (las cuentas son datos reales de la SMV), pero las razones quedan vacías
# y esas observaciones no entran a la regresión.
neg = df["patrimonio"] <= 0
log.info(f"Observaciones con patrimonio <= 0 (razones -> NaN, se conservan): {int(neg.sum())}")
df.loc[neg, ["roe", "multiplicador", "apalancamiento", "deuda_fin_patrimonio"]] = np.nan
df["patrimonio_negativo"] = neg.astype(int)
# Total de activos igual a cero: el estado presentado es inconsistente (error de la
# fuente); la fila se conserva pero sus razones quedan vacías.
sin_activos = df["activos"] <= 0
log.info(f"Observaciones con activos <= 0 (estado inconsistente, razones -> NaN): {int(sin_activos.sum())}")
df.loc[sin_activos, ["roe", "roa", "margen_neto", "rotacion", "multiplicador",
                     "apalancamiento", "activos_musd", "ln_activos", "deuda_fin_activos",
                     "pasivo_sin_costo_activos", "roe_prom", "roa_prom"]] = np.nan
sin_ventas = df["ingresos"] <= 0
log.info(f"Observaciones sin ingresos (margen no definido -> NaN): {int(sin_ventas.sum())}")
df.loc[sin_ventas, ["margen_neto"]] = np.nan

# Winsorización al 1 % y 99 % solo para las variables de la regresión (columnas *_w).
# Las razones originales se conservan para que la identidad DuPont siga cumpliéndose.
for v in ["roe", "apalancamiento"]:
    p1, p99 = df[v].quantile([0.01, 0.99])
    n_ext = int(((df[v] < p1) | (df[v] > p99)).sum())
    df[v + "_w"] = df[v].clip(p1, p99)
    log.info(f"Winsorización {v}: p1={p1:.3f}, p99={p99:.3f}, {n_ext} valores recortados")

# La winsorización NO se aplica a margen, rotación ni multiplicador: la identidad DuPont
# (roe = margen x rotación x multiplicador) se verifica y se usa siempre con las razones originales.
err = (df["margen_neto"] * df["rotacion"] * df["multiplicador"] - df["roe"]).abs()
log.info(f"Identidad DuPont con razones originales: error máximo = {np.nanmax(err):.2e} p.p.")
# Deuda financiera / patrimonio: también se winsoriza (solo para la regresión complementaria)
p1, p99 = df["deuda_fin_patrimonio"].quantile([0.01, 0.99])
df["deuda_fin_patrimonio_w"] = df["deuda_fin_patrimonio"].clip(p1, p99)
# Atípicos del ROE (marcados, NO eliminados): fuera de [Q1 - 3*RIC, Q3 + 3*RIC]
q1, q3 = df["roe"].quantile([0.25, 0.75])
df["atipico_roe"] = ((df["roe"] < q1 - 3 * (q3 - q1)) | (df["roe"] > q3 + 3 * (q3 - q1))).astype(int)
log.info(f"ROE atípico (fuera de 3 RIC, se marca y se conserva): {int(df['atipico_roe'].sum())}")

# ----------------------------------------------------------------------------
# 7. Guardado
# ----------------------------------------------------------------------------
# Orden de columnas: Id, periodo (anio, periodo, trimestre), llave de la empresa y variables.
columnas = ["anio", "periodo", "trimestre", "empresa", "cod_smv", "moneda",
            "activos", "pasivos", "patrimonio", "ingresos", "utilidad_neta",
            "roe", "roa", "margen_neto", "rotacion", "multiplicador", "apalancamiento",
            "activos_musd", "ln_activos", "roe_w", "apalancamiento_w",
            "precio_cobre", "precio_oro", "tipo_cambio", "ln_cobre", "ln_oro",
            "precio_accion", "retorno_accion",
            # --- columnas nuevas (versión 2), al final para no alterar las originales ---
            "deuda_financiera", "gastos_financieros", "ebit", "ebt",
            "deuda_fin_patrimonio", "deuda_fin_patrimonio_w", "deuda_fin_activos",
            "pasivo_sin_costo_activos", "carga_tributaria", "carga_intereses", "margen_operativo",
            "activos_prom", "patrimonio_prom", "roe_prom", "roa_prom",
            "patrimonio_negativo", "cambio_moneda", "atipico_roe"]
df = (df[columnas].sort_values(["anio", "trimestre", "empresa"])
        .round(6).reset_index(drop=True))
df.insert(0, "Id", np.arange(1, len(df) + 1))     # identificador correlativo 1, 2, 3, ...
salida = DIR_PROC / f"datos_procesados_{CODIGO}.csv"
# separador punto y coma (;) y punto decimal, para abrirlo bien en Excel en español
df.to_csv(salida, index=False, sep=";", encoding="utf-8", lineterminator="\n")   # mismo SHA-256 en Windows y Linux
log.info(f"Procesado guardado: {salida.name} ({len(df)} filas de {n0}, "
         f"{df['empresa'].nunique()} empresas, {df['periodo'].nunique()} trimestres, "
         f"{df.shape[1]} columnas)")

# Huella digital SHA-256 del archivo procesado (para el README y el anexo del artículo)
import hashlib
huella = hashlib.sha256(salida.read_bytes()).hexdigest()
log.info(f"SHA-256 de {salida.name}: {huella}")
