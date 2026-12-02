# -*- coding: utf-8 -*-
"""
05_dashboard.py - Dashboard interactivo: apalancamiento y rentabilidad (DuPont)
de las mineras peruanas, 2000T1-2025T4.

Lee la base final y los resultados del análisis y escribe un único archivo HTML
autocontenido (datos y gráficos dentro; se abre con doble clic, sin internet):

    entrada: datos_procesados/datos_procesados_2024200493L.csv
             salidas/tabla04_caracterizacion_empresas.csv
             salidas/resultados_clave.json
    salida:  salidas/dashboard_apalancamiento.html

Uso (desde la carpeta del proyecto):  python codigo/05_dashboard.py
Solo necesita pandas (ya está en requirements.txt).
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parent.parent
RUTA_DATOS = BASE / "datos_procesados" / "datos_procesados_2024200493L.csv"
RUTA_EMPRESAS = BASE / "salidas" / "tabla04_caracterizacion_empresas.csv"
RUTA_RESULTADOS = BASE / "salidas" / "resultados_clave.json"
REPO = "https://github.com/NilsGeorgiaChavezVilchez/Apalancamiento-y-rentabilidad-de-las-mineras-peruanas"
RUTA_SALIDA = BASE / "salidas" / "dashboard_apalancamiento.html"


# Unidad minera principal de cada empresa y su ubicación aproximada (lat, lon),
# solo para ubicarlas en el mapa del dashboard.
UBICACION = {
    "CERRO VERDE": ("Cerro Verde, Arequipa", -16.53, -71.59),
    "SOUTHERN PERU": ("Toquepala y Cuajone, Tacna y Moquegua", -17.25, -70.61),
    "BUENAVENTURA": ("Uchucchacua y Orcopampa (sede en Lima)", -10.60, -76.85),
    "YANACOCHA": ("Yanacocha, Cajamarca", -6.98, -78.50),
    "VOLCAN": ("Cerro de Pasco y Yauli, Pasco y Junín", -10.68, -76.26),
    "MINSUR": ("San Rafael, Puno", -14.23, -70.32),
    "SHOUGANG HIERRO": ("Marcona, Ica", -15.20, -75.10),
    "NEXA PERU": ("Cerro Lindo, Ica", -13.03, -75.93),
    "GOLD FIELDS LA CIMA": ("Cerro Corona, Cajamarca", -6.76, -78.60),
    "EL BROCAL": ("Colquijirca, Pasco", -10.76, -76.24),
    "PODEROSA": ("Pataz, La Libertad", -7.78, -77.60),
    "NEXA ATACOCHA": ("Atacocha, Pasco", -10.58, -76.18),
    "CORONA": ("Yauricocha, Lima", -12.32, -75.72),
    "SAN IGNACIO DE MOROCOCHA": ("San Vicente, Junín", -11.22, -75.40),
    "SANTA LUISA": ("Huanzalá, Huánuco", -9.85, -77.00),
    "RAURA": ("Raura, Huánuco y Lima", -10.43, -76.75),
    "CONDESTABLE": ("Condestable, Lima", -12.68, -76.60),
}


def redondear(x, nd=4):
    return None if x is None or pd.isna(x) or np.isinf(x) else round(float(x), nd)


def preparar_datos():
    df = pd.read_csv(RUTA_DATOS, sep=";")
    emp = pd.read_csv(RUTA_EMPRESAS)
    emp["clave"] = emp["Empresa"].str.upper()
    meta = emp.set_index("clave")

    df["patrimonio_activos"] = np.where(df["activos"] > 0, df["patrimonio"] / df["activos"], np.nan)
    df["pasivos_activos"] = np.where(df["activos"] > 0, df["pasivos"] / df["activos"], np.nan)

    empresas = sorted(df["empresa"].unique(), key=lambda e: -meta.loc[e, "Activos promedio (millones US$)"])
    idx = {e: i for i, e in enumerate(empresas)}
    info = [{
        "nombre": meta.loc[e, "Empresa"],
        "metal": meta.loc[e, "Metal principal"],
        "grupo": meta.loc[e, "Grupo"],
        "situacion": meta.loc[e, "Situación en la SMV"],
        "periodo": meta.loc[e, "Periodo"],
        "unidad": UBICACION[e][0], "lat": UBICACION[e][1], "lon": UBICACION[e][2],
    } for e in empresas]

    # Una fila por empresa-trimestre:
    # [empresa, año, trim, roe, margen, rotación, multiplicador, pasivo/patrimonio,
    #  deuda fin./activos, pasivo sin costo/activos, pasivos/activos, activos US$ mill.]
    cols = ["roe", "margen_neto", "rotacion", "multiplicador", "apalancamiento",
            "deuda_fin_activos", "pasivo_sin_costo_activos", "pasivos_activos", "activos_musd"]
    filas = []
    for r in df.itertuples(index=False):
        filas.append([idx[r.empresa], int(r.anio), int(r.trimestre)] +
                     [redondear(getattr(r, c)) for c in cols])

    macro = (df.groupby("anio")[["precio_cobre", "precio_oro"]].mean().round(4)
             .reset_index().values.tolist())
    return df, info, filas, macro


def preparar_resultados():
    r = json.loads(RUTA_RESULTADOS.read_text(encoding="utf-8"))
    sh = r["shapley"]
    return {
        "n_total": r["n_total"], "n_base": r["n_base"],
        "shapley": [{"c": k, "v": v["cov"], "lo": v["ic_inf"], "hi": v["ic_sup"]} for k, v in sh.items()],
        "H1": r["H1"], "H2": r["H2"], "H4": r["H4"],
        "H3": {"dif_rot": r["H3"]["rotacion"]["dif"], "dif_mult": r["H3"]["multiplicador"]["dif"],
               "p": r["H3"]["rotacion"]["p"], "decision": r["H3"]["decision"]},
        "base": r["base"], "deuda_fin": r["deuda_fin"], "estructura": r["estructura"], "corr": r["corr"],
        "h4_canales": r["h4_canales"],
    }


PLANTILLA = r"""<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="claude:viewport-fit-sides" content="cover">
<title>Apalancamiento minero DuPont</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Allura&family=DM+Sans:opsz,wght@9..40,400;9..40,500;9..40,700&display=swap" rel="stylesheet">
<style>
/* VOICE trabajo: sitio de investigación sobrio, como el ejemplo que dio la usuaria
   IDEA "Research works": portada con tarjetas y una página por tema, con tarjeta de detalle
   PICTURE el mapa del Perú con las 17 mineras en la página del mapa; un gráfico grande por página
   COLOUR fondo marfil #f8f7f3, tarjetas blancas, tinta casi negra, marrón cobre #8a5a2b, pátina #3d7a72
   TYPE Georgia para títulos + DM Sans para texto; firma en Allura
   LAYOUT barra superior fija; portada en rejilla de 3 tarjetas; páginas de una columna de 1080px */
:root{color-scheme:light dark;
--bg:light-dark(#f8f7f3,#151412);--card:light-dark(#ffffff,#1f1d1a);--ink:light-dark(#22201d,#efebe4);
--mut:light-dark(#6d6860,#a7a097);--rule:light-dark(#e7e3da,#36322c);--cu:light-dark(#8a5a2b,#d29a62);
--cu2:light-dark(#dcc3a6,#6e5236);--pat:light-dark(#3d7a72,#6fb7ad);--stone:light-dark(#b3ada3,#5f5a53);
--sea:light-dark(#e9eef0,#1a2226);--land:light-dark(#f3efe6,#2a2722);--neg:light-dark(#a8352f,#e07a70);--btn:light-dark(#2f2c28,#e9e4dc);--btnink:light-dark(#fff,#1a1815)}
:root[data-theme=light]{color-scheme:light}
:root[data-theme=dark]{color-scheme:dark}
*{box-sizing:border-box;min-width:0}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.6 "DM Sans",system-ui,-apple-system,"Segoe UI",Arial,sans-serif;overflow-x:clip}
body::before{content:"";position:fixed;top:0;left:0;right:0;height:env(safe-area-inset-top,0px);background:var(--bg);z-index:30}
.serif,h1,h2,h3{font-family:Georgia,"Times New Roman",serif;font-weight:400;letter-spacing:-.01em}
.gut{padding-left:max(4vw,16px,env(safe-area-inset-left,0px));padding-right:max(4vw,16px,env(safe-area-inset-right,0px))}
nav{position:sticky;top:env(safe-area-inset-top,0px);z-index:20;background:color-mix(in srgb,var(--bg) 92%,transparent);backdrop-filter:blur(6px);border-bottom:1px solid var(--rule)}
nav .in{max-width:1180px;margin:0 auto;height:56px;display:grid;grid-template-columns:1fr auto 1fr;align-items:center}
.logo{font-family:Allura,"Segoe Script","Brush Script MT",cursive;font-size:28px;color:var(--mut);text-decoration:none;white-space:nowrap}
.ntitle{font-family:Georgia,serif;font-size:19px;white-space:nowrap}
.nlinks{justify-self:end;display:flex;gap:0;font-size:13px}
.nlinks a{color:var(--ink);text-decoration:none;padding:6px 14px}
.nlinks a+a{border-left:1px solid var(--rule)}
.nlinks a:hover,.nlinks a.on{color:var(--cu)}
main{max-width:1180px;margin:0 auto;padding-block:28px 56px}
.page{display:none}
.page.on{display:block}
.crumb{display:inline-flex;gap:8px;align-items:center;color:var(--mut);font-size:13px;text-decoration:none;font-weight:500}
.crumb:hover{color:var(--cu)}
h1{font-size:clamp(28px,3.4vw,40px);line-height:1.15;margin:14px 0 22px;max-width:24ch}
.hero-title{text-align:center;font-size:clamp(38px,5.4vw,60px);margin:26px auto 8px;max-width:none}
.lead{text-align:center;color:var(--mut);max-width:62ch;margin:0 auto 34px;font-size:16px}
.cards{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px}
.tile{background:var(--card);border:1px solid var(--rule);border-radius:4px;padding:8px;text-decoration:none;color:var(--ink);display:flex;flex-direction:column;transition:transform .2s,box-shadow .2s}
.tile:hover{transform:translateY(-3px);box-shadow:0 10px 24px -14px rgba(0,0,0,.25)}
.tile svg{display:block;width:100%;aspect-ratio:1.18;border-radius:2px}
.tile .tt{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:14px;align-items:center;padding:18px 12px 18px}
.tile .tt span{font-family:Georgia,serif;font-size:17px;line-height:1.35}
.tile .tt small{display:block;font-family:"DM Sans",sans-serif;color:var(--mut);font-size:13px;margin-top:4px}
.arrow{font-size:18px;color:var(--ink)}
.box{background:var(--card);border:1px solid var(--rule);border-radius:6px;box-shadow:0 1px 2px rgba(0,0,0,.03)}
.pad{padding:22px 22px}
.filt{display:flex;flex-wrap:wrap;gap:12px;align-items:end;margin:0 0 16px}
.filt label{display:flex;flex-direction:column;font-size:12px;color:var(--mut);gap:3px;font-weight:500}
select{font:inherit;font-size:16px;color:var(--ink);background:var(--card);border:1px solid var(--rule);border-radius:6px;padding:7px 10px;min-height:42px}
select:focus-visible,button:focus-visible,a:focus-visible{outline:2px solid var(--cu);outline-offset:2px}
.seg{display:inline-flex;background:var(--card);border:1px solid var(--rule);border-radius:6px;padding:3px;gap:2px}
.seg button{font:inherit;font-size:13px;font-weight:500;border:0;background:transparent;color:var(--ink);padding:6px 12px;border-radius:4px;cursor:pointer;min-height:34px}
.seg button.on{background:var(--btn);color:var(--btnink)}
.mapwrap{position:relative;height:clamp(420px,62vh,640px);overflow:hidden;border-radius:6px 6px 0 0;background:var(--sea)}
.mapwrap>svg{position:absolute;inset:0;width:100%;height:100%}
.mapwrap .seg{position:absolute;top:14px;left:14px;z-index:2}
.maplegend{position:absolute;right:14px;bottom:14px;z-index:2;background:color-mix(in srgb,var(--card) 92%,transparent);border:1px solid var(--rule);border-radius:6px;padding:8px 10px;font-size:12px;color:var(--mut)}
.det{border-top:1px solid var(--rule)}
.head{display:grid;grid-template-columns:96px minmax(0,1fr);gap:18px;align-items:center;padding-bottom:18px;border-bottom:1px solid var(--rule)}
.badge{width:96px;height:76px;border-radius:4px}
.kick{font-size:12px;color:var(--mut);font-weight:700}
.head h2{font-size:28px;margin:2px 0}
.head p{margin:0;color:var(--mut);font-size:13px}
.pair{display:grid;grid-template-columns:1fr 1fr;border-bottom:1px solid var(--rule)}
.pair>div{padding:16px 0}
.pair .l{font-size:12px;color:var(--mut)}
.pair .v{font-family:Georgia,serif;font-size:26px;font-variant-numeric:tabular-nums}
.expl{color:var(--mut);font-size:14px;margin:16px 0 18px;max-width:none}
.chart{border:1px solid var(--rule);border-radius:6px;padding:16px 16px 10px;margin-top:16px;background:var(--card)}
.ch{display:flex;justify-content:space-between;gap:10px;align-items:flex-start;flex-wrap:wrap}
.ch h3{font-size:18px;margin:0}
.ch small{display:block;color:var(--mut);font-size:12px;font-family:"DM Sans",sans-serif}
.dl{font:inherit;font-size:12px;font-weight:700;color:var(--ink);background:var(--card);border:1px solid var(--rule);border-radius:6px;padding:6px 10px;cursor:pointer;min-height:34px;white-space:nowrap}
.dl:hover{border-color:var(--cu);color:var(--cu)}
.fig{position:relative;min-height:320px;margin-top:6px}
.fig.sm{min-height:180px}
.fig.strip{min-height:110px}
.fig>svg{position:absolute;inset:0;width:100%;height:100%;overflow:visible}
svg text{font:12px "DM Sans",system-ui,sans-serif;fill:var(--mut);paint-order:stroke;stroke:var(--card);stroke-width:4px}
svg .lab{fill:var(--ink);font-weight:700}
.mrows{margin-top:12px}
.mrow{display:flex;justify-content:space-between;gap:12px;padding:10px 2px;border-bottom:1px solid var(--rule);font-size:13px;color:var(--mut)}
.mrow b{color:var(--ink);font-variant-numeric:tabular-nums;white-space:nowrap}
.foot{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;padding:34px 0 18px;border-bottom:1px solid var(--rule)}
.btn{display:inline-flex;gap:12px;align-items:center;background:var(--btn);color:var(--btnink);text-decoration:none;font-weight:700;font-size:13px;padding:13px 18px;border-radius:4px}
.ext{color:var(--mut);font-size:13px;text-decoration:none}
.ext:hover{color:var(--cu)}
.legend{display:flex;flex-wrap:wrap;gap:14px;font-size:12px;color:var(--mut);margin:8px 0 0}
.legend i{display:inline-block;width:16px;height:3px;vertical-align:middle;margin-right:6px;border-radius:2px}
.legend b{display:inline-block;width:10px;height:10px;border-radius:50%;vertical-align:middle;margin-right:6px}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));border-bottom:1px solid var(--rule)}
.kpi{padding:14px 12px 14px 0}
.kpi .l{font-size:12px;color:var(--mut)}
.kpi .v{font-family:Georgia,serif;font-size:26px;white-space:nowrap;font-variant-numeric:tabular-nums}
.kpi .c{font-size:12px;color:var(--mut);white-space:nowrap}
.g2{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}
.rows{margin-top:12px}
.row{display:grid;grid-template-columns:150px minmax(0,1fr) 54px;gap:10px;align-items:center;padding:5px 0;font-size:13px;cursor:pointer}
.row:hover .nm,.row.sel .nm{color:var(--cu)}
.row.sel .nm{font-weight:700}
.bar{display:flex;height:16px;border-radius:2px;overflow:hidden;background:var(--rule)}
.bar span{display:block;height:100%}
.num{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.shap{display:grid;grid-template-columns:110px minmax(0,1fr) 60px;gap:10px;align-items:center;margin:12px 0;font-size:14px}
.track{position:relative;height:22px}
.track .b{position:absolute;top:3px;bottom:3px;border-radius:0 2px 2px 0}
.track .ci{position:absolute;top:10px;height:2px;background:var(--ink)}
.track .ci::before,.track .ci::after{content:"";position:absolute;top:-4px;width:1px;height:10px;background:var(--ink)}
.track .ci::before{left:0}.track .ci::after{right:0}
.scroll{overflow-x:auto}
table{border-collapse:collapse;width:100%;font-size:13px}
th,td{padding:9px 8px;border-bottom:1px solid var(--rule);text-align:right;font-variant-numeric:tabular-nums}
th{font-weight:700;cursor:pointer;white-space:nowrap;user-select:none;color:var(--mut)}
th:first-child,td:first-child{text-align:left}
tbody tr{cursor:pointer}
tbody tr:hover td{background:color-mix(in srgb,var(--cu) 6%,transparent)}
tr.sel td{background:color-mix(in srgb,var(--cu) 12%,transparent)}
.hip td{text-align:left;vertical-align:top}
.hip td:first-child{width:36%}
.tag{display:inline-block;padding:2px 9px;border-radius:10px;font-size:11px;font-weight:700;white-space:nowrap}
.tag.si{background:color-mix(in srgb,var(--pat) 16%,transparent);color:var(--pat)}
.tag.no{background:color-mix(in srgb,var(--stone) 26%,transparent);color:var(--mut)}
.about{display:grid;grid-template-columns:minmax(0,1.6fr) minmax(0,1fr);gap:28px}
.about p{margin:0 0 14px}
dl{margin:0;font-size:13px}
dt{color:var(--mut);font-size:12px;margin-top:12px}
dd{margin:2px 0 0}
footer{max-width:1180px;margin:0 auto;padding-block:0 32px;font-size:12px;color:var(--mut)}
@media(max-width:900px){.cards{grid-template-columns:repeat(2,minmax(0,1fr))}.g2,.about{grid-template-columns:minmax(0,1fr)}}
@media(max-width:600px){.cards{grid-template-columns:minmax(0,1fr)}.ntitle{display:none}nav .in{grid-template-columns:auto 1fr}.nlinks a{padding:6px 10px}.head{grid-template-columns:64px minmax(0,1fr)}.badge{width:64px;height:54px}.head h2{font-size:23px}.pad{padding:16px}.row{grid-template-columns:96px minmax(0,1fr) 46px}th,td{padding:7px 4px}.hide-m{display:none}.mapwrap{height:540px}.maplegend{top:60px;bottom:auto;left:14px;right:auto}}
@media(prefers-reduced-motion:reduce){.tile{transition:none}}
</style>
</head>
<body>
<nav class="gut"><div class="in">
  <a class="logo" href="#inicio">Nils G. Chavez</a>
  <div class="ntitle">Apalancamiento minero</div>
  <div class="nlinks"><a href="#inicio" data-nav="inicio">Inicio</a><a href="#acerca" data-nav="acerca">Acerca de</a></div>
</div></nav>

<main class="gut">

<!-- ================= PORTADA ================= -->
<section class="page" id="p-inicio">
  <h1 class="hero-title">Apalancamiento y rentabilidad</h1>
  <p class="lead">Las mineras peruanas a través de la identidad DuPont, 2000–2025. Panel de 17 empresas y 1489 trimestres con estados financieros de la SMV y precios del BCRP.</p>
  <div class="cards" id="cards"></div>
</section>

<!-- ================= MAPA ================= -->
<section class="page" id="p-mapa">
  <a class="crumb" href="#inicio">‹ &nbsp;Inicio</a>
  <h1>Dónde operan las 17 mineras y cuánto rinde su patrimonio</h1>
  <div class="filt" data-filt></div>
  <div class="box">
    <div class="mapwrap" id="mapa">
      <div class="seg" id="segMapa"><button data-m="roe" class="on">ROE</button><button data-m="grupo">Metal</button><button data-m="apa">Deuda</button></div>
      <div class="maplegend" id="mapLeg"></div>
    </div>
    <div class="det pad">
      <div class="head"><svg class="badge" id="badge" viewBox="0 0 96 76"></svg><div><div class="kick" id="dKick"></div><h2 id="dName"></h2><p id="dUnit"></p></div></div>
      <div class="pair"><div><div class="l">ROE mediano (trimestral)</div><div class="v" id="dRoe"></div></div><div><div class="l">Pasivo / patrimonio mediano</div><div class="v" id="dApa"></div></div></div>
      <p class="expl" id="dExpl"></p>
      <div class="chart">
        <div class="ch"><div><h3>Rentabilidad del patrimonio</h3><small>ROE trimestral, mediana de cada año (%)</small></div><button class="dl" data-csv="empresa">↓ CSV</button></div>
        <div class="legend" id="dLeg"></div>
        <div class="fig" id="dFig"></div>
      </div>
      <div class="mrows" id="dRows"></div>
    </div>
  </div>
  <div class="foot"><a class="btn" href="#evolucion">Ver evolución del panel &nbsp;→</a><a class="ext" href="__REPO__" target="_blank" rel="noopener">Repositorio ↗</a></div>
</section>

<!-- ================= EVOLUCIÓN ================= -->
<section class="page" id="p-evolucion">
  <a class="crumb" href="#inicio">‹ &nbsp;Inicio</a>
  <h1>El ROE sube y baja con el cobre</h1>
  <div class="filt" data-filt></div>
  <div class="box pad">
    <div class="kpis" id="kpis"></div>
    <p class="expl" id="kpiNote"></p>
    <div class="chart">
      <div class="ch"><div><h3 id="tEvo">ROE trimestral del panel</h3><small>Mediana de cada año (%)</small></div><button class="dl" data-csv="evolucion">↓ CSV</button></div>
      <div class="legend" id="legEvo"></div>
      <div class="fig" id="figRoe"></div>
    </div>
    <div class="chart">
      <div class="ch"><div><h3>Precio del cobre</h3><small>LME, US$ por libra, promedio anual (BCRP)</small></div></div>
      <div class="fig strip" id="figCu"></div>
    </div>
    <div class="mrows">
      <div class="mrow">Correlación ROE–cobre (Pearson / Spearman)<b>__CORR_CU__</b></div>
      <div class="mrow">Efecto de ln(cobre) sobre el ROE, efectos fijos (H2)<b>__B_CU__</b></div>
      <div class="mrow">Efecto de ln(activos) sobre el ROE<b>__B_ACT__</b></div>
    </div>
  </div>
  <div class="foot"><a class="btn" href="#dupont">Ver factores DuPont &nbsp;→</a><a class="ext" href="__REPO__" target="_blank" rel="noopener">Repositorio ↗</a></div>
</section>

<!-- ================= DUPONT ================= -->
<section class="page" id="p-dupont">
  <a class="crumb" href="#inicio">‹ &nbsp;Inicio</a>
  <h1>Margen, rotación y multiplicador: los tres factores del ROE</h1>
  <div class="filt" data-filt></div>
  <div class="box pad">
    <p class="expl" style="margin-top:0">ROE = margen neto × rotación de activos × multiplicador de capital, y el multiplicador = 1 + pasivo/patrimonio. La línea gris es el panel completo como referencia cuando eliges una empresa.</p>
    <div class="legend" id="legDu"></div>
    <div class="g2">
      <div class="chart"><div class="ch"><div><h3>Margen neto</h3><small>Utilidad neta / ventas, %</small></div></div><div class="fig sm" id="fMar"></div></div>
      <div class="chart"><div class="ch"><div><h3>Rotación de activos</h3><small>Ventas / activos, veces por trimestre</small></div></div><div class="fig sm" id="fRot"></div></div>
      <div class="chart"><div class="ch"><div><h3>Multiplicador de capital</h3><small>Activos / patrimonio, veces</small></div></div><div class="fig sm" id="fMul"></div></div>
      <div class="chart"><div class="ch"><div><h3>Pasivo / patrimonio</h3><small>Veces</small></div></div><div class="fig sm" id="fApa"></div></div>
    </div>
    <div class="chart">
      <div class="ch"><div><h3>El margen explica casi toda la variación del ROE</h3><small>Contribución de Shapley a Var(ΔROE), IC 95 % bootstrap por bloques de empresa (tabla09)</small></div></div>
      <div id="shap"></div>
    </div>
  </div>
  <div class="foot"><a class="btn" href="#estructura">Ver estructura financiera &nbsp;→</a><a class="ext" href="__REPO__" target="_blank" rel="noopener">Repositorio ↗</a></div>
</section>

<!-- ================= ESTRUCTURA ================= -->
<section class="page" id="p-estructura">
  <a class="crumb" href="#inicio">‹ &nbsp;Inicio</a>
  <h1>Más deuda no trae más rentabilidad</h1>
  <div class="filt" data-filt></div>
  <div class="box pad">
    <div class="pair"><div><div class="l">Deuda financiera / activos, panel</div><div class="v" id="eDf"></div></div><div><div class="l">Pasivo sin costo / activos, panel</div><div class="v" id="ePs"></div></div></div>
    <p class="expl">La mayor parte del pasivo de las mineras no paga intereses (proveedores, provisiones, impuestos diferidos). Por eso el estudio separa la deuda con costo financiero del pasivo total.</p>
    <div class="g2">
      <div class="chart">
        <div class="ch"><div><h3>Estructura financiera</h3><small>Promedio en los años elegidos, % de los activos</small></div><button class="dl" data-csv="estructura">↓ CSV</button></div>
        <div class="legend"><span><i style="background:var(--cu)"></i>Deuda financiera</span><span><i style="background:var(--cu2)"></i>Pasivo sin costo</span><span><i style="background:var(--stone)"></i>Patrimonio</span></div>
        <div class="rows" id="rowsEst"></div>
      </div>
      <div class="chart">
        <div class="ch"><div><h3>Rentabilidad frente a apalancamiento</h3><small>Medianas por empresa; tamaño = activos. Toca un punto para elegirla.</small></div></div>
        <div class="legend" id="legGrp"></div>
        <div class="fig" id="figSc" style="min-height:400px"></div>
      </div>
    </div>
    <div class="mrows">
      <div class="mrow">Pasivo/patrimonio sobre el ROE, efectos fijos (H1)<b>__B_APA__</b></div>
      <div class="mrow">Deuda con costo / patrimonio sobre el ROE<b>__B_DF__</b></div>
      <div class="mrow">Deuda financiera / activos: inicio → fin del periodo<b>__DF_INI_FIN__</b></div>
    </div>
  </div>
  <div class="foot"><a class="btn" href="#hipotesis">Ver contraste de hipótesis &nbsp;→</a><a class="ext" href="__REPO__" target="_blank" rel="noopener">Repositorio ↗</a></div>
</section>

<!-- ================= HIPÓTESIS ================= -->
<section class="page" id="p-hipotesis">
  <a class="crumb" href="#inicio">‹ &nbsp;Inicio</a>
  <h1>Qué hipótesis se sostienen</h1>
  <div class="box pad">
    <div class="pair"><div><div class="l">Hipótesis con H0 rechazada (α = 0,05)</div><div class="v">3 de 4</div></div><div><div class="l">Observaciones en la regresión base</div><div class="v">__NBASE__</div></div></div>
    <p class="expl">Efectos fijos por empresa con errores de Driscoll-Kraay; H3 con 1999 réplicas bootstrap por bloques; H4 con Wald de Granger a 4 rezagos. Fuente: tabla24 y resultados_clave.json.</p>
    <div class="scroll"><table class="hip"><thead><tr><th>Hipótesis</th><th>Resultado</th><th>Decisión</th></tr></thead><tbody id="hipBody"></tbody></table></div>
  </div>
  <div class="foot"><a class="btn" href="#empresas">Ver perfil por empresa &nbsp;→</a><a class="ext" href="__REPO__" target="_blank" rel="noopener">Repositorio ↗</a></div>
</section>

<!-- ================= EMPRESAS ================= -->
<section class="page" id="p-empresas">
  <a class="crumb" href="#inicio">‹ &nbsp;Inicio</a>
  <h1>Perfil DuPont de cada minera</h1>
  <div class="filt" data-filt></div>
  <div class="box pad">
    <div class="ch"><p class="expl" style="margin:0">Medianas trimestrales en los años elegidos. Toca un encabezado para ordenar y una fila para ver la empresa en el mapa.</p><button class="dl" data-csv="tabla">↓ CSV</button></div>
    <div class="scroll"><table id="tab"><thead><tr>
      <th data-k="nombre">Empresa</th><th data-k="grupo" class="hide-m">Metal</th><th data-k="roe">ROE %</th><th data-k="mar">Margen %</th><th data-k="rot">Rotación</th><th data-k="mul">Multipl.</th><th data-k="apa">Pas./Pat.</th><th data-k="n" class="hide-m">Trim.</th>
    </tr></thead><tbody id="tabBody"></tbody></table></div>
  </div>
  <div class="foot"><a class="btn" href="#mapa">Volver al mapa &nbsp;→</a><a class="ext" href="__REPO__" target="_blank" rel="noopener">Repositorio ↗</a></div>
</section>

<!-- ================= ACERCA ================= -->
<section class="page" id="p-acerca">
  <a class="crumb" href="#inicio">‹ &nbsp;Inicio</a>
  <h1>Acerca del estudio</h1>
  <div class="box pad about">
    <div>
      <p>Este estudio examina si el endeudamiento se relaciona con la rentabilidad sobre el patrimonio (ROE) de las mineras peruanas o si esta responde, sobre todo, al ciclo de los metales.</p>
      <p>Se construyó un panel no balanceado de 1489 observaciones trimestrales de 17 mineras (13 vigentes y 4 retiradas de la SMV, para evitar el sesgo de supervivencia) entre 2000 y 2025. El ROE se descompuso con la identidad DuPont, sus variaciones se repartieron con valores de Shapley y sus determinantes se estimaron con efectos fijos y errores de Driscoll-Kraay.</p>
      <p>El margen neto concentra el 89,5 % de la varianza de las variaciones del ROE. Un precio del cobre más alto se asocia con un ROE mayor, mientras que la razón pasivo/patrimonio no muestra el efecto palanca y la deuda con costo financiero se asocia con un ROE menor.</p>
      <p class="expl">Las ubicaciones del mapa son aproximadas y corresponden a la unidad minera principal de cada empresa; los estados financieros son individuales y cubren todas sus operaciones.</p>
    </div>
    <dl>
      <dt>Autora</dt><dd>Nils Georgia Chavez Vilchez (2024200493L)</dd>
      <dt>Docente</dt><dd>Dr. Ciro Iván Machacuay Meza</dd>
      <dt>Asignatura</dt><dd>Finanzas I (055D), Unidad II, tema N.º 87 · 2026-II</dd>
      <dt>Institución</dt><dd>Facultad de Economía, Universidad Nacional del Centro del Perú, Huancayo</dd>
      <dt>Fuentes</dt><dd>SMV (estados financieros individuales trimestrales), BCRPData (cobre, oro, tipo de cambio), Yahoo Finance (precios de acciones)</dd>
      <dt>Datos</dt><dd>datos_procesados_2024200493L.csv, corte al 31-12-2025</dd>
    </dl>
  </div>
</section>
</main>
<footer class="gut">Generado por codigo/05_dashboard.py a partir de la base y de salidas/resultados_clave.json. Las razones usan los valores originales sin winsorizar; con patrimonio negativo el ROE queda vacío.</footer>

<script>
{
const EMP = __EMPRESAS__;
const Q = __FILAS__;
const MACRO = __MACRO__;
const R = __RESULTADOS__;
const C = {e:0,a:1,t:2,roe:3,mar:4,rot:5,mul:6,apa:7,dfa:8,psc:9,pa:10,act:11};
const GCOL = {"Cobre":"#b0643a","Oro":"#c49a1a","Polimetálica":"#3d7a72","Estaño y hierro":"#6c6896"};
const years = [...new Set(Q.map(r=>r[C.a]))].sort((a,b)=>a-b);
const $ = id => document.getElementById(id);
const st = {emp:0, y0:years[0], y1:years[years.length-1], sort:"roe", dir:-1, modo:"roe", page:"inicio"};
const esc = s => String(s).replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const med = a => { const v=a.filter(x=>x!==null&&isFinite(x)).sort((x,y)=>x-y); if(!v.length) return null; const m=v.length>>1; return v.length%2?v[m]:(v[m-1]+v[m])/2; };
const mean = a => { const v=a.filter(x=>x!==null&&isFinite(x)); return v.length? v.reduce((s,x)=>s+x,0)/v.length : null; };
const f = (x,d=1) => x===null||x===undefined||!isFinite(x) ? "–" : (Math.abs(x)<1e-9?0:x).toLocaleString("es-PE",{minimumFractionDigits:d,maximumFractionDigits:d});
const enRango = r => r[C.a]>=st.y0 && r[C.a]<=st.y1;
const filas = emp => Q.filter(r => enRango(r) && (emp<0 || r[C.e]===emp));
const yrs = () => years.filter(y=>y>=st.y0&&y<=st.y1);
const porAnio = (emp, k) => yrs().map(y => [y, med(Q.filter(r=>r[C.a]===y && (emp<0||r[C.e]===emp)).map(r=>r[k]))]);
const nm = () => st.emp<0? "Panel completo" : EMP[st.emp].nombre;

// ---------- tarjetas de la portada ----------
const TILES = [
  ["mapa","Mapa de las 17 mineras","Ubicación, ROE y deuda de cada empresa"],
  ["evolucion","Evolución del ROE y el cobre","Cifras clave del panel, 2000–2025"],
  ["dupont","Los tres factores DuPont","Margen, rotación, multiplicador y Shapley"],
  ["estructura","Estructura financiera","Deuda con costo, pasivo sin costo y patrimonio"],
  ["hipotesis","Contraste de hipótesis","H1 a H4 con efectos fijos y bootstrap"],
  ["empresas","Perfil por empresa","Tabla DuPont ordenable"]
];
function tileArt(k){
  const bg = "var(--land)", s = 1;
  const wave = (amp,off) => { let d="M0,"+(150+off); for(let x=0;x<=320;x+=8){ const y=150+off-amp*Math.sin(x/34)-amp*.6*Math.sin(x/13+off); d+=` L${x},${y.toFixed(1)}`; } return d; };
  const A = {
    mapa: `<rect width="320" height="272" fill="var(--sea)"/><path d="${PERU_PATH(320,272,18)}" fill="var(--land)" stroke="var(--stone)" stroke-width="1"/>${EMP.map((e,i)=>{const p=PROJ(320,272,18)(e.lon,e.lat);return `<circle cx="${p[0]}" cy="${p[1]}" r="${4+Math.sqrt(statsEmp(i).act||1)/8}" fill="${GCOL[e.grupo]}" fill-opacity=".7" stroke="#fff" stroke-width="1"/>`}).join("")}`,
    evolucion: `<rect width="320" height="272" fill="${bg}"/><path d="${wave(34,0)} L320,272 L0,272Z" fill="var(--cu)" opacity=".18"/><path d="${wave(34,0)}" fill="none" stroke="var(--cu)" stroke-width="3"/><path d="${wave(18,60)}" fill="none" stroke="var(--pat)" stroke-width="2"/>`,
    dupont: `<rect width="320" height="272" fill="${bg}"/>${[[36,"var(--cu)",170],[132,"var(--stone)",70],[228,"var(--cu2)",100]].map(([x,c,h])=>`<rect x="${x}" y="${210-h}" width="56" height="${h}" fill="${c}"/>`).join("")}<text x="112" y="200" text-anchor="middle" style="font:26px Georgia;fill:var(--ink);stroke:none">×</text><text x="208" y="200" text-anchor="middle" style="font:26px Georgia;fill:var(--ink);stroke:none">×</text><text x="160" y="246" text-anchor="middle" style="font:15px Georgia;fill:var(--mut);stroke:none">margen · rotación · multiplicador</text>`,
    estructura: `<rect width="320" height="272" fill="${bg}"/>${[.42,.28,.2,.16,.12,.09,.06].map((v,i)=>`<rect x="30" y="${34+i*30}" width="${260*v}" height="18" fill="var(--cu)"/><rect x="${30+260*v}" y="${34+i*30}" width="${260*(.3-i*.02)}" height="18" fill="var(--cu2)"/><rect x="${30+260*(v+.3-i*.02)}" y="${34+i*30}" width="${260*(1-v-.3+i*.02)}" height="18" fill="var(--stone)"/>`).join("")}`,
    hipotesis: `<rect width="320" height="272" fill="${bg}"/>${["H1","H2","H3","H4"].map((h,i)=>`<text x="44" y="${76+i*50}" style="font:26px Georgia;fill:var(--ink);stroke:none">${h}</text><rect x="110" y="${56+i*50}" width="160" height="26" rx="13" fill="${i===0?'var(--stone)':'var(--pat)'}" opacity="${i===0?.45:.8}"/>`).join("")}`,
    empresas: `<rect width="320" height="272" fill="${bg}"/>${Array.from({length:8},(_,i)=>`<line x1="30" x2="290" y1="${44+i*28}" y2="${44+i*28}" stroke="var(--stone)" opacity=".6"/><rect x="30" y="${50+i*28}" width="${70+((i*37)%60)}" height="10" fill="var(--ink)" opacity=".7"/><rect x="${200}" y="${50+i*28}" width="${30+((i*53)%50)}" height="10" fill="var(--cu)"/>`).join("")}`
  };
  return `<svg viewBox="0 0 320 272" preserveAspectRatio="xMidYMid slice">${A[k]}</svg>`;
}

// ---------- mapa del Perú (contorno simplificado) ----------
const PERU = [[-81.33,-4.67],[-80.34,-3.39],[-80.1,-3.9],[-79.9,-4.4],[-79.4,-4.5],[-79.0,-5.0],[-78.6,-4.6],[-78.4,-3.6],[-78.0,-2.7],[-77.0,-2.6],[-76.6,-2.6],[-75.6,-1.6],[-75.2,-0.97],[-74.8,-0.4],[-75.2,-0.05],[-74.3,-0.6],[-73.6,-1.2],[-73.0,-1.6],[-72.2,-2.4],[-71.4,-2.2],[-70.6,-2.2],[-70.1,-2.7],[-70.6,-3.4],[-69.95,-4.22],[-70.6,-4.2],[-71.6,-4.5],[-72.4,-5.0],[-73.0,-5.8],[-73.2,-6.6],[-73.8,-7.4],[-74.0,-7.6],[-73.6,-8.4],[-73.2,-9.1],[-72.6,-9.5],[-72.2,-10.0],[-71.3,-9.98],[-70.6,-9.5],[-70.5,-11.0],[-69.6,-10.95],[-68.7,-12.5],[-68.95,-13.5],[-68.9,-14.3],[-69.3,-14.9],[-69.2,-15.4],[-69.0,-16.1],[-69.5,-17.0],[-69.5,-17.5],[-69.9,-18.2],[-70.4,-18.35],[-71.0,-17.9],[-71.4,-17.7],[-72.4,-16.95],[-73.5,-16.3],[-74.4,-15.8],[-75.2,-15.3],[-75.9,-14.6],[-76.3,-13.9],[-76.4,-13.2],[-76.8,-12.5],[-77.15,-12.05],[-77.6,-11.2],[-78.1,-10.3],[-78.6,-9.1],[-79.0,-8.2],[-79.4,-7.6],[-79.9,-6.9],[-80.9,-6.0],[-81.2,-5.3],[-81.1,-4.9]];
const CIUDADES = [["Lima",-77.03,-12.05],["Cusco",-71.97,-13.53],["Iquitos",-73.25,-3.75],["Pucallpa",-74.55,-8.38]];
function PROJ(W,H,pad){
  const lon0=-81.6,lon1=-68.5,lat0=-0.0,lat1=-18.6, k=Math.cos(9.5*Math.PI/180);
  const sw=(lon1-lon0)*k, sh=(lat0-lat1), sc=Math.min((W-2*pad)/sw,(H-2*pad)/sh);
  const ox=(W-sw*sc)/2, oy=(H-sh*sc)/2;
  return (lon,lat)=>[ +(ox+(lon-lon0)*k*sc).toFixed(1), +(oy+(lat0-lat)*sc).toFixed(1) ];
}
function PERU_PATH(W,H,pad){ const P=PROJ(W,H,pad); return "M"+PERU.map(p=>P(p[0],p[1]).join(",")).join(" L")+"Z"; }

function statsEmp(i){ const rs=filas(i); return {roe:med(rs.map(r=>r[C.roe])), apa:med(rs.map(r=>r[C.apa])), mar:med(rs.map(r=>r[C.mar])), rot:med(rs.map(r=>r[C.rot])), mul:med(rs.map(r=>r[C.mul])), dfa:mean(rs.map(r=>r[C.dfa])), act:mean(rs.map(r=>r[C.act])), n:rs.length}; }
function colorPor(e,s){
  if(st.modo==="grupo") return GCOL[e.grupo];
  if(st.modo==="apa"){ const v=s.apa; if(v===null) return "var(--stone)"; const t=Math.min(1,v/1.5); return `color-mix(in srgb,#3d7a72 ${Math.round((1-t)*100)}%,#a8352f)`; }
  const v=s.roe; if(v===null) return "var(--stone)"; if(v<0) return "#a8352f"; const t=Math.min(1,v/10); return `color-mix(in srgb,#dcc3a6 ${Math.round((1-t)*100)}%,#7a4a1f)`;
}
function mapa(){
  const el=$("mapa"), draw=()=>{
    const W=el.clientWidth,H=el.clientHeight; if(W<50) return;
    const P=PROJ(W,H,30); const S=EMP.map((e,i)=>({i,e,s:statsEmp(i)}));
    const amax=Math.max(...S.map(o=>o.s.act||0))||1;
    let g=`<defs><pattern id="hat" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="6" stroke="var(--stone)" stroke-width=".6" opacity=".35"/></pattern></defs>`;
    g+=`<path d="${PERU_PATH(W,H,30)}" fill="var(--land)" stroke="var(--stone)" stroke-width="1.2"/><path d="${PERU_PATH(W,H,30)}" fill="url(#hat)"/>`;
    g+=`<text x="${P(-80.4,-14.5)[0]}" y="${P(-80.4,-14.5)[1]}" style="font-style:italic;stroke:none" fill="var(--mut)">Océano Pacífico</text>`;
    CIUDADES.forEach(c=>{const p=P(c[1],c[2]); const L=c[0]==="Lima"; g+=`<rect x="${p[0]-2.5}" y="${p[1]-2.5}" width="5" height="5" fill="var(--ink)"/><text x="${L?p[0]-6:p[0]+6}" y="${p[1]+4}" text-anchor="${L?'end':'start'}">${c[0]}</text>`;});
    S.filter(o=>o.s.n>0).sort((a,b)=>(b.s.act||0)-(a.s.act||0)).forEach(o=>{
      const p=P(o.e.lon,o.e.lat), r=6+16*Math.sqrt((o.s.act||0)/amax), sel=o.i===st.emp;
      g+=`<circle data-i="${o.i}" cx="${p[0]}" cy="${p[1]}" r="${r}" fill="${colorPor(o.e,o.s)}" fill-opacity="${sel?1:.82}" stroke="${sel?'var(--ink)':'#fff'}" stroke-width="${sel?3:1.5}" style="cursor:pointer"><title>${esc(o.e.nombre)}: ROE ${f(o.s.roe)} %, pasivo/patrimonio ${f(o.s.apa,2)}</title></circle>`;
    });
    const se=S[st.emp]; if(se&&se.s.n>0){ const p=P(se.e.lon,se.e.lat), r=6+16*Math.sqrt((se.s.act||0)/amax), right=p[0]>W*.62; g+=`<text x="${right?p[0]-r-8:p[0]+r+8}" y="${p[1]+5}" text-anchor="${right?'end':'start'}" class="lab" style="font-size:15px;font-family:Georgia">${esc(se.e.nombre)}</text>`; }
    if(se&&se.s.n===0){ g+=`<text x="${W/2}" y="${H-20}" text-anchor="middle">${esc(se.e.nombre)} no tiene datos en los años elegidos</text>`; }
    el.querySelectorAll("svg").forEach(s=>s.remove());
    el.insertAdjacentHTML("afterbegin",`<svg>${g}</svg>`);
    el.querySelectorAll("circle[data-i]").forEach(c=>c.onclick=()=>{st.emp=+c.dataset.i; render();});
  };
  el._draw=draw; draw();
  const L={roe:`<b>Color: ROE mediano</b><div style="display:flex;align-items:center;gap:6px;margin-top:4px"><span>&lt;0</span><span style="width:90px;height:8px;background:linear-gradient(90deg,#a8352f 0 12%,#dcc3a6 12%,#7a4a1f)"></span><span>10 %+</span></div>`,
    grupo:`<b>Color: metal principal</b><br>`+Object.entries(GCOL).map(([g,c])=>`<span style="white-space:nowrap;margin-right:8px"><span style="display:inline-block;width:9px;height:9px;border-radius:50%;background:${c};margin-right:4px"></span>${g}</span>`).join("<br>"),
    apa:`<b>Color: pasivo / patrimonio</b><div style="display:flex;align-items:center;gap:6px;margin-top:4px"><span>0</span><span style="width:90px;height:8px;background:linear-gradient(90deg,#3d7a72,#a8352f)"></span><span>1,5+</span></div>`};
  $("mapLeg").innerHTML=L[st.modo]+`<div style="margin-top:4px">Tamaño = activos</div>`;
}
function detalle(){
  const i = st.emp<0?0:st.emp, e=EMP[i], s=statsEmp(i), p=statsEmp(-1);
  $("dKick").textContent=`${e.metal} · ${e.situacion} en la SMV`;
  $("dName").textContent=e.nombre;
  $("dUnit").textContent=`Unidad principal: ${e.unidad} · datos ${e.periodo}`;
  $("dRoe").textContent=f(s.roe)+" %"; $("dApa").textContent=f(s.apa,2)+"×";
  const comp = (s.roe!==null&&p.roe!==null)? (s.roe>p.roe?"por encima":"por debajo") : "";
  $("dExpl").textContent = s.n? `Entre ${st.y0} y ${st.y1}, ${e.nombre} tuvo un ROE trimestral mediano de ${f(s.roe)} %, ${comp} del panel (${f(p.roe)} %), con ${f(s.apa,2)} soles de pasivo por cada sol de patrimonio frente a ${f(p.apa,2)} del panel. Su margen neto mediano fue ${f(s.mar)} % y su deuda con costo financiero, en promedio, el ${f(s.dfa*100)} % de sus activos.` : `${e.nombre} no reportó estados en los años elegidos.`;
  $("badge").innerHTML=`<rect width="96" height="76" fill="${GCOL[e.grupo]}"/><path d="M0,76 L22,40 L36,54 L54,22 L74,48 L96,30 L96,76Z" fill="#fff" opacity=".22"/><path d="M0,76 L30,56 L50,64 L72,50 L96,60 L96,76Z" fill="#000" opacity=".15"/><text x="8" y="20" style="font:700 11px 'DM Sans';fill:#fff;stroke:none">${esc(e.grupo.toUpperCase())}</text>`;
  $("dLeg").innerHTML=`<span><i style="background:var(--cu)"></i>${esc(e.nombre)}</span><span><i style="background:var(--stone)"></i>Panel completo</span>`;
  lineas($("dFig"), [{n:"Panel",d:porAnio(-1,C.roe),c:"var(--stone)",w:1.5},{n:e.nombre,d:porAnio(i,C.roe),c:"var(--cu)",w:2.5,main:true,area:true}], {zero:true});
  $("dRows").innerHTML=[["Margen neto mediano",f(s.mar)+" %"],["Rotación de activos mediana",f(s.rot,3)+"×"],["Multiplicador de capital mediano",f(s.mul,2)+"×"],["Deuda financiera / activos (promedio)",f(s.dfa*100)+" %"],["Activos promedio",f(s.act,0)+" millones US$"],["Trimestres en el rango",String(s.n)]].map(r=>`<div class="mrow">${r[0]}<b>${r[1]}</b></div>`).join("");
}

// ---------- gráfico de líneas ----------
function lineas(el, series, opt={}){
  const draw = () => {
    const W = el.clientWidth, H = el.clientHeight, m = {l:42, r:opt.r??56, t:12, b:26};
    const pts = series.flatMap(s=>s.d.filter(p=>p[1]!==null));
    if(!pts.length || W<50){ el.innerHTML = '<svg><text x="0" y="20">Sin datos en este rango</text></svg>'; return; }
    const xs = yrs(), x0 = xs[0], x1 = Math.max(xs[xs.length-1], x0+1), yl = xs[xs.length-1];
    let lo = Math.min(...pts.map(p=>p[1]), opt.zero?0:Infinity), hi = Math.max(...pts.map(p=>p[1]));
    if(hi===lo){hi+=1;lo-=1;}
    const pad=(hi-lo)*.08; lo-=pad; hi+=pad;
    const X = v => m.l + (v-x0)/(x1-x0)*(W-m.l-m.r), Y = v => m.t + (hi-v)/(hi-lo)*(H-m.t-m.b);
    const step = (()=>{const raw=(hi-lo)/(opt.ticks||4), p=10**Math.floor(Math.log10(raw)), n=raw/p; return (n<1.5?1:n<3?2:n<7?5:10)*p;})();
    let g = "";
    for(let v=Math.ceil(lo/step)*step; v<=hi; v+=step){ const y=Y(v); g += `<line x1="${m.l}" x2="${W-m.r}" y1="${y}" y2="${y}" stroke="var(--rule)"/><text x="${m.l-6}" y="${y+4}" text-anchor="end">${f(v, step<1?(step<.1?2:1):0)}</text>`; }
    if(lo<0&&hi>0) g += `<line x1="${m.l}" x2="${W-m.r}" y1="${Y(0)}" y2="${Y(0)}" stroke="var(--ink)" stroke-width="1"/>`;
    const every = W<300? 1e9 : W<560? 10 : 5;
    xs.forEach(y=>{ if((y%every===0 && y-x0>=3 && yl-y>=3)||y===x0||y===yl) g += `<text x="${X(y)}" y="${H-6}" text-anchor="middle">${y}</text>`; });
    series.forEach(s=>{
      const segs=[]; let cur=[];
      s.d.forEach(p=>{ if(p[1]===null){ if(cur.length) segs.push(cur); cur=[]; } else cur.push(p); });
      if(cur.length) segs.push(cur);
      segs.forEach(sg=>{
        if(s.area){ const b=Y(Math.max(lo,Math.min(0,hi))); g += `<path d="M${X(sg[0][0])},${b} ${sg.map(p=>`L${X(p[0])},${Y(p[1])}`).join(" ")} L${X(sg[sg.length-1][0])},${b}Z" fill="${s.c}" opacity=".12"/>`; }
        g += `<path d="${sg.map((p,i)=>(i?"L":"M")+X(p[0])+","+Y(p[1])).join(" ")}" fill="none" stroke="${s.c}" stroke-width="${s.w||2}" stroke-linejoin="round"/>`;
        if(sg.length===1) g += `<circle cx="${X(sg[0][0])}" cy="${Y(sg[0][1])}" r="3" fill="${s.c}"/>`;
      });
      const last = s.d.filter(p=>p[1]!==null).pop();
      if(last){ g += `<circle cx="${X(last[0])}" cy="${Y(last[1])}" r="3.5" fill="${s.c}"/><text x="${X(last[0])+7}" y="${Y(last[1])+4}" class="${s.main?'lab':''}">${f(last[1], opt.dec??1)}</text>`; }
    });
    g += `<line class="hv" y1="${m.t}" y2="${H-m.b}" stroke="var(--ink)" stroke-dasharray="2 3" opacity="0"/><g class="hvt"></g><rect x="${m.l}" y="0" width="${Math.max(0,W-m.l-m.r)}" height="${H}" fill="transparent"/>`;
    el.innerHTML = `<svg>${g}</svg>`;
    const svg = el.firstChild, hv = svg.querySelector(".hv"), ht = svg.querySelector(".hvt");
    svg.onpointermove = ev => {
      const bx = svg.getBoundingClientRect(), px = ev.clientX-bx.left;
      const yr = Math.round(x0 + (px-m.l)/(W-m.l-m.r)*(x1-x0));
      if(yr<xs[0]||yr>yl) return;
      const xx = X(yr); hv.setAttribute("x1",xx); hv.setAttribute("x2",xx); hv.setAttribute("opacity",".6");
      const vals = series.map(s=>{const p=s.d.find(p=>p[0]===yr); return p&&p[1]!==null? `${s.n}: ${f(p[1],opt.dec??1)}`:null;}).filter(Boolean);
      const left = xx > W/2, a = left?'end':'start', tx = left?xx-8:xx+8;
      ht.innerHTML = `<text x="${tx}" y="${m.t+12}" text-anchor="${a}" class="lab">${yr}</text>` + vals.map((v,i)=>`<text x="${tx}" y="${m.t+28+i*15}" text-anchor="${a}">${esc(v)}</text>`).join("");
    };
    svg.onpointerleave = () => { hv.setAttribute("opacity","0"); ht.innerHTML=""; };
  };
  el._draw = draw; draw();
}

// ---------- dispersión ----------
function dispersion(el){
  const draw = () => {
    const W = el.clientWidth, H = el.clientHeight, m = {l:40,r:14,t:16,b:40};
    const d = EMP.map((e,i)=>({i,e,...statsEmp(i)})).filter(p=>p.roe!==null&&p.apa!==null);
    if(!d.length || W<50){ el.innerHTML='<svg><text x="0" y="20">Sin datos en este rango</text></svg>'; return; }
    const xmax = Math.max(...d.map(p=>p.apa))*1.12, ylo = Math.min(0,...d.map(p=>p.roe))-1, yhi = Math.max(...d.map(p=>p.roe))+1.5;
    const X = v => m.l + v/xmax*(W-m.l-m.r), Y = v => m.t + (yhi-v)/(yhi-ylo)*(H-m.t-m.b);
    const amax = Math.max(...d.map(p=>p.act||0)), rad = a => 5 + 15*Math.sqrt((a||0)/amax);
    let g = ""; const ys = (yhi-ylo)>20?5:2;
    for(let v=Math.ceil(ylo/ys)*ys; v<=yhi; v+=ys) g += `<line x1="${m.l}" x2="${W-m.r}" y1="${Y(v)}" y2="${Y(v)}" stroke="${v===0?'var(--ink)':'var(--rule)'}"/><text x="${m.l-6}" y="${Y(v)+4}" text-anchor="end">${v}</text>`;
    const xsx = xmax>3?1:xmax>1.2?0.5:0.25;
    for(let v=0; v<=xmax; v+=xsx) g += `<text x="${X(v)}" y="${H-m.b+16}" text-anchor="middle">${f(v, xsx<1?(xsx<.5?2:1):0)}</text>`;
    g += `<text x="${W-m.r}" y="${H-4}" text-anchor="end">Pasivo / patrimonio →</text><text x="${m.l}" y="${m.t-4}">ROE % ↑</text>`;
    const p0 = statsEmp(-1);
    if(p0.roe!==null) g += `<line x1="${m.l}" x2="${W-m.r}" y1="${Y(p0.roe)}" y2="${Y(p0.roe)}" stroke="var(--stone)" stroke-dasharray="4 4"/><line x1="${X(p0.apa)}" x2="${X(p0.apa)}" y1="${m.t}" y2="${H-m.b}" stroke="var(--stone)" stroke-dasharray="4 4"/>`;
    d.sort((a,b)=>(b.act||0)-(a.act||0)).forEach(p=>{ const sel=p.i===st.emp; g += `<circle data-i="${p.i}" cx="${X(p.apa)}" cy="${Y(p.roe)}" r="${rad(p.act)}" fill="${GCOL[p.e.grupo]}" fill-opacity="${st.emp>=0&&!sel?.25:.6}" stroke="${sel?'var(--ink)':GCOL[p.e.grupo]}" stroke-width="${sel?2.5:1}" style="cursor:pointer"><title>${esc(p.e.nombre)}: ROE ${f(p.roe)} %, pasivo/patrimonio ${f(p.apa,2)}</title></circle>`; });
    const lab = d.slice(0, W<480?3:5); [...d].sort((a,b)=>b.apa-a.apa).slice(0,3).forEach(p=>{ if(!lab.includes(p)) lab.push(p); });
    const s = d.find(p=>p.i===st.emp); if(s && !lab.includes(s)) lab.push(s);
    lab.forEach(p=>{ const xx=X(p.apa)+rad(p.act)+3, right = xx > W-100; g += `<text x="${right?X(p.apa)-rad(p.act)-3:xx}" y="${Y(p.roe)+4}" text-anchor="${right?'end':'start'}" class="${p.i===st.emp?'lab':''}">${esc(p.e.nombre)}</text>`; });
    el.innerHTML = `<svg>${g}</svg>`;
    el.querySelectorAll("circle[data-i]").forEach(c => c.onclick = () => { st.emp = (st.emp===+c.dataset.i? -1 : +c.dataset.i); render(); });
  };
  el._draw = draw; draw();
}

// ---------- KPIs, estructura, tabla, Shapley, hipótesis ----------
function kpis(){
  const rs = filas(st.emp), pr = filas(-1);
  const defs = [["ROE",C.roe,"%",1],["Margen neto",C.mar,"%",1],["Rotación",C.rot,"×",3],["Multiplicador",C.mul,"×",2],["Pasivo / patrimonio",C.apa,"×",2],["Deuda fin. / activos",C.dfa,"%",1]];
  $("kpis").innerHTML = defs.map(([l,k,u,d])=>{
    const isP = k===C.dfa, fn = isP? mean : med; let v = fn(rs.map(r=>r[k])), p = fn(pr.map(r=>r[k]));
    if(isP){ v = v===null?null:v*100; p = p===null?null:p*100; }
    const un = u==="%"?" %":"×";
    return `<div class="kpi"><div class="l">${l}</div><div class="v">${f(v,d)}${un}</div><div class="c">${st.emp>=0? "Panel: "+f(p,d)+un : (isP?"promedio":"mediana")}</div></div>`;
  }).join("");
  $("kpiNote").textContent = `${nm()}, ${st.y0}–${st.y1}: ${rs.length} trimestres. Medianas de las razones trimestrales.`;
}
function estructura(){
  const d = EMP.map((e,i)=>{ const rs=filas(i); const df=mean(rs.map(r=>r[C.dfa])), pa=mean(rs.map(r=>r[C.pa])); return {i,e,df,ps:(pa!==null&&df!==null)?pa-df:null,pt:pa!==null?1-pa:null}; }).filter(p=>p.df!==null&&p.pt!==null);
  const pr = filas(-1), pdf = mean(pr.map(r=>r[C.dfa])), ppa = mean(pr.map(r=>r[C.pa]));
  $("eDf").textContent = f(pdf*100)+" %"; $("ePs").textContent = f((ppa-pdf)*100)+" %";
  d.sort((a,b)=>b.df-a.df);
  const w = v => Math.max(0, Math.min(100, v*100)).toFixed(1);
  const fila = (p, nombre, b) => `<div class="row ${p.i===st.emp?'sel':''}" ${p.i>=0?`data-i="${p.i}"`:''} title="Deuda financiera ${f(p.df*100)} %, pasivo sin costo ${f(p.ps*100)} %, patrimonio ${f(p.pt*100)} %"><div class="nm" ${b?'style="font-weight:700"':''}>${esc(nombre)}</div><div class="bar"><span style="width:${w(p.df)}%;background:var(--cu)"></span><span style="width:${w(p.ps)}%;background:var(--cu2)"></span><span style="width:${w(p.pt)}%;background:var(--stone)"></span></div><div class="num">${f(p.df*100)} %</div></div>`;
  $("rowsEst").innerHTML = (pdf!==null? fila({i:-2,df:pdf,ps:ppa-pdf,pt:1-ppa},"Panel",true) : "") + d.map(p=>fila(p,p.e.nombre)).join("");
  $("rowsEst").querySelectorAll(".row[data-i]").forEach(r=>r.onclick=()=>{ st.emp = (st.emp===+r.dataset.i? -1 : +r.dataset.i); render(); });
  window._est = d;
}
function tablaDatos(){ return EMP.map((e,i)=>({i, nombre:e.nombre, grupo:e.grupo, ...statsEmp(i)})).filter(p=>p.n>0); }
function tabla(){
  const d = tablaDatos(), k = st.sort;
  d.sort((a,b)=>{ const x=a[k], y=b[k]; if(x===null) return 1; if(y===null) return -1; return (typeof x==="string"? x.localeCompare(y) : x-y)*st.dir; });
  $("tabBody").innerHTML = d.map(p=>`<tr data-i="${p.i}" class="${p.i===st.emp?'sel':''}"><td>${esc(p.nombre)}</td><td class="hide-m">${esc(p.grupo)}</td><td style="color:${p.roe<0?'var(--neg)':'inherit'}">${f(p.roe)}</td><td>${f(p.mar)}</td><td>${f(p.rot,3)}</td><td>${f(p.mul,2)}</td><td>${f(p.apa,2)}</td><td class="hide-m">${p.n}</td></tr>`).join("");
  $("tabBody").querySelectorAll("tr").forEach(r=>r.onclick=()=>{ st.emp=+r.dataset.i; location.hash="mapa"; render(); });
  document.querySelectorAll("#tab th").forEach(th=>th.textContent = th.textContent.replace(/ [▲▼]$/,"") + (th.dataset.k===k? (st.dir>0?" ▲":" ▼") : ""));
}
document.querySelectorAll("#tab th").forEach(th=>th.onclick=()=>{ const k=th.dataset.k; st.dir = st.sort===k? -st.dir : (k==="nombre"||k==="grupo"?1:-1); st.sort=k; tabla(); });
function estaticos(){
  const lo=-10, hi=110, P=v=>((Math.max(lo,Math.min(hi,v))-lo)/(hi-lo)*100);
  $("shap").innerHTML = R.shapley.map(s=>`<div class="shap"><div>${esc(s.c)}</div><div class="track"><span style="position:absolute;left:${P(0)}%;top:0;bottom:0;border-left:1px solid var(--ink)"></span><div class="b" style="left:${P(Math.min(0,s.v))}%;width:${P(Math.abs(s.v))-P(0)}%;background:${s.c==='Margen neto'?'var(--cu)':'var(--stone)'}"></div><div class="ci" style="left:${P(s.lo)}%;width:${P(s.hi)-P(s.lo)}%"></div></div><div class="num"><b>${f(s.v)} %</b></div></div>`).join("") +
    `<p class="expl" style="margin:6px 0 0">IC 95 %: ${R.shapley.map(s=>`${esc(s.c)} [${f(s.lo)}; ${f(s.hi)}]`).join(" · ")}. N = 1409 variaciones trimestrales.</p>`;
  const pv = p => p<0.001? "p < 0,001" : `p = ${f(p,3)}`;
  const H = [
    ["H1. Más pasivo/patrimonio eleva el ROE (β₁ > 0)", `β₁ = ${f(R.H1.b,3)} (EE ${f(R.H1.se,3)}), ${pv(R.H1.p1)} unilateral; IC 95 % [${f(R.H1.ic[0],2)}; ${f(R.H1.ic[1],2)}]. No hay efecto palanca.`, R.H1.decision],
    ["H2. El precio del cobre eleva el ROE (β₂ > 0)", `β₂ = ${f(R.H2.b,3)} por unidad de ln(cobre) (EE ${f(R.H2.se,3)}), ${pv(R.H2.p1)} unilateral.`, R.H2.decision],
    ["H3. El margen aporta más a la varianza del ROE que la rotación y el multiplicador", `Diferencia de Shapley: ${f(R.H3.dif_rot)} p.p. frente a rotación y ${f(R.H3.dif_mult)} p.p. frente a multiplicador; p bootstrap = ${f(R.H3.p,4)}.`, R.H3.decision],
    ["H4. El ROE pasado precede al pasivo/patrimonio (Granger, 4 rezagos)", `χ² = ${f(R.H4.chi2,2)}, ${pv(R.H4.p)}; suma de rezagos ${f(R.H4.suma,4)}. El ajuste ocurre por crecimiento del patrimonio, no por menos pasivo.`, R.H4.decision],
    ["Complemento. Deuda con costo financiero / patrimonio", `β = ${f(R.deuda_fin.b,3)} (EE ${f(R.deuda_fin.se,3)}), p = ${f(R.deuda_fin.p,3)}: la deuda que paga intereses se asocia con un ROE menor.`, null]
  ];
  $("hipBody").innerHTML = H.map(h=>`<tr><td><b>${esc(h[0])}</b></td><td>${esc(h[1])}</td><td>${h[2]===null?'<span class="tag no">Robustez</span>':h[2]?'<span class="tag si">Se rechaza H0</span>':'<span class="tag no">No se rechaza H0</span>'}</td></tr>`).join("") +
    `<tr><td colspan="3" class="expl" style="text-align:left">R² intra del modelo base = ${f(R.base.r2_within,3)}; α = 0,05.</td></tr>`;
}

// ---------- descargas CSV ----------
function csv(tipo){
  let rows=[];
  if(tipo==="empresa"){ const i=st.emp<0?0:st.emp; rows=[["anio","roe_mediana_"+EMP[i].nombre,"roe_mediana_panel"]]; const a=porAnio(i,C.roe), b=porAnio(-1,C.roe); a.forEach((p,j)=>rows.push([p[0],p[1],b[j][1]])); }
  if(tipo==="evolucion"){ rows=[["anio","roe","margen_neto","rotacion","multiplicador","pasivo_patrimonio","precio_cobre"]]; yrs().forEach(y=>{ const rs=Q.filter(r=>r[C.a]===y&&(st.emp<0||r[C.e]===st.emp)); const m=MACRO.find(x=>x[0]===y); rows.push([y,...[C.roe,C.mar,C.rot,C.mul,C.apa].map(k=>med(rs.map(r=>r[k]))), m?m[1]:""]); }); }
  if(tipo==="estructura"){ rows=[["empresa","deuda_financiera_activos","pasivo_sin_costo_activos","patrimonio_activos"]]; (window._est||[]).forEach(p=>rows.push([p.e.nombre,p.df,p.ps,p.pt])); }
  if(tipo==="tabla"){ rows=[["empresa","grupo","roe","margen_neto","rotacion","multiplicador","pasivo_patrimonio","trimestres"]]; tablaDatos().forEach(p=>rows.push([p.nombre,p.grupo,p.roe,p.mar,p.rot,p.mul,p.apa,p.n])); }
  const txt = "﻿"+rows.map(r=>r.map(v=>v===null||v===undefined?"":(typeof v==="number"? +v.toFixed(4) : `"${String(v).replace(/"/g,'""')}"`)).join(";")).join("\n");
  try{ const a=document.createElement("a"); a.href=URL.createObjectURL(new Blob([txt],{type:"text/csv;charset=utf-8"})); a.download=`dashboard_${tipo}_${st.y0}-${st.y1}.csv`; document.body.appendChild(a); a.click(); a.remove(); }catch(e){}
}
document.querySelectorAll("[data-csv]").forEach(b=>b.onclick=()=>csv(b.dataset.csv));

// ---------- filtros compartidos ----------
document.querySelectorAll("[data-filt]").forEach((box,n)=>{
  box.innerHTML = `<label>Empresa<select data-f="emp"><option value="-1">Panel completo (17 mineras)</option>${EMP.map((e,i)=>`<option value="${i}">${esc(e.nombre)}</option>`).join("")}</select></label><label>Desde<select data-f="y0">${years.map(y=>`<option>${y}</option>`).join("")}</select></label><label>Hasta<select data-f="y1">${years.map(y=>`<option>${y}</option>`).join("")}</select></label>`;
});
document.querySelectorAll("[data-f]").forEach(s=>s.onchange=()=>{
  const k=s.dataset.f, v=+s.value; st[k]=v;
  if(k==="y0"&&st.y0>st.y1) st.y1=st.y0; if(k==="y1"&&st.y1<st.y0) st.y0=st.y1;
  render();
});
document.querySelectorAll("#segMapa button").forEach(b=>b.onclick=()=>{ st.modo=b.dataset.m; document.querySelectorAll("#segMapa button").forEach(x=>x.classList.toggle("on",x===b)); mapa(); });

// ---------- render y rutas ----------
function render(){
  document.querySelectorAll("[data-f]").forEach(s=>{ s.value = st[s.dataset.f]; });
  const pg = st.page;
  if(pg==="mapa"){ if(st.emp<0) st.emp=0; document.querySelectorAll('[data-f="emp"]').forEach(s=>s.value=st.emp); mapa(); detalle(); }
  if(pg==="evolucion"){
    kpis();
    $("tEvo").textContent = st.emp<0? "ROE trimestral del panel" : `ROE trimestral de ${nm()}`;
    $("legEvo").innerHTML = `<span><i style="background:var(--cu)"></i>${esc(nm())}</span>` + (st.emp>=0? '<span><i style="background:var(--stone)"></i>Panel completo</span>' : '');
    const s=[{n:nm(),d:porAnio(st.emp,C.roe),c:"var(--cu)",w:2.5,main:true,area:true}]; if(st.emp>=0) s.unshift({n:"Panel",d:porAnio(-1,C.roe),c:"var(--stone)",w:1.5});
    lineas($("figRoe"), s, {zero:true});
    lineas($("figCu"), [{n:"Cobre",d:MACRO.filter(m=>m[0]>=st.y0&&m[0]<=st.y1).map(m=>[m[0],m[1]]),c:"var(--pat)",w:2,main:true}], {dec:2,ticks:2});
  }
  if(pg==="dupont"){
    const ser = k => { const s=[{n:nm(),d:porAnio(st.emp,k),c:"var(--cu)",w:2.5,main:true}]; if(st.emp>=0) s.unshift({n:"Panel",d:porAnio(-1,k),c:"var(--stone)",w:1.5}); return s; };
    $("legDu").innerHTML = `<span><i style="background:var(--cu)"></i>${esc(nm())}</span>` + (st.emp>=0? '<span><i style="background:var(--stone)"></i>Panel completo</span>' : '');
    lineas($("fMar"), ser(C.mar), {dec:1}); lineas($("fRot"), ser(C.rot), {dec:3}); lineas($("fMul"), ser(C.mul), {dec:2}); lineas($("fApa"), ser(C.apa), {dec:2});
  }
  if(pg==="estructura"){ estructura(); dispersion($("figSc")); }
  if(pg==="empresas") tabla();
}
const PAGES = ["inicio","mapa","evolucion","dupont","estructura","hipotesis","empresas","acerca"];
function ruta(){
  const h = (location.hash||"").replace(/^#\/?/,"");
  st.page = PAGES.includes(h)? h : "inicio";
  document.querySelectorAll(".page").forEach(p=>p.classList.toggle("on", p.id==="p-"+st.page));
  document.querySelectorAll("[data-nav]").forEach(a=>a.classList.toggle("on", a.dataset.nav===st.page));
  window.scrollTo(0,0); render();
}
$("cards").innerHTML = TILES.map(t=>`<a class="tile" href="#${t[0]}">${tileArt(t[0])}<div class="tt"><span>${t[1]}<small>${t[2]}</small></span><span class="arrow">→</span></div></a>`).join("");
$("legGrp").innerHTML = Object.entries(GCOL).map(([g,c])=>`<span><b style="background:${c}"></b>${g}</span>`).join("");
estaticos();
window.addEventListener("hashchange", ruta);
ruta();
const ro = new ResizeObserver(ents => ents.forEach(en => en.target._draw && en.target._draw()));
document.querySelectorAll(".fig,.mapwrap").forEach(el => ro.observe(el));
}
</script>
</body>
</html>
"""


def coef(d):
    """β con su p-valor bilateral, en formato de texto para el dashboard."""
    p = d["p"]
    estrellas = "***" if p < 0.001 else "**" if p < 0.01 else "*" if p < 0.05 else ""
    ptxt = "p < 0,001" if p < 0.001 else f"p = {p:.3f}".replace(".", ",")
    return f'{d["b"]:.3f}{estrellas} ({ptxt})'.replace(".", ",", 1)


def main():
    df, info, filas, macro = preparar_datos()
    res = preparar_resultados()

    def js(obj):
        return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")

    html = (PLANTILLA
            .replace("__EMPRESAS__", js(info))
            .replace("__FILAS__", js(filas))
            .replace("__MACRO__", js(macro))
            .replace("__RESULTADOS__", js(res))
            .replace("__REPO__", REPO)
            .replace("__NBASE__", str(res["n_base"]))
            .replace("__CORR_CU__", f'{res["corr"]["pearson_roe_cobre"]:.3f} / {res["corr"]["spearman_roe_cobre"]:.3f}'.replace(".", ","))
            .replace("__B_CU__", coef(res["base"]["ln_cobre"]))
            .replace("__B_ACT__", coef(res["base"]["ln_activos"]))
            .replace("__B_APA__", coef(res["base"]["apalancamiento_w"]))
            .replace("__B_DF__", coef(res["deuda_fin"]))
            .replace("__DF_INI_FIN__", f'{res["estructura"]["deuda_fin_ini"]:.1f} % → {res["estructura"]["deuda_fin_fin"]:.1f} %'.replace(".", ",")))
    RUTA_SALIDA.write_text(html, encoding="utf-8", newline="\n")
    print(f"Dashboard escrito en {RUTA_SALIDA} ({RUTA_SALIDA.stat().st_size/1024:.0f} KB, "
          f"{len(df)} filas, {len(info)} empresas)")


if __name__ == "__main__":
    main()
