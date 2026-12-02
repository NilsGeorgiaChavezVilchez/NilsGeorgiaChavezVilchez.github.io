# -*- coding: utf-8 -*-
"""
05_dashboard.py - Dashboard interactivo: apalancamiento y rentabilidad (DuPont)
de las mineras peruanas, 2000T1-2025T4.

Reúne las tres carpetas de la entrega en un sitio de una sola página (HTML con
datos y gráficos dentro; se abre con doble clic):

    carpeta N.º 3: datos_procesados/datos_procesados_2024200493L.csv, salidas/tabla*.csv,
                   salidas/figura*.png, salidas/resultados_clave.json, README.md,
                   diccionario_variables.md y codigo/*.py
    carpetas N.º 1 y N.º 2: salidas/dashboard_recursos/contenido.json y sus imágenes,
                   que escribe codigo/06_recursos_dashboard.py (correrlo antes)
    salida:        salidas/dashboard_apalancamiento.html

El HTML enlaza los PDF de la carpeta N.º 1 y los zips de la N.º 2 con rutas relativas,
así que debe quedarse dentro de salidas/ para que esos enlaces funcionen.

Uso (desde la carpeta del proyecto):
    python codigo/06_recursos_dashboard.py   # una vez, o cuando cambien los PDF (necesita pymupdf)
    python codigo/05_dashboard.py            # solo pandas
"""
import html
import json
import os
import re
import urllib.parse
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


# ------------------------------------------------- carpetas N.º 1 y N.º 2
AUTORA = "Nils Georgia Chavez Vilchez"
RAIZ = BASE.parent                                   # CHAVEZ_VILCHEZ_NILS_GEORGIA_UNIDAD-II
C1 = RAIZ / f"Nº 1 Productos - {AUTORA}"
C2 = RAIZ / f"Nº 2 Desarrollo - {AUTORA}"
RUTA_RECURSOS = BASE / "salidas" / "dashboard_recursos" / "contenido.json"

PALABRAS = {"anio": "año", "dupont": "DuPont", "h3": "H3", "h4": "H4", "vif": "VIF", "montecarlo": "Monte Carlo",
            "eleccion": "elección", "operacionalizacion": "operacionalización", "fundamentacion": "fundamentación",
            "hipotesis": "hipótesis", "caracterizacion": "caracterización", "auditoria": "auditoría",
            "diagnostico": "diagnóstico", "validacion": "validación", "driscoll": "Driscoll-", "kraay": "Kraay",
            "evolucion": "evolución", "pearson": "Pearson", "spearman": "Spearman", "granger": "Granger",
            "shapley": "Shapley", "leave": "leave-one-out", "one": "", "out": "", "metodos": "métodos"}


def enlace(p):
    """Ruta relativa (codificada para URL) desde salidas/ hasta el archivo p."""
    rel = os.path.relpath(p, RUTA_SALIDA.parent).replace(os.sep, "/")
    return urllib.parse.quote(rel)


def enlace_si(p):
    return enlace(p) if Path(p).exists() else ""


def titulo_archivo(stem):
    """tabla14_resultados_principales -> ("Tabla 14", "Resultados principales")."""
    m = re.match(r"(tabla|figura)(\d+)([a-z]?)_(.*)", stem)
    if not m:
        return stem, ""
    palabras = [PALABRAS.get(w, w) for w in m.group(4).split("_")]
    txt = re.sub(r"\s+", " ", " ".join(w for w in palabras if w)).replace("Driscoll- Kraay", "Driscoll-Kraay").strip()
    return f"{m.group(1).capitalize()} {int(m.group(2))}{m.group(3)}", txt[:1].upper() + txt[1:]


def md_a_html(md):
    """Conversor mínimo de Markdown (títulos, listas, tablas, código, negrita, enlaces) para el README."""
    def inline(t):
        t = html.escape(t, quote=False)
        t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
        t = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", t)
        t = re.sub(r"\[([^\]]+)\]\((https?://[^)]+)\)", r'<a href="\2" target="_blank" rel="noopener">\1</a>', t)
        t = re.sub(r"(?<![\"=>])(https?://[^\s<]+)", r'<a href="\1" target="_blank" rel="noopener">\1</a>', t)
        return t
    out, lineas, i = [], md.split("\n"), 0
    while i < len(lineas):
        L = lineas[i]
        if L.startswith("```"):
            j = i + 1
            while j < len(lineas) and not lineas[j].startswith("```"):
                j += 1
            out.append("<pre>" + html.escape("\n".join(lineas[i + 1:j])) + "</pre>")
            i = j + 1
            continue
        m = re.match(r"^(#{1,4})\s+(.*)", L)
        if m:
            n = min(len(m.group(1)) + 2, 5)
            out.append(f"<h{n}>{inline(m.group(2))}</h{n}>")
        elif L.startswith("|"):
            filas = []
            while i < len(lineas) and lineas[i].startswith("|"):
                if not re.match(r"^\|[\s:|-]+\|$", lineas[i]):
                    filas.append([c.strip() for c in lineas[i].strip().strip("|").split("|")])
                i += 1
            cab = "".join(f"<th>{inline(c)}</th>" for c in filas[0])
            cuerpo = "".join("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in f) + "</tr>" for f in filas[1:])
            out.append(f'<div class="scroll"><table class="md"><thead><tr>{cab}</tr></thead><tbody>{cuerpo}</tbody></table></div>')
            continue
        elif re.match(r"^\s*[-*]\s+", L):
            items = []
            while i < len(lineas) and re.match(r"^\s*[-*]\s+", lineas[i]):
                items.append(re.sub(r"^\s*[-*]\s+", "", lineas[i]))
                i += 1
            out.append("<ul>" + "".join(f"<li>{inline(x)}</li>" for x in items) + "</ul>")
            continue
        elif L.strip():
            par = [L]
            while i + 1 < len(lineas) and lineas[i + 1].strip() and not re.match(r"^(#|\||```|\s*[-*]\s)", lineas[i + 1]):
                i += 1
                par.append(lineas[i])
            out.append(f"<p>{inline(' '.join(par))}</p>")
        i += 1
    return "\n".join(out)


def leer_tabla(f):
    t = pd.read_csv(f, dtype=str, keep_default_na=False)
    def fmt(v):
        try:
            x = float(v)
            if v.strip().lstrip("-").isdigit():
                return v
            if x != 0 and abs(x) < 1e-4:
                return f"{x:.2e}"
            return f"{x:.4f}".rstrip("0").rstrip(".") if abs(x) < 1e6 else v
        except ValueError:
            return v
    return {"cols": list(t.columns), "rows": [[fmt(v) for v in r] for r in t.values.tolist()]}


def preparar_archivos():
    """Contenido de las carpetas N.º 1 y N.º 2 (de 06_recursos_dashboard.py) y de las salidas de la N.º 3."""
    sal = BASE / "salidas"
    con = json.loads(RUTA_RECURSOS.read_text(encoding="utf-8")) if RUTA_RECURSOS.exists() else {}
    figuras = []
    for f in sorted(sal.glob("figura*.png")):
        k, t = titulo_archivo(f.stem)
        figuras.append({"f": f.name, "svg": f.with_suffix(".svg").name if f.with_suffix(".svg").exists() else "", "k": k, "t": t})
    tablas = []
    for f in sorted(sal.glob("tabla*.csv"), key=lambda p: (int(re.search(r"\d+", p.stem).group()), p.stem)):
        k, t = titulo_archivo(f.stem)
        tablas.append({"id": f.stem, "k": k, "t": t, "csv": f.name, "tex": f.with_suffix(".tex").name if f.with_suffix(".tex").exists() else "", **leer_tabla(f)})
    pdf = {
        "articulo": enlace_si(C1 / f"Articulo - {AUTORA}" / f"Articulo - {AUTORA}.pdf"),
        "beamer": enlace_si(C1 / f"Beamer - {AUTORA}" / f"Beamer - {AUTORA}.pdf"),
        "poster": enlace_si(C1 / f"Póster - {AUTORA}" / f"Póster - {AUTORA}.pdf"),
        "posteres": [enlace_si(C1 / f"Pósteres en español - {AUTORA}" / f"Poster {n} - {AUTORA}.pdf") for n in range(1, 21)],
        "en": [enlace_si(C1 / f"Artículos en inglés - {AUTORA}" / f"Paper {n} ingles - {AUTORA}.pdf") for n in range(1, 21)],
        "es": [enlace_si(C1 / f"Artículos español - {AUTORA}" / f"Paper {n} español - {AUTORA}.pdf") for n in range(1, 21)],
    }
    for z in con.get("fuentes_typst", []):
        z["url"] = enlace_si(RAIZ / z["zip"])
        z["leeme_html"] = md_a_html(z.pop("leeme", "")) if z.get("leeme") else ""
    for c in con.get("inventario", []):
        for a in c["archivos"]:
            a["u"] = enlace(RAIZ / c["carpeta"] / a["r"])
    scripts = [{"f": f.name, "u": enlace(f), "kb": round(f.stat().st_size / 1024, 1),
                "lineas": len(f.read_text(encoding="utf-8", errors="replace").splitlines())}
               for f in sorted((BASE / "codigo").glob("*.py"))]
    docs = {}
    for nombre in ("README.md", "diccionario_variables.md"):
        f = BASE / nombre
        docs[nombre] = md_a_html(f.read_text(encoding="utf-8")) if f.exists() else ""
    return {"con": con, "figuras": figuras, "tablas": tablas, "pdf": pdf, "scripts": scripts, "docs": docs,
            "rutas": {"codigo": enlace(BASE / "codigo"), "datos": enlace(BASE / "datos_procesados" / "datos_procesados_2024200493L.csv"),
                      "readme": enlace(BASE / "README.md"), "dicc": enlace(BASE / "diccionario_variables.md"),
                      "log": enlace(BASE / "log_ejecucion.txt"), "req": enlace(BASE / "requirements.txt")}}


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
/* ---- v3: portada por grupos, estudio en rueda, antecedentes, productos, archivos ---- */
.meta-line{text-align:center;color:var(--mut);font-size:13px;margin:-18px auto 30px}
.grp{margin:0 0 40px}
.grp-h{display:grid;grid-template-columns:auto minmax(0,1fr);gap:16px;align-items:end;border-bottom:1px solid var(--rule);padding-bottom:12px;margin-bottom:18px}
.grp-h .n{font-family:Georgia,serif;font-size:44px;line-height:.9;color:var(--cu)}
.grp-h h2{font-size:24px;margin:0}
.grp-h p{margin:2px 0 0;color:var(--mut);font-size:13px}
.tile .ph{display:block;width:100%;aspect-ratio:1.18;object-fit:cover;object-position:top;border-radius:2px;background:var(--land)}
.tile .mos{display:grid;grid-template-columns:1fr 1fr;gap:4px;aspect-ratio:1.18;overflow:hidden;border-radius:2px}
.tile .mos img{width:100%;height:100%;object-fit:cover;object-position:top}
.chips{display:flex;flex-wrap:wrap;gap:6px}
.chip{font:inherit;font-size:12px;font-weight:500;border:1px solid var(--rule);background:var(--card);color:var(--ink);border-radius:20px;padding:5px 12px;cursor:pointer;min-height:32px}
.chip.on{background:var(--btn);color:var(--btnink);border-color:var(--btn)}
span.chip{cursor:default;min-height:0;padding:3px 10px}
.study{display:grid;grid-template-columns:minmax(0,.95fr) minmax(0,1.15fr);gap:28px;align-items:start}
.wheelcol{position:sticky;top:76px;display:flex;flex-direction:column;align-items:center;gap:14px}
.wheel{width:100%;max-width:470px;aspect-ratio:1;position:relative}
.wheel svg{position:absolute;inset:0;width:100%;height:100%;overflow:visible}
.wheel .node{cursor:pointer}
.wheel .node circle{transition:fill .25s,stroke .25s}
.wheel .node text{stroke:none}
.wheel .node:hover circle.c{stroke:var(--cu)}
.wctrl{display:flex;gap:8px}
.wctrl button{font:inherit;font-size:18px;width:44px;height:44px;border-radius:50%;border:1px solid var(--rule);background:var(--card);color:var(--ink);cursor:pointer}
.wctrl button:hover{border-color:var(--cu);color:var(--cu)}
.spanel{padding:26px 28px;max-height:calc(100vh - 110px);overflow:auto}
.spanel .kick{text-transform:uppercase;letter-spacing:.08em}
.spanel h2{font-size:30px;margin:4px 0 14px}
.spanel h3{font-size:19px;margin:22px 0 8px;color:var(--cu)}
.spanel p{margin:0 0 12px;text-align:justify;hyphens:auto}
.callout{border-left:3px solid var(--cu);background:color-mix(in srgb,var(--cu) 7%,transparent);padding:14px 16px;border-radius:0 6px 6px 0;margin:4px 0 18px}
.callout .l{font-size:11px;font-weight:700;letter-spacing:.08em;text-transform:uppercase;color:var(--cu);margin-bottom:4px}
.callout p{margin:0;font-family:Georgia,serif;font-size:17px;line-height:1.45;text-align:left}
.callout ol{margin:6px 0 0;padding-left:20px;font-size:14px}
.abs{font-style:italic;color:var(--mut)}
.btnrow{display:flex;flex-wrap:wrap;gap:8px;margin:16px 0 4px}
.lbtn{display:inline-flex;align-items:center;gap:6px;font:inherit;font-size:12px;font-weight:700;color:var(--ink);background:var(--card);border:1px solid var(--rule);border-radius:6px;padding:7px 12px;text-decoration:none;cursor:pointer;min-height:34px;white-space:nowrap}
.lbtn:hover{border-color:var(--cu);color:var(--cu)}
.lbtn.dark{background:var(--btn);color:var(--btnink);border-color:var(--btn)}
.lbtn.dark:hover{color:var(--btnink);opacity:.88}
.pages{display:grid;grid-auto-flow:column;grid-auto-columns:120px;gap:10px;overflow-x:auto;padding:10px 2px 8px;scroll-snap-type:x mandatory}
.pages button{border:1px solid var(--rule);background:#fff;padding:0;cursor:zoom-in;border-radius:3px;scroll-snap-align:start}
.pages img{display:block;width:100%;aspect-ratio:.707;object-fit:cover;border-radius:3px}
.pages span{display:block;font-size:11px;color:var(--mut);padding:3px 0;text-align:center;background:var(--card)}
.tbar{display:flex;flex-wrap:wrap;gap:12px;align-items:center;margin:0 0 14px}
.search{flex:1 1 260px;font:inherit;font-size:16px;color:var(--ink);background:var(--card);border:1px solid var(--rule);border-radius:6px;padding:9px 12px;min-height:44px}
.count{font-size:13px;color:var(--mut)}
.ant{display:grid;grid-template-columns:84px minmax(0,1fr) 40px;gap:16px;align-items:start;padding:16px 18px;border-bottom:1px solid var(--rule)}
.ant:last-child{border-bottom:0}
.ant>img{width:84px;aspect-ratio:.75;object-fit:cover;object-position:top;border:1px solid var(--rule);border-radius:2px;cursor:zoom-in;background:#fff}
.ant h3{font-size:18px;margin:2px 0 2px;line-height:1.3}
.ant .en{margin:0;color:var(--mut);font-size:13px;font-style:italic}
.ant .meta{margin:6px 0 0;font-size:13px}
.ant .kick{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.ltag{display:inline-block;font-size:11px;font-weight:700;padding:2px 9px;border-radius:10px;background:color-mix(in srgb,var(--pat) 14%,transparent);color:var(--pat)}
.plus{font:inherit;font-size:22px;line-height:1;width:40px;height:40px;border-radius:50%;border:1px solid var(--rule);background:var(--card);color:var(--ink);cursor:pointer}
.plus:hover{border-color:var(--cu);color:var(--cu)}
.ax{grid-column:2/4;padding-top:6px}
.tabs{display:flex;flex-wrap:wrap;gap:0;border-bottom:1px solid var(--rule);margin-bottom:12px}
.tabs button{font:inherit;font-size:13px;font-weight:500;border:0;border-bottom:2px solid transparent;background:none;color:var(--mut);padding:8px 12px;cursor:pointer;min-height:38px}
.tabs button.on{color:var(--ink);border-bottom-color:var(--cu)}
.ficha{display:grid;grid-template-columns:150px minmax(0,1fr);gap:6px 16px;font-size:14px;margin:0}
.ficha dt{margin:0;color:var(--mut);font-size:12px;padding-top:2px}
.ficha dd{margin:0}
.psec{display:grid;grid-template-columns:minmax(0,1fr) 180px;gap:18px}
.psec h4{font-family:Georgia,serif;font-weight:400;font-size:15px;margin:12px 0 2px}
.psec h4 small{color:var(--cu);font-family:"DM Sans",sans-serif;font-weight:700;margin-right:6px}
.psec p{margin:0;font-size:13.5px}
.psec img{width:100%;border:1px solid var(--rule);border-radius:3px;cursor:zoom-in;position:sticky;top:76px}
.apa{font-size:14px;padding-left:28px;text-indent:-28px}
.slides{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:14px}
.slide{border:1px solid var(--rule);border-radius:4px;background:var(--card);padding:0;cursor:zoom-in;text-align:left;font:inherit;color:var(--ink);overflow:hidden}
.slide img{display:block;width:100%;aspect-ratio:16/9;object-fit:cover;background:#fff}
.slide span{display:block;padding:8px 10px;font-size:13px}
.slide span b{color:var(--cu);margin-right:6px}
.prod{display:grid;grid-template-columns:220px minmax(0,1fr);gap:24px;align-items:start}
.prod>img,.prod>button img{width:100%;border:1px solid var(--rule);border-radius:3px;background:#fff}
.prod>button{padding:0;border:0;background:none;cursor:zoom-in}
.posters{display:grid;grid-template-columns:repeat(auto-fill,minmax(120px,1fr));gap:10px}
.posters button{padding:0;border:1px solid var(--rule);border-radius:3px;background:#fff;cursor:zoom-in;overflow:hidden}
.posters img{display:block;width:100%;aspect-ratio:.707;object-fit:cover;object-position:top}
.posters span{display:block;font-size:11px;padding:4px;background:var(--card);color:var(--mut)}
.sec-h{display:flex;justify-content:space-between;gap:12px;align-items:end;flex-wrap:wrap;margin:34px 0 12px}
.sec-h h2{font-size:24px;margin:0}
.sec-h p{margin:2px 0 0;color:var(--mut);font-size:13px}
.figs{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px}
.figc{border:1px solid var(--rule);border-radius:4px;background:var(--card);overflow:hidden;display:flex;flex-direction:column}
.figc button{padding:0;border:0;background:#fff;cursor:zoom-in}
.figc img{display:block;width:100%;aspect-ratio:1.45;object-fit:contain;background:#fff}
.figc .tx{padding:10px 12px 12px;display:flex;flex-direction:column;gap:6px;flex:1}
.figc .tx b{font-size:11px;color:var(--cu);letter-spacing:.06em;text-transform:uppercase}
.figc .tx span{font-family:Georgia,serif;font-size:15px;line-height:1.3;flex:1}
.figc .lk{display:flex;gap:6px}
.tlay{display:grid;grid-template-columns:270px minmax(0,1fr);gap:18px;align-items:start}
.tlist{max-height:70vh;overflow:auto;border:1px solid var(--rule);border-radius:6px;background:var(--card)}
.tlist button{display:block;width:100%;text-align:left;font:inherit;font-size:13px;border:0;border-bottom:1px solid var(--rule);background:none;color:var(--ink);padding:9px 12px;cursor:pointer}
.tlist button b{display:block;font-size:11px;color:var(--mut)}
.tlist button.on{background:color-mix(in srgb,var(--cu) 10%,transparent)}
.tlist button.on b{color:var(--cu)}
.tview table td,.tview table th{text-align:left;white-space:normal;vertical-align:top;cursor:default;min-width:70px}
.tview table td.n{text-align:right;white-space:nowrap}
.tview tbody tr{cursor:default}
.tview .scroll{max-height:68vh;overflow:auto}
.tview thead th{position:sticky;top:0;background:var(--card)}
.steps{display:grid;gap:0}
.step{display:grid;grid-template-columns:64px minmax(0,1fr) auto;gap:16px;padding:18px 0;border-bottom:1px solid var(--rule);align-items:start}
.step .sn{font-family:Georgia,serif;font-size:34px;color:var(--cu);line-height:1}
.step h3{font-size:18px;margin:0 0 4px}
.step p{margin:0;color:var(--mut);font-size:14px}
.step .io{font-size:12px;margin-top:6px;color:var(--ink)}
.step code,.doc p code,.doc li code,.doc p a,.doc li a{overflow-wrap:anywhere}
.step code,.doc code,.zipc code{font-size:12px;background:color-mix(in srgb,var(--stone) 18%,transparent);padding:1px 5px;border-radius:3px}
details.box{margin-top:14px}
details.box>summary{cursor:pointer;padding:16px 20px;font-family:Georgia,serif;font-size:18px;list-style:none;display:flex;justify-content:space-between;gap:10px}
details.box>summary::after{content:"+";font-family:"DM Sans";font-size:20px;color:var(--mut)}
details.box[open]>summary::after{content:"–"}
details.box>summary small{display:block;font-family:"DM Sans";font-size:12px;color:var(--mut)}
.doc{padding:0 22px 20px;font-size:14px}
.doc h3,.doc h4,.doc h5{font-family:Georgia,serif;font-weight:400;margin:20px 0 6px}
.doc h3{font-size:22px}.doc h4{font-size:18px;color:var(--cu)}.doc h5{font-size:15px}
.doc pre{background:color-mix(in srgb,var(--stone) 14%,transparent);padding:12px;border-radius:6px;overflow:auto;font-size:12px;white-space:pre}
.doc table.md td,.doc table.md th{text-align:left;font-variant-numeric:normal;vertical-align:top;cursor:default;white-space:normal;min-width:90px}
.doc ul{padding-left:20px}
.zips{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px}
.zipc{padding:18px}
.zipc h3{font-size:20px;margin:0 0 2px}
.zipc .s{font-size:12px;color:var(--mut)}
.flist{font-size:12px;max-height:240px;overflow:auto;margin:8px 0 0;padding:0;list-style:none;border-top:1px solid var(--rule)}
.flist li{display:flex;justify-content:space-between;gap:8px;padding:5px 0;border-bottom:1px solid var(--rule)}
.flist li a{color:var(--ink);text-decoration:none;overflow-wrap:anywhere}
.flist li a:hover{color:var(--cu)}
.flist li span{color:var(--mut);white-space:nowrap}
.inv{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px}
.inv .box{padding:16px}
.inv h3{font-size:17px;margin:0}
.inv .big{font-family:Georgia,serif;font-size:30px}
.inv details{margin-top:6px;font-size:13px}
.inv summary{cursor:pointer;padding:4px 0;color:var(--ink)}
.inv summary span{color:var(--mut)}
#lb{position:fixed;inset:0;z-index:50;background:rgba(18,16,14,.92);display:none;flex-direction:column;align-items:center;justify-content:center;padding:52px 16px 16px}
#lb.on{display:flex}
#lb img{max-width:min(1200px,100%);max-height:calc(100vh - 140px);object-fit:contain;background:#fff;border-radius:2px}
#lb .cap{color:#eee;font-size:14px;margin-top:10px;text-align:center;max-width:900px}
#lb .cap a{color:#f0c08e}
#lb button{position:absolute;font:inherit;background:rgba(255,255,255,.12);color:#fff;border:0;border-radius:50%;width:46px;height:46px;font-size:22px;cursor:pointer}
#lb .x{top:10px;right:12px}
#lb .pv{left:12px;top:50%}
#lb .nx{right:12px;top:50%}
.nlinks a.hm{display:inline}
@media(max-width:900px){.study,.tlay{grid-template-columns:minmax(0,1fr)}.wheelcol{position:static}.spanel{max-height:none}.figs,.zips,.inv{grid-template-columns:repeat(2,minmax(0,1fr))}.tlist{max-height:240px}.psec{grid-template-columns:minmax(0,1fr)}.psec img{display:none}}
@media(max-width:600px){.figs,.zips,.inv{grid-template-columns:minmax(0,1fr)}.ant{grid-template-columns:60px minmax(0,1fr) 40px;gap:12px;padding:14px 12px}.ant>img{width:60px}.ax{grid-column:1/4}.ficha{grid-template-columns:minmax(0,1fr)}.ficha dd{margin-bottom:6px}.prod{grid-template-columns:minmax(0,1fr)}.prod>img,.prod>button{max-width:260px}.spanel{padding:18px}.spanel h2{font-size:25px}.step{grid-template-columns:44px minmax(0,1fr)}.step .sn{font-size:26px}.step>a{grid-column:2}.nlinks a.hm{display:none}.grp-h .n{font-size:34px}.wctrl button{width:40px;height:40px}}
</style>
</head>
<body>
<nav class="gut"><div class="in">
  <a class="logo" href="#inicio">Nils G. Chavez</a>
  <div class="ntitle">Apalancamiento minero</div>
  <div class="nlinks"><a href="#inicio" data-nav="inicio">Inicio</a><a class="hm" href="#investigacion" data-nav="investigacion">Investigación</a><a class="hm" href="#mapa" data-nav="mapa">Panel</a><a class="hm" href="#figuras" data-nav="figuras">Archivos</a><a href="#acerca" data-nav="acerca">Acerca de</a></div>
</div></nav>

<main class="gut">

<!-- ================= PORTADA ================= -->
<section class="page" id="p-inicio">
  <h1 class="hero-title">Apalancamiento y rentabilidad</h1>
  <p class="lead">Las mineras peruanas a través de la identidad DuPont, 2000–2025. Todo el trabajo de la Unidad II en un solo lugar: el artículo y sus antecedentes, el panel de 17 empresas y 1489 trimestres, y los archivos que lo producen.</p>
  <p class="meta-line">Nils Georgia Chavez Vilchez · Finanzas I (055D) · UNCP 2026-II · Tema N.º 87</p>
  <div class="grp"><div class="grp-h"><span class="n">01</span><div><h2>La investigación</h2><p>Carpeta N.º 1 Productos: artículo, 20 antecedentes con sus pósteres, beamer y póster</p></div></div><div class="cards" id="cardsInv"></div></div>
  <div class="grp"><div class="grp-h"><span class="n">02</span><div><h2>Panel interactivo</h2><p>Carpeta N.º 3: la base de datos explorada por empresa y por año</p></div></div><div class="cards" id="cardsPan"></div></div>
  <div class="grp"><div class="grp-h"><span class="n">03</span><div><h2>Archivos del trabajo</h2><p>Carpetas N.º 2 y N.º 3: figuras, tablas, fuentes Typst, código y datos</p></div></div><div class="cards" id="cardsArc"></div></div>
</section>

<!-- ================= INVESTIGACIÓN (rueda) ================= -->
<section class="page" id="p-investigacion">
  <a class="crumb" href="#inicio">‹ &nbsp;Inicio</a>
  <h1 style="max-width:30ch">Apalancamiento y rentabilidad de las mineras peruanas: una descomposición DuPont con datos de panel, 2000–2025</h1>
  <div class="study">
    <div class="wheelcol">
      <div class="wheel" id="wheel"></div>
      <div class="wctrl"><button id="wPrev" aria-label="Sección anterior">‹</button><button id="wReset" aria-label="Volver al inicio">⟲</button><button id="wNext" aria-label="Sección siguiente">›</button></div>
      <div class="btnrow" style="justify-content:center;margin:0"><a class="lbtn dark" data-pdf="articulo" target="_blank">Artículo PDF ↓</a><a class="lbtn" href="#productos">Beamer y póster</a></div>
    </div>
    <article class="box spanel" id="spanel"></article>
  </div>
  <div class="chart" style="margin-top:22px">
    <div class="ch"><div><h3>Las páginas del artículo</h3><small id="pagN">Toca una página para verla en grande</small></div></div>
    <div class="pages" id="pages"></div>
  </div>
  <div class="foot"><a class="btn" href="#antecedentes">Ver los 20 antecedentes &nbsp;→</a><a class="ext" href="__REPO__" target="_blank" rel="noopener">Repositorio ↗</a></div>
</section>

<!-- ================= ANTECEDENTES ================= -->
<section class="page" id="p-antecedentes">
  <a class="crumb" href="#inicio">‹ &nbsp;Inicio</a>
  <h1>Veinte estudios que sostienen la investigación</h1>
  <p class="expl" style="margin-top:-8px">Cada ficha une la matriz de antecedentes (tabla01) con el póster en español que se hizo de cada artículo. Abre una ficha con + para ver el resumen, el póster por secciones y la referencia, y los enlaces al artículo original en inglés y a su versión en español.</p>
  <div class="tbar"><input class="search" id="antQ" type="search" placeholder="Buscar autor, título, revista o método"><span class="count" id="antN"></span></div>
  <div class="chips" id="antL" style="margin-bottom:16px"></div>
  <div class="box" id="antList"></div>
  <div class="foot"><a class="btn" href="#productos">Ver los productos &nbsp;→</a><a class="ext" href="__REPO__" target="_blank" rel="noopener">Repositorio ↗</a></div>
</section>

<!-- ================= PRODUCTOS ================= -->
<section class="page" id="p-productos">
  <a class="crumb" href="#inicio">‹ &nbsp;Inicio</a>
  <h1>Artículo, beamer y póster</h1>
  <div class="box pad prod">
    <button data-lbk="articulo" data-i="0"><img id="prodCover" alt="Portada del artículo"></button>
    <div>
      <div class="kick">ARTÍCULO CIENTÍFICO</div>
      <h2 style="font-size:24px;margin:4px 0 8px">Apalancamiento y rentabilidad de las mineras peruanas</h2>
      <p class="expl" style="margin:0 0 10px" id="prodArt"></p>
      <div class="chips" id="prodKw"></div>
      <div class="btnrow"><a class="lbtn dark" data-pdf="articulo" target="_blank">Artículo PDF ↓</a><a class="lbtn" href="#investigacion">Leer por secciones →</a></div>
    </div>
  </div>
  <div class="sec-h"><div><h2>Presentación (beamer)</h2><p>Diez diapositivas para la exposición. Toca una para verla en grande.</p></div><a class="lbtn" data-pdf="beamer" target="_blank">Beamer PDF ↓</a></div>
  <div class="slides" id="slides"></div>
  <div class="sec-h"><div><h2>Póster de la investigación</h2><p>Formato A0, resume pregunta, datos, método y resultados.</p></div><a class="lbtn" data-pdf="poster" target="_blank">Póster PDF ↓</a></div>
  <div class="box pad prod"><button data-lbk="poster" data-i="0"><img id="prodPoster" alt="Póster de la investigación"></button><div id="prodPosterTx"></div></div>
  <div class="sec-h"><div><h2>Pósteres de los antecedentes</h2><p>Uno por cada artículo revisado, en español.</p></div><a class="lbtn" href="#antecedentes">Ver fichas →</a></div>
  <div class="posters" id="posters"></div>
  <div class="foot"><a class="btn" href="#mapa">Ir al panel interactivo &nbsp;→</a><a class="ext" href="__REPO__" target="_blank" rel="noopener">Repositorio ↗</a></div>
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
  <div class="foot"><a class="btn" href="#figuras">Ver figuras y tablas &nbsp;→</a><a class="ext" href="__REPO__" target="_blank" rel="noopener">Repositorio ↗</a></div>
</section>

<!-- ================= FIGURAS Y TABLAS ================= -->
<section class="page" id="p-figuras">
  <a class="crumb" href="#inicio">‹ &nbsp;Inicio</a>
  <h1>Figuras y tablas del análisis</h1>
  <p class="expl" style="margin-top:-8px">Las 15 figuras y 28 tablas que escribe <code>codigo/04_analisis.py</code> en la carpeta <code>salidas/</code>. Cada una se abre aquí y enlaza a su archivo (PNG y SVG; CSV y TEX).</p>
  <div class="seg" id="segFT" style="margin-bottom:16px"><button data-v="f" class="on">Figuras</button><button data-v="t">Tablas</button></div>
  <div id="vF"><div class="figs" id="figs"></div></div>
  <div id="vT" hidden>
    <div class="tlay">
      <div class="tlist" id="tlist"></div>
      <div class="box pad tview"><div class="ch"><div><div class="kick" id="tK"></div><h3 id="tT" style="font-size:20px"></h3></div><div class="btnrow" style="margin:0" id="tLinks"></div></div><div id="tBody" style="margin-top:12px"></div></div>
    </div>
  </div>
  <div class="foot"><a class="btn" href="#desarrollo">Ver el desarrollo (Typst) &nbsp;→</a><a class="ext" href="__REPO__" target="_blank" rel="noopener">Repositorio ↗</a></div>
</section>

<!-- ================= DESARROLLO (carpeta 2) ================= -->
<section class="page" id="p-desarrollo">
  <a class="crumb" href="#inicio">‹ &nbsp;Inicio</a>
  <h1>Desarrollo: las fuentes de cada producto</h1>
  <p class="expl" style="margin-top:-8px">La carpeta N.º 2 guarda, en zips, el código Typst con el que se compilaron el artículo, el beamer, el póster y los 20 pósteres de antecedentes. Cada zip trae su LEEME con las instrucciones de compilación.</p>
  <div class="zips" id="zips"></div>
  <div class="sec-h"><div><h2>Fuentes de los pósteres de antecedentes</h2><p id="zpN"></p></div></div>
  <div class="box pad"><ul class="flist" id="zpList" style="max-height:none;border-top:0"></ul></div>
  <div class="foot"><a class="btn" href="#codigo">Ver base de datos y código &nbsp;→</a><a class="ext" href="__REPO__" target="_blank" rel="noopener">Repositorio ↗</a></div>
</section>

<!-- ================= CÓDIGO Y DATOS (carpeta 3) ================= -->
<section class="page" id="p-codigo">
  <a class="crumb" href="#inicio">‹ &nbsp;Inicio</a>
  <h1>Base de datos y código</h1>
  <div class="box pad">
    <div class="kpis" id="cKpi"></div>
    <div class="steps" id="steps"></div>
  </div>
  <div class="g2" style="margin-top:16px">
    <div class="chart"><div class="ch"><div><h3>Fuentes de datos</h3><small>tabla26</small></div></div><div id="fuentes"></div></div>
    <div class="chart"><div class="ch"><div><h3>Auditoría de calidad</h3><small>tabla05</small></div></div><div class="mrows" id="audit"></div></div>
  </div>
  <details class="box"><summary><span>README de la carpeta N.º 3<small>Base obtenida, tratamiento, fuentes, orden de ejecución, modelo y citas</small></span></summary><div class="doc" id="docReadme"></div></details>
  <details class="box"><summary><span>Diccionario de variables<small>Las 47 columnas de la base, con unidad, fuente y endpoint</small></span></summary><div class="doc" id="docDicc"></div></details>
  <div class="sec-h"><div><h2>Inventario de la entrega</h2><p>Todos los archivos de las tres carpetas, con enlace a cada uno.</p></div></div>
  <div class="inv" id="inv"></div>
  <div class="foot"><a class="btn" href="#inicio">Volver al inicio &nbsp;→</a><a class="ext" href="__REPO__" target="_blank" rel="noopener">Repositorio ↗</a></div>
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
      <dt>Entrega</dt><dd>N.º 1 Productos (artículo, beamer, póster, 20 pósteres y 40 artículos de antecedentes) · N.º 2 Desarrollo (fuentes Typst) · N.º 3 Base de datos y código</dd>
    </dl>
  </div>
</section>
</main>
<footer class="gut">Generado por codigo/05_dashboard.py (con los recursos de codigo/06_recursos_dashboard.py) a partir de las tres carpetas de la entrega. Las razones usan los valores originales sin winsorizar; con patrimonio negativo el ROE queda vacío.</footer>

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


// ================= v3: carpetas N.º 1, 2 y 3 =================
const A = __ARCHIVOS__;
const CON = A.con || {}, ART = CON.articulo || {secciones:[]}, ANT = CON.antecedentes || [], RS = "dashboard_recursos/";
const img = (f, alt="") => f? `<img src="${RS}${esc(f)}" alt="${esc(alt)}" loading="lazy">` : "";
const kb = v => v>=1024? f(v/1024,1)+" MB" : f(v,0)+" KB";
document.querySelectorAll("[data-pdf]").forEach(a=>{ const u=A.pdf[a.dataset.pdf]; if(u) a.href=u; else a.style.display="none"; });

// ---------- visor de imágenes ----------
const LB = {items:[], i:0};
document.body.insertAdjacentHTML("beforeend", `<div id="lb" role="dialog" aria-modal="true"><button class="x" aria-label="Cerrar">×</button><button class="pv" aria-label="Anterior">‹</button><img alt=""><div class="cap"></div><button class="nx" aria-label="Siguiente">›</button></div>`);
const lbEl = $("lb");
function lbShow(){ const it=LB.items[LB.i]; lbEl.querySelector("img").src=it.src; lbEl.querySelector(".cap").innerHTML=esc(it.cap||"")+(it.href?` · <a href="${it.href}" target="_blank" rel="noopener">abrir archivo ↗</a>`:"")+(LB.items.length>1?` · ${LB.i+1}/${LB.items.length}`:""); lbEl.querySelector(".pv").style.display=lbEl.querySelector(".nx").style.display=LB.items.length>1?"":"none"; }
function lb(items,i){ LB.items=items; LB.i=i||0; lbShow(); lbEl.classList.add("on"); }
lbEl.querySelector(".x").onclick=()=>lbEl.classList.remove("on");
lbEl.onclick=e=>{ if(e.target===lbEl) lbEl.classList.remove("on"); };
lbEl.querySelector(".pv").onclick=()=>{ LB.i=(LB.i-1+LB.items.length)%LB.items.length; lbShow(); };
lbEl.querySelector(".nx").onclick=()=>{ LB.i=(LB.i+1)%LB.items.length; lbShow(); };
document.addEventListener("keydown",e=>{ if(!lbEl.classList.contains("on")) return; if(e.key==="Escape") lbEl.classList.remove("on"); if(e.key==="ArrowLeft") lbEl.querySelector(".pv").click(); if(e.key==="ArrowRight") lbEl.querySelector(".nx").click(); });
const GAL = {
  articulo: () => (ART.paginas_img||[]).map((p,i)=>({src:RS+p, cap:`Artículo, página ${i+1} de ${ART.paginas_img.length}`, href:A.pdf.articulo})),
  beamer: () => (CON.beamer||[]).map(b=>({src:RS+b.img, cap:`Diapositiva ${b.n}: ${b.titulo}`, href:A.pdf.beamer})),
  poster: () => CON.poster_img? [{src:RS+CON.poster_img, cap:"Póster de la investigación", href:A.pdf.poster}] : [],
  posteres: () => ANT.map(p=>({src:RS+p.poster_img, cap:`Póster ${p.n}: ${p.titulo_es}`, href:A.pdf.posteres[p.n-1]})),
  figuras: () => A.figuras.map(x=>({src:x.f, cap:`${x.k}. ${x.t}`, href:x.svg||x.f}))
};
document.addEventListener("click",e=>{ const b=e.target.closest("[data-lbk]"); if(!b) return; e.preventDefault(); const g=GAL[b.dataset.lbk](); if(g.length) lb(g,+b.dataset.i||0); });

// ---------- tarjetas de la portada ----------
const P4 = ANT.slice(0,4).map(p=>p.portada_img||p.poster_img);
const TILES_INV = [
  ["investigacion","El artículo, sección por sección","Pregunta, hipótesis, método, resultados y conclusiones", ART.paginas_img&&ART.paginas_img[0]? `<img class="ph" src="${RS}${ART.paginas_img[0]}" alt="">` : tileArt("hipotesis")],
  ["antecedentes","Los 20 antecedentes","Fichas buscables con póster, artículo y versión en español", P4.length? `<div class="mos">${P4.map(s=>`<img src="${RS}${s}" alt="">`).join("")}</div>` : tileArt("empresas")],
  ["productos","Beamer y póster","Las diapositivas de la exposición y el póster A0", CON.beamer&&CON.beamer[0]? `<img class="ph" src="${RS}${CON.beamer[0].img}" alt="" style="object-position:center">` : tileArt("dupont")]
];
const svgArt = k => {
  const bg="var(--land)";
  if(k==="desarrollo") return `<svg viewBox="0 0 320 272" preserveAspectRatio="xMidYMid slice"><rect width="320" height="272" fill="${bg}"/>${[0,1,2].map(i=>`<g transform="translate(${44+i*84},${70+i*18})"><rect width="78" height="96" rx="4" fill="var(--card)" stroke="var(--stone)"/><rect x="26" y="0" width="26" height="96" fill="var(--cu2)" opacity=".7"/><rect x="31" y="40" width="16" height="16" rx="2" fill="var(--cu)"/><text x="39" y="118" text-anchor="middle" style="font:13px Georgia;fill:var(--ink);stroke:none">${["artículo","beamer","póster"][i]}</text></g>`).join("")}<text x="160" y="250" text-anchor="middle" style="font:15px Georgia;fill:var(--mut);stroke:none">.typ → .pdf</text></svg>`;
  return `<svg viewBox="0 0 320 272" preserveAspectRatio="xMidYMid slice"><rect width="320" height="272" fill="${bg}"/>${["01 extracción API","02 scraping SMV","03 limpieza","04 análisis","05 dashboard"].map((t,i)=>`<g transform="translate(40,${36+i*42})"><circle cx="14" cy="14" r="14" fill="${i===4?'var(--cu)':'var(--card)'}" stroke="var(--cu)"/><text x="14" y="18" text-anchor="middle" style="font:700 11px 'DM Sans';fill:${i===4?'#fff':'var(--cu)'};stroke:none">${t.slice(0,2)}</text><text x="40" y="19" style="font:15px Georgia;fill:var(--ink);stroke:none">${t.slice(3)}</text>${i<4?'<line x1="14" y1="28" x2="14" y2="42" stroke="var(--stone)"/>':''}</g>`).join("")}</svg>`;
};
const TILES_ARC = [
  ["figuras","Figuras y tablas","15 figuras y 28 tablas del análisis", A.figuras.length? `<img class="ph" src="${A.figuras.find(x=>/figura13/.test(x.f))?.f||A.figuras[0].f}" alt="" style="object-fit:contain;background:#fff">` : tileArt("estructura")],
  ["desarrollo","Desarrollo en Typst","Fuentes del artículo, beamer y pósteres (carpeta N.º 2)", svgArt("desarrollo")],
  ["codigo","Base de datos y código","Flujo 01–06, fuentes, diccionario e inventario", svgArt("codigo")]
];
const tileHtml = (k,t,s,art) => `<a class="tile" href="#${k}">${art}<div class="tt"><span>${t}<small>${s}</small></span><span class="arrow">→</span></div></a>`;

// ---------- rueda del artículo ----------
const SEC = (()=>{
  const by = t => ART.secciones.find(s=>s.t.toLowerCase().startsWith(t));
  const out = [{k:"resumen", t:"Resumen"}];
  [["introducción","introduccion","Introducción"],["antecedentes","antecedentes","Antecedentes"],["materiales","metodos","Materiales y métodos"],["resultados","resultados","Resultados"],["discusión","discusion","Discusión"],["conclusiones","conclusiones","Conclusiones"]].forEach(([b,k,t])=>{ const s=by(b); if(s) out.push({k,t,s}); });
  const anexos = ART.secciones.filter(s=>/^(declaración|anexo)/i.test(s.t));
  if(anexos.length) out.push({k:"anexo", t:"Anexos", anexos});
  return out;
})();
const W = {i:0, rot:0, anim:null};
const parrafos = s => s.subs.map(sb=>(sb.t?`<h3>${esc(sb.t)}</h3>`:"")+sb.p.map(p=>`<p>${esc(p)}</p>`).join("")).join("");
function panel(){
  const s = SEC[W.i]; let h = `<div class="kick">Sección ${W.i+1} de ${SEC.length}</div><h2>${esc(s.t)}</h2>`;
  if(s.k==="resumen"){
    h += `<p>${esc(ART.resumen||"")}</p>`;
    if(ART.palabras_clave&&ART.palabras_clave.length) h += `<div class="chips" style="margin:4px 0 16px">${ART.palabras_clave.map(k=>`<span class="chip">${esc(k)}</span>`).join("")}${ART.jel?`<span class="chip">JEL: ${esc(ART.jel)}</span>`:""}</div>`;
    if(ART.abstract) h += `<h3>Abstract</h3><p class="abs">${esc(ART.abstract)}</p>`;
  } else if(s.k==="introduccion"){
    if(ART.pregunta) h += `<div class="callout"><div class="l">Pregunta de investigación</div><p>${esc(ART.pregunta)}</p></div>`;
    h += parrafos(s.s);
    if(ART.objetivo) h += `<div class="callout"><div class="l">Objetivo general</div><p>${esc(ART.objetivo)}</p>${ART.especificos&&ART.especificos.length?`<div class="l" style="margin-top:10px">Objetivos específicos</div><ol>${ART.especificos.map(o=>`<li>${esc(o)}</li>`).join("")}</ol>`:""}</div>`;
  } else if(s.k==="resultados"){
    const sh = R.shapley.find(x=>x.c==="Margen neto");
    h += `<div class="kpis" style="margin-bottom:14px">${[["Margen en Var(ΔROE)", sh?f(sh.v)+" %":"–", "Shapley, H3"],["β ln(cobre)", f(R.H2.b,2), "H2, p < 0,001"],["β pasivo/patrimonio", f(R.H1.b,2), "H1 no se rechaza"],["Granger ROE → apal.", "p = "+f(R.H4.p,3), "H4"]].map(k=>`<div class="kpi"><div class="l">${k[0]}</div><div class="v">${k[1]}</div><div class="c">${k[2]}</div></div>`).join("")}</div>`;
    h += parrafos(s.s) + `<div class="btnrow"><a class="lbtn dark" href="#dupont">Factores DuPont →</a><a class="lbtn" href="#hipotesis">Hipótesis</a><a class="lbtn" href="#estructura">Estructura financiera</a><a class="lbtn" href="#figuras">Figuras y tablas</a></div>`;
  } else if(s.k==="anexo"){
    h += s.anexos.map(a=>`<h3>${esc(a.t)}</h3>`+parrafos(a)).join("");
  } else {
    h += parrafos(s.s);
    if(s.k==="antecedentes") h += `<div class="btnrow"><a class="lbtn dark" href="#antecedentes">Ver las 20 fichas →</a></div>`;
    if(s.k==="metodos") h += `<div class="btnrow"><a class="lbtn dark" href="#codigo">Ver el flujo de código →</a><a class="lbtn" href="#mapa">Mapa de las 17 mineras</a></div>`;
  }
  const n = SEC[(W.i+1)%SEC.length];
  h += `<div class="btnrow" style="justify-content:flex-end;border-top:1px solid var(--rule);padding-top:14px;margin-top:18px"><button class="lbtn" data-wgo="${(W.i+1)%SEC.length}">Siguiente: ${esc(n.t)} ›</button></div>`;
  const sp = $("spanel"); sp.innerHTML = h; sp.scrollTop = 0;
  sp.querySelectorAll("[data-wgo]").forEach(b=>b.onclick=()=>irSec(+b.dataset.wgo));
}
function rueda(){
  const el=$("wheel"), S=el.clientWidth; if(S<50) return;
  const c=S/2, R0=S*(S<440?.30:.36), rn=Math.max(20,S*(S<440?.068:.075)), n=SEC.length;
  let g=`<circle cx="${c}" cy="${c}" r="${R0}" fill="none" stroke="var(--rule)" stroke-width="1.5"/><circle cx="${c}" cy="${c}" r="${R0*.52}" fill="var(--card)" stroke="var(--rule)"/>`;
  g+=`<text x="${c}" y="${c-8}" text-anchor="middle" style="font:${S<380?15:19}px Georgia;fill:var(--ink);stroke:none">Apalancamiento</text><text x="${c}" y="${c+16}" text-anchor="middle" style="font:${S<380?15:19}px Georgia;fill:var(--ink);stroke:none">y rentabilidad</text><text x="${c}" y="${c+36}" text-anchor="middle" style="font:11px 'DM Sans';fill:var(--mut);stroke:none">DuPont · 2000–2025</text>`;
  const a0 = W.rot;
  g+=`<line x1="${c+R0*.52}" y1="${c}" x2="${c+R0-rn}" y2="${c}" stroke="var(--cu)" stroke-width="2"/>`;
  SEC.forEach((s,i)=>{
    const a=(i*360/n - a0)*Math.PI/180, x=c+R0*Math.cos(a), y=c+R0*Math.sin(a), on=i===W.i;
    const lx=c+(R0+rn+10)*Math.cos(a), ly=c+(R0+rn+10)*Math.sin(a), cs=Math.cos(a);
    const anc = Math.abs(cs)<.3? "middle" : cs>0? "start" : "end";
    const dy = Math.abs(cs)<.3? (Math.sin(a)>0? 12 : -2) : 4;
    const words = s.t.split(" "); const lines = s.t.length>13&&words.length>1? [words.slice(0,Math.ceil(words.length/2)).join(" "), words.slice(Math.ceil(words.length/2)).join(" ")] : [s.t];
    g+=`<g class="node" data-i="${i}" role="button" tabindex="0" aria-label="${esc(s.t)}"><circle class="c" cx="${x}" cy="${y}" r="${rn}" fill="${on?'var(--cu)':'var(--card)'}" stroke="${on?'var(--cu)':'var(--stone)'}" stroke-width="1.5"/><text x="${x}" y="${y+5}" text-anchor="middle" style="font:${S<380?13:16}px Georgia;fill:${on?'#fff':'var(--ink)'}">${String(i+1).padStart(2,"0")}</text>`+
       (on? "" : lines.map((l,j)=>`<text x="${lx}" y="${ly+dy+(j-(lines.length-1)/2)*14}" text-anchor="${anc}" style="font:${S<380?11:12.5}px 'DM Sans';fill:var(--mut)">${esc(l)}</text>`).join(""))+`</g>`;
  });
  el.innerHTML=`<svg viewBox="0 0 ${S} ${S}">${g}</svg>`;
  el.querySelectorAll(".node").forEach(nd=>{ nd.onclick=()=>irSec(+nd.dataset.i); nd.onkeydown=e=>{ if(e.key==="Enter"||e.key===" "){ e.preventDefault(); irSec(+nd.dataset.i); } }; });
}
function irSec(i){
  const n=SEC.length; i=(i+n)%n; const from=W.rot, step=360/n;
  let to=i*step; while(to-from>180) to-=360; while(from-to>180) to+=360;
  W.i=i; panel(); cancelAnimationFrame(W.anim);
  const t0=performance.now(), dur=matchMedia("(prefers-reduced-motion: reduce)").matches?0:550;
  const tick=t=>{ const k=dur?Math.min(1,(t-t0)/dur):1, e=1-Math.pow(1-k,3); W.rot=from+(to-from)*e; rueda(); if(k<1) W.anim=requestAnimationFrame(tick); else W.rot=((to%360)+360)%360; };
  W.anim=requestAnimationFrame(tick);
}
$("wPrev").onclick=()=>irSec(W.i-1); $("wNext").onclick=()=>irSec(W.i+1); $("wReset").onclick=()=>irSec(0);
$("wheel")._draw=rueda;
function paginas(){
  const ps=ART.paginas_img||[]; $("pagN").textContent = ps.length? `${ps.length} páginas · toca una para verla en grande` : "Ejecuta codigo/06_recursos_dashboard.py para ver las páginas";
  $("pages").innerHTML = ps.map((p,i)=>`<button data-lbk="articulo" data-i="${i}">${img(p,"Página "+(i+1))}<span>${i+1}</span></button>`).join("");
}

// ---------- antecedentes ----------
const AS = {q:"", linea:"", open:new Set()};
const lineas_ = [...new Set(ANT.map(p=>p.linea).filter(Boolean))];
function antTexto(p){ return [p.titulo_es,p.titulo_en,p.autores,p.revista,p.metodo,p.contexto,p.linea,p.apa,p.credito].join(" ").toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g,""); }
function antecedentes(){
  const q = AS.q.toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g,"").trim();
  const d = ANT.filter(p=>(!AS.linea||p.linea===AS.linea) && (!q || q.split(/\s+/).every(w=>antTexto(p).includes(w))));
  $("antN").textContent = `${d.length} de ${ANT.length} artículos`;
  $("antL").innerHTML = [["","Todas las líneas"],...lineas_.map(l=>[l,l])].map(([v,t])=>`<button class="chip ${AS.linea===v?'on':''}" data-l="${esc(v)}">${esc(t)}</button>`).join("");
  $("antL").querySelectorAll("button").forEach(b=>b.onclick=()=>{ AS.linea=b.dataset.l; antecedentes(); });
  $("antList").innerHTML = d.length? d.map(p=>{
    const op = AS.open.has(p.n), anio=(p.autores||"").match(/\((\d{4})\)/);
    let h = `<div class="ant" data-n="${p.n}">${p.portada_img?`<img src="${RS}${p.portada_img}" alt="Portada del artículo ${p.n}" loading="lazy" data-lbk="posteres" data-i="${ANT.indexOf(p)}">`:"<span></span>"}
      <div><div class="kick"><span>ANTECEDENTE ${p.n}</span>${p.linea?`<span class="ltag">${esc(p.linea)}</span>`:""}</div><h3>${esc(p.titulo_es)}</h3><p class="en">${esc(p.titulo_en)}</p>
      <p class="meta"><b>${esc(p.autores||p.credito)}</b>${p.revista?` · <i>${esc(p.revista)}</i>`:""}${p.periodo?` · datos ${esc(p.periodo)}`:""}</p></div>
      <button class="plus" aria-expanded="${op}" aria-label="${op?'Cerrar':'Abrir'} ficha">${op?"–":"+"}</button>`;
    if(op){
      const tab = AS["tab"+p.n]||"ficha";
      h += `<div class="ax"><div class="tabs">${[["ficha","Resumen"],["poster","Póster por secciones"],["ref","Referencia"]].map(([k,t])=>`<button data-t="${k}" class="${tab===k?'on':''}">${t}</button>`).join("")}</div>`;
      if(tab==="ficha") h += `<dl class="ficha">${[["Contexto y muestra",p.contexto],["Periodo",p.periodo],["Método",p.metodo],["Hallazgo principal",p.hallazgo],["Aporte a este estudio",p.aporte]].filter(x=>x[1]).map(x=>`<dt>${x[0]}</dt><dd>${esc(x[1])}</dd>`).join("")}</dl>`;
      if(tab==="poster") h += `<div class="psec"><div>${p.secciones.map(s=>`<h4><small>${esc(s.n)}</small>${esc(s.t)}</h4><p>${esc(s.txt)}</p>`).join("")}</div>${p.poster_img?`<img src="${RS}${p.poster_img}" alt="Póster ${p.n}" loading="lazy" data-lbk="posteres" data-i="${ANT.indexOf(p)}">`:""}</div>`;
      if(tab==="ref") h += `<p class="apa">${esc(p.apa)}</p><p class="expl" style="margin:6px 0 0">${esc(p.credito)}${p.n_tabla01?` · Fila ${p.n_tabla01} de la tabla01 (matriz de antecedentes)`:""}</p>`;
      const i=p.n-1;
      h += `<div class="btnrow">${p.doi?`<a class="lbtn dark" href="https://doi.org/${esc(p.doi)}" target="_blank" rel="noopener">DOI ↗</a>`:""}${A.pdf.posteres[i]?`<a class="lbtn" href="${A.pdf.posteres[i]}" target="_blank">Póster PDF</a>`:""}${A.pdf.en[i]?`<a class="lbtn" href="${A.pdf.en[i]}" target="_blank">Artículo original</a>`:""}${A.pdf.es[i]?`<a class="lbtn" href="${A.pdf.es[i]}" target="_blank">Versión en español</a>`:""}</div></div>`;
    }
    return h + `</div>`;
  }).join("") : `<p class="pad expl">Ningún antecedente coincide con la búsqueda.</p>`;
  $("antList").querySelectorAll(".ant").forEach(c=>{
    const n=+c.dataset.n;
    c.querySelector(".plus").onclick=()=>{ AS.open.has(n)? AS.open.delete(n) : AS.open.add(n); antecedentes(); };
    c.querySelectorAll(".tabs button").forEach(b=>b.onclick=()=>{ AS["tab"+n]=b.dataset.t; antecedentes(); });
  });
}
$("antQ").oninput=e=>{ AS.q=e.target.value; antecedentes(); };

// ---------- productos ----------
function productos(){
  const ps=ART.paginas_img||[];
  if(ps[0]) $("prodCover").src=RS+ps[0];
  $("prodArt").textContent = `${ART.paginas||ps.length} páginas en formato de revista (plantilla elspub de Elsevier, compilada con Typst). Incluye resumen y abstract, 4 hipótesis, 17 mineras y 1489 trimestres, y la declaración de uso de IA.`;
  $("prodKw").innerHTML = (ART.palabras_clave||[]).map(k=>`<span class="chip">${esc(k)}</span>`).join("");
  $("slides").innerHTML = (CON.beamer||[]).map((b,i)=>`<button class="slide" data-lbk="beamer" data-i="${i}">${img(b.img,"Diapositiva "+b.n)}<span><b>${String(b.n).padStart(2,"0")}</b>${esc(b.titulo)}</span></button>`).join("");
  if(CON.poster_img) $("prodPoster").src=RS+CON.poster_img;
  $("prodPosterTx").innerHTML = `<div class="kick">PÓSTER CIENTÍFICO</div><h2 style="font-size:22px;margin:4px 0 8px">Apalancamiento y rentabilidad de las mineras peruanas</h2><p class="expl" style="margin:0">La investigación completa en una sola lámina, para la sustentación. Toca la imagen para ampliarla o abre el PDF para leerlo a tamaño real.</p><div class="btnrow"><a class="lbtn dark" ${A.pdf.poster?`href="${A.pdf.poster}"`:""} target="_blank">Póster PDF ↓</a><button class="lbtn" data-lbk="poster" data-i="0">Ver en grande</button></div>`;
  $("posters").innerHTML = ANT.map((p,i)=>`<button data-lbk="posteres" data-i="${i}">${img(p.poster_img,"Póster "+p.n)}<span>${p.n}. ${esc((p.autores||"").replace(/\s*\(.*$/,""))}</span></button>`).join("");
}

// ---------- figuras y tablas ----------
const FT = {v:"f", t:0};
function figTab(){
  $("vF").hidden = FT.v!=="f"; $("vT").hidden = FT.v!=="t";
  document.querySelectorAll("#segFT button").forEach(b=>b.classList.toggle("on", b.dataset.v===FT.v));
  if(FT.v==="f"){
    $("figs").innerHTML = A.figuras.map((x,i)=>`<div class="figc"><button data-lbk="figuras" data-i="${i}"><img src="${esc(x.f)}" alt="${esc(x.k)}" loading="lazy"></button><div class="tx"><b>${esc(x.k)}</b><span>${esc(x.t)}</span><div class="lk"><a class="lbtn" href="${esc(x.f)}" target="_blank">PNG</a>${x.svg?`<a class="lbtn" href="${esc(x.svg)}" target="_blank">SVG</a>`:""}</div></div></div>`).join("");
  } else {
    $("tlist").innerHTML = A.tablas.map((t,i)=>`<button data-i="${i}" class="${i===FT.t?'on':''}"><b>${esc(t.k)}</b>${esc(t.t)}</button>`).join("");
    $("tlist").querySelectorAll("button").forEach(b=>b.onclick=()=>{ FT.t=+b.dataset.i; figTab(); if(innerWidth<900) $("tT").scrollIntoView({behavior:"smooth",block:"start"}); });
    const t = A.tablas[FT.t]; if(!t) return;
    $("tK").textContent = t.k.toUpperCase(); $("tT").textContent = t.t;
    $("tLinks").innerHTML = `<a class="lbtn" href="${esc(t.csv)}" download>CSV ↓</a>${t.tex?`<a class="lbtn" href="${esc(t.tex)}" target="_blank">TEX</a>`:""}`;
    const num = v => /^-?[\d.,]+(e-?\d+)?$/i.test(v);
    $("tBody").innerHTML = `<div class="scroll"><table><thead><tr>${t.cols.map(c=>`<th>${esc(c)}</th>`).join("")}</tr></thead><tbody>${t.rows.map(r=>`<tr>${r.map(v=>`<td class="${num(v)?'n':''}">${esc(v)}</td>`).join("")}</tr>`).join("")}</tbody></table></div><p class="expl" style="margin:8px 0 0">${t.rows.length} filas · ${t.cols.length} columnas · archivo <code>salidas/${esc(t.csv)}</code></p>`;
  }
}
document.querySelectorAll("#segFT button").forEach(b=>b.onclick=()=>{ FT.v=b.dataset.v; figTab(); });

// ---------- desarrollo (carpeta 2) ----------
function desarrollo(){
  const Z = CON.fuentes_typst||[], prin = Z.filter(z=>!/^Poster \d/.test(z.nombre)), post = Z.filter(z=>/^Poster \d/.test(z.nombre));
  const desc = {"Articulo":"Plantilla elspub (Elsevier). main.typ arma el texto; cifras.typ y tablas.typ traen los números y tablas de la carpeta N.º 3, y referencias.typ la bibliografía APA.","Beamer":"Tema sleiden (Leiden) para Typst, diez diapositivas con las figuras del análisis.","Póster":"Póster A0 listo para compilar en typst.app."};
  $("zips").innerHTML = prin.map(z=>`<div class="box zipc"><div class="kick">ZIP · CARPETA N.º 2</div><h3>${esc(z.nombre==="Articulo"?"Artículo":z.nombre)}</h3><div class="s">${z.archivos} archivos · ${kb(z.kb)}</div><p class="expl" style="margin:10px 0">${esc(desc[z.nombre]||"")}</p>${z.url?`<a class="lbtn dark" href="${z.url}">Descargar zip ↓</a>`:""}
    ${z.leeme_html?`<details style="margin-top:12px"><summary style="cursor:pointer;font-weight:700;font-size:13px">LEEME (instrucciones)</summary><div class="doc" style="padding:6px 0 0">${z.leeme_html}</div></details>`:""}
    ${z.lista&&z.lista.length?`<details style="margin-top:8px"><summary style="cursor:pointer;font-weight:700;font-size:13px">Archivos del zip</summary><ul class="flist">${z.lista.map(n=>`<li><span style="color:var(--ink)">${esc(n.replace(/^[^/]*\//,""))}</span></li>`).join("")}</ul></details>`:""}</div>`).join("") || `<p class="expl">Ejecuta codigo/06_recursos_dashboard.py para leer la carpeta N.º 2.</p>`;
  $("zpN").textContent = post.length? `${post.length} zips, uno por póster, ${kb(post.reduce((s,z)=>s+z.kb,0))} en total` : "";
  $("zpList").innerHTML = post.map(z=>{ const n=+z.nombre.replace(/\D/g,""), p=ANT.find(a=>a.n===n); return `<li><a ${z.url?`href="${z.url}"`:""}>${esc(z.nombre)}${p?` · ${esc(p.autores||"")}`:""}</a><span>${kb(z.kb)}</span></li>`; }).join("");
}

// ---------- código y datos (carpeta 3) ----------
const PASOS = {
  "01_extraccion_api.py":["Extracción por API","BCRPData (cobre, oro y tipo de cambio) y Yahoo Finance (9 acciones).","datos_crudos/api_*.csv y .json"],
  "02_scraping_web.py":["Descarga programática de la SMV","Estados financieros individuales trimestrales de 17 mineras, vigentes y retiradas; guarda cada página HTML.","datos_crudos/smv_html/ y datos_crudos_2024200493L.csv"],
  "03_limpieza_datos.py":["Limpieza y construcción del panel","Une las fuentes, homologa cuentas pre y post NIIF, calcula DuPont y marca la calidad.","datos_procesados/datos_procesados_2024200493L.csv"],
  "04_analisis.py":["Análisis econométrico","Descriptivos, Shapley, efectos fijos con Driscoll-Kraay, Granger, robustez y Monte Carlo.","salidas/tabla01–28, figura01–15, resultados_clave.json"],
  "05_dashboard.py":["Este sitio","Une la base, los resultados y el contenido de las tres carpetas en un HTML.","salidas/dashboard_apalancamiento.html"],
  "06_recursos_dashboard.py":["Recursos del sitio","Lee los PDF de la carpeta N.º 1 y los zips de la N.º 2 (textos, miniaturas y LEEME).","salidas/dashboard_recursos/"]
};
function codigo(){
  const inv = CON.inventario||[], n3 = inv.find(c=>/^Nº 3/.test(c.carpeta));
  $("cKpi").innerHTML = [["Observaciones","1489","empresa-trimestre"],["Mineras","17","13 vigentes, 4 retiradas"],["Columnas","47","ver diccionario"],["Páginas SMV",n3?String(n3.html_smv):"1490","HTML originales"],["Scripts",String(A.scripts.length),"Python 3.13"]].map(k=>`<div class="kpi"><div class="l">${k[0]}</div><div class="v">${k[1]}</div><div class="c">${k[2]}</div></div>`).join("");
  $("steps").innerHTML = A.scripts.map(s=>{ const p=PASOS[s.f]||[s.f,"",""]; return `<div class="step"><div class="sn">${s.f.slice(0,2)}</div><div><h3>${esc(p[0])}</h3><p>${esc(p[1])}</p><div class="io">→ <code>${esc(p[2])}</code></div></div><a class="lbtn" href="${s.u}" target="_blank">${esc(s.f)} · ${s.lineas} líneas</a></div>`; }).join("") +
    `<div class="btnrow"><a class="lbtn dark" href="${A.rutas.datos}" download>Base de datos CSV ↓</a><a class="lbtn" href="${A.rutas.readme}" target="_blank">README.md</a><a class="lbtn" href="${A.rutas.dicc}" target="_blank">Diccionario</a><a class="lbtn" href="${A.rutas.req}" target="_blank">requirements.txt</a><a class="lbtn" href="${A.rutas.log}" target="_blank">log_ejecucion.txt</a></div>`;
  const tf = A.tablas.find(t=>/tabla26/.test(t.id)), ta = A.tablas.find(t=>/tabla05/.test(t.id));
  $("fuentes").innerHTML = tf? tf.rows.map(r=>`<div class="mrow" style="display:block"><b style="font-family:Georgia;font-weight:400;font-size:16px">${esc(r[0])}</b> <span class="ltag">${esc(r[1])}</span><div style="margin-top:4px;color:var(--ink)">${esc(r[2])}</div><div>${esc(r[4])} · consulta: ${esc(r[5])}</div><div style="overflow-wrap:anywhere"><a href="${esc(r[3])}" target="_blank" rel="noopener" style="color:var(--cu)">${esc(r[3])}</a></div></div>`).join("") : "";
  $("audit").innerHTML = ta? ta.rows.map(r=>`<div class="mrow">${esc(r[0])}<b>${esc(r[1])}</b></div>`).join("") : "";
  $("docReadme").innerHTML = A.docs["README.md"]||""; $("docDicc").innerHTML = A.docs["diccionario_variables.md"]||"";
  $("inv").innerHTML = inv.map(c=>{
    const grupos = {}; c.archivos.forEach(a=>{ const k=a.r.includes("/")? a.r.split("/")[0] : "(raíz)"; (grupos[k]=grupos[k]||[]).push(a); });
    const tot = c.archivos.reduce((s,a)=>s+a.kb,0);
    return `<div class="box"><div class="kick">${esc(c.carpeta.split(" - ")[0])}</div><h3>${esc(c.carpeta.replace(/^Nº \d+ /,"").replace(/ - .*$/,""))}</h3><div class="big">${c.archivos.length+c.html_smv}</div><div class="count">archivos · ${kb(tot)}${c.html_smv?` · incluye ${c.html_smv} páginas HTML de la SMV`:""}</div>` +
      Object.entries(grupos).map(([g,as])=>`<details><summary>${esc(g.replace(/ - Nils Georgia Chavez Vilchez$/,""))} <span>(${as.length})</span></summary><ul class="flist">${as.map(a=>`<li><a href="${a.u}" target="_blank">${esc(a.r.slice(g==="(raíz)"?0:g.length+1).replace(/ - Nils Georgia Chavez Vilchez/g,""))}</a><span>${kb(a.kb)}</span></li>`).join("")}</ul></details>`).join("") + `</div>`;
  }).join("");
}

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
  if(pg==="investigacion"){ if(!$("spanel").innerHTML){ panel(); paginas(); } rueda(); }
  if(pg==="antecedentes") antecedentes();
  if(pg==="productos") productos();
  if(pg==="figuras") figTab();
  if(pg==="desarrollo") desarrollo();
  if(pg==="codigo") codigo();
}
const PAGES = ["inicio","investigacion","antecedentes","productos","mapa","evolucion","dupont","estructura","hipotesis","empresas","figuras","desarrollo","codigo","acerca"];
function ruta(){
  const h = (location.hash||"").replace(/^#\/?/,"");
  st.page = PAGES.includes(h)? h : "inicio";
  document.querySelectorAll(".page").forEach(p=>p.classList.toggle("on", p.id==="p-"+st.page));
  const SECC = {investigacion:"investigacion",antecedentes:"investigacion",productos:"investigacion",mapa:"mapa",evolucion:"mapa",dupont:"mapa",estructura:"mapa",hipotesis:"mapa",empresas:"mapa",figuras:"figuras",desarrollo:"figuras",codigo:"figuras"};
  document.querySelectorAll("[data-nav]").forEach(a=>a.classList.toggle("on", a.dataset.nav===(SECC[st.page]||st.page)));
  window.scrollTo(0,0); render();
}
$("cardsInv").innerHTML = TILES_INV.map(t=>tileHtml(...t)).join("");
$("cardsPan").innerHTML = TILES.map(t=>tileHtml(t[0],t[1],t[2],tileArt(t[0]))).join("");
$("cardsArc").innerHTML = TILES_ARC.map(t=>tileHtml(...t)).join("");
$("legGrp").innerHTML = Object.entries(GCOL).map(([g,c])=>`<span><b style="background:${c}"></b>${g}</span>`).join("");
estaticos();
window.addEventListener("hashchange", ruta);
ruta();
const ro = new ResizeObserver(ents => ents.forEach(en => en.target._draw && en.target._draw()));
document.querySelectorAll(".fig,.mapwrap,.wheel").forEach(el => ro.observe(el));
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
            .replace("__ARCHIVOS__", js(preparar_archivos()))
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
