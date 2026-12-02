# Nombres y apellidos: Nils Georgia Chavez Vilchez
# Código de matrícula: 2024200493L
# Tema N.º 87: Apalancamiento y rentabilidad de las mineras peruanas: descomposición DuPont
# Fecha de extracción: 2026-11-25
"""
04_analisis.py  (versión 3, 2026-11-30)
Genera, solo a partir de datos_procesados_2024200493L.csv (y de la matriz de antecedentes,
que va escrita dentro de este mismo script), todas las tablas y figuras del artículo:
  - tablas en salidas/ como .csv (y .tex para LaTeX);
  - figuras en salidas/ como .svg (vectorial) y .png (300 ppp);
  - resultados_clave.json y resumen_resultados.txt con los números que cita el artículo.

Modelo central (identidad contable, no se estima):
    ROE = margen neto x rotación de activos x multiplicador de capital
Modelo econométrico base (panel de empresas i y trimestres t), definido ANTES de ver resultados:
    ROE_it = a_i + b1*(Pasivo/Patrimonio)_it + b2*ln(Cobre)_t + b3*ln(Activos)_it
                 + b4*TipoCambio_t (Modelo 1)  ó  + b4*ln(Oro)_t (Modelo 2) + e_it

Hipótesis (las mismas cuatro del proyecto, sin cambios en su enunciado):
  H1. La razón deuda/patrimonio tiene un efecto positivo sobre el ROE (efecto palanca).
  H2. El precio internacional del cobre tiene un efecto positivo sobre el ROE.
  H3. El margen neto es el componente DuPont que más contribuye a la variabilidad del ROE,
      por encima del multiplicador de capital. Contraste inferencial: la contribución de
      Shapley del margen a las variaciones del ROE es mayor que la de la rotación Y que la
      del multiplicador (dos contrastes unilaterales; prueba de intersección-unión).
      Versión 3: la inferencia combina dos bootstrap, uno por bloques de empresa (dependencia
      temporal dentro de cada empresa) y otro por bloques de trimestres comunes (remuestrea
      trimestres consecutivos con todas las empresas a la vez, por lo que conserva la
      dependencia transversal). Se rechaza H0 solo si ambos esquemas la rechazan.
  H4. La rentabilidad pasada anticipa el endeudamiento futuro (Granger: ROE -> deuda).
      Se interpreta como PRECEDENCIA PREDICTIVA, no como causalidad económica.
      Versión 3: se separa el canal de la deuda (crecimiento del pasivo y de la deuda
      financiera) del canal contable del patrimonio (crecimiento del patrimonio).

Tres tipos de evidencia que el artículo distingue:
  (1) identidad contable (DuPont y Shapley: se cumplen por construcción),
  (2) asociación estadística (correlaciones y regresiones de panel),
  (3) causalidad económica (solo con supuestos de identificación: variables instrumentales,
      cuya validez se evalúa con la prueba de Sargan).

Semilla aleatoria: 493 (últimos cuatro dígitos del código de matrícula, 0493).
Los componentes DuPont NUNCA entran como regresores del ROE (su producto es el propio ROE).
"""

import io
import json
import logging
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats
import matplotlib
matplotlib.use("Agg")                     # genera imágenes sin abrir ventanas
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, ListedColormap
from matplotlib.patches import FancyBboxPatch, Patch
from matplotlib.lines import Line2D
import statsmodels.api as sm
from statsmodels.stats.outliers_influence import variance_inflation_factor
from statsmodels.tsa.stattools import adfuller, acf
from statsmodels.stats.diagnostic import het_breuschpagan, acorr_ljungbox, het_arch
from linearmodels.iv import IV2SLS
from linearmodels.panel import PanelOLS, PooledOLS, RandomEffects

FECHA_INICIO = "2000-01-01"
FECHA_CORTE = "2025-12-31"
CODIGO = "2024200493L"
SEMILLA = 493        # últimos cuatro dígitos del código de matrícula 2024200493L (0493)
ALFA = 0.05          # nivel de significancia de todos los contrastes de hipótesis
B_BOOT = 1000        # réplicas bootstrap de los coeficientes (cada réplica reestima el panel)
B_SH = 1999          # réplicas bootstrap de las participaciones de Shapley (p mínimo = 1/2000)

RAIZ = Path(__file__).resolve().parent.parent
DIR_SAL = RAIZ / "salidas"
DIR_SAL.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | 04_analisis | %(message)s",
    handlers=[logging.FileHandler(RAIZ / "log_ejecucion.txt", encoding="utf-8"),
              logging.StreamHandler()],
)
log = logging.getLogger()
logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)
CLAVE = {}           # números clave que se guardan en resultados_clave.json


# ============================================================================
# 0. DATOS Y VARIABLES DERIVADAS
# ============================================================================
df = pd.read_csv(RAIZ / "datos_procesados" / f"datos_procesados_{CODIGO}.csv", sep=";")
df["fecha"] = pd.PeriodIndex.from_fields(year=df["anio"], quarter=df["trimestre"],
                                         freq="Q").to_timestamp(how="start")
df["t"] = df["anio"] * 4 + df["trimestre"]          # contador de trimestres (para rezagos)
df = df.sort_values(["empresa", "t"]).reset_index(drop=True)
log.info(f"Procesado leído: {len(df)} filas, {df['empresa'].nunique()} empresas, {df.shape[1]} columnas")

# Metal principal de cada empresa (según su producción principal; para heterogeneidad)
METAL = {"CERRO VERDE": "Cobre", "SOUTHERN PERU": "Cobre", "CONDESTABLE": "Cobre",
         "BUENAVENTURA": "Oro", "PODEROSA": "Oro", "YANACOCHA": "Oro", "GOLD FIELDS LA CIMA": "Oro",
         "MINSUR": "Estaño y hierro", "SHOUGANG HIERRO": "Estaño y hierro",
         "VOLCAN": "Polimetálica", "NEXA PERU": "Polimetálica", "NEXA ATACOCHA": "Polimetálica",
         "EL BROCAL": "Polimetálica", "RAURA": "Polimetálica", "SANTA LUISA": "Polimetálica",
         "SAN IGNACIO DE MOROCOCHA": "Polimetálica", "CORONA": "Polimetálica"}
METAL_DETALLE = {"CERRO VERDE": "Cobre", "SOUTHERN PERU": "Cobre", "CONDESTABLE": "Cobre",
                 "BUENAVENTURA": "Oro y plata", "PODEROSA": "Oro", "YANACOCHA": "Oro",
                 "GOLD FIELDS LA CIMA": "Oro y cobre", "MINSUR": "Estaño",
                 "SHOUGANG HIERRO": "Hierro", "VOLCAN": "Zinc, plomo y plata",
                 "NEXA PERU": "Zinc, plomo y cobre", "NEXA ATACOCHA": "Zinc y plomo",
                 "EL BROCAL": "Cobre, zinc y plomo", "RAURA": "Zinc, plomo y cobre",
                 "SANTA LUISA": "Zinc y plomo", "SAN IGNACIO DE MOROCOCHA": "Zinc, plomo y plata",
                 "CORONA": "Zinc, plomo, cobre y plata"}
RETIRADAS = ["RAURA", "CONDESTABLE", "YANACOCHA", "GOLD FIELDS LA CIMA"]
GRUPOS = ["Cobre", "Oro", "Polimetálica", "Estaño y hierro"]
df["metal"] = df["empresa"].map(METAL)
for g_ in GRUPOS:
    df["g_" + g_] = (df["metal"] == g_).astype(int)


def rezago(v, k, datos=None):
    """Rezago k de v dentro de cada empresa (vacío si faltan trimestres intermedios).
    Con k negativo es un adelanto."""
    d = df if datos is None else datos
    previo = d.groupby("empresa")[v].shift(k)
    t_previo = d.groupby("empresa")["t"].shift(k)
    return previo.where(d["t"] - t_previo == k)


# Rezagos y diferencias
for v in ["roe_w", "apalancamiento_w", "deuda_fin_patrimonio_w"]:
    for k in range(1, 5):
        df[f"{v}_l{k}"] = rezago(v, k)
df["ln_activos_l1"] = rezago("ln_activos", 1)
for v in ["ln_cobre", "ln_activos", "tipo_cambio"]:
    df[f"d_{v}_f"] = df[v] - rezago(v, 1)          # primera diferencia dentro de la empresa
df["d_roe_w"] = df["roe_w"] - df["roe_w_l1"]
df["d_roe_w_l1"] = df["roe_w_l1"] - df["roe_w_l2"]
df["d_apalancamiento_w"] = df["apalancamiento_w"] - df["apalancamiento_w_l1"]

# Variables macro (una sola serie por trimestre): diferencias, rezagos y componente cíclico
macro = (df.groupby("t")[["ln_cobre", "ln_oro", "tipo_cambio", "precio_cobre", "precio_oro"]]
           .first().sort_index())
macro["d_ln_cobre"] = macro["ln_cobre"].diff()
macro["d_ln_oro"] = macro["ln_oro"].diff()
macro["d_tipo_cambio"] = macro["tipo_cambio"].diff()
# Componente cíclico del cobre: desvío del ln(precio) respecto de su media móvil de 16 trimestres
# (4 años) ANTERIORES; no usa información futura.
macro["cobre_ciclo"] = macro["ln_cobre"] - macro["ln_cobre"].shift(1).rolling(16).mean()
for k in range(1, 9):
    macro[f"ln_cobre_l{k}"] = macro["ln_cobre"].shift(k)
for k in range(1, 5):
    macro[f"ln_cobre_f{k}"] = macro["ln_cobre"].shift(-k)      # adelantos (para precedencia)
df = df.merge(macro.drop(columns=["ln_cobre", "ln_oro", "tipo_cambio", "precio_cobre", "precio_oro"]),
              left_on="t", right_index=True, how="left")

# Winsorización (1 % y 99 %) de variables dependientes alternativas usadas solo en robustez
for v in ["roe_prom", "roa", "margen_neto"]:
    p1, p99 = df[v].quantile([0.01, 0.99])
    df[v + "_w"] = df[v].clip(p1, p99)

ETIQUETAS = {"roe_w": "ROE (%)", "roe": "ROE sin winsorizar (%)", "roa": "ROA (%)", "roa_w": "ROA (%)",
             "apalancamiento_w": "Pasivo / patrimonio", "deuda_fin_patrimonio_w": "Deuda financiera / patrimonio",
             "ln_cobre": "ln(precio del cobre)", "ln_oro": "ln(precio del oro)", "ln_activos": "ln(activos)",
             "tipo_cambio": "Tipo de cambio", "roe_w_l1": "ROE (t-1)",
             "apalancamiento_w_l1": "Pasivo / patrimonio (t-1)", "ln_activos_l1": "ln(activos) (t-1)",
             "d_ln_cobre": "Δ ln(cobre)", "d_tipo_cambio": "Δ tipo de cambio", "cobre_ciclo": "Cobre cíclico",
             "d_roe_w_l1": "Δ ROE (t-1)", "d_apalancamiento_w": "Δ pasivo / patrimonio",
             "d_ln_cobre_f": "Δ ln(cobre)", "d_ln_activos_f": "Δ ln(activos)", "d_tipo_cambio_f": "Δ tipo de cambio",
             "d_roe_w": "Δ ROE", "g_pasivo": "Crecimiento del pasivo (%)", "g_patrimonio": "Crecimiento del patrimonio (%)",
             "d_deuda_fin_act": "Δ deuda financiera / activos (p.p.)",
             "retorno_accion": "Retorno de la acción (%)", "margen_neto_w": "Margen neto (%)",
             "rotacion": "Rotación (veces)", "multiplicador": "Multiplicador (veces)",
             "roe_prom_w": "ROE con saldos promedio (%)"}
for k in range(1, 9):
    ETIQUETAS[f"ln_cobre_l{k}"] = f"ln(cobre) (t-{k})"
for v, e in [("roe_w", "ROE"), ("apalancamiento_w", "Pasivo / patrimonio")]:
    for k in range(1, 5):
        ETIQUETAS[f"{v}_l{k}"] = f"{e} (t-{k})"

X1 = ["apalancamiento_w", "ln_cobre", "ln_activos", "tipo_cambio"]     # Modelo 1 (base)
X2 = ["apalancamiento_w", "ln_cobre", "ln_activos", "ln_oro"]          # Modelo 2
panel = df.set_index(["empresa", "fecha"])
base = panel[["roe_w"] + X1 + ["ln_oro"]].dropna()                     # misma muestra en ambos
log.info(f"Muestra de estimación base: {len(base)} observaciones")

# Registro de la muestra efectiva de cada análisis (tabla 27)
MUESTRAS = []


def registrar(analisis, datos, criterio):
    """Guarda N, empresas y periodo efectivos de un análisis."""
    if isinstance(datos.index, pd.MultiIndex):
        emp = datos.index.get_level_values(0)
        fec = pd.DatetimeIndex(datos.index.get_level_values(1))
        per = f"{fec.min().year}T{fec.min().quarter}–{fec.max().year}T{fec.max().quarter}"
    else:
        emp = datos["empresa"]
        tt = datos["t"]
        per = f"{(tt.min() - 1) // 4}T{(tt.min() - 1) % 4 + 1}–{(tt.max() - 1) // 4}T{(tt.max() - 1) % 4 + 1}"
    MUESTRAS.append({"Análisis": analisis, "Observaciones": int(len(datos)),
                     "Empresas": int(pd.Series(emp).nunique()), "Periodo": per, "Criterio de inclusión": criterio})


# ----------------------------------------------------------------------------
# Estilo de figuras (paleta validada: azul, naranja, aguamarina; rojo = pérdidas)
# ----------------------------------------------------------------------------
AZUL, AZUL_CLARO, NARANJA, AQUA = "#257de0", "#cfe2fa", "#f47230", "#00b894"
ROJO, GRIS, GRIS_CLARO, TINTA, AMARILLO, VIOLETA = "#ec4647", "#8c8c8c", "#e9e9e9", "#222222", "#f2a600", "#6a4ce2"
COLOR_METAL = {"Cobre": NARANJA, "Oro": AMARILLO, "Polimetálica": AZUL, "Estaño y hierro": VIOLETA}
MARCA_METAL = {"Cobre": "o", "Oro": "s", "Polimetálica": "D", "Estaño y hierro": "^"}
DIVERGENTE = LinearSegmentedColormap.from_list("div", [ROJO, "#ececec", AZUL])
SECUENCIAL = LinearSegmentedColormap.from_list("seq", ["#eef4fc", "#8fbcef", AZUL, "#123f73"])
plt.rcParams.update({
    "figure.dpi": 110, "savefig.dpi": 300, "savefig.bbox": "tight", "savefig.facecolor": "white",
    "svg.fonttype": "path",
    "font.family": "sans-serif", "font.sans-serif": ["Calibri", "Carlito", "Segoe UI", "DejaVu Sans"],
    # Las figuras se dibujan a su tamaño final en el artículo (ancho de texto de 6.27 pulgadas:
    # A4 a una columna con márgenes de 2.54 cm) para que todo texto interno mida entre 8 y 10 pt (APA 7).
    "font.size": 9, "axes.titlesize": 9.5, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "axes.titlepad": 5, "axes.labelcolor": TINTA, "axes.labelsize": 9, "axes.edgecolor": "#b5b5b5",
    "axes.linewidth": 0.7, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "axes.grid.axis": "y", "grid.color": GRIS_CLARO, "grid.linewidth": 0.6,
    "xtick.color": "#444444", "ytick.color": "#444444", "xtick.labelsize": 8.5, "ytick.labelsize": 8.5,
    "xtick.major.size": 2.5, "ytick.major.size": 2.5, "xtick.major.width": 0.6, "ytick.major.width": 0.6,
    "legend.frameon": False, "legend.fontsize": 8.5, "legend.handlelength": 1.4, "legend.columnspacing": 1.2,
    "lines.solid_capstyle": "round", "lines.linewidth": 1.4, "patch.linewidth": 0.6,
})
ANCHO = 6.27         # ancho de texto en pulgadas (A4, una columna, márgenes de 2.54 cm)


def guardar_tabla(tabla, nombre, indice=True):
    """Guarda una tabla en CSV (UTF-8) y en LaTeX."""
    tabla.to_csv(DIR_SAL / f"{nombre}.csv", encoding="utf-8", index=indice)
    try:
        tabla.to_latex(DIR_SAL / f"{nombre}.tex", index=indice, float_format="%.3f")
    except Exception as e:                      # la versión .tex es opcional
        log.info(f"No se generó {nombre}.tex: {e}")


def guardar_figura(fig, nombre):
    """Guarda la figura en SVG (vectorial, para el artículo) y PNG de 300 ppp.
    El título y la nota de la figura van en el artículo (formato APA), no dentro de la imagen."""
    fig.savefig(DIR_SAL / f"{nombre}.svg")
    fig.savefig(DIR_SAL / f"{nombre}.png")
    plt.close(fig)


def eventos(ax):
    """Sombrea la crisis financiera 2008-09 y el inicio de la COVID-19."""
    for ini, fin in [("2008-07-01", "2009-03-31"), ("2020-01-01", "2020-06-30")]:
        ax.axvspan(pd.Timestamp(ini), pd.Timestamp(fin), color="#f2f2f2", zorder=0)


def estrellas(p):
    return "***" if p < 0.01 else "**" if p < 0.05 else "*" if p < 0.10 else ""


def conclusion(p, si_rechaza, si_no):
    return si_rechaza if p < ALFA else si_no


def fmt_p(p):
    return "< .001" if p < 0.001 else f"{p:.3f}".replace("0.", ".", 1)


def columna_resultado(res, variables, extra):
    """Columna de una tabla de regresión: coeficiente con estrellas y (error estándar)."""
    col = {}
    for v in variables:
        if v in res.params.index:
            col[ETIQUETAS.get(v, v)] = f"{res.params[v]:.3f}{estrellas(res.pvalues[v])}"
            col[ETIQUETAS.get(v, v) + " "] = f"({res.std_errors[v]:.3f})"
    col["Observaciones"] = f"{int(res.nobs)}"
    col.update(extra)
    return col


FILAS_PIE = ("Observaciones", "Empresas", "R2 within", "R2", "Efectos", "Errores estándar")


def tabla_regresiones(columnas):
    tabla = pd.DataFrame(columnas)
    filas_coef = [f for f in tabla.index if f not in FILAS_PIE]
    resto = [f for f in FILAS_PIE if f in tabla.index]
    return tabla.reindex(filas_coef + resto).fillna("")


def ef_dk(datos, dep, X, efectos_tiempo=False, ancho=None):
    """Efectos fijos de empresa con errores Driscoll-Kraay (núcleo de Bartlett): robustos a
    heterocedasticidad, autocorrelación y dependencia transversal. Adecuados con T grande
    (hasta 104 trimestres) frente a N pequeño (17 empresas). Ancho de banda: por defecto la
    regla de Newey y West (1994) que aplica linearmodels, floor(4·(T/100)^(2/9)) = 4 trimestres
    con T = 104; la tabla 28 muestra la sensibilidad a otros anchos."""
    m = datos[[dep] + X].dropna()
    extra = {} if ancho is None else {"bandwidth": ancho}
    return PanelOLS(m[dep], m[X], entity_effects=True,
                    time_effects=efectos_tiempo).fit(cov_type="kernel", kernel="bartlett", **extra)


def pd_dk(datos, dep, X):
    """Primeras diferencias agrupadas (sin efectos de empresa, que la diferencia ya elimina),
    con constante y errores Driscoll-Kraay."""
    m = datos[[dep] + X].dropna()
    return PanelOLS(m[dep], sm.add_constant(m[X])).fit(cov_type="kernel", kernel="bartlett")


def intra(serie, grupos):
    """Transformación intra-empresa (desvío respecto de la media de cada empresa)."""
    return serie - serie.groupby(grupos).transform("mean")


def combinacion_lineal(res, pesos):
    """Estimación, error estándar y p-valor de sum(w_j * b_j) con la matriz de covarianzas."""
    nombres = list(pesos)
    w = np.array([pesos[n] for n in nombres])
    b = float(w @ res.params[nombres].values)
    se = float(np.sqrt(w @ res.cov.loc[nombres, nombres].values @ w))
    return b, se, 2 * stats.norm.sf(abs(b / se))


# ============================================================================
# 1. TABLAS DE MARCO: ANTECEDENTES, OPERACIONALIZACIÓN, HIPÓTESIS, EMPRESAS, AUDITORÍA
# ============================================================================
# Tabla 1. Matriz de los 20 antecedentes (elaborada a partir de la lectura de los artículos)
# La matriz va dentro del script (texto separado por ";") para que la Carpeta N.º 3 tenga
# solo las carpetas que pide la consigna; no es un dato extraído de la API ni del scraping.
MATRIZ_ANTECEDENTES = """\
N;Autores (año);Revista;Línea;Contexto y muestra;Periodo;Método;Hallazgo principal;Aporte a este estudio
1;Novaes et al. (2025);Research in International Business and Finance;DuPont y rentabilidad;Empresas cotizadas de Brasil;2010–2023;Panel, holgura de recursos medida como desvío de rotación, margen y apalancamiento respecto de la industria, variables instrumentales;Los inversionistas institucionales prefieren firmas con menor holgura, sobre todo en rotación de activos;Cada factor DuPont transmite información distinta: justifica analizar los componentes por separado
2;Benedek et al. (2025);International Journal of Production Economics;DuPont y rentabilidad;Empresas automotrices cotizadas;2012–2022;Panel con efectos inmediatos y rezagados de 1 y 2 años, índice de digitalización por aprendizaje automático y análisis de contenido;La digitalización mejora la rotación de activos fijos, no eleva el margen EBITDA y llega al ROE con rezago;Los efectos sobre margen y rotación pueden compensarse: se estiman canales y rezagos
3;Shi et al. (2026);International Review of Economics and Finance;DuPont y rentabilidad;Mineras chinas cotizadas;2012–2024;Efectos fijos de dos vías, variables instrumentales, panel dinámico;La inversión en seguridad mejora el desempeño económico, el desempeño pasado influye en el actual;Respalda efectos fijos, modelo dinámico y tratamiento de la endogeneidad
4;Barburski y Hołda (2023);Energies;Estructura de capital;Empresas de energía y minería de 12 países de la UE (Orbis);2012–2020;Modelo lineal de panel de un factor;Relación negativa entre estructura de financiamiento y rentabilidad en ambos sectores;Antecedente de signo negativo entre deuda y rentabilidad (jerarquía financiera)
5;Chudy-Laskowska y Rokita (2024);Energies;Estructura de capital;984 empresas energéticas de Polonia;2018–2021;Correlación de Pearson, prueba de Wilcoxon, regresión lineal múltiple (ocho modelos de ROA);El patrimonio/activos eleva siempre el ROA, el pasivo total/patrimonio no es significativo;Distinguir medidas de apalancamiento (pasivo total frente a deuda) y su efecto
6;Chabchoub et al. (2026);Sustainability;Estructura de capital;35 mineras de minerales críticos de Australia, Canadá, Chile, Brasil e Indonesia;2015–2024;Efectos fijos, especificaciones dinámicas y GMM de sistema;La innovación verde mejora el desempeño financiero, el apalancamiento (control) se asocia negativamente con ROA y q de Tobin;Evidencia minera reciente de efecto negativo del apalancamiento
7;Buchanan (2025);Mineral Economics;Estructura de capital;Empresas con activos minerales (valoración);No aplica (ensayo metodológico);Vinculación de métricas bursátiles con valor actual neto y modelo CAPM;La razón valor empresa/VAN integra la deuda y el mercado en la valoración del proyecto;La deuda entra en el valor de la empresa: vínculo entre apalancamiento y valoración
8;Cunningham (2025);Mineral Economics;Estructura de capital;Proyectos típicos de cobre porfirítico y de kimberlita diamantífera;No aplica (evaluación cualitativa);Evaluación cualitativa de riesgo y retorno por etapas del financiamiento de proyectos;El cobre tiene un perfil de riesgo y retorno más acotado y atractivo para el prestamista;Contexto del financiamiento con deuda en minería del cobre
9;Ekins et al. (2026);Mineral Economics;Estructura de capital;Minerales de la transición energética;No aplica (revisión);Revisión de riesgos y del financiamiento sostenible;Riesgos tecnológicos, sociales y de cadena encarecen el financiamiento de la minería;Explica por qué el costo de la deuda minera es alto y variable
10;Fikru et al. (2024);The Extractive Industries and Society;Estructura de capital;200 empresas mineras con calificación ESG;Datos propietarios recientes;Comparación de medias y correlaciones entre calificaciones ESG y variables financieras;Las mineras con calificación ESG son más grandes, pero no más rentables ni con menor costo de deuda;El tamaño se controla, la rentabilidad no depende de etiquetas de financiamiento
11;Calzada Olvera e Iizuka (2024);Industrial and Corporate Change;Precios de los metales;Sector minero mundial (evidencia de la literatura y de la industria);No aplica (marco conceptual con evidencia);Modelo conceptual de la ganancia minera en función del precio, el volumen y los costos;La exploración e I+D propias suben con los precios, la innovación de proveedores, cuando bajan;La minera es tomadora de precios: el cobre se trata como exógeno
12;Gillis et al. (2024);Resources Policy;Precios de los metales;266 deterioros de activos de mineras de la Bolsa de Toronto;2002–2015;Análisis de causas declaradas y de predictores de los deterioros;Las caídas de precios de los metales explican más de la mitad de los deterioros;El precio del metal afecta la utilidad neta (margen) por deterioros
13;Mugebe et al. (2023);Resources Policy;Precios de los metales;Mineras y etapas históricas de innovación tecnológica;Histórico;Marco conceptual para vincular innovación, productividad y valor bursátil;La innovación sostiene la rentabilidad, pero precio y tipo de cambio pueden anular su efecto;Justifica controlar por tipo de cambio y precio del metal
14;Atakhanova et al. (2026);Mineral Economics;Precios de los metales;Países exportadores de cobre (incluye el Perú);2000–2022;Panel de países por etapas de la cadena del cobre;Baja elasticidad precio de las exportaciones de cobre y alta respuesta a capacidades productivas;La oferta reacciona poco al precio en el corto plazo: el precio mueve el margen
15;González et al. (2024);Mineral Economics;Precios de los metales;Nacionalización de la gran minería del cobre en Chile;1967–2022;Valor actual neto ex post con tasa de 10 % y escenario contrafactual;La nacionalización fue apenas positiva, tasas sobre 11.1 % la volverían pérdida;Sensibilidad del valor minero al costo de capital
16;Nobahar et al. (2026);Minerals;Eficiencia operativa;Más de tres millones de escenarios simulados mina-planta;No aplica (simulación);Metamodelos de inteligencia artificial (bosques aleatorios) con modelos de costos por etapa;Respuestas no lineales de los costos por tonelada a las variables de diseño;Los costos operativos determinan el margen
17;Laghaei et al. (2026);Mineral Economics;Eficiencia operativa;Dos operaciones representativas de arenas minerales de Australia;Horizonte de 20 años;Evaluación técnico-económica con flujo de caja descontado y sensibilidad;La inversión de capital y el precio del concentrado son las variables más sensibles;El precio del producto domina el valor del proyecto
18;Leyton-Urzúa et al. (2026);Minerals;Eficiencia operativa;Planta SX-EW de cobre en Chile (caso);Multiperiodo;Programación lineal entera mixta con método ε-restricción;El portafolio óptimo alcanza un VAN de USD 5.363 millones con restricciones de empleo;Decisiones de inversión con capital limitado en minería del cobre
19;Ríos et al. (2026);Mineral Economics;Eficiencia operativa;Minería del cobre de Chile (encuesta y contratos);Reciente;Revisión, encuesta exploratoria y análisis de contratos;Blockchain podría mejorar la productividad, con beneficios concentrados en proyectos grandes;La productividad (rotación) es una palanca de la rentabilidad
20;Yousefian et al. (2024);Mineral Economics;Eficiencia operativa;40 mineras europeas;2018–2021;Análisis envolvente de datos y regresión de panel;La responsabilidad social mejora parcialmente la productividad total de los factores;La eficiencia y la productividad se asocian con el ROA
"""
t01 = pd.read_csv(io.StringIO(MATRIZ_ANTECEDENTES), sep=";")
guardar_tabla(t01, "tabla01_matriz_antecedentes", indice=False)

# Tabla 2. Operacionalización de variables
t02 = pd.DataFrame([
    ["ROE", "Dependiente", "Utilidad neta del trimestre / patrimonio al cierre × 100", "% trimestral", "SMV", "—"],
    ["ROA", "Dependiente alternativa", "Utilidad neta / activos al cierre × 100", "% trimestral", "SMV", "—"],
    ["Margen neto", "Componente DuPont 1", "Utilidad neta / ingresos × 100", "%", "SMV", "+ (cobre)"],
    ["Rotación de activos", "Componente DuPont 2", "Ingresos / activos", "veces", "SMV", "+ (cobre)"],
    ["Multiplicador de capital", "Componente DuPont 3", "Activos / patrimonio = 1 + pasivo/patrimonio", "veces", "SMV", "+ (deuda)"],
    ["Pasivo / patrimonio", "Explicativa principal (H1)", "Pasivo total / patrimonio", "veces", "SMV", "+ (H1)"],
    ["Deuda financiera / patrimonio", "Explicativa complementaria", "Pasivos con costo financiero / patrimonio", "veces", "SMV", "+ / −"],
    ["ln(precio del cobre)", "Exógena (H2)", "Logaritmo del promedio trimestral del cobre LME", "ln(US$/lb)", "BCRP (PN01652XM)", "+ (H2)"],
    ["ln(precio del oro)", "Exógena (Modelo 2)", "Logaritmo del promedio trimestral del oro LME", "ln(US$/oz)", "BCRP (PN01654XM)", "+"],
    ["Tipo de cambio", "Control macroeconómico", "Promedio trimestral interbancario", "S/ por US$", "BCRP (PN01207PM)", "+ / −"],
    ["ln(activos)", "Control de tamaño", "Logaritmo de activos en millones de US$", "ln(millones US$)", "SMV + BCRP", "+ / −"],
    ["Carga tributaria, carga de intereses, margen operativo", "DuPont de cinco factores (complementaria)",
     "UN/EBT, EBT/EBIT, EBIT/ingresos (solo con EBT y EBIT positivos)", "veces y %", "SMV", "—"],
    ["Retorno de la acción", "Validación de mercado", "Variación trimestral del precio de cierre", "%", "Yahoo Finance", "+"],
], columns=["Variable", "Rol", "Definición operacional", "Unidad", "Fuente", "Signo esperado"])
guardar_tabla(t02, "tabla02_operacionalizacion", indice=False)

# Tabla 3. Fundamentación de las hipótesis
t03 = pd.DataFrame([
    ["H1", "La razón deuda/patrimonio tiene un efecto positivo sobre el ROE (efecto palanca)",
     "Efecto palanca y Modigliani-Miller con impuestos; en contra: jerarquía financiera",
     "Barburski y Hołda (2023); Chudy-Laskowska y Rokita (2024); Chabchoub et al. (2026)",
     "H0: β1 ≤ 0; H1: β1 > 0", "t unilateral de β1, EF con errores Driscoll-Kraay"],
    ["H2", "El precio internacional del cobre tiene un efecto positivo sobre el ROE",
     "Empresas tomadoras de precio; ciclo de los metales",
     "Calzada Olvera e Iizuka (2024); Gillis et al. (2024); Atakhanova et al. (2026)",
     "H0: β2 ≤ 0; H1: β2 > 0", "t unilateral de β2, EF con errores Driscoll-Kraay"],
    ["H3", "El margen neto es el componente DuPont que más contribuye a la variabilidad del ROE, por encima del multiplicador",
     "Identidad DuPont; el margen absorbe precios y costos",
     "Novaes et al. (2025); Benedek et al. (2025); Gillis et al. (2024)",
     "H0: s_margen ≤ s_k; H1: s_margen > s_k (k = rotación y multiplicador)",
     "Contribuciones de Shapley; bootstrap por bloques de empresa; intersección-unión"],
    ["H4", "La rentabilidad pasada anticipa el endeudamiento futuro",
     "Jerarquía financiera (Myers y Majluf, 1984); trade-off",
     "Barburski y Hołda (2023); Shi et al. (2026)",
     "H0: rezagos del ROE = 0 en la ecuación de la deuda; H1: algún rezago ≠ 0",
     "Wald de precedencia de Granger en panel (4 rezagos, EF con Driscoll-Kraay)"],
], columns=["Hipótesis", "Enunciado", "Fundamento teórico", "Antecedentes", "Formalización", "Prueba"])
guardar_tabla(t03, "tabla03_fundamentacion_hipotesis", indice=False)

# Tabla 4. Caracterización de empresas y muestras
filas = []
for emp, g in df.groupby("empresa"):
    filas.append({"Empresa": emp.title(), "Código SMV": str(g["cod_smv"].iloc[-1]),
                  "Metal principal": METAL_DETALLE[emp], "Grupo": METAL[emp],
                  "Situación en la SMV": "Retirada" if emp in RETIRADAS else "Vigente",
                  "Moneda": "/".join(sorted(g["moneda"].unique())),
                  "Periodo": f"{g['periodo'].iloc[0]}–{g['periodo'].iloc[-1]}",
                  "Trimestres": len(g), "ROE válido": int(g["roe"].notna().sum()),
                  "En la regresión base": int(base.index.get_level_values(0).isin([emp]).sum()),
                  "Patrimonio negativo": int(g["patrimonio_negativo"].sum()),
                  "Activos promedio (millones US$)": round(g["activos_musd"].mean(), 1)})
t04 = pd.DataFrame(filas).sort_values("Activos promedio (millones US$)", ascending=False)
guardar_tabla(t04, "tabla04_caracterizacion_empresas", indice=False)

# Tabla 5. Auditoría de la base y control de calidad
control = pd.read_csv(RAIZ / "datos_procesados" / "control_trimestral_vs_acumulado.csv", sep=";")
control_c = control[control["completo"]]
dif_contable = ((df["activos"] - df["pasivos"] - df["patrimonio"]).abs()
                / df["activos"].where(df["activos"] > 0))
error_dupont = (df["margen_neto"] * df["rotacion"] * df["multiplicador"] - df["roe"]).abs()
roe_w_difiere = int(((df["roe_w"] - df["roe"]).abs() > 1e-9).sum())
t05 = pd.DataFrame([
    ["Observaciones empresa-trimestre", len(df)],
    ["Empresas", df["empresa"].nunique()],
    ["Trimestres (2000T1–2025T4)", df["periodo"].nunique()],
    ["Filas duplicadas (empresa, año, trimestre)", int(df.duplicated(["empresa", "anio", "trimestre"]).sum())],
    ["Identidad contable activos = pasivos + patrimonio: desvío máximo (%)", round(100 * dif_contable.max(), 4)],
    ["Identidad DuPont con razones originales: error máximo (p.p.)", float(f"{np.nanmax(error_dupont):.1e}")],
    ["Filas en que la winsorización cambia el ROE (solo variable dependiente)", roe_w_difiere],
    ["Filas con patrimonio negativo (ROE y multiplicador no definidos)", int(df["patrimonio_negativo"].sum())],
    ["Filas con activos en cero (inconsistencia de la fuente)", int((df["activos"] <= 0).sum())],
    ["Filas con ingresos nulos o negativos (margen no definido)", int((df["ingresos"] <= 0).sum())],
    ["Estados presentados en US$ / en soles", f"{int((df['moneda'] == 'USD').sum())} / {int((df['moneda'] == 'PEN').sum())}"],
    ["Cambios de moneda de presentación dentro de una empresa", int(df["cambio_moneda"].sum())],
    ["Ingresos: trimestres cuya suma coincide con el acumulado (%)",
     round(100 * control_c.loc[control_c["variable"] == "ingresos", "coincide"].mean(), 1)],
    ["Utilidad neta: trimestres cuya suma coincide con el acumulado (%)",
     round(100 * control_c.loc[control_c["variable"] == "utilidad_neta", "coincide"].mean(), 1)],
    ["Trimestres con valor 'Específico' igual al 'Acumulado' (posible acumulado mal cargado)",
     int(control_c["especifico_igual_acumulado"].sum())],
    ["ROE atípico (fuera de 3 RIC; se conserva y se prueba sin él)", int(df["atipico_roe"].sum())],
    ["Deuda financiera mayor que el pasivo total", int((df["deuda_financiera"] > df["pasivos"]).sum())],
    ["Observaciones utilizables en la regresión base", len(base)],
], columns=["Comprobación", "Resultado"])
t05["Resultado"] = t05["Resultado"].map(lambda x: f"{x:g}" if isinstance(x, (int, float, np.integer, np.floating)) else x)
guardar_tabla(t05, "tabla05_auditoria_calidad", indice=False)
CLAVE["auditoria"] = dict(zip(t05["Comprobación"], t05["Resultado"]))
CLAVE["n_total"], CLAVE["n_base"] = len(df), len(base)
CLAVE["control_ingresos_pct"] = float(round(100 * control_c.loc[control_c["variable"] == "ingresos", "coincide"].mean(), 1))
CLAVE["control_utilidad_pct"] = float(round(100 * control_c.loc[control_c["variable"] == "utilidad_neta", "coincide"].mean(), 1))
nd = control_c[control_c["nueva_discrepancia"]]
CLAVE["control_mediana_discrepancia_pct"] = float(round(100 * (nd["diferencia"].abs() / nd["acumulado"].abs()).median(), 2))
registrar("Base procesada completa", df, "Todas las filas empresa-trimestre de la SMV")
registrar("Regresión base (Modelos 1 y 2)", base, "ROE, pasivo/patrimonio, cobre, oro, activos y tipo de cambio no faltantes (patrimonio > 0, activos > 0)")

# ============================================================================
# 2. DESCRIPTIVOS
# ============================================================================
# Tabla 6. Estadísticos descriptivos del panel
variables = {"roe": "ROE trimestral (%)", "roe_prom": "ROE con saldos promedio (%)", "roa": "ROA trimestral (%)",
             "margen_neto": "Margen neto (%)", "rotacion": "Rotación de activos (veces)",
             "multiplicador": "Multiplicador de capital (veces)", "apalancamiento": "Pasivo / patrimonio (veces)",
             "deuda_fin_patrimonio": "Deuda financiera / patrimonio (veces)",
             "deuda_fin_activos": "Deuda financiera / activos", "activos_musd": "Activos (millones US$)",
             "precio_cobre": "Precio del cobre (US$/lb)", "precio_oro": "Precio del oro (US$/oz)",
             "tipo_cambio": "Tipo de cambio (S/ por US$)", "retorno_accion": "Retorno trimestral de la acción (%)"}
t06 = df[list(variables)].describe(percentiles=[0.25, 0.5, 0.75]).T
t06 = t06[["count", "mean", "std", "min", "25%", "50%", "75%", "max"]]
t06.columns = ["N", "Media", "DE", "Mínimo", "P25", "Mediana", "P75", "Máximo"]
t06["Asimetría"] = df[list(variables)].skew()
t06.index = [variables[v] for v in t06.index]
guardar_tabla(t06.round(3), "tabla06_descriptivos")

# Tabla 7. Descriptivos por empresa
t07 = (df.groupby("empresa").agg(
    N=("roe", "count"), ROE_media=("roe", "mean"), ROE_DE=("roe", "std"),
    ROA_media=("roa", "mean"), Margen_mediana=("margen_neto", "median"), Rotacion_media=("rotacion", "mean"),
    Multiplicador_media=("multiplicador", "mean"), Pasivo_patrimonio=("apalancamiento", "mean"),
    Deuda_fin_patrimonio=("deuda_fin_patrimonio", "mean"), Trimestres_perdida=("roe", lambda s: int((s < 0).sum())))
    .sort_values("ROE_media", ascending=False).round(3))
t07.index = [e.title() for e in t07.index]
t07.index.name = "Empresa"
guardar_tabla(t07, "tabla07_descriptivos_por_empresa")

# Tabla 8. Perfil DuPont por empresa: medianas de 3 y 5 factores
t08 = (df.groupby("empresa").agg(
    ROE=("roe", "median"), Margen=("margen_neto", "median"), Rotacion=("rotacion", "median"),
    Multiplicador=("multiplicador", "median"), Carga_tributaria=("carga_tributaria", "median"),
    Carga_intereses=("carga_intereses", "median"), Margen_operativo=("margen_operativo", "median"),
    N_cinco_factores=("carga_tributaria", "count")).sort_values("ROE", ascending=False))
t08.index = [e.title() for e in t08.index]
t08.index.name = "Empresa"
t08.loc["Panel"] = [df["roe"].median(), df["margen_neto"].median(), df["rotacion"].median(),
                    df["multiplicador"].median(), df["carga_tributaria"].median(), df["carga_intereses"].median(),
                    df["margen_operativo"].median(), df["carga_tributaria"].count()]
t08 = t08.round(3)
guardar_tabla(t08, "tabla08_perfil_dupont")
CLAVE["n_cinco_factores"] = int(df["carga_tributaria"].count())
CLAVE["cinco_factores_panel"] = {"carga_tributaria": round(float(df["carga_tributaria"].median()), 3),
                                 "carga_intereses": round(float(df["carga_intereses"].median()), 3),
                                 "margen_operativo": round(float(df["margen_operativo"].median()), 2)}
registrar("DuPont de cinco factores (descriptivo)", df[df["carga_tributaria"].notna()],
          "EBT > 0, EBIT > 0, ingresos > 0 y patrimonio > 0")

# ----------------------------------------------------------------------------
# Tabla 9. Contribución de cada componente a la variabilidad del ROE (base de H3)
# ----------------------------------------------------------------------------
# (a) Contribuciones de Shapley a la variación trimestral del ROE. Para f = a·b·c entre
#     t-1 y t, la contribución de a es Δa·[(b0c0 + b1c1)/3 + (b0c1 + b1c0)/6] (simétrico para
#     b y c). Las tres contribuciones suman EXACTAMENTE ΔROE, también con pérdidas (margen < 0).
sh = df[["empresa", "t", "fecha", "anio", "roe", "margen_neto", "rotacion", "multiplicador"]].copy()
ok = sh[["roe", "margen_neto", "rotacion", "multiplicador"]].notna().all(axis=1)
sh = sh[ok].sort_values(["empresa", "t"])
for v in ["roe", "margen_neto", "rotacion", "multiplicador", "t"]:
    sh[v + "_0"] = sh.groupby("empresa")[v].shift(1)
sh = sh[sh["t"] - sh["t_0"] == 1].copy()
a0, a1 = sh["margen_neto_0"] / 100, sh["margen_neto"] / 100
b0, b1 = sh["rotacion_0"], sh["rotacion"]
c0, c1 = sh["multiplicador_0"], sh["multiplicador"]
sh["C_margen"] = 100 * (a1 - a0) * ((b0 * c0 + b1 * c1) / 3 + (b0 * c1 + b1 * c0) / 6)
sh["C_rotacion"] = 100 * (b1 - b0) * ((a0 * c0 + a1 * c1) / 3 + (a0 * c1 + a1 * c0) / 6)
sh["C_multiplicador"] = 100 * (c1 - c0) * ((a0 * b0 + a1 * b1) / 3 + (a0 * b1 + a1 * b0) / 6)
sh["d_roe"] = sh["roe"] - sh["roe_0"]
error_shapley = float((sh[["C_margen", "C_rotacion", "C_multiplicador"]].sum(axis=1) - sh["d_roe"]).abs().max())
log.info(f"Shapley: {len(sh)} variaciones trimestrales; error máximo de la suma = {error_shapley:.1e}")
registrar("Contribuciones de Shapley (H3)", sh, "Dos trimestres consecutivos con patrimonio > 0 e ingresos > 0 (incluye pérdidas)")
COMP = ["C_margen", "C_rotacion", "C_multiplicador"]
NOMBRE_COMP = {"C_margen": "Margen neto", "C_rotacion": "Rotación", "C_multiplicador": "Multiplicador"}


def participaciones(d):
    """Participación de cada componente en la varianza de ΔROE: Cov(C_k, ΔROE) / Var(ΔROE)
    (suman 1), y participación en la suma de contribuciones absolutas."""
    v = d["d_roe"].var()
    cov = {k: np.cov(d[k], d["d_roe"])[0, 1] / v for k in COMP}
    absol = d[COMP].abs().mean()
    return cov, (absol / absol.sum()).to_dict()


cov_sh, abs_sh = participaciones(sh)
lo_, hi_ = sh["d_roe"].quantile([0.01, 0.99])            # robustez: sin el 1 % extremo de ΔROE
sh_rec = sh[(sh["d_roe"] >= lo_) & (sh["d_roe"] <= hi_)]
cov_rec, _ = participaciones(sh_rec)
sh_in = sh.copy()                                        # robustez: centrado por empresa
for k in COMP + ["d_roe"]:
    sh_in[k] = intra(sh_in[k], sh_in["empresa"])
cov_in, _ = participaciones(sh_in)

# Bootstrap de las participaciones (base del contraste de H3), con dos esquemas:
#  (a) bloques de empresa: se remuestrean empresas completas; conserva la dependencia temporal
#      dentro de cada empresa, pero trata a las empresas como independientes entre sí;
#  (b) bloques de trimestres comunes (bloques móviles de Künsch, 1989): se remuestrean tramos de
#      L trimestres consecutivos con TODAS las empresas observadas en ellos, de modo que se
#      conservan los choques comunes del ciclo (dependencia transversal) y la autocorrelación de
#      corto plazo. L = round(T^(1/3)) trimestres; la tabla 9b informa L = 4 y L = 8.
M_SH = sh[COMP + ["d_roe"]].to_numpy()


def participaciones_np(M):
    """Versión matricial de participaciones() para el bootstrap (mismas fórmulas)."""
    dr = M[:, 3]
    v = dr.var(ddof=1)
    cov = [np.cov(M[:, j], dr)[0, 1] / v for j in range(3)]
    ab = np.abs(M[:, :3]).mean(axis=0)
    return cov + list(ab / ab.sum())


def boot_empresas(B, rng):
    idx = [np.flatnonzero(sh["empresa"].to_numpy() == e) for e in sh["empresa"].unique()]
    out = [participaciones_np(M_SH[np.concatenate([idx[i] for i in rng.integers(0, len(idx), len(idx))])])
           for _ in range(B)]
    return pd.DataFrame(out, columns=[k + "_cov" for k in COMP] + [k + "_abs" for k in COMP])


TRIMS_SH = np.sort(sh["t"].unique())
IDX_T = [np.flatnonzero(sh["t"].to_numpy() == t_) for t_ in TRIMS_SH]


def boot_trimestres(B, L, rng):
    nb = int(np.ceil(len(TRIMS_SH) / L))
    out = []
    for _ in range(B):
        ini = rng.integers(0, len(TRIMS_SH) - L + 1, size=nb)
        sel = np.concatenate([np.arange(i, i + L) for i in ini])[:len(TRIMS_SH)]
        out.append(participaciones_np(M_SH[np.concatenate([IDX_T[j] for j in sel])]))
    return pd.DataFrame(out, columns=[k + "_cov" for k in COMP] + [k + "_abs" for k in COMP])


L_SH = int(round(len(TRIMS_SH) ** (1 / 3)))
rng = np.random.default_rng(SEMILLA)
boot_sh = boot_empresas(B_SH, rng)                         # (a) bloques de empresa
boot_tr = {L: boot_trimestres(B_SH, L, np.random.default_rng(SEMILLA + L)) for L in sorted({4, L_SH, 8})}
boot_st = boot_tr[L_SH]                                    # (b) bloques de trimestres comunes
log.info(f"Bootstrap de Shapley: {B_SH} réplicas por esquema; bloques de {L_SH} trimestres ({len(TRIMS_SH)} trimestres)")

# (b) Varianza de ln(ROE) en niveles (método de la versión 1; solo ROE > 0 y margen > 0)
pos = df[(df["roe"] > 0) & (df["margen_neto"] > 0)].copy()
ln_roe = np.log(pos["roe"])
comp_ln = {"C_margen": np.log(pos["margen_neto"]), "C_rotacion": np.log(pos["rotacion"]),
           "C_multiplicador": np.log(pos["multiplicador"])}
var_ln, var_ln_in = {}, {}
for k, serie in comp_ln.items():
    var_ln[k] = np.cov(serie, ln_roe)[0, 1] / ln_roe.var()
    dr = intra(ln_roe, pos["empresa"])
    var_ln_in[k] = np.cov(intra(serie, pos["empresa"]), dr)[0, 1] / dr.var()
registrar("Varianza de ln(ROE) en niveles (complementaria)", pos, "ROE > 0 y margen > 0 (excluye pérdidas)")

filas = []
for k in COMP:
    filas.append({"Componente": NOMBRE_COMP[k],
                  "Shapley: Cov(C,ΔROE)/Var(ΔROE) (%)": 100 * cov_sh[k],
                  "IC 95 % inf. (empresas)": 100 * boot_sh[k + "_cov"].quantile(0.025),
                  "IC 95 % sup. (empresas)": 100 * boot_sh[k + "_cov"].quantile(0.975),
                  "IC 95 % inf. (trimestres)": 100 * boot_st[k + "_cov"].quantile(0.025),
                  "IC 95 % sup. (trimestres)": 100 * boot_st[k + "_cov"].quantile(0.975),
                  "Shapley: contribución absoluta (%)": 100 * abs_sh[k],
                  "Shapley sin 1 % extremo de ΔROE (%)": 100 * cov_rec[k],
                  "Shapley intra-empresa (%)": 100 * cov_in[k],
                  "Varianza de ln(ROE), solo ROE > 0 (%)": 100 * var_ln[k],
                  "Varianza de ln(ROE) intra-empresa (%)": 100 * var_ln_in[k]})
t09 = pd.DataFrame(filas).set_index("Componente").round(2)
t09.loc["Suma"] = t09.sum().round(2)
t09.loc["Suma", [c for c in t09.columns if c.startswith("IC")]] = np.nan
t09.loc["Observaciones"] = [len(sh), np.nan, np.nan, np.nan, np.nan, len(sh), len(sh_rec), len(sh), len(pos), len(pos)]
guardar_tabla(t09, "tabla09_contribuciones_dupont")
CLAVE["shapley"] = {NOMBRE_COMP[k]: {"cov": round(100 * cov_sh[k], 2), "abs": round(100 * abs_sh[k], 2),
                                     "ic_inf": round(100 * boot_sh[k + "_cov"].quantile(0.025), 2),
                                     "ic_sup": round(100 * boot_sh[k + "_cov"].quantile(0.975), 2),
                                     "ic_inf_t": round(100 * boot_st[k + "_cov"].quantile(0.025), 2),
                                     "ic_sup_t": round(100 * boot_st[k + "_cov"].quantile(0.975), 2),
                                     "rec": round(100 * cov_rec[k], 2), "intra": round(100 * cov_in[k], 2),
                                     "lnvar": round(100 * var_ln[k], 2), "lnvar_intra": round(100 * var_ln_in[k], 2)}
                    for k in COMP}
CLAVE["n_shapley"], CLAVE["n_lnvar"], CLAVE["error_shapley"] = len(sh), len(pos), error_shapley
CLAVE["n_shapley_rec"] = len(sh_rec)
CLAVE["shapley_boot"] = {"B": B_SH, "L": L_SH, "T": int(len(TRIMS_SH))}
CLAVE["shapley_con_perdidas"] = int(((sh["roe"] < 0) | (sh["roe_0"] < 0)).sum())

# ----------------------------------------------------------------------------
# Tabla 10. Correlaciones: Pearson (a), Spearman (b), intra-empresa (c) y parciales (d)
# ----------------------------------------------------------------------------
corr_vars = ["roe_w", "apalancamiento_w", "deuda_fin_patrimonio_w", "ln_activos", "ln_cobre", "ln_oro",
             "tipo_cambio", "retorno_accion"]
ETQ_C = ["ROE", "Pasivo/patrimonio", "Deuda fin./patrimonio", "ln(activos)", "ln(cobre)", "ln(oro)",
         "Tipo de cambio", "Retorno acción"]


def matriz_corr(datos, metodo):
    """Matriz de correlaciones con estrellas (por pares) y matriz numérica."""
    cols = datos.columns
    txt = pd.DataFrame("", index=cols, columns=cols)
    num = pd.DataFrame(np.nan, index=cols, columns=cols)
    f = stats.pearsonr if metodo == "pearson" else stats.spearmanr
    for a in cols:
        for b in cols:
            if a == b:
                txt.loc[a, b], num.loc[a, b] = "1", 1.0
                continue
            par = datos[[a, b]].dropna()
            r, pv = f(par[a], par[b])
            txt.loc[a, b], num.loc[a, b] = f"{r:.3f}{estrellas(pv)}", r
    txt.index = txt.columns = num.index = num.columns = ETQ_C
    return txt, num


corr_p_txt, corr_p = matriz_corr(df[corr_vars], "pearson")
corr_s_txt, corr_s = matriz_corr(df[corr_vars], "spearman")
dintra = df[corr_vars].apply(lambda s: intra(s, df["empresa"]))
corr_i_txt, corr_i = matriz_corr(dintra, "pearson")
guardar_tabla(corr_p_txt, "tabla10a_correlaciones_pearson")
guardar_tabla(corr_s_txt, "tabla10b_correlaciones_spearman")
guardar_tabla(corr_i_txt, "tabla10c_correlaciones_intraempresa")

# (d) Correlaciones parciales intra-empresa del ROE con cada regresor, controlando por los demás
dp = base.reset_index()
dp_in = dp[["roe_w"] + X1].apply(lambda s: intra(s, dp["empresa"]))
filas = []
for v in X1:
    otros = [x for x in X1 if x != v]
    ry = sm.OLS(dp_in["roe_w"], dp_in[otros]).fit().resid
    rx = sm.OLS(dp_in[v], dp_in[otros]).fit().resid
    r = np.corrcoef(ry, rx)[0, 1]
    gl = len(dp_in) - len(X1) - dp["empresa"].nunique()
    tt = r * np.sqrt(gl / (1 - r ** 2))
    filas.append({"Variable": ETIQUETAS[v], "Correlación simple intra-empresa": np.corrcoef(dp_in["roe_w"], dp_in[v])[0, 1],
                  "Correlación parcial intra-empresa": r, "t": tt, "p": 2 * stats.t.sf(abs(tt), gl)})
t10d = pd.DataFrame(filas).round(4)
guardar_tabla(t10d, "tabla10d_correlaciones_parciales", indice=False)
CLAVE["corr"] = {"pearson_roe_apal": round(float(corr_p.iloc[0, 1]), 3), "pearson_roe_cobre": round(float(corr_p.iloc[0, 4]), 3),
                 "spearman_roe_apal": round(float(corr_s.iloc[0, 1]), 3), "spearman_roe_cobre": round(float(corr_s.iloc[0, 4]), 3),
                 "intra_roe_apal": round(float(corr_i.iloc[0, 1]), 3), "intra_roe_cobre": round(float(corr_i.iloc[0, 4]), 3),
                 "parcial_apal": round(float(t10d.iloc[0, 2]), 3), "parcial_cobre": round(float(t10d.iloc[1, 2]), 3),
                 "parcial_apal_p": float(t10d.iloc[0, 4]), "parcial_cobre_p": float(t10d.iloc[1, 4]),
                 "roe_retorno": round(float(corr_p.iloc[0, 7]), 3), "spearman_roe_retorno": round(float(corr_s.iloc[0, 7]), 3),
                 "pearson_roe_df": round(float(corr_p.iloc[0, 2]), 3)}
registrar("Correlaciones con el retorno bursátil", df[df["retorno_accion"].notna() & df["roe_w"].notna()],
          "Empresas con acción en Yahoo Finance (9) y ROE definido")

# ----------------------------------------------------------------------------
# Tabla 11. Cobre contemporáneo, rezagado y adelantado frente a la rentabilidad
# ----------------------------------------------------------------------------
filas = []
for k in range(-4, 9):
    col = "ln_cobre" if k == 0 else (f"ln_cobre_l{k}" if k > 0 else f"ln_cobre_f{-k}")
    for dep in ["roe_w", "roa_w"]:
        m = df[["empresa", dep, col]].dropna()
        r = np.corrcoef(intra(m[dep], m["empresa"]), intra(m[col], m["empresa"]))[0, 1]
        res_k = ef_dk(panel, dep, [col, "apalancamiento_w", "ln_activos", "tipo_cambio"])
        filas.append({"Desfase (trimestres)": k, "Dependiente": "ROE" if dep == "roe_w" else "ROA",
                      "Correlación intra-empresa": r, "Coeficiente EF-DK": res_k.params[col],
                      "EE": res_k.std_errors[col], "p": res_k.pvalues[col], "N": int(res_k.nobs)})
t11 = pd.DataFrame(filas).round(4)
guardar_tabla(t11, "tabla11_cobre_rezagos", indice=False)
# Modelo de rezagos distribuidos (cobre t, t-1, ..., t-4): efecto de largo plazo = suma
XDL = ["apalancamiento_w", "ln_cobre"] + [f"ln_cobre_l{k}" for k in range(1, 5)] + ["ln_activos", "tipo_cambio"]
res_dl = ef_dk(panel, "roe_w", XDL)
lp_b, lp_se, lp_p = combinacion_lineal(res_dl, {v: 1.0 for v in ["ln_cobre"] + [f"ln_cobre_l{k}" for k in range(1, 5)]})
t11roe = t11[t11["Dependiente"] == "ROE"]
CLAVE["rezagos"] = {"lp_b": round(lp_b, 3), "lp_se": round(lp_se, 3), "lp_p": lp_p, "n": int(res_dl.nobs),
                    "k_max_corr": int(t11roe.sort_values("Correlación intra-empresa", ascending=False)["Desfase (trimestres)"].iloc[0]),
                    "corr_k0": round(float(t11roe.loc[t11roe["Desfase (trimestres)"] == 0, "Correlación intra-empresa"].iloc[0]), 3),
                    "corr_kmax": round(float(t11roe["Correlación intra-empresa"].max()), 3),
                    "b_t": round(float(res_dl.params["ln_cobre"]), 3), "p_t": float(res_dl.pvalues["ln_cobre"])}

# ============================================================================
# 3. PRUEBAS PREVIAS
# ============================================================================
filas = []
for nombre, X in [("Modelo 1", X1), ("Modelo 2", X2)]:
    Xc = sm.add_constant(base[X])
    for j, v in enumerate(X, start=1):
        filas.append({"Modelo": nombre, "Variable": ETIQUETAS[v], "VIF": round(variance_inflation_factor(Xc.values, j), 3)})
t12a = pd.DataFrame(filas)
guardar_tabla(t12a, "tabla12a_vif", indice=False)
CLAVE["vif_max"] = float(t12a["VIF"].max())

# Tabla 12b. Estacionariedad en niveles y primeras diferencias
#  - Variables de empresa: Fisher-ADF de panel (Maddala y Wu, 1999), P = -2·Σ ln p_i ~ χ²(2N).
#  - Variables macro: ADF sobre la serie trimestral. H0: raíz unitaria.
filas = []
for v, etq in [("roe_w", "ROE"), ("apalancamiento_w", "Pasivo / patrimonio"),
               ("deuda_fin_patrimonio_w", "Deuda financiera / patrimonio"), ("ln_activos", "ln(activos)")]:
    for nivel in ["Niveles", "Primeras diferencias"]:
        pvals = []
        for _, g in df.groupby("empresa"):
            s = g.set_index("t")[v].dropna()
            if nivel == "Primeras diferencias":
                s = s.diff()[s.index.to_series().diff() == 1].dropna()
            if len(s) >= 20:
                pvals.append(adfuller(s, regression="c", autolag="AIC")[1])
        pvals = np.clip(pvals, 1e-12, 1)
        P = -2 * np.sum(np.log(pvals))
        p = stats.chi2.sf(P, 2 * len(pvals))
        filas.append({"Variable": etq, "Transformación": nivel, "Prueba": f"Fisher-ADF de panel ({len(pvals)} empresas)",
                      "Estadístico": round(P, 3), "p": p, "Conclusión": conclusion(p, "Se rechaza la raíz unitaria", "No se rechaza la raíz unitaria")})
for v, etq in [("ln_cobre", "ln(cobre)"), ("ln_oro", "ln(oro)"), ("tipo_cambio", "Tipo de cambio"),
               ("cobre_ciclo", "Cobre cíclico")]:
    for nivel in ["Niveles", "Primeras diferencias"]:
        s = macro[v].dropna()
        if nivel == "Primeras diferencias":
            s = s.diff().dropna()
        est, p = adfuller(s, regression="c", autolag="AIC")[:2]
        filas.append({"Variable": etq, "Transformación": nivel, "Prueba": f"ADF ({len(s)} trimestres)",
                      "Estadístico": round(est, 3), "p": p, "Conclusión": conclusion(p, "Se rechaza la raíz unitaria", "No se rechaza la raíz unitaria")})
# CIPS de Pesaran (2007): ADF de cada empresa aumentado con la media transversal (CADF), que
# absorbe un factor común; es la prueba de segunda generación adecuada cuando la prueba CD detecta
# dependencia transversal (la Fisher-ADF de arriba supone empresas independientes).
# Δy_it = a_i + b_i·y_i,t-1 + c_i·ȳ_t-1 + d_i·Δȳ_t + e_i·Δy_i,t-1 + f_i·Δȳ_t-1 + u_it (un rezago).
# CIPS = media de los t de b_i truncados en [-6.19; 2.61] (Pesaran, 2007, caso con constante).
# Como el panel no es balanceado, los valores críticos y el p se obtienen por simulación bajo H0
# (paseos aleatorios con exactamente el mismo patrón de datos faltantes), con 499 réplicas.
def cips(Y):
    ybar = np.nanmean(Y, axis=1)
    dY, dyb = np.diff(Y, axis=0), np.diff(ybar)
    ts = []
    for i in range(Y.shape[1]):
        X = np.column_stack([np.ones(len(dY) - 1), Y[1:-1, i], ybar[1:-1], dyb[1:], dY[:-1, i], dyb[:-1]])
        yv = dY[1:, i]
        ok = np.isfinite(X).all(axis=1) & np.isfinite(yv)
        if ok.sum() < 20:
            continue
        Xo, yo = X[ok], yv[ok]
        bet, *_ = np.linalg.lstsq(Xo, yo, rcond=None)
        u = yo - Xo @ bet
        s2 = u @ u / (len(yo) - Xo.shape[1])
        se = np.sqrt(s2 * np.linalg.pinv(Xo.T @ Xo)[1, 1])
        ts.append(np.clip(bet[1] / se, -6.19, 2.61))
    return float(np.mean(ts)), len(ts)


import warnings
rng_c = np.random.default_rng(SEMILLA)
CIPS = {}
for v, etq in [("roe_w", "ROE"), ("apalancamiento_w", "Pasivo / patrimonio"),
               ("deuda_fin_patrimonio_w", "Deuda financiera / patrimonio"), ("ln_activos", "ln(activos)")]:
    Yn = df.pivot(index="t", columns="empresa", values=v).reindex(np.arange(df["t"].min(), df["t"].max() + 1)).to_numpy()
    for nivel, Y in [("Niveles", Yn), ("Primeras diferencias", np.diff(Yn, axis=0))]:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            est, n_emp = cips(Y)
            mask = np.isfinite(Y)
            sim = []
            for _ in range(499):
                Z = np.cumsum(rng_c.standard_normal(Y.shape), axis=0)
                Z[~mask] = np.nan
                sim.append(cips(Z)[0])
        sim = np.array(sim)
        p = (1 + (sim <= est).sum()) / (len(sim) + 1)
        cv5 = float(np.percentile(sim, 5))
        CIPS[f"{etq}|{nivel}"] = {"est": round(est, 3), "p": float(p), "cv5": round(cv5, 3), "n": n_emp}
        filas.append({"Variable": etq, "Transformación": nivel,
                      "Prueba": f"CIPS de Pesaran ({n_emp} empresas; valor crítico 5 % = {cv5:.2f})",
                      "Estadístico": round(est, 3), "p": p, "Conclusión": conclusion(p, "Se rechaza la raíz unitaria", "No se rechaza la raíz unitaria")})
CLAVE["cips"] = CIPS
t12b = pd.DataFrame(filas)
guardar_tabla(t12b, "tabla12b_estacionariedad", indice=False)
CLAVE["raiz"] = {f"{r.Variable}|{r.Transformación}": {"est": r.Estadístico, "p": float(r.p), "concl": r.Conclusión}
                 for r in t12b.itertuples()}

# ============================================================================
# 4. ELECCIÓN DEL ESTIMADOR Y RESULTADOS PRINCIPALES
# ============================================================================
y = base["roe_w"]
res_pool = PooledOLS(y, sm.add_constant(base[X1])).fit(cov_type="clustered", cluster_entity=True)
res_ea = RandomEffects(y, sm.add_constant(base[X1])).fit(cov_type="clustered", cluster_entity=True)
res_ef = PanelOLS(y, base[X1], entity_effects=True).fit(cov_type="clustered", cluster_entity=True)
res_ef_dk = PanelOLS(y, base[X1], entity_effects=True).fit(cov_type="kernel", kernel="bartlett")
res_ef2 = PanelOLS(y, base[X2], entity_effects=True).fit(cov_type="clustered", cluster_entity=True)
res_ef2_dk = PanelOLS(y, base[X2], entity_effects=True).fit(cov_type="kernel", kernel="bartlett")
res_ef2v = PanelOLS(y, base[["apalancamiento_w", "ln_activos"]], entity_effects=True,
                    time_effects=True).fit(cov_type="clustered", cluster_entity=True)
T_BASE = base.index.get_level_values(1).nunique()
CLAVE["dk_T"] = int(T_BASE)
CLAVE["dk_bandwidth"] = int(np.floor(4 * (T_BASE / 100) ** (2 / 9)))     # regla que usa linearmodels

ef_sin_robustos = PanelOLS(y, base[X1], entity_effects=True).fit(cov_type="unadjusted")
f_pool = ef_sin_robustos.f_pooled
e = PooledOLS(y, sm.add_constant(base[X1])).fit().resids
n_obs = len(e)
T_i = e.groupby(level=0).size()
lm = (n_obs ** 2 / (2 * ((T_i ** 2).sum() - n_obs))) * ((e.groupby(level=0).sum() ** 2).sum() / (e ** 2).sum() - 1) ** 2
p_lm = stats.chi2.sf(lm, 1)
ea_sin_robustos = RandomEffects(y, sm.add_constant(base[X1])).fit(cov_type="unadjusted")
dif = ef_sin_robustos.params[X1] - ea_sin_robustos.params[X1]
v_dif = ef_sin_robustos.cov.loc[X1, X1] - ea_sin_robustos.cov.loc[X1, X1]
hausman = float(dif.T @ np.linalg.pinv(v_dif.values) @ dif)
p_haus = stats.chi2.sf(hausman, len(X1))
t13 = pd.DataFrame([
    {"Prueba": "F de efectos de empresa (MCO agrupado vs EF)", "Estadístico": f_pool.stat, "p": f_pool.pval,
     "Conclusión": conclusion(f_pool.pval, "Usar EF", "MCO agrupado")},
    {"Prueba": "Breusch-Pagan LM (MCO agrupado vs EA)", "Estadístico": lm, "p": p_lm,
     "Conclusión": conclusion(p_lm, "Usar EA antes que MCO", "MCO agrupado")},
    {"Prueba": "Hausman (EF vs EA)", "Estadístico": hausman, "p": p_haus, "Conclusión": conclusion(p_haus, "Usar EF", "Usar EA")},
]).round(4)
guardar_tabla(t13, "tabla13_eleccion_estimador", indice=False)
CLAVE["estimador"] = {"F": round(f_pool.stat, 2), "F_p": f_pool.pval, "LM": round(lm, 2), "LM_p": p_lm,
                      "hausman": round(hausman, 2), "hausman_p": p_haus}

t14 = tabla_regresiones({
    "(1) MCO agrupado": columna_resultado(res_pool, X1, {"Efectos": "Ninguno", "Errores estándar": "Cluster", "R2": f"{res_pool.rsquared:.3f}"}),
    "(2) EA": columna_resultado(res_ea, X1, {"Efectos": "Aleatorios", "Errores estándar": "Cluster", "R2": f"{res_ea.rsquared:.3f}"}),
    "(3) EF M1": columna_resultado(res_ef, X1, {"Efectos": "Empresa", "Errores estándar": "Cluster", "R2 within": f"{res_ef.rsquared_within:.3f}"}),
    "(4) EF M1": columna_resultado(res_ef_dk, X1, {"Efectos": "Empresa", "Errores estándar": "D-K", "R2 within": f"{res_ef_dk.rsquared_within:.3f}"}),
    "(5) EF M2": columna_resultado(res_ef2, X2, {"Efectos": "Empresa", "Errores estándar": "Cluster", "R2 within": f"{res_ef2.rsquared_within:.3f}"}),
    "(6) EF M2": columna_resultado(res_ef2_dk, X2, {"Efectos": "Empresa", "Errores estándar": "D-K", "R2 within": f"{res_ef2_dk.rsquared_within:.3f}"}),
    "(7) EF dos vías": columna_resultado(res_ef2v, X1, {"Efectos": "Empresa y trimestre", "Errores estándar": "Cluster", "R2 within": f"{res_ef2v.rsquared_within:.3f}"}),
})
t14.loc["Empresas"] = str(base.index.get_level_values(0).nunique())
guardar_tabla(t14, "tabla14_resultados_principales")

# Tabla 28. Sensibilidad de los errores Driscoll-Kraay al ancho de banda (núcleo de Bartlett).
# Ancho 0 = solo heterocedasticidad y correlación contemporánea entre empresas; la regla por
# defecto (4 trimestres) cubre un año de autocorrelación; 8 y 12 cubren dos y tres años.
filas = []
for bw in [0, 2, CLAVE["dk_bandwidth"], 8, 12]:
    r = ef_dk(panel, "roe_w", X1, ancho=bw)
    for v in ["apalancamiento_w", "ln_cobre"]:
        filas.append({"Ancho de banda (trimestres)": bw, "Variable": ETIQUETAS[v], "Coeficiente": r.params[v],
                      "EE Driscoll-Kraay": r.std_errors[v], "t": r.tstats[v], "p bilateral": r.pvalues[v]})
t28 = pd.DataFrame(filas).round(4)
guardar_tabla(t28, "tabla28_sensibilidad_driscoll_kraay", indice=False)
CLAVE["dk_sens"] = {f"{r_['Variable']}|{int(r_['Ancho de banda (trimestres)'])}": {"se": round(float(r_["EE Driscoll-Kraay"]), 3),
                                                                               "p": float(r_["p bilateral"])} for _, r_ in t28.iterrows()}
CLAVE["dk_sens_rango"] = {v: [round(float(t28.loc[t28["Variable"] == ETIQUETAS[v], "EE Driscoll-Kraay"].min()), 3),
                              round(float(t28.loc[t28["Variable"] == ETIQUETAS[v], "EE Driscoll-Kraay"].max()), 3),
                              float(t28.loc[t28["Variable"] == ETIQUETAS[v], "p bilateral"].max())]
                          for v in ["apalancamiento_w", "ln_cobre"]}
CLAVE["base"] = {v: {"b": round(float(res_ef_dk.params[v]), 3), "se": round(float(res_ef_dk.std_errors[v]), 3),
                     "t": round(float(res_ef_dk.tstats[v]), 3), "p": float(res_ef_dk.pvalues[v])} for v in X1}
CLAVE["base"]["r2_within"] = round(float(res_ef_dk.rsquared_within), 3)
CLAVE["m2_oro"] = {"b": round(float(res_ef2_dk.params["ln_oro"]), 3), "p": float(res_ef2_dk.pvalues["ln_oro"]),
                   "cobre_b": round(float(res_ef2_dk.params["ln_cobre"]), 3), "cobre_p": float(res_ef2_dk.pvalues["ln_cobre"]),
                   "apal_b": round(float(res_ef2_dk.params["apalancamiento_w"]), 3), "apal_p": float(res_ef2_dk.pvalues["apalancamiento_w"])}
CLAVE["dos_vias_apal"] = {"b": round(float(res_ef2v.params["apalancamiento_w"]), 3), "p": float(res_ef2v.pvalues["apalancamiento_w"])}
CLAVE["pool_apal"] = {"b": round(float(res_pool.params["apalancamiento_w"]), 3), "p": float(res_pool.pvalues["apalancamiento_w"])}
CLAVE["roe_medio_base"] = round(float(base["roe_w"].mean()), 3)

# ============================================================================
# 5. DIAGNÓSTICO DE LOS RESIDUOS
# ============================================================================
resid = ef_sin_robustos.resids.rename("e").reset_index()
resid.columns = ["empresa", "fecha", "e"]
sigma2 = (resid["e"] ** 2).mean()
W = 0.0
for _, g in resid.groupby("empresa"):
    Ti, s2i = len(g), (g["e"] ** 2).mean()
    W += (s2i - sigma2) ** 2 / (((g["e"] ** 2 - s2i) ** 2).sum() / (Ti * (Ti - 1)))
p_wald = stats.chi2.sf(W, resid["empresa"].nunique())

d = df[["empresa", "t", "roe_w"] + X1].dropna().sort_values(["empresa", "t"])
okd = d.groupby("empresa")["t"].diff() == 1
dd = d.groupby("empresa")[["roe_w"] + X1].diff()[okd]
dd["empresa"] = d.loc[okd.index[okd], "empresa"]
dd["u"] = sm.OLS(dd["roe_w"], dd[X1]).fit().resid
dd["t"] = d.loc[dd.index, "t"]
dd["u_l1"] = dd.groupby("empresa")["u"].shift(1).where(dd.groupby("empresa")["t"].diff() == 1)
aux = dd.dropna(subset=["u", "u_l1"])
mod_w = sm.OLS(aux["u"], aux[["u_l1"]]).fit(cov_type="cluster", cov_kwds={"groups": aux["empresa"].factorize()[0]})
F_wool = ((mod_w.params["u_l1"] + 0.5) / mod_w.bse["u_l1"]) ** 2
p_wool = stats.f.sf(F_wool, 1, aux["empresa"].nunique() - 1)

ancho = resid.pivot(index="fecha", columns="empresa", values="e")
suma, n_pares = 0.0, 0
for a_ in range(ancho.shape[1]):
    for b_ in range(a_ + 1, ancho.shape[1]):
        par = ancho.iloc[:, [a_, b_]].dropna()
        if len(par) >= 8:
            suma += np.sqrt(len(par)) * np.corrcoef(par.iloc[:, 0], par.iloc[:, 1])[0, 1]
            n_pares += 1
CD = np.sqrt(1 / n_pares) * suma
p_cd = 2 * stats.norm.sf(abs(CD))
mco = sm.OLS(base["roe_w"], sm.add_constant(base[X1])).fit()
bp_stat, bp_p = het_breuschpagan(mco.resid, mco.model.exog)[:2]
jb, p_jb = stats.jarque_bera(resid["e"])[:2]
t15 = pd.DataFrame([
    {"Prueba": "Wald modificado (heterocedasticidad por grupos)", "Estadístico": W, "p": p_wald,
     "Conclusión": conclusion(p_wald, "Hay heterocedasticidad", "Homocedasticidad")},
    {"Prueba": "Breusch-Pagan (heterocedasticidad, MCO agrupado)", "Estadístico": bp_stat, "p": bp_p,
     "Conclusión": conclusion(bp_p, "Hay heterocedasticidad", "Homocedasticidad")},
    {"Prueba": "Wooldridge (autocorrelación de primer orden)", "Estadístico": F_wool, "p": p_wool,
     "Conclusión": conclusion(p_wool, "Hay autocorrelación", "Sin autocorrelación")},
    {"Prueba": "Pesaran CD (dependencia transversal)", "Estadístico": CD, "p": p_cd,
     "Conclusión": conclusion(p_cd, "Hay dependencia transversal", "Independencia")},
    {"Prueba": "Jarque-Bera (normalidad de residuos)", "Estadístico": jb, "p": p_jb,
     "Conclusión": conclusion(p_jb, "No normales", "Normales")},
]).round(4)
guardar_tabla(t15, "tabla15_diagnostico_residuos", indice=False)
CLAVE["diagnostico"] = {"wald": round(W, 1), "wald_p": p_wald, "bp": round(bp_stat, 2), "bp_p": bp_p,
                        "wooldridge": round(F_wool, 2), "wooldridge_p": p_wool, "cd": round(CD, 2), "cd_p": p_cd,
                        "jb": round(jb, 1), "jb_p": p_jb}

# ============================================================================
# 6. CANALES DUPONT Y MEDIDAS ALTERNATIVAS
# ============================================================================
# Tabla 16. Cada componente como variable DEPENDIENTE (nunca como regresor del ROE).
# En el multiplicador no entra pasivo/patrimonio: multiplicador = 1 + pasivo/patrimonio (identidad).
canales = {
    "ROE (%)": ef_dk(panel, "roe_w", X1),
    "Margen neto (%)": ef_dk(panel, "margen_neto_w", X1),
    "Rotación (veces)": ef_dk(panel, "rotacion", X1),
    "Multiplicador (veces)": ef_dk(panel, "multiplicador", ["ln_cobre", "ln_activos", "tipo_cambio"]),
    "ROA (%)": ef_dk(panel, "roa_w", X1),
}
t16 = tabla_regresiones({k: columna_resultado(r, X1, {"R2 within": f"{r.rsquared_within:.3f}",
                                                     "Empresas": f"{int(r.entity_info['total'])}"})
                         for k, r in canales.items()})
guardar_tabla(t16, "tabla16_canales_dupont")
CLAVE["canales"] = {k: {v: {"b": round(float(r.params[v]), 3), "p": float(r.pvalues[v])} for v in X1 if v in r.params.index}
                    for k, r in canales.items()}

# Tabla 17. Medidas alternativas de apalancamiento, rentabilidad y precio del cobre
XDF = ["deuda_fin_patrimonio_w", "ln_cobre", "ln_activos", "tipo_cambio"]
XAMB = ["apalancamiento_w", "deuda_fin_patrimonio_w", "ln_cobre", "ln_activos", "tipo_cambio"]
XDIF = ["apalancamiento_w", "d_ln_cobre", "ln_activos", "d_tipo_cambio"]
XCIC = ["apalancamiento_w", "cobre_ciclo", "ln_activos", "tipo_cambio"]
# Todas las variables en primeras diferencias: evita la regresión desbalanceada entre un ROE
# estacionario y un ln(cobre) con raíz unitaria (tabla 12b).
XPD = ["d_apalancamiento_w", "d_ln_cobre_f", "d_ln_activos_f", "d_tipo_cambio_f"]
alt = {
    "(1) Base": (ef_dk(panel, "roe_w", X1), X1),
    "(2) Deuda financiera": (ef_dk(panel, "roe_w", XDF), XDF),
    "(3) Ambas medidas": (ef_dk(panel, "roe_w", XAMB), XAMB),
    "(4) ROE saldos promedio": (ef_dk(panel, "roe_prom_w", X1), X1),
    "(5) Cobre en diferencias": (ef_dk(panel, "roe_w", XDIF), XDIF),
    "(6) Cobre cíclico": (ef_dk(panel, "roe_w", XCIC), XCIC),
    "(7) Rezagos del cobre": (res_dl, XDL),
    "(8) Primeras diferencias": (pd_dk(panel, "d_roe_w", XPD), XPD),
}
vars_alt = list(dict.fromkeys(sum([x for _, x in alt.values()], [])))
t17 = tabla_regresiones({k: columna_resultado(r, vars_alt, {"R2 within" if k != "(8) Primeras diferencias" else "R2":
                                                           f"{(r.rsquared_within if k != '(8) Primeras diferencias' else r.rsquared):.3f}",
                                                           "Empresas": f"{int(r.entity_info['total'])}"})
                         for k, (r, _) in alt.items()})
t17.loc["Cobre: efecto de largo plazo (t a t-4)"] = ""
t17.loc["Cobre: efecto de largo plazo (t a t-4)", "(7) Rezagos del cobre"] = f"{lp_b:.3f}{estrellas(lp_p)} ({lp_se:.3f})"
guardar_tabla(t17, "tabla17_medidas_alternativas")
r2 = alt["(2) Deuda financiera"][0]
r3 = alt["(3) Ambas medidas"][0]
r4, r5, r6 = alt["(4) ROE saldos promedio"][0], alt["(5) Cobre en diferencias"][0], alt["(6) Cobre cíclico"][0]
CLAVE["deuda_fin"] = {"b": round(float(r2.params["deuda_fin_patrimonio_w"]), 3), "se": round(float(r2.std_errors["deuda_fin_patrimonio_w"]), 3),
                      "p": float(r2.pvalues["deuda_fin_patrimonio_w"]), "n": int(r2.nobs),
                      "ambas_apal_b": round(float(r3.params["apalancamiento_w"]), 3), "ambas_apal_p": float(r3.pvalues["apalancamiento_w"]),
                      "ambas_df_b": round(float(r3.params["deuda_fin_patrimonio_w"]), 3), "ambas_df_p": float(r3.pvalues["deuda_fin_patrimonio_w"])}
CLAVE["alternativas"] = {"prom_apal_b": round(float(r4.params["apalancamiento_w"]), 3), "prom_apal_p": float(r4.pvalues["apalancamiento_w"]),
                         "prom_cobre_b": round(float(r4.params["ln_cobre"]), 3), "prom_cobre_p": float(r4.pvalues["ln_cobre"]),
                         "dif_cobre_b": round(float(r5.params["d_ln_cobre"]), 3), "dif_cobre_p": float(r5.pvalues["d_ln_cobre"]),
                         "ciclo_cobre_b": round(float(r6.params["cobre_ciclo"]), 3), "ciclo_cobre_p": float(r6.pvalues["cobre_ciclo"]),
                         "ciclo_n": int(r6.nobs)}
r8 = alt["(8) Primeras diferencias"][0]
CLAVE["primeras_dif"] = {v: {"b": round(float(r8.params[v]), 3), "se": round(float(r8.std_errors[v]), 3), "p": float(r8.pvalues[v])}
                         for v in XPD}
CLAVE["primeras_dif"]["n"] = int(r8.nobs)
CLAVE["primeras_dif"]["r2"] = round(float(r8.rsquared), 3)

# ============================================================================
# 7. ENDOGENEIDAD Y PRECEDENCIA PREDICTIVA
# ============================================================================
L_roe = [f"roe_w_l{k}" for k in range(1, 5)]
L_apal = [f"apalancamiento_w_l{k}" for k in range(1, 5)]
filas, granger = [], {}
for dep, propios, otros, texto in [("roe_w", L_roe, L_apal, "Pasivo/patrimonio → ROE"),
                                   ("apalancamiento_w", L_apal, L_roe, "ROE → Pasivo/patrimonio")]:
    r = ef_dk(panel, dep, propios + otros)
    R = np.zeros((len(otros), len(r.params)))
    for j, v in enumerate(otros):
        R[j, list(r.params.index).index(v)] = 1
    w = r.wald_test(R, np.zeros(len(otros)))
    sb, sse, _ = combinacion_lineal(r, {v: 1.0 for v in otros})
    granger[texto] = {"chi2": float(w.stat), "p": float(w.pval), "suma": sb, "se_suma": sse, "n": int(r.nobs)}
    filas.append({"Hipótesis nula": f"{texto}: sin precedencia", "χ² de Wald": w.stat, "gl": len(otros), "p": w.pval,
                  "Suma de coeficientes": sb, "EE de la suma": sse, "N": int(r.nobs),
                  "Conclusión": conclusion(w.pval, "Hay precedencia predictiva", "Sin precedencia")})
t18a = pd.DataFrame(filas).round(4)
guardar_tabla(t18a, "tabla18a_precedencia_granger", indice=False)
CLAVE["granger"] = granger

# Tabla 18c. Complemento de H4: ¿el ROE pasado reduce la razón pasivo/patrimonio porque la
# empresa devuelve deuda o porque la utilidad retenida engrosa el patrimonio? Como
# Δln(P/Pat) = Δln(pasivo) − Δln(patrimonio), se estima por separado el crecimiento del pasivo,
# el del patrimonio y la variación de la deuda financiera sobre activos, cada uno frente a cuatro
# rezagos del ROE y a cuatro rezagos propios (EF, Driscoll-Kraay). Crecimientos en % (100·Δln),
# winsorizados al 1 % y 99 % igual que las demás variables de robustez.
# El pasivo y el patrimonio están en la moneda de presentación: en los 14 trimestres en que una
# empresa cambia de soles a dólares (o al revés), su variación mezcla el cambio de moneda con el
# crecimiento real, así que esos trimestres se excluyen del crecimiento (cambio_moneda = 1).
# La deuda financiera sobre activos es una razón y no depende de la moneda.
ok_g = (df["patrimonio"] > 0) & (df["pasivos"] > 0)
for v, serie in [("g_pasivo", 100 * np.log(df["pasivos"].where(ok_g))),
                 ("g_patrimonio", 100 * np.log(df["patrimonio"].where(ok_g))),
                 ("d_deuda_fin_act", 100 * df["deuda_fin_activos"].where(ok_g))]:
    df["_nivel"] = serie
    df[v] = df["_nivel"] - rezago("_nivel", 1)
    if v in ("g_pasivo", "g_patrimonio"):
        df[v] = df[v].where(df["cambio_moneda"] == 0)
    q1, q99 = df[v].quantile([0.01, 0.99])
    df[v] = df[v].clip(q1, q99)
    for k in range(1, 5):
        df[f"{v}_l{k}"] = rezago(v, k)
df = df.drop(columns="_nivel")
panel_h4 = df.set_index(["empresa", "fecha"])
filas, h4c = [], {}
for v in ["g_pasivo", "g_patrimonio", "d_deuda_fin_act"]:
    propios = [f"{v}_l{k}" for k in range(1, 5)]
    m_ = panel_h4[[v] + L_roe + propios].dropna()
    r = ef_dk(m_, v, L_roe + propios)
    R = np.zeros((4, len(r.params)))
    for j, x in enumerate(L_roe):
        R[j, list(r.params.index).index(x)] = 1
    w = r.wald_test(R, np.zeros(4))
    sb, sse, sp = combinacion_lineal(r, {x: 1.0 for x in L_roe})
    h4c[v] = {"chi2": round(float(w.stat), 3), "p": float(w.pval), "suma": round(sb, 4), "se": round(sse, 4), "p_suma": float(sp),
              "n": int(r.nobs), "media": round(float(m_[v].mean()), 3)}
    filas.append({"Variable dependiente": ETIQUETAS[v], "χ² de Wald (rezagos del ROE)": w.stat, "gl": 4, "p": w.pval,
                  "Suma de coeficientes del ROE": sb, "EE de la suma": sse, "p de la suma": sp,
                  "Media de la dependiente": m_[v].mean(), "N": int(r.nobs),
                  "Conclusión": conclusion(w.pval, "El ROE pasado anticipa esta variable", "Sin precedencia")})
t18c = pd.DataFrame(filas).round(4)
guardar_tabla(t18c, "tabla18c_h4_deuda_y_patrimonio", indice=False)
CLAVE["h4_canales"] = h4c
registrar("Complemento de H4 (pasivo, patrimonio y deuda financiera)", panel_h4[["g_pasivo"] + L_roe + [f"g_pasivo_l{k}" for k in range(1, 5)]].dropna(),
          "Patrimonio > 0 y pasivo > 0 en trimestres consecutivos; cuatro rezagos")
registrar("Precedencia de Granger (H4)", panel[["apalancamiento_w"] + L_apal + L_roe].dropna(),
          "Cuatro trimestres previos consecutivos con ROE y pasivo/patrimonio definidos")


def ef_vi(instrumentos):
    """EF con variables instrumentales: transformación intra-empresa y MC2E."""
    cols = ["empresa", "roe_w", "apalancamiento_w", "ln_cobre", "ln_activos", "tipo_cambio"] + instrumentos
    ivd = df[cols].dropna().copy()
    num_ = cols[1:]
    ivd[num_] = ivd[num_] - ivd.groupby("empresa")[num_].transform("mean")
    mod = IV2SLS(ivd["roe_w"], ivd[["ln_cobre", "ln_activos", "tipo_cambio"]], ivd[["apalancamiento_w"]], ivd[instrumentos])
    res = mod.fit(cov_type="clustered", clusters=ivd["empresa"].factorize()[0])
    res_u = mod.fit(cov_type="unadjusted")
    return res, res_u, res.first_stage.diagnostics["f.stat"].iloc[0], res_u.wu_hausman(), res_u.sargan


iv_sets = {"EF-VI (A): t-2 y t-3": ["apalancamiento_w_l2", "apalancamiento_w_l3"],
           "EF-VI (B): t-3 y t-4": ["apalancamiento_w_l3", "apalancamiento_w_l4"]}
cols_iv, iv_res = {"EF (MCO, D-K)": columna_resultado(res_ef_dk, X1, {"Errores estándar": "D-K"})}, {}
for nombre, ins in iv_sets.items():
    res_iv, res_iv_u, fst, wu, sargan = ef_vi(ins)
    iv_res[nombre] = {"res": res_iv, "F": float(fst), "wu_p": float(wu.pval), "sargan": float(sargan.stat), "sargan_p": float(sargan.pval)}
    col = columna_resultado(res_iv, X1, {"Errores estándar": "Cluster"})
    col.update({"F parcial de la primera etapa": f"{fst:.2f}", "Wu-Hausman (p)": f"{wu.stat:.2f} ({fmt_p(wu.pval)})",
                "Sargan (p)": f"{sargan.stat:.2f} ({fmt_p(sargan.pval)})",
                "Validez de los instrumentos": "Rechazada (Sargan)" if sargan.pval < ALFA else "No rechazada"})
    cols_iv[nombre] = col
ah = df[["empresa", "d_roe_w", "d_roe_w_l1", "d_apalancamiento_w", "d_ln_cobre_f", "d_ln_activos_f",
         "d_tipo_cambio_f", "roe_w_l2", "apalancamiento_w_l2"]].dropna()
res_ah = IV2SLS(ah["d_roe_w"], ah[["d_ln_cobre_f", "d_ln_activos_f", "d_tipo_cambio_f"]],
                ah[["d_roe_w_l1", "d_apalancamiento_w"]], ah[["roe_w_l2", "apalancamiento_w_l2"]]
                ).fit(cov_type="clustered", clusters=ah["empresa"].factorize()[0])
f_ah = res_ah.first_stage.diagnostics["f.stat"]
col_ah = columna_resultado(res_ah, ["d_roe_w_l1", "d_apalancamiento_w", "d_ln_cobre_f", "d_ln_activos_f", "d_tipo_cambio_f"],
                           {"Errores estándar": "Cluster"})
col_ah["F parcial de la primera etapa"] = f"{f_ah.iloc[0]:.2f} / {f_ah.iloc[1]:.2f}"
col_ah["Validez de los instrumentos"] = "Exactamente identificado"
cols_iv["Anderson-Hsiao"] = col_ah
t18b = tabla_regresiones(cols_iv)
pie = ["F parcial de la primera etapa", "Wu-Hausman (p)", "Sargan (p)", "Validez de los instrumentos"]
t18b = t18b.reindex([i for i in t18b.index if i not in pie] + pie).fillna("")
guardar_tabla(t18b, "tabla18b_variables_instrumentales")
CLAVE["vi"] = {k: {"b": round(float(v["res"].params["apalancamiento_w"]), 3), "se": round(float(v["res"].std_errors["apalancamiento_w"]), 3),
                   "p": float(v["res"].pvalues["apalancamiento_w"]), "F": round(v["F"], 1), "wu_p": v["wu_p"],
                   "sargan": round(v["sargan"], 2), "sargan_p": v["sargan_p"], "n": int(v["res"].nobs)} for k, v in iv_res.items()}
CLAVE["ah"] = {"pers": round(float(res_ah.params["d_roe_w_l1"]), 3), "pers_p": float(res_ah.pvalues["d_roe_w_l1"]),
               "apal": round(float(res_ah.params["d_apalancamiento_w"]), 3), "apal_p": float(res_ah.pvalues["d_apalancamiento_w"]),
               "cobre": round(float(res_ah.params["d_ln_cobre_f"]), 3), "cobre_p": float(res_ah.pvalues["d_ln_cobre_f"]),
               "n": int(res_ah.nobs), "F1": round(float(f_ah.iloc[0]), 1), "F2": round(float(f_ah.iloc[1]), 1)}

# ============================================================================
# 8. ROBUSTEZ, LEAVE-ONE-OUT, HETEROGENEIDAD Y MAGNITUD
# ============================================================================
X1_l1 = ["apalancamiento_w_l1", "ln_cobre", "ln_activos_l1", "tipo_cambio"]
especs = {
    "Base (Modelo 1)": (panel, "roe_w", X1),
    "ROE sin winsorizar": (panel, "roe", X1),
    "ROE con saldos promedio": (panel, "roe_prom_w", X1),
    "ROA como dependiente": (panel, "roa_w", X1),
    "Modelo 2 (oro en vez de tipo de cambio)": (panel, "roe_w", X2),
    "Regresores rezagados un trimestre": (panel, "roe_w", X1_l1),
    "Dinámico (con ROE t-1)": (panel, "roe_w", ["roe_w_l1"] + X1),
    "Periodo NIIF (2011–2025)": (panel[panel["anio"] >= 2011], "roe_w", X1),
    "Periodo pre-NIIF (2000–2010)": (panel[panel["anio"] <= 2010], "roe_w", X1),
    "Sin empresas retiradas": (panel[~panel.index.get_level_values(0).isin(RETIRADAS)], "roe_w", X1),
    "Sin ROE atípicos (3 RIC)": (panel[panel["atipico_roe"] == 0], "roe_w", X1),
    "Solo estados en US$": (panel[panel["moneda"] == "USD"], "roe_w", X1),
    "Solo estados en soles": (panel[panel["moneda"] == "PEN"], "roe_w", X1),
}
filas, robustez = [], {}
for nombre, (datos, dep, X) in especs.items():
    r = ef_dk(datos, dep, X)
    robustez[nombre] = r
    va = [x for x in X if x.startswith("apalancamiento")][0]
    filas.append({"Especificación": nombre, "β pasivo/patrimonio": r.params[va], "EE (1)": r.std_errors[va], "p (1)": r.pvalues[va],
                  "β ln(cobre)": r.params["ln_cobre"], "EE (2)": r.std_errors["ln_cobre"], "p (2)": r.pvalues["ln_cobre"],
                  "N": int(r.nobs), "Empresas": int(r.entity_info["total"]), "R2 within": r.rsquared_within})
t19 = pd.DataFrame(filas).round(4)
guardar_tabla(t19, "tabla19_robustez", indice=False)
CLAVE["robustez"] = {"n_especs": len(t19), "cobre_pos_sig": int(((t19["β ln(cobre)"] > 0) & (t19["p (2)"] < ALFA)).sum()),
                     "apal_pos_sig": int(((t19["β pasivo/patrimonio"] > 0) & (t19["p (1)"] < ALFA)).sum()),
                     "apal_neg_sig": int(((t19["β pasivo/patrimonio"] < 0) & (t19["p (1)"] < ALFA)).sum()),
                     "cobre_min": round(float(t19["β ln(cobre)"].min()), 3), "cobre_max": round(float(t19["β ln(cobre)"].max()), 3),
                     "apal_min": round(float(t19["β pasivo/patrimonio"].min()), 3), "apal_max": round(float(t19["β pasivo/patrimonio"].max()), 3)}
CLAVE["robustez_detalle"] = {r_["Especificación"]: {"apal_b": float(r_["β pasivo/patrimonio"]), "apal_p": float(r_["p (1)"]),
                                                   "cobre_b": float(r_["β ln(cobre)"]), "cobre_p": float(r_["p (2)"]), "n": int(r_["N"])}
                             for _, r_ in t19.iterrows()}

# Tabla 20. Leave-one-out: se excluye cada empresa y se reestima el modelo base
filas = []
for emp in sorted(df["empresa"].unique()):
    r = ef_dk(panel[panel.index.get_level_values(0) != emp], "roe_w", X1)
    filas.append({"Empresa excluida": emp.title(), "β pasivo/patrimonio": r.params["apalancamiento_w"],
                  "p (1)": r.pvalues["apalancamiento_w"], "β ln(cobre)": r.params["ln_cobre"], "p (2)": r.pvalues["ln_cobre"],
                  "N": int(r.nobs)})
t20 = pd.DataFrame(filas).round(4)
guardar_tabla(t20, "tabla20_leave_one_out", indice=False)
CLAVE["loo"] = {"cobre_min": round(float(t20["β ln(cobre)"].min()), 3), "cobre_max": round(float(t20["β ln(cobre)"].max()), 3),
                "cobre_p_max": float(t20["p (2)"].max()), "apal_min": round(float(t20["β pasivo/patrimonio"].min()), 3),
                "apal_max": round(float(t20["β pasivo/patrimonio"].max()), 3), "apal_p_min": float(t20["p (1)"].min()),
                "emp_cobre_min": t20.loc[t20["β ln(cobre)"].idxmin(), "Empresa excluida"],
                "emp_apal_pmin": t20.loc[t20["p (1)"].idxmin(), "Empresa excluida"],
                "apal_sig": int((t20["p (1)"] < ALFA).sum()), "cobre_sig": int((t20["p (2)"] < ALFA).sum())}

# Tabla 21. Heterogeneidad por metal principal: pendientes por grupo (interacciones completas)
for g_ in GRUPOS:
    df["apal_x_" + g_] = df["apalancamiento_w"] * df["g_" + g_]
    df["cobre_x_" + g_] = df["ln_cobre"] * df["g_" + g_]
df["oro_x_Oro"] = df["ln_oro"] * df["g_Oro"]
panel = df.set_index(["empresa", "fecha"])
XH = [f"apal_x_{g_}" for g_ in GRUPOS] + [f"cobre_x_{g_}" for g_ in GRUPOS] + ["ln_activos", "tipo_cambio"]
res_het = ef_dk(panel, "roe_w", XH)
filas = []
for g_ in GRUPOS:
    filas.append({"Grupo": g_, "Empresas": int(df.loc[df["g_" + g_] == 1, "empresa"].nunique()),
                  "N": int(panel.loc[panel["g_" + g_] == 1, ["roe_w"] + X1].dropna().shape[0]),
                  "β pasivo/patrimonio": res_het.params[f"apal_x_{g_}"], "EE (1)": res_het.std_errors[f"apal_x_{g_}"],
                  "p (1)": res_het.pvalues[f"apal_x_{g_}"], "β ln(cobre)": res_het.params[f"cobre_x_{g_}"],
                  "EE (2)": res_het.std_errors[f"cobre_x_{g_}"], "p (2)": res_het.pvalues[f"cobre_x_{g_}"]})
t21 = pd.DataFrame(filas)


def wald_igualdad(res, nombres):
    """Wald de igualdad de coeficientes entre grupos (H0: todos iguales)."""
    R = np.zeros((len(nombres) - 1, len(res.params)))
    idx = list(res.params.index)
    for j in range(len(nombres) - 1):
        R[j, idx.index(nombres[j])], R[j, idx.index(nombres[j + 1])] = 1, -1
    return res.wald_test(R, np.zeros(len(nombres) - 1))


w_cobre = wald_igualdad(res_het, [f"cobre_x_{g_}" for g_ in GRUPOS])
w_apal = wald_igualdad(res_het, [f"apal_x_{g_}" for g_ in GRUPOS])
res_oro = ef_dk(panel, "roe_w", X1 + ["oro_x_Oro"])
t21 = t21.round(4).astype(object)
t21.loc[len(t21)] = ["Wald de igualdad entre grupos", "", "", f"χ² = {w_apal.stat:.2f}", "", f"{w_apal.pval:.4f}",
                     f"χ² = {w_cobre.stat:.2f}", "", f"{w_cobre.pval:.4f}"]
guardar_tabla(t21, "tabla21_heterogeneidad_metal", indice=False)
CLAVE["metal"] = {g_: {"apal_b": round(float(res_het.params[f"apal_x_{g_}"]), 3), "apal_p": float(res_het.pvalues[f"apal_x_{g_}"]),
                       "cobre_b": round(float(res_het.params[f"cobre_x_{g_}"]), 3), "cobre_p": float(res_het.pvalues[f"cobre_x_{g_}"])}
                  for g_ in GRUPOS}
CLAVE["metal"]["wald_cobre"] = {"chi2": round(float(w_cobre.stat), 2), "p": float(w_cobre.pval)}
CLAVE["metal"]["wald_apal"] = {"chi2": round(float(w_apal.stat), 2), "p": float(w_apal.pval)}
CLAVE["metal"]["oro_aurif"] = {"b": round(float(res_oro.params["oro_x_Oro"]), 3), "p": float(res_oro.pvalues["oro_x_Oro"])}

# Heterogeneidad por moneda de presentación: contraste formal de igualdad de pendientes. Las
# submuestras de la tabla 19 se estiman por separado y no permiten contrastar la diferencia, por
# lo que se estima un solo modelo con interacciones completas (pendiente para US$ y para soles,
# efectos fijos de empresa y Driscoll-Kraay) y se aplica un Wald a la igualdad de cada pendiente.
for m_ in ("USD", "PEN"):
    df["g_mon_" + m_] = (df["moneda"] == m_).astype(float)
    df["apal_x_" + m_] = df["apalancamiento_w"] * df["g_mon_" + m_]
    df["cobre_x_" + m_] = df["ln_cobre"] * df["g_mon_" + m_]
panel = df.set_index(["empresa", "fecha"])
XM = ["apal_x_USD", "apal_x_PEN", "cobre_x_USD", "cobre_x_PEN", "g_mon_PEN", "ln_activos", "tipo_cambio"]
res_mon = ef_dk(panel, "roe_w", XM)
w_mon_apal = wald_igualdad(res_mon, ["apal_x_USD", "apal_x_PEN"])
w_mon_cobre = wald_igualdad(res_mon, ["cobre_x_USD", "cobre_x_PEN"])
filas_m = []
for m_, etiqueta in (("USD", "Estados en US$"), ("PEN", "Estados en soles")):
    filas_m.append([etiqueta, int(df.loc[df["moneda"] == m_, "empresa"].nunique()),
                    int(panel.loc[panel["moneda"] == m_, ["roe_w"] + X1].dropna().shape[0]),
                    round(float(res_mon.params[f"apal_x_{m_}"]), 4), round(float(res_mon.std_errors[f"apal_x_{m_}"]), 4),
                    round(float(res_mon.pvalues[f"apal_x_{m_}"]), 4), round(float(res_mon.params[f"cobre_x_{m_}"]), 4),
                    round(float(res_mon.std_errors[f"cobre_x_{m_}"]), 4), round(float(res_mon.pvalues[f"cobre_x_{m_}"]), 4)])
filas_m.append(["Wald de igualdad entre monedas", "", "", f"χ² = {w_mon_apal.stat:.2f}", "", f"{w_mon_apal.pval:.4f}",
                f"χ² = {w_mon_cobre.stat:.2f}", "", f"{w_mon_cobre.pval:.4f}"])
for f_ in filas_m:
    t21.loc[len(t21)] = f_
guardar_tabla(t21, "tabla21_heterogeneidad_metal", indice=False)
CLAVE["moneda"] = {m_: {"apal_b": round(float(res_mon.params[f"apal_x_{m_}"]), 3), "apal_p": float(res_mon.pvalues[f"apal_x_{m_}"]),
                        "cobre_b": round(float(res_mon.params[f"cobre_x_{m_}"]), 3), "cobre_p": float(res_mon.pvalues[f"cobre_x_{m_}"])}
                   for m_ in ("USD", "PEN")}
CLAVE["moneda"]["wald_apal"] = {"chi2": round(float(w_mon_apal.stat), 2), "p": float(w_mon_apal.pval)}
CLAVE["moneda"]["wald_cobre"] = {"chi2": round(float(w_mon_cobre.stat), 2), "p": float(w_mon_cobre.pval)}
CLAVE["moneda"]["n"] = int(res_mon.nobs)

# Tabla 22. Magnitud económica y coeficientes estandarizados
filas = []
sd_y_in = intra(base["roe_w"], base.index.get_level_values(0)).std()
for v in X1:
    sd_in = intra(base[v], base.index.get_level_values(0)).std()
    b = res_ef_dk.params[v]
    filas.append({"Variable": ETIQUETAS[v], "Coeficiente": b, "DE intra-empresa": sd_in,
                  "Efecto de 1 DE intra (p.p.)": b * sd_in, "Respecto del ROE medio (%)": 100 * b * sd_in / base["roe_w"].mean(),
                  "Beta estandarizado intra": b * sd_in / sd_y_in, "Beta estandarizado total": b * base[v].std() / base["roe_w"].std(),
                  "p": res_ef_dk.pvalues[v]})
bc = res_ef_dk.params["ln_cobre"]
filas.append({"Variable": "Cobre +10 %", "Coeficiente": bc, "DE intra-empresa": np.nan,
              "Efecto de 1 DE intra (p.p.)": bc * np.log(1.10), "Respecto del ROE medio (%)": 100 * bc * np.log(1.10) / base["roe_w"].mean(),
              "Beta estandarizado intra": np.nan, "Beta estandarizado total": np.nan, "p": res_ef_dk.pvalues["ln_cobre"]})
t22 = pd.DataFrame(filas).round(4)
guardar_tabla(t22, "tabla22_magnitud_estandarizados", indice=False)
CLAVE["magnitud"] = {r_["Variable"]: {"efecto": round(float(r_["Efecto de 1 DE intra (p.p.)"]), 3),
                                      "rel": round(float(r_["Respecto del ROE medio (%)"]), 2),
                                      "beta_in": None if pd.isna(r_["Beta estandarizado intra"]) else round(float(r_["Beta estandarizado intra"]), 3)}
                     for _, r_ in t22.iterrows()}

# Tabla 23. Bootstrap por bloques de empresa de los coeficientes del modelo base
rng = np.random.default_rng(SEMILLA)
datos_b = base[["roe_w"] + X1].reset_index()
grupos_b = {e_: g for e_, g in datos_b.groupby("empresa")}
emp_b = list(grupos_b)
coef_boot = []
for _ in range(B_BOOT):
    elegidas = rng.choice(emp_b, size=len(emp_b), replace=True)
    muestra = pd.concat([grupos_b[e_].assign(empresa=f"{e_}_{k}") for k, e_ in enumerate(elegidas)]).set_index(["empresa", "fecha"])
    try:
        coef_boot.append(PanelOLS(muestra["roe_w"], muestra[X1], entity_effects=True).fit().params)
    except ValueError:
        continue
coef_boot = pd.DataFrame(coef_boot)
t23 = pd.DataFrame({"Coeficiente": res_ef_dk.params[X1], "EE Driscoll-Kraay": res_ef_dk.std_errors[X1],
                    "EE bootstrap": coef_boot.std(), "IC 95 % inf.": coef_boot.quantile(0.025),
                    "IC 95 % sup.": coef_boot.quantile(0.975), "Réplicas > 0 (%)": 100 * (coef_boot > 0).mean()}).round(3)
t23.index = [ETIQUETAS[v] for v in X1]
guardar_tabla(t23, "tabla23_bootstrap_bloques")
CLAVE["bootstrap"] = {v: {"ic_inf": round(float(coef_boot[v].quantile(0.025)), 3), "ic_sup": round(float(coef_boot[v].quantile(0.975)), 3),
                          "pos": round(float(100 * (coef_boot[v] > 0).mean()), 1)} for v in X1}
CLAVE["bootstrap"]["replicas"] = len(coef_boot)

# ============================================================================
# 9. CONTRASTE CONSOLIDADO DE HIPÓTESIS (tabla 24)
# ============================================================================
filas = []
gl_dk = res_ef_dk.df_resid
for h, v, interp_si, interp_no in [
        ("H1", "apalancamiento_w", "Dentro de cada empresa, más pasivo por sol de patrimonio se asocia con un ROE mayor.",
         "Dentro de cada empresa, más pasivo por sol de patrimonio no se asocia con un ROE mayor."),
        ("H2", "ln_cobre", "Dentro de cada empresa, un precio del cobre más alto se asocia con un ROE mayor.",
         "No hay evidencia de asociación positiva entre el precio del cobre y el ROE.")]:
    b, se, tt = res_ef_dk.params[v], res_ef_dk.std_errors[v], res_ef_dk.tstats[v]
    p1 = stats.t.sf(tt, gl_dk)                # unilateral (H1: β > 0)
    dec = p1 < ALFA
    filas.append({"Hipótesis": h, "H0": f"β{'1' if h == 'H1' else '2'} ≤ 0", "H1": f"β{'1' if h == 'H1' else '2'} > 0",
                  "Prueba": "t unilateral (EF, Driscoll-Kraay)", "α": ALFA, "Estimación": b, "EE": se,
                  "Estadístico": tt, "p": p1, "IC 95 %": f"[{b - 1.96 * se:.3f}; {b + 1.96 * se:.3f}]",
                  "Decisión": "Se rechaza H0" if dec else "No se rechaza H0",
                  "Interpretación económica": interp_si if dec else interp_no})
    CLAVE[h] = {"b": round(float(b), 3), "se": round(float(se), 3), "t": round(float(tt), 3), "p1": float(p1),
                "p2": float(res_ef_dk.pvalues[v]), "ic": [round(float(b - 1.96 * se), 3), round(float(b + 1.96 * se), 3)],
                "decision": bool(dec)}
def contraste_h3(bs, otro):
    """Diferencia margen − otro componente y p unilateral bootstrap (H1: diferencia > 0)."""
    dif_b = bs["C_margen_cov"] - bs[otro + "_cov"]
    return {"se": float(dif_b.std()), "p": float((1 + (dif_b <= 0).sum()) / (len(dif_b) + 1)),
            "ic": (float(dif_b.quantile(0.025)), float(dif_b.quantile(0.975)))}


h3, filas_h3b = {}, []
for otro in ["C_rotacion", "C_multiplicador"]:
    dif_obs = cov_sh["C_margen"] - cov_sh[otro]
    ce, ct = contraste_h3(boot_sh, otro), contraste_h3(boot_st, otro)
    h3[otro] = {"dif": dif_obs, "se": ct["se"], "z": dif_obs / ct["se"], "p": max(ce["p"], ct["p"]),
                "p_emp": ce["p"], "p_trim": ct["p"], "se_emp": ce["se"], "ic": ct["ic"], "ic_emp": ce["ic"]}
    for esquema, bs in [("Bloques de empresa", boot_sh)] + [(f"Bloques de {L} trimestres comunes", boot_tr[L]) for L in boot_tr]:
        c_ = contraste_h3(bs, otro)
        filas_h3b.append({"Esquema": esquema, "Contraste": f"Margen − {NOMBRE_COMP[otro].lower()}",
                          "Diferencia (p.p.)": 100 * dif_obs, "EE bootstrap": 100 * c_["se"],
                          "IC 95 % inf.": 100 * c_["ic"][0], "IC 95 % sup.": 100 * c_["ic"][1],
                          "p unilateral": c_["p"], "Réplicas": len(bs)})
dec_h3 = all(h3[o]["p"] < ALFA for o in h3)
t09b = pd.DataFrame(filas_h3b).round(4)
guardar_tabla(t09b, "tabla09b_bootstrap_shapley_h3", indice=False)
for otro, nombre in [("C_rotacion", "rotación"), ("C_multiplicador", "multiplicador")]:
    x = h3[otro]
    filas.append({"Hipótesis": f"H3 (frente a {nombre})", "H0": f"s_margen ≤ s_{nombre}", "H1": f"s_margen > s_{nombre}",
                  "Prueba": f"Bootstrap unilateral por bloques de empresa y de {L_SH} trimestres comunes (p = el mayor)", "α": ALFA,
                  "Estimación": 100 * x["dif"], "EE": 100 * x["se"], "Estadístico": x["z"], "p": x["p"],
                  "IC 95 %": f"[{100 * x['ic'][0]:.2f}; {100 * x['ic'][1]:.2f}]",
                  "Decisión": "Se rechaza H0" if x["p"] < ALFA else "No se rechaza H0",
                  "Interpretación económica": (f"El margen aporta más que la {nombre} a la varianza de las variaciones del ROE."
                                               if x["p"] < ALFA else f"No se puede afirmar que el margen aporte más que la {nombre}.")
                  .replace("la multiplicador", "el multiplicador")})
filas.append({"Hipótesis": "H3 (conjunta)", "H0": "s_margen ≤ máx(s_rotación, s_multiplicador)", "H1": "s_margen > ambos",
              "Prueba": "Intersección-unión", "α": ALFA, "Estimación": np.nan, "EE": np.nan,
              "Estadístico": np.nan, "p": max(h3[o]["p"] for o in h3), "IC 95 %": "",
              "Decisión": "Se rechaza H0" if dec_h3 else "No se rechaza H0",
              "Interpretación económica": ("El margen es el componente que más contribuye a la variabilidad del ROE."
                                           if dec_h3 else "El margen no domina a los otros dos componentes a la vez.")})
CLAVE["H3"] = {k.replace("C_", ""): {"dif": round(100 * float(v["dif"]), 2), "se": round(100 * float(v["se"]), 2),
                                     "se_emp": round(100 * float(v["se_emp"]), 2),
                                     "z": round(float(v["z"]), 3), "p": float(v["p"]), "p_emp": float(v["p_emp"]),
                                     "p_trim": float(v["p_trim"]),
                                     "ic": [round(100 * float(v["ic"][0]), 2), round(100 * float(v["ic"][1]), 2)],
                                     "ic_emp": [round(100 * float(v["ic_emp"][0]), 2), round(100 * float(v["ic_emp"][1]), 2)]}
               for k, v in h3.items()}
CLAVE["H3"]["decision"] = bool(dec_h3)
CLAVE["H3"]["p_min_posible"] = 1 / (B_SH + 1)
CLAVE["H3"]["sens"] = {f"{r_['Esquema']}|{r_['Contraste']}": {"ic": [round(r_["IC 95 % inf."], 2), round(r_["IC 95 % sup."], 2)],
                                                            "p": float(r_["p unilateral"])} for _, r_ in t09b.iterrows()}
g4 = granger["ROE → Pasivo/patrimonio"]
dec4 = g4["p"] < ALFA
filas.append({"Hipótesis": "H4", "H0": "γ1 = … = γ4 = 0", "H1": "Algún γk ≠ 0",
              "Prueba": "Wald χ²(4), EF con Driscoll-Kraay", "α": ALFA, "Estimación": g4["suma"], "EE": g4["se_suma"],
              "Estadístico": g4["chi2"], "p": g4["p"],
              "IC 95 %": f"[{g4['suma'] - 1.96 * g4['se_suma']:.3f}; {g4['suma'] + 1.96 * g4['se_suma']:.3f}]",
              "Decisión": "Se rechaza H0" if dec4 else "No se rechaza H0",
              "Interpretación económica": (("El ROE pasado anticipa el pasivo/patrimonio futuro; la suma de coeficientes "
                                            + ("negativa es coherente con la jerarquía financiera." if g4["suma"] < 0 else
                                               "positiva no es la que predice la jerarquía financiera.")
                                            + " Es precedencia predictiva, no causalidad económica.")
                                           if dec4 else "El ROE pasado no anticipa el endeudamiento.")})
CLAVE["H4"] = {"chi2": round(g4["chi2"], 3), "p": g4["p"], "suma": round(g4["suma"], 4), "se": round(g4["se_suma"], 4),
               "ic": [round(g4["suma"] - 1.96 * g4["se_suma"], 4), round(g4["suma"] + 1.96 * g4["se_suma"], 4)],
               "decision": bool(dec4), "n": g4["n"],
               "inversa_chi2": round(granger["Pasivo/patrimonio → ROE"]["chi2"], 3), "inversa_p": granger["Pasivo/patrimonio → ROE"]["p"]}
t24 = pd.DataFrame(filas)
for c in ["Estimación", "EE", "Estadístico", "p"]:
    t24[c] = t24[c].astype(float).round(4)
guardar_tabla(t24, "tabla24_contraste_hipotesis", indice=False)

# ============================================================================
# 10. SIMULACIÓN DE MONTE CARLO, SOLO SI SUS SUPUESTOS SE VALIDAN (tabla 25)
# ============================================================================
# Supuesto: el ln(cobre) es un paseo aleatorio con deriva (incrementos estacionarios y sin
# autocorrelación). Si los incrementos no son normales, se remuestrean los incrementos históricos.
# Validación fuera de muestra (regla fijada antes de ver el resultado): calibrar con 2000T1–2021T4,
# simular 2022T1–2025T4 y exigir que al menos el 80 % de los trimestres observados del cobre y del
# ROE medio del panel caigan en la banda simulada del 90 %.
N_SIM, HORIZONTE = 10_000, 4
d_cobre = macro["d_ln_cobre"].dropna()
adf_d = adfuller(d_cobre, regression="c", autolag="AIC")[1]
lb_p = float(acorr_ljungbox(d_cobre, lags=[4], return_df=True)["lb_pvalue"].iloc[0])
jb_d = stats.jarque_bera(d_cobre)[1]
arch_p = het_arch(d_cobre - d_cobre.mean(), nlags=4)[1]
normal_ok = jb_d >= ALFA
rng = np.random.default_rng(SEMILLA)


def incrementos(hist, n, h):
    if normal_ok:
        return rng.normal(hist.mean(), hist.std(), size=(n, h))
    return rng.choice(hist.values, size=(n, h), replace=True)


T_CORTE = 2021 * 4 + 4
hist_c = d_cobre[d_cobre.index <= T_CORTE]
ln_c_corte = macro.loc[T_CORTE, "ln_cobre"]
tray_bt = ln_c_corte + np.cumsum(incrementos(hist_c, N_SIM, 16), axis=1)
obs_bt = macro.loc[T_CORTE + 1:T_CORTE + 16, "ln_cobre"].values
banda = np.percentile(tray_bt, [5, 95], axis=0)
cob_cobre = float(np.mean((obs_bt >= banda[0]) & (obs_bt <= banda[1])))
pan_bt = panel[panel["t"] <= T_CORTE]
base_bt = pan_bt[["roe_w"] + X1].dropna()
res_bt = PanelOLS(base_bt["roe_w"], base_bt[X1], entity_effects=True).fit(cov_type="kernel", kernel="bartlett")
ef_bt = (base_bt["roe_w"] - base_bt[X1] @ res_bt.params[X1]).groupby(level=0).mean()
sd_bt = res_bt.resids.groupby(level=0).std()
fuera = df[(df["t"] > T_CORTE)].dropna(subset=["roe_w"] + X1)
fuera = fuera[fuera["empresa"].isin(ef_bt.index)]
cobertura_roe, roe_bt_bandas = [], []
for k, (tq, g) in enumerate(fuera.groupby("t")):
    sim = np.zeros(N_SIM)
    for _, f in g.iterrows():
        fija = (res_bt.params["apalancamiento_w"] * f["apalancamiento_w"] + res_bt.params["ln_activos"] * f["ln_activos"]
                + res_bt.params["tipo_cambio"] * f["tipo_cambio"])
        sim += ef_bt[f["empresa"]] + fija + res_bt.params["ln_cobre"] * tray_bt[:, k] + rng.normal(0, sd_bt[f["empresa"]], N_SIM)
    sim /= len(g)
    lo, hi = np.percentile(sim, [5, 95])
    obs = g["roe_w"].mean()
    cobertura_roe.append(lo <= obs <= hi)
    roe_bt_bandas.append({"t": tq, "obs": obs, "lo": lo, "hi": hi, "med": np.median(sim)})
cob_roe = float(np.mean(cobertura_roe))
mc_valido = bool((adf_d < ALFA) and (lb_p >= ALFA) and (cob_cobre >= 0.80) and (cob_roe >= 0.80))
t25a = pd.DataFrame([
    ["Δ ln(cobre) estacionario (ADF, H0: raíz unitaria)", f"p = {fmt_p(adf_d)}", "Cumple" if adf_d < ALFA else "No cumple"],
    ["Δ ln(cobre) sin autocorrelación (Ljung-Box, 4 rezagos)", f"p = {fmt_p(lb_p)}", "Cumple" if lb_p >= ALFA else "No cumple"],
    ["Δ ln(cobre) normal (Jarque-Bera)", f"p = {fmt_p(jb_d)}",
     "Cumple (se usa la normal)" if normal_ok else "No cumple (se remuestrean los incrementos históricos)"],
    ["Δ ln(cobre) sin efectos ARCH (4 rezagos)", f"p = {fmt_p(arch_p)}",
     "Cumple" if arch_p >= ALFA else "No cumple (la banda puede subestimar el riesgo)"],
    ["Cobertura fuera de muestra del cobre 2022T1–2025T4 (banda del 90 %)", f"{100 * cob_cobre:.1f} %", "Cumple" if cob_cobre >= 0.8 else "No cumple"],
    ["Cobertura fuera de muestra del ROE medio 2022T1–2025T4 (banda del 90 %)", f"{100 * cob_roe:.1f} %", "Cumple" if cob_roe >= 0.8 else "No cumple"],
    ["Decisión", "", "Simulación validada" if mc_valido else "Simulación no validada: no se usa para conclusiones"],
], columns=["Supuesto o prueba", "Resultado", "Evaluación"])
guardar_tabla(t25a, "tabla25a_validacion_montecarlo", indice=False)
CLAVE["mc_validacion"] = {"adf_p": float(adf_d), "lb_p": lb_p, "jb_p": float(jb_d), "arch_p": float(arch_p), "normal": bool(normal_ok),
                          "cob_cobre": round(100 * cob_cobre, 1), "cob_roe": round(100 * cob_roe, 1), "valido": mc_valido}

# Versión 3: como la simulación no superó la validación, ya no se generan escenarios de 2026
# (antes tablas 25b y 25c); el resultado que se informa es la propia validación fallida.
log.info(f"Monte Carlo: validado={mc_valido} (cobertura cobre {100 * cob_cobre:.0f} %, ROE {100 * cob_roe:.0f} %); "
         "no se generan escenarios")

# ============================================================================
# 11. FUENTES Y MUESTRAS EFECTIVAS
# ============================================================================
t26 = pd.DataFrame([
    ["SMV", "Descarga programática (vía 2)", "Estados financieros individuales trimestrales de 17 mineras",
     "https://www.smv.gob.pe/SIMV/Frm_InformacionFinanciera", "2000T1–2025T4", "25 y 26 de noviembre de 2026"],
    ["BCRP (BCRPData)", "API (vía 1)", "Cobre LME (PN01652XM), oro LME (PN01654XM), tipo de cambio (PN01207PM)",
     "https://estadisticas.bcrp.gob.pe/estadisticas/series/api/", "2000-01 a 2025-12 (mensual)", "26 de noviembre de 2026"],
    ["Yahoo Finance (yfinance 1.8.0)", "API (vía 1)", "Precio de cierre diario de 9 acciones", "https://finance.yahoo.com/",
     "Según disponibilidad de cada acción", "26 de noviembre de 2026"],
], columns=["Fuente", "Vía", "Variables", "Endpoint o URL", "Cobertura", "Fecha de consulta"])
guardar_tabla(t26, "tabla26_fuentes", indice=False)
for nombre, r in [("Canales DuPont: margen neto", canales["Margen neto (%)"]),
                  ("Canales DuPont: multiplicador", canales["Multiplicador (veces)"]),
                  ("Deuda financiera / patrimonio", r2), ("ROE con saldos promedio", r4),
                  ("Cobre cíclico", r6), ("Rezagos distribuidos del cobre", res_dl), ("Heterogeneidad por metal", res_het)]:
    MUESTRAS.append({"Análisis": nombre, "Observaciones": int(r.nobs), "Empresas": int(r.entity_info["total"]),
                     "Periodo": "", "Criterio de inclusión": "Variables del modelo no faltantes"})
for nombre, r, crit in [("EF-VI (A): instrumentos t-2 y t-3", iv_res["EF-VI (A): t-2 y t-3"]["res"], "Rezagos t-2 y t-3 consecutivos"),
                        ("EF-VI (B): instrumentos t-3 y t-4", iv_res["EF-VI (B): t-3 y t-4"]["res"], "Rezagos t-3 y t-4 consecutivos"),
                        ("Anderson-Hsiao", res_ah, "Diferencias y rezago t-2 consecutivos")]:
    MUESTRAS.append({"Análisis": nombre, "Observaciones": int(r.nobs), "Empresas": "", "Periodo": "", "Criterio de inclusión": crit})
MUESTRAS.append({"Análisis": "Validación de Monte Carlo (calibración 2000T1–2021T4)", "Observaciones": int(len(base_bt)),
                 "Empresas": int(base_bt.index.get_level_values(0).nunique()), "Periodo": "2000T1–2021T4",
                 "Criterio de inclusión": "Muestra base hasta 2021T4; evaluación fuera de muestra 2022T1–2025T4"})
t27 = pd.DataFrame(MUESTRAS)
guardar_tabla(t27, "tabla27_muestras_efectivas", indice=False)

with open(DIR_SAL / "detalle_modelos.txt", "w", encoding="utf-8") as f:
    f.write("Variable dependiente: ROE trimestral winsorizado (%) salvo indicación. *** p<0.01, ** p<0.05, * p<0.10\n\n")
    for nombre, r in ([("MCO agrupado", res_pool), ("Efectos aleatorios", res_ea), ("EF Modelo 1 (cluster)", res_ef),
                       ("EF Modelo 1 (Driscoll-Kraay)", res_ef_dk), ("EF Modelo 2 (Driscoll-Kraay)", res_ef2_dk),
                       ("EF dos vías", res_ef2v), ("Rezagos distribuidos", res_dl), ("Heterogeneidad por metal", res_het)]
                      + list(robustez.items())):
        f.write(f"===== {nombre} =====\n{r.summary}\n\n")

# ============================================================================
# 12. FIGURAS (SVG + PNG). El número, el título y la nota van en el artículo (APA 7).
# ============================================================================
EMP_ORDEN = df.groupby("empresa")["roe_w"].median().sort_values(ascending=False).index


def t_a_fecha(tt):
    """Contador de trimestres (anio*4 + trimestre) -> fecha de inicio del trimestre."""
    tt = np.asarray(tt, dtype=int)
    return pd.PeriodIndex.from_fields(year=(tt - 1) // 4, quarter=(tt - 1) % 4 + 1, freq="Q").to_timestamp()


def ejes_limpios(ax):
    ax.grid(False)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.tick_params(length=0)


# Figura 1. Marco conceptual DuPont
fig, ax = plt.subplots(figsize=(ANCHO, 4.1))
ax.set_xlim(0, 100)
ax.set_ylim(-2, 60)
ax.axis("off")


def caja(x, y, w, h, texto, color, sub=None, borde=None):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.4,rounding_size=1.2", fc=color,
                                ec=borde or "#bcd3f2", lw=0.9))
    ax.text(x + w / 2, y + h / 2 + (1.5 if sub else 0), texto, ha="center", va="center", fontsize=9,
            fontweight="bold", color=TINTA)
    if sub:
        ax.text(x + w / 2, y + h / 2 - 2.0, sub, ha="center", va="center", fontsize=8, color="#444444")


def flecha(x0, y0, x1, y1, color=GRIS, ls="-", rad=0.0):
    ax.annotate("", xy=(x1, y1), xytext=(x0, y0),
                arrowprops=dict(arrowstyle="-|>", color=color, lw=1.0, ls=ls, connectionstyle=f"arc3,rad={rad}"))


caja(38, 51, 24, 7.5, "ROE", "#dbe9fb", "Utilidad neta / patrimonio", AZUL)
caja(10, 35, 26, 7.5, "ROA", "#eef4fc", "Utilidad neta / activos")
caja(62, 35, 30, 7.5, "Multiplicador", "#eef4fc", "Activos / patrimonio")
caja(0, 19, 23, 7.5, "Margen neto", "#eef4fc", "Utilidad / ingresos")
caja(26, 19, 21, 7.5, "Rotación", "#eef4fc", "Ingresos / activos")
flecha(28, 43, 43, 50.6)
flecha(74, 43, 57, 50.6)
flecha(17, 34.6, 11, 27)
flecha(29, 34.6, 36, 27)
ax.text(49, 38.8, "ROE = margen\n× rotación\n× multiplicador", ha="center", va="center", fontsize=8, style="italic", color="#444444")
caja(53, 19, 19, 7.5, "Precio del cobre", "#fde3d4", "Exógeno (H2)", NARANJA)
caja(76, 19, 24, 7.5, "Pasivo / patrimonio", "#d9f3ec", "Financiamiento (H1)", AQUA)
flecha(52.6, 22.8, 47.4, 22.8, NARANJA)
flecha(56, 27, 21, 27.2, NARANJA, rad=0.25)
flecha(87, 27, 80, 34.6, AQUA)
ax.text(85.5, 30.4, "+1", fontsize=8.5, color="#1b8f74", fontweight="bold")
flecha(82, 18.6, 16, 18.2, AQUA, ls=":", rad=-0.15)
ax.text(46, 11.6, "intereses: − margen", fontsize=8, color="#1b8f74")
caja(76, 1, 24, 7.5, "ROE pasado", "#f6f6f6", "Jerarquía financiera (H4)", "#cfcfcf")
flecha(88, 8.9, 88, 18.4, GRIS, ls="--")
caja(0, 1, 47, 7.5, "DuPont de cinco factores", "#f6f6f6", "Carga tributaria × carga de intereses × margen operativo", "#cfcfcf")
flecha(11, 18.6, 15, 9.3, ls="--")
guardar_figura(fig, "figura01_marco_conceptual_dupont")

# Figura 2. Disponibilidad de datos (empresa × trimestre)
todas_t = np.arange(df["t"].min(), df["t"].max() + 1)
orden_disp = df.groupby("empresa")["t"].min().sort_values(kind="stable").index
M = np.zeros((len(orden_disp), len(todas_t)))
for i, emp in enumerate(orden_disp):
    g = df[df["empresa"] == emp]
    for _, f in g.iterrows():
        M[i, int(f["t"] - todas_t[0])] = 3 if f["activos"] <= 0 else (2 if f["patrimonio_negativo"] == 1 else 1)
fig, ax = plt.subplots(figsize=(ANCHO, 3.9))
ax.pcolormesh(M, cmap=ListedColormap(["#f3f3f3", AZUL, ROJO, AMARILLO]), vmin=-0.5, vmax=3.5, edgecolors="white", linewidth=0.2)
anios = np.arange(2000, 2026, 5)
ax.set_xticks([(a - 2000) * 4 + 0.5 for a in anios], anios)
ax.set_yticks(np.arange(len(orden_disp)) + 0.5, [e_.title() for e_ in orden_disp])
ax.invert_yaxis()
ejes_limpios(ax)
ax.legend(handles=[Patch(color="#f3f3f3", label="Sin estado financiero en la SMV"), Patch(color=AZUL, label="Dato válido"),
                   Patch(color=ROJO, label="Patrimonio negativo"), Patch(color=AMARILLO, label="Activos = 0 (inconsistencia)")],
          loc="upper center", bbox_to_anchor=(0.45, -0.06), ncol=2)
guardar_figura(fig, "figura02_disponibilidad_datos")

# Figura 3. Evolución del ROE, el ROA y los precios de los metales
por_t = df.groupby("fecha")
fig, ejes = plt.subplots(3, 1, figsize=(ANCHO, 6.0), sharex=True, gridspec_kw={"hspace": 0.32})
for eje, v, titulo in [(ejes[0], "roe", "a) ROE trimestral (%): mediana y rango intercuartílico"),
                       (ejes[1], "roa", "b) ROA trimestral (%): mediana y rango intercuartílico")]:
    eventos(eje)
    eje.fill_between(por_t[v].median().index, por_t[v].quantile(0.25), por_t[v].quantile(0.75), color=AZUL_CLARO, lw=0, label="P25–P75")
    eje.plot(por_t[v].median().index, por_t[v].median(), color=AZUL, lw=1.6, label="Mediana")
    eje.axhline(0, color=GRIS, lw=0.7)
    eje.set_title(titulo)
    eje.set_ylabel("%")
ejes[0].legend(loc="upper right", ncol=2)
eventos(ejes[2])
ind = macro[["precio_cobre", "precio_oro"]].copy()
ind = 100 * ind / ind.iloc[0]
fechas_m = t_a_fecha(ind.index)
ejes[2].plot(fechas_m, ind["precio_cobre"], color=NARANJA, lw=1.6, label="Cobre")
ejes[2].plot(fechas_m, ind["precio_oro"], color=AMARILLO, lw=1.6, label="Oro")
ejes[2].set_title("c) Precios internacionales (índice 2000T1 = 100)")
ejes[2].set_ylabel("Índice")
ejes[2].legend(loc="upper left")
guardar_figura(fig, "figura03_evolucion_rentabilidad_precios")

# Figura 4. Estructura financiera (promedio anual de proporciones sobre activos)
ef_ = df[(df["patrimonio"] > 0) & (df["activos"] > 0)].copy()
ef_["Deuda financiera"] = ef_["deuda_fin_activos"]
ef_["Pasivo sin costo financiero"] = ef_["pasivo_sin_costo_activos"]
ef_["Patrimonio"] = ef_["patrimonio"] / ef_["activos"]
est = ef_.groupby("anio")[["Deuda financiera", "Pasivo sin costo financiero", "Patrimonio"]].mean()
est = est.div(est.sum(axis=1), axis=0) * 100
fig, ax = plt.subplots(figsize=(ANCHO, 3.0))
abajo = np.zeros(len(est))
for col, color in zip(est.columns, [AQUA, "#9cc4f2", AZUL]):
    ax.bar(est.index, est[col], bottom=abajo, color=color, width=0.8, label=col, edgecolor="white", linewidth=0.6)
    abajo += est[col].values
for x, v0 in zip(est.index[::5], est["Deuda financiera"].values[::5]):
    ax.text(x, v0 / 2, f"{v0:.0f}", ha="center", va="center", fontsize=8, color=TINTA)
ax.set_ylabel("% de los activos totales")
ax.set_ylim(0, 100)
ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=3)
guardar_figura(fig, "figura04_estructura_financiera")
CLAVE["estructura"] = {"deuda_fin_ini": round(float(est["Deuda financiera"].iloc[0]), 1), "deuda_fin_fin": round(float(est["Deuda financiera"].iloc[-1]), 1),
                       "patrimonio_ini": round(float(est["Patrimonio"].iloc[0]), 1), "patrimonio_fin": round(float(est["Patrimonio"].iloc[-1]), 1),
                       "deuda_fin_media": round(float(est["Deuda financiera"].mean()), 1), "sin_costo_media": round(float(est["Pasivo sin costo financiero"].mean()), 1)}

# Figura 5. Distribuciones por empresa (cajas, sin valores extremos dibujados)
fig, ejes = plt.subplots(1, 4, figsize=(ANCHO, 4.8), sharey=True, gridspec_kw={"wspace": 0.22})
orden_box = list(EMP_ORDEN)[::-1]
for eje, v, titulo in zip(ejes, ["roe_w", "margen_neto", "rotacion", "multiplicador"],
                          ["a) ROE (%)", "b) Margen (%)", "c) Rotación", "d) Multiplicador"]):
    datos_v = [df.loc[df["empresa"] == e_, v].dropna() for e_ in orden_box]
    cajas = eje.boxplot(datos_v, orientation="horizontal", widths=0.6, patch_artist=True, showfliers=False,
                        medianprops=dict(color=TINTA, lw=1.2), whiskerprops=dict(color=GRIS, lw=0.7),
                        capprops=dict(color=GRIS, lw=0.7), boxprops=dict(lw=0.7))
    for cj, dv in zip(cajas["boxes"], datos_v):
        neg = dv.median() < 0 if v in ("roe_w", "margen_neto") else False
        cj.set(facecolor="#f9d3d3" if neg else AZUL_CLARO, edgecolor=ROJO if neg else AZUL)
    if v in ("roe_w", "margen_neto"):
        eje.axvline(0, color=GRIS, lw=0.7)
    eje.set_title(titulo)
    eje.grid(axis="x", color=GRIS_CLARO)
    eje.grid(axis="y", visible=False)
ejes[0].set_yticks(range(1, len(orden_box) + 1), [e_.title() for e_ in orden_box])
guardar_figura(fig, "figura05_distribuciones_por_empresa")

# Figura 6. Mapas de calor por empresa y año (mediana anual) de los componentes DuPont, 2 × 2
fig, ejes = plt.subplots(2, 2, figsize=(ANCHO, 7.4), gridspec_kw={"hspace": 0.32, "wspace": 0.06})
specs_h = [("roe", "a) ROE (%)", DIVERGENTE, (-10, 10)), ("margen_neto", "b) Margen neto (%)", DIVERGENTE, (-40, 40)),
           ("rotacion", "c) Rotación (veces)", SECUENCIAL, (0, 0.4)), ("multiplicador", "d) Multiplicador (veces)", SECUENCIAL, (1, 3))]
for k, (eje, (v, titulo, cm, (vmin, vmax))) in enumerate(zip(ejes.flat, specs_h)):
    mapa = df.pivot_table(index="empresa", columns="anio", values=v, aggfunc="median").reindex(EMP_ORDEN)
    cm = cm.copy()
    cm.set_bad("white")
    im = eje.pcolormesh(np.ma.masked_invalid(mapa.values), cmap=cm, vmin=vmin, vmax=vmax, edgecolors="white", linewidth=0.4)
    eje.set_xticks(np.arange(0, len(mapa.columns), 5) + 0.5, mapa.columns[::5])
    if k % 2 == 1:                              # evita que 2025 y 2000 de paneles contiguos se toquen
        eje.set_xticks(np.arange(5, len(mapa.columns), 5) + 0.5, mapa.columns[5::5])
    eje.set_yticks(np.arange(len(mapa.index)) + 0.5, [e_.title() for e_ in mapa.index] if k % 2 == 0 else [])
    eje.invert_yaxis()
    ejes_limpios(eje)
    eje.set_title(titulo)
    cb = fig.colorbar(im, ax=eje, orientation="horizontal", pad=0.1, shrink=0.8, aspect=30, extend="both")
    cb.outline.set_visible(False)
    cb.ax.tick_params(labelsize=8, length=0)
guardar_figura(fig, "figura06_mapas_calor_empresa_anio")

# Figura 7. Correlaciones: Pearson, Spearman e intra-empresa (matriz triangular)
fig, ejes = plt.subplots(1, 3, figsize=(ANCHO, 2.9), gridspec_kw={"wspace": 0.06})
etq_cort = ["ROE", "P/Pat", "DF/Pat", "lnAct", "lnCu", "lnAu", "TC", "Ret"]
for eje, mat, titulo in zip(ejes, [corr_p, corr_s, corr_i], ["a) Pearson", "b) Spearman", "c) Intra-empresa"]):
    mask = np.triu(np.ones_like(mat, dtype=bool), k=1)
    im = eje.imshow(np.ma.masked_where(mask, mat.values), cmap=DIVERGENTE, vmin=-1, vmax=1)
    for i in range(len(mat)):
        for j in range(i):
            val = mat.values[i, j]
            eje.text(j, i, f"{val:.1f}".replace("0.", ".").replace("-.", "−."), ha="center", va="center", fontsize=8,
                     color="white" if abs(val) > 0.6 else TINTA)
    eje.set_xticks(range(len(etq_cort)), etq_cort, rotation=90)
    eje.set_yticks(range(len(etq_cort)), etq_cort if eje is ejes[0] else [])
    ejes_limpios(eje)
    eje.set_title(titulo)
guardar_figura(fig, "figura07_correlaciones")

# Figura 8. Contribuciones de Shapley
anual = sh.groupby("anio")[COMP + ["d_roe"]].mean()
cobre_anual = df.groupby("anio")["precio_cobre"].mean()
a_pico = int(cobre_anual.loc[2005:2013].idxmax())       # episodios fijados por el ciclo del cobre
a_valle = int(cobre_anual.loc[a_pico:2019].idxmin())
a_fin = int(df["anio"].max())
anu = df[df["patrimonio"] > 0].groupby(["empresa", "anio"]).agg(un=("utilidad_neta", "sum"), ing=("ingresos", "sum"),
                                                                 act=("activos", "last"), pat=("patrimonio", "last"), n=("t", "count"))
anu = anu[(anu["n"] == 4) & (anu["ing"] > 0) & (anu["act"] > 0)]
anu["m"], anu["r"], anu["k"] = anu["un"] / anu["ing"], anu["ing"] / anu["act"], anu["act"] / anu["pat"]


def episodio(a_ini, a_f):
    """Shapley entre dos años (componentes anuales) para las empresas presentes en ambos."""
    e0, e1 = anu.xs(a_ini, level="anio"), anu.xs(a_f, level="anio")
    comunes = e0.index.intersection(e1.index)
    e0, e1 = e0.loc[comunes], e1.loc[comunes]
    A0, A1, B0, B1, K0, K1 = e0["m"], e1["m"], e0["r"], e1["r"], e0["k"], e1["k"]
    cm_ = 100 * (A1 - A0) * ((B0 * K0 + B1 * K1) / 3 + (B0 * K1 + B1 * K0) / 6)
    cr_ = 100 * (B1 - B0) * ((A0 * K0 + A1 * K1) / 3 + (A0 * K1 + A1 * K0) / 6)
    ck_ = 100 * (K1 - K0) * ((A0 * B0 + A1 * B1) / 3 + (A0 * B1 + A1 * B0) / 6)
    return {"ini": a_ini, "fin": a_f, "empresas": len(comunes), "roe0": (100 * A0 * B0 * K0).mean(),
            "roe1": (100 * A1 * B1 * K1).mean(), "margen": cm_.mean(), "rotacion": cr_.mean(), "multiplicador": ck_.mean()}


episodios = [episodio(a_pico, a_valle), episodio(a_valle, a_fin)]
CLAVE["episodios"] = [{k: (round(float(v), 2) if isinstance(v, (float, np.floating)) else int(v)) for k, v in e_.items()} for e_ in episodios]
fig = plt.figure(figsize=(ANCHO, 6.6))
gs = fig.add_gridspec(2, 3, height_ratios=[1.05, 1], hspace=0.62, wspace=0.42)
ax = fig.add_subplot(gs[0, :])
colores_c = {"C_margen": AZUL, "C_rotacion": AQUA, "C_multiplicador": NARANJA}
pos_b, neg_b = np.zeros(len(anual)), np.zeros(len(anual))
for k in COMP:
    vals = anual[k].values
    ax.bar(anual.index, np.where(vals > 0, vals, 0), bottom=pos_b, color=colores_c[k], width=0.8, label=NOMBRE_COMP[k], edgecolor="white", lw=0.5)
    ax.bar(anual.index, np.where(vals < 0, vals, 0), bottom=neg_b, color=colores_c[k], width=0.8, edgecolor="white", lw=0.5)
    pos_b += np.where(vals > 0, vals, 0)
    neg_b += np.where(vals < 0, vals, 0)
ax.plot(anual.index, anual["d_roe"], "o", color=TINTA, ms=3.5, label="ΔROE medio")
ax.set_ylim(min(neg_b.min(), anual["d_roe"].min()) * 1.12, max(pos_b.max(), anual["d_roe"].max()) * 1.12)
ax.axhline(0, color=GRIS, lw=0.7)
ax.set_ylabel("p.p.")
ax.set_title("a) Contribución media a la variación trimestral del ROE, por año")
ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=4)
for j, ep in enumerate(episodios):
    ax2 = fig.add_subplot(gs[1, j])
    pasos = [(str(ep["ini"]), ep["roe0"]), ("Margen", ep["margen"]), ("Rotación", ep["rotacion"]),
             ("Multipl.", ep["multiplicador"]), (str(ep["fin"]), ep["roe1"])]
    acum = 0
    for i, (nom, val) in enumerate(pasos):
        if i in (0, len(pasos) - 1):
            ax2.bar(i, val, color=GRIS, width=0.62)
            ax2.text(i, val, f"{val:.1f}", ha="center", va="bottom" if val >= 0 else "top", fontsize=8)
            acum = val
        else:
            ax2.bar(i, val, bottom=acum, color=AZUL if val >= 0 else ROJO, width=0.62)
            ax2.text(i, acum + val, f"{val:+.1f}", ha="center", va="bottom" if val >= 0 else "top", fontsize=8)
            acum += val
    ax2.set_xticks(range(len(pasos)), [p_[0] for p_ in pasos], rotation=45, ha="right")
    ax2.axhline(0, color=GRIS, lw=0.7)
    y0_, y1_ = ax2.get_ylim()
    ax2.set_ylim(y0_ - 0.06 * (y1_ - y0_), y1_ + 0.14 * (y1_ - y0_))
    ax2.set_title(f"{'b' if j == 0 else 'c'}) ROE anual {ep['ini']}–{ep['fin']}")
ax3 = fig.add_subplot(gs[1, 2])
for i, k in enumerate(COMP):
    lo, hi = boot_st[k + "_cov"].quantile([0.025, 0.975])
    ax3.barh(i, 100 * cov_sh[k], color=colores_c[k], height=0.55)
    ax3.errorbar(100 * cov_sh[k], i, xerr=[[100 * (cov_sh[k] - lo)], [100 * (hi - cov_sh[k])]], color=TINTA, capsize=2.5, lw=0.9)
    ax3.text(100 * hi + 3, i, f"{100 * cov_sh[k]:.0f}", va="center", fontsize=8)
ax3.set_yticks(range(3), ["Margen", "Rotación", "Multipl."])
ax3.invert_yaxis()
ax3.axvline(0, color=GRIS, lw=0.7)
ax3.grid(axis="x", color=GRIS_CLARO)
ax3.grid(axis="y", visible=False)
ax3.set_xlim(right=max(100 * boot_st[[k + "_cov" for k in COMP]].quantile(0.975)) + 30)
ax3.set_xlabel("% de Var(ΔROE)")
ax3.set_title("d) Participación, IC 95 %")
guardar_figura(fig, "figura08_contribuciones_shapley")

# Figura 9. Regresiones parciales (Frisch-Waugh-Lovell) dentro de cada empresa
fig, ejes = plt.subplots(1, 2, figsize=(ANCHO, 3.0), gridspec_kw={"wspace": 0.28})
for eje, v, color in [(ejes[0], "apalancamiento_w", AQUA), (ejes[1], "ln_cobre", NARANJA)]:
    otros = [x for x in X1 if x != v]
    ry = sm.OLS(dp_in["roe_w"], dp_in[otros]).fit().resid
    rx = sm.OLS(dp_in[v], dp_in[otros]).fit().resid
    eje.scatter(rx, ry, s=5, color=color, alpha=0.35, edgecolor="none")
    xs = np.linspace(rx.min(), rx.max(), 50)
    eje.plot(xs, res_ef_dk.params[v] * xs, color=TINTA, lw=1.4)
    eje.text(0.97, 0.95, f"pendiente = {res_ef_dk.params[v]:.2f}\np {'' if res_ef_dk.pvalues[v] < 0.001 else '= '}{fmt_p(res_ef_dk.pvalues[v])}",
             transform=eje.transAxes, ha="right", va="top", fontsize=8, bbox=dict(boxstyle="round,pad=0.3", fc="white", ec=GRIS_CLARO))
    eje.axhline(0, color=GRIS, lw=0.6)
    eje.axvline(0, color=GRIS, lw=0.6)
    eje.grid(axis="x", color=GRIS_CLARO)
    eje.set_xlabel(f"{ETIQUETAS[v]} (residuo)")
    eje.set_title(f"{'a' if v == 'apalancamiento_w' else 'b'}) {ETIQUETAS[v]}")
ejes[0].set_ylabel("ROE (residuo, p.p.)")
guardar_figura(fig, "figura09_regresiones_parciales")

# Figura 10. Gráfico de bosque
fig, ejes = plt.subplots(1, 2, figsize=(ANCHO - 0.42, 4.9), sharey=True, gridspec_kw={"wspace": 0.08})
modelos = [("MCO agrupado (cluster)", res_pool), ("Efectos aleatorios (cluster)", res_ea), ("EF (cluster)", res_ef),
           ("EF, Driscoll-Kraay (base)", res_ef_dk), ("EF Modelo 2 (oro)", res_ef2_dk)] + \
          [(k, v) for k, v in robustez.items() if k not in ("Base (Modelo 1)", "Modelo 2 (oro en vez de tipo de cambio)")]
for eje, var_list, titulo in [(ejes[0], ["apalancamiento_w", "apalancamiento_w_l1"], "a) Pasivo / patrimonio (H1)"),
                              (ejes[1], ["ln_cobre"], "b) ln(precio del cobre) (H2)")]:
    for k, (nombre, r) in enumerate(modelos):
        v = [x for x in var_list if x in r.params.index][0]
        b, se = r.params[v], r.std_errors[v]
        col = (AZUL if b > 0 else ROJO) if abs(b / se) > 1.96 else GRIS
        marca = "D" if nombre == "ROA como dependiente" else "o"     # otra variable dependiente
        eje.plot([b - 1.96 * se, b + 1.96 * se], [k, k], color=col, lw=1.8, alpha=0.55)
        eje.plot(b, k, marca, color=col, ms=4.5, mec="white", mew=0.8)
    if eje is ejes[0]:
        for j, (nombre, v_) in enumerate(iv_res.items()):
            r = v_["res"]
            b, se = r.params["apalancamiento_w"], r.std_errors["apalancamiento_w"]
            kk = len(modelos) + j
            eje.plot([b - 1.96 * se, b + 1.96 * se], [kk, kk], color=GRIS, lw=1.8, alpha=0.55, ls=":")
            eje.plot(b, kk, "o", color="white", ms=4.5, mec=GRIS, mew=1.0)
    eje.axvline(0, color=TINTA, lw=0.7, ls=(0, (3, 3)))
    eje.set_title(titulo)
    eje.set_xlabel("Coeficiente e IC 95 %")
    eje.grid(axis="x", color=GRIS_CLARO)
    eje.grid(axis="y", visible=False)
nombres_y = [("ROA como dependiente (VD = ROA)" if m_[0] == "ROA como dependiente" else m_[0]) for m_ in modelos] + [f"{k.split(':')[0]} (Sargan rechaza)" if v_["sargan_p"] < ALFA else k for k, v_ in iv_res.items()]
ejes[0].set_yticks(range(len(nombres_y)), nombres_y)
ejes[0].invert_yaxis()
ejes[0].legend(handles=[Line2D([], [], marker="o", ls="", color=AZUL, label="Positivo, p < .05"),
                        Line2D([], [], marker="o", ls="", color=ROJO, label="Negativo, p < .05"),
                        Line2D([], [], marker="o", ls="", color=GRIS, label="No significativo"),
                        Line2D([], [], marker="o", ls="", mfc="white", mec=GRIS, label="Variables instrumentales"),
                        Line2D([], [], marker="D", ls="", color=GRIS, label="Variable dependiente: ROA")],
               loc="upper center", bbox_to_anchor=(0.55, -0.11), ncol=3)
guardar_figura(fig, "figura10_bosque_coeficientes")

# Figura 11. Diagnóstico de los residuos
ajustados = (base["roe_w"] - ef_sin_robustos.resids)
res_e = ef_sin_robustos.resids
fig, ejes = plt.subplots(2, 2, figsize=(ANCHO, 4.9), gridspec_kw={"hspace": 0.55, "wspace": 0.3})
ejes[0, 0].hist(res_e, bins=50, color=AZUL, alpha=0.85, density=True)
xs = np.linspace(res_e.min(), res_e.max(), 200)
ejes[0, 0].plot(xs, stats.norm.pdf(xs, res_e.mean(), res_e.std()), color=NARANJA, lw=1.4, label="Normal")
ejes[0, 0].legend()
ejes[0, 0].set_title("a) Histograma")
ejes[0, 0].set_xlabel("Residuo (p.p.)")
(osm, osr), (pend_, int_, _) = stats.probplot(res_e, dist="norm")
ejes[0, 1].scatter(osm, osr, s=4, color=AZUL, alpha=0.5)
ejes[0, 1].plot(osm, pend_ * osm + int_, color=NARANJA, lw=1.4)
ejes[0, 1].set_title("b) Q-Q normal")
ejes[0, 1].set_xlabel("Cuantiles teóricos")
ejes[0, 1].set_ylabel("Cuantiles observados")
ejes[1, 0].scatter(ajustados, res_e, s=4, color=AZUL, alpha=0.35)
ejes[1, 0].axhline(0, color=TINTA, lw=0.7)
ejes[1, 0].set_title("c) Residuos y valores ajustados")
ejes[1, 0].set_xlabel("ROE ajustado (%)")
ejes[1, 0].set_ylabel("Residuo (p.p.)")
acfs = [acf(g.values, nlags=8, fft=False)[1:] for _, g in res_e.groupby(level=0) if len(g) > 20]
acf_m = np.mean(acfs, axis=0)
ejes[1, 1].bar(range(1, 9), acf_m, color=AZUL, width=0.6)
banda_ = 1.96 / np.sqrt(len(res_e) / len(acfs))
ejes[1, 1].axhspan(-banda_, banda_, color=GRIS_CLARO, zorder=0)
ejes[1, 1].axhline(0, color=TINTA, lw=0.7)
ejes[1, 1].set_title("d) Autocorrelación media por empresa")
ejes[1, 1].set_xlabel("Rezago (trimestres)")
guardar_figura(fig, "figura11_diagnostico_residuos")
CLAVE["acf1_media"] = round(float(acf_m[0]), 3)

# Figura 12. Cobre y rentabilidad con desfases
t11a = t11[t11["Dependiente"] == "ROA"]
fig, ejes = plt.subplots(1, 3, figsize=(ANCHO, 2.9), gridspec_kw={"wspace": 0.45, "width_ratios": [1, 1, 1.15]})
ejes[0].bar(t11roe["Desfase (trimestres)"] - 0.2, t11roe["Correlación intra-empresa"], width=0.4, color=AZUL, label="ROE")
ejes[0].bar(t11a["Desfase (trimestres)"] + 0.2, t11a["Correlación intra-empresa"], width=0.4, color=AQUA, label="ROA")
ejes[0].axhline(0, color=TINTA, lw=0.7)
ejes[0].set_xlabel("Desfase k (trimestres)")
ejes[0].set_title("a) Correlación")
ejes[0].set_ylabel("Correlación intra-empresa")
ejes[0].legend(loc="lower left")
ejes[1].errorbar(t11roe["Desfase (trimestres)"], t11roe["Coeficiente EF-DK"], yerr=1.96 * t11roe["EE"], fmt="o", color=AZUL, capsize=2, ms=3.5, lw=0.9)
ejes[1].axhline(0, color=TINTA, lw=0.7)
ejes[1].set_xlabel("Desfase k (trimestres)")
ejes[1].set_title("b) Coeficiente, IC 95 %")
ejes[1].set_ylabel("Efecto sobre el ROE (p.p.)")
nombres_dl = ["ln_cobre"] + [f"ln_cobre_l{k}" for k in range(1, 5)]
bdl, sdl = res_dl.params[nombres_dl], res_dl.std_errors[nombres_dl]
ejes[2].bar(range(5), bdl, color=[(AZUL if b > 0 else ROJO) if abs(b / s) > 1.96 else GRIS for b, s in zip(bdl, sdl)], width=0.6)
ejes[2].errorbar(range(5), bdl, yerr=1.96 * sdl, fmt="none", color=TINTA, capsize=2, lw=0.9)
ejes[2].bar(6, lp_b, color=NARANJA, width=0.6)
ejes[2].errorbar(6, lp_b, yerr=1.96 * lp_se, fmt="none", color=TINTA, capsize=2, lw=0.9)
ejes[2].set_xticks(list(range(5)) + [6], ["t", "t−1", "t−2", "t−3", "t−4", "Suma"])
ejes[2].axhline(0, color=TINTA, lw=0.7)
ejes[2].set_title("c) Rezagos distribuidos")
ejes[2].set_ylabel("Efecto sobre el ROE (p.p.)")
ejes[2].tick_params(axis="x", labelsize=8)
guardar_figura(fig, "figura12_cobre_rezagos")

# Figura 13. Matriz rentabilidad–apalancamiento por empresa
mat_ = df.groupby("empresa").agg(apal=("apalancamiento", "median"), roe=("roe", "median"), act=("activos_musd", "mean"))
mat_["metal"] = mat_.index.map(METAL)
fig, ax = plt.subplots(figsize=(ANCHO, 4.4))
for g_ in GRUPOS:
    s_ = mat_[mat_["metal"] == g_]
    ax.scatter(s_["apal"], s_["roe"], s=25 + 180 * np.sqrt(s_["act"] / mat_["act"].max()), color=COLOR_METAL[g_],
               marker=MARCA_METAL[g_], alpha=0.85, edgecolor="white", linewidth=1.0, label=g_)
# Etiquetas: desplazamiento directo para empresas aisladas; columna con línea guía para el grupo central denso
DESPL = {"MINSUR": (-8, 0, "right"), "BUENAVENTURA": (-8, -2, "right"), "SOUTHERN PERU": (-9, 2, "right"),
         "CERRO VERDE": (0, -15, "center"), "YANACOCHA": (-8, 0, "right"), "GOLD FIELDS LA CIMA": (6, -9, "left"),
         "VOLCAN": (8, -4, "left"), "CONDESTABLE": (-6, -11, "right")}
COLUMNA = {"PODEROSA": 10.4, "CORONA": 9.1, "NEXA PERU": 7.8, "SANTA LUISA": 6.5, "RAURA": 5.2,
           "NEXA ATACOCHA": 3.9, "EL BROCAL": 2.6}
for emp, f in mat_.iterrows():
    if emp in COLUMNA:
        ax.annotate(emp.title(), (f["apal"], f["roe"]), xytext=(1.3, COLUMNA[emp]), textcoords="data", fontsize=8,
                    color=TINTA, ha="left", va="center",
                    arrowprops=dict(arrowstyle="-", color=GRIS, lw=0.5, shrinkA=1, shrinkB=4))
    else:
        dx, dy, ha = DESPL.get(emp, (5, 3, "left"))
        ax.annotate(emp.title(), (f["apal"], f["roe"]), xytext=(dx, dy), textcoords="offset points", fontsize=8, color=TINTA, ha=ha)
ax.set_xlim(-0.2, 2.65)
ax.axvline(mat_["apal"].median(), color=GRIS, lw=0.7, ls=(0, (3, 3)))
ax.axhline(mat_["roe"].median(), color=GRIS, lw=0.7, ls=(0, (3, 3)))
ax.grid(axis="x", color=GRIS_CLARO)
ax.set_xlabel("Pasivo / patrimonio (mediana de la empresa, veces)")
ax.set_ylabel("ROE trimestral (mediana, %)")
ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.13), ncol=4, title="Metal principal (tamaño = activos medios)", title_fontsize=8)
guardar_figura(fig, "figura13_matriz_rentabilidad_apalancamiento")
CLAVE["matriz_corr_emp"] = {"spearman": round(float(stats.spearmanr(mat_["apal"], mat_["roe"])[0]), 3),
                            "p": float(stats.spearmanr(mat_["apal"], mat_["roe"])[1])}

# Figura 14. Robustez: leave-one-out y magnitud estandarizada
fig, ejes = plt.subplots(1, 3, figsize=(ANCHO - 0.6, 4.3), gridspec_kw={"wspace": 0.12, "width_ratios": [1, 1, 1.25]})
t20o = t20.sort_values("Empresa excluida", ascending=False)
for eje, col, pcol, v, titulo in [(ejes[0], "β pasivo/patrimonio", "p (1)", "apalancamiento_w", "a) Pasivo / patrimonio"),
                                  (ejes[1], "β ln(cobre)", "p (2)", "ln_cobre", "b) ln(cobre)")]:
    yy = np.arange(len(t20o))
    eje.scatter(t20o[col], yy, color=[(AZUL if b_ > 0 else ROJO) if p_ < ALFA else GRIS
                                      for b_, p_ in zip(t20o[col], t20o[pcol])], s=16, zorder=3)
    eje.axvline(res_ef_dk.params[v], color=NARANJA, lw=1.1, label="Muestra completa")
    eje.axvline(0, color=TINTA, lw=0.6, ls=(0, (3, 3)))
    eje.set_yticks(yy, t20o["Empresa excluida"] if eje is ejes[0] else [])
    eje.set_title(titulo)
    eje.set_xlabel("Coeficiente sin la empresa")
    eje.grid(axis="x", color=GRIS_CLARO)
    eje.grid(axis="y", visible=False)
fig.legend(handles=[Line2D([], [], color=NARANJA, lw=1.1, label="Muestra completa"),
                    Line2D([], [], marker="o", ls="", color=AZUL, label="Positivo, p < .05"),
                    Line2D([], [], marker="o", ls="", color=ROJO, label="Negativo, p < .05"),
                    Line2D([], [], marker="o", ls="", color=GRIS, label="No significativo")],
           loc="lower center", bbox_to_anchor=(0.5, -0.04), ncol=4)
mg = t22[t22["Variable"] != "Cobre +10 %"]
ax_m = ejes[2]
pos_m = ax_m.get_position()
ax_m.set_position([pos_m.x0 + 0.1, pos_m.y0, pos_m.width - 0.1, pos_m.height])
yy = np.arange(len(mg))
ax_m.barh(yy, mg["Beta estandarizado intra"], color=[(AZUL if b_ > 0 else ROJO) if p_ < ALFA else GRIS
                                                   for b_, p_ in zip(mg["Beta estandarizado intra"], mg["p"])], height=0.5)
for i, (_, r_) in enumerate(mg.iterrows()):
    ax_m.text(r_["Beta estandarizado intra"], i, f" {r_['Beta estandarizado intra']:+.2f} ",
              va="center", ha="left" if r_["Beta estandarizado intra"] >= 0 else "right", fontsize=8)
ax_m.set_yticks(yy, ["P/Pat", "ln(cobre)", "ln(activos)", "TC"])
ax_m.yaxis.tick_right()
ax_m.tick_params(axis="y", length=0, pad=6)
ax_m.invert_yaxis()
ax_m.axvline(0, color=TINTA, lw=0.7)
lim = mg["Beta estandarizado intra"].abs().max() * 2.2
ax_m.set_xlim(-lim, lim)
ax_m.grid(axis="x", color=GRIS_CLARO)
ax_m.grid(axis="y", visible=False)
ax_m.set_xlabel("DE del ROE por 1 DE")
ax_m.set_title("c) Efecto estandarizado")
guardar_figura(fig, "figura14_robustez_magnitud")

# Figura 15. Monte Carlo: solo la validación fuera de muestra (no superada)
fig, ejes = plt.subplots(1, 2, figsize=(ANCHO, 2.7), gridspec_kw={"wspace": 0.3})
tt_bt = np.arange(T_CORTE + 1, T_CORTE + 17)
f_bt = t_a_fecha(tt_bt)
ejes[0].fill_between(f_bt, np.exp(banda[0]), np.exp(banda[1]), color=NARANJA, alpha=0.2, lw=0, label="Banda 90 %")
ejes[0].plot(f_bt, np.exp(np.median(tray_bt, axis=0)), color=NARANJA, lw=1.2, label="Mediana simulada")
ejes[0].plot(f_bt, np.exp(obs_bt), "o-", color=TINTA, ms=2.5, lw=0.9, label="Observado")
ejes[0].set_title(f"a) Cobre: cobertura {100 * cob_cobre:.0f} %")
ejes[0].set_ylabel("US$ por libra")
ejes[0].legend(loc="upper left")
rb = pd.DataFrame(roe_bt_bandas)
f_rb = t_a_fecha(rb["t"])
ejes[1].fill_between(f_rb, rb["lo"], rb["hi"], color=AZUL, alpha=0.2, lw=0, label="Banda 90 %")
ejes[1].plot(f_rb, rb["med"], color=AZUL, lw=1.2, label="Mediana simulada")
ejes[1].plot(f_rb, rb["obs"], "o-", color=TINTA, ms=2.5, lw=0.9, label="Observado")
ejes[1].set_title(f"b) ROE medio: cobertura {100 * cob_roe:.0f} %")
ejes[1].set_ylabel("ROE trimestral (%)")
import matplotlib.dates as mdates
for eje in ejes:
    eje.xaxis.set_major_locator(mdates.YearLocator())
    eje.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
guardar_figura(fig, "figura15_montecarlo")

# ============================================================================
# 13. RESUMEN Y NÚMEROS CLAVE
# ============================================================================
CLAVE["episodios_anios"] = {"pico": a_pico, "valle": a_valle, "fin": a_fin}
CLAVE["semilla"], CLAVE["B"], CLAVE["alfa"], CLAVE["n_sim"] = SEMILLA, B_BOOT, ALFA, N_SIM


def a_json(o):
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        return float(o)
    if isinstance(o, np.bool_):
        return bool(o)
    return str(o)


with open(DIR_SAL / "resultados_clave.json", "w", encoding="utf-8") as f:
    json.dump(CLAVE, f, ensure_ascii=False, indent=1, default=a_json)
with open(DIR_SAL / "resumen_resultados.txt", "w", encoding="utf-8") as f:
    f.write("RESUMEN DE RESULTADOS CLAVE (generado por 04_analisis.py, versión 3)\n\n")
    f.write(f"Muestra: {len(df)} observaciones, {df['empresa'].nunique()} empresas; regresión base: {len(base)}.\n")
    for k in COMP:
        f.write(f"Shapley {NOMBRE_COMP[k]}: {100 * cov_sh[k]:.2f} % de Var(ΔROE) "
                f"[IC95 bloques de empresa {100 * boot_sh[k + '_cov'].quantile(0.025):.2f}; {100 * boot_sh[k + '_cov'].quantile(0.975):.2f}] "
                f"[IC95 bloques de {L_SH} trimestres {100 * boot_st[k + '_cov'].quantile(0.025):.2f}; {100 * boot_st[k + '_cov'].quantile(0.975):.2f}]\n")
    for _, r_ in t24.iterrows():
        f.write(f"{r_['Hipótesis']}: estimación {r_['Estimación']}, p = {r_['p']}, {r_['Decisión']}\n")
    f.write(f"Monte Carlo validado: {mc_valido}\n")
n_tab = len(list(DIR_SAL.glob("tabla*.csv")))
n_fig = len(list(DIR_SAL.glob("figura*.svg")))
log.info(f"{n_tab} tablas (CSV y LaTeX), {n_fig} figuras (SVG y PNG), resultados_clave.json, "
         f"detalle_modelos.txt y resumen_resultados.txt guardados en /salidas")
