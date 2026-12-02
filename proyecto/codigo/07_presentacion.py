"""
07_presentacion.py
Presentación interactiva de la investigación (un solo HTML, funciona sin servidor).

  "Apalancamiento y rentabilidad de las mineras peruanas: una descomposición
   DuPont con datos de panel, 2000–2025"
  Nils Georgia Chavez Vilchez (2024200493L) · Finanzas I · UNCP 2026-II

Une en 17 escenas tipo diapositiva:
  - la base de datos (datos_procesados) y los resultados (resultados_clave.json),
  - el contenido de las carpetas N.º 1 y N.º 2 (salidas/dashboard_recursos/, de 06),
  - las figuras y tablas de salidas/.
Incluye relieve 3D y laboratorio DuPont 3D (three.js r128), atlas con imágenes
satelitales Esri World Imagery (Leaflet 1.9.4, necesita internet; sin conexión
muestra un mapa vectorial), simulador de escenarios con los coeficientes del
modelo de efectos fijos y una proyección Monte Carlo del cobre 2026–2030.

Requisitos: haber ejecutado 04_analisis.py y 06_recursos_dashboard.py.
Uso:        python codigo/07_presentacion.py
Salida:     salidas/Dashboard - Nils Georgia Chavez Vilchez.html
            (abrir junto a salidas/dashboard_recursos/ y las figuras de salidas/)

Sitio web:  python codigo/07_presentacion.py --sitio
            Crea la carpeta sitio_github/ (index.html + figuras, tablas, PDF, zips,
            código y datos) lista para subir a un repositorio de GitHub Pages.
            Omite los archivos de más de 25 MB (límite de subida web de GitHub).
"""
import importlib.util
import json
import os
import shutil
import sys
import urllib.parse
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
LIB = AQUI / "lib"
PLANTILLA = AQUI / "presentacion"

# Reutiliza la preparación de datos del dashboard (05_dashboard.py)
_spec = importlib.util.spec_from_file_location("dashboard05", AQUI / "05_dashboard.py")
d5 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(d5)

SALIDA = d5.BASE / "salidas" / "Dashboard - Nils Georgia Chavez Vilchez.html"
EXTRA = ["metal", "episodios", "episodios_anios", "mc_validacion", "magnitud", "roe_medio_base",
         "granger", "robustez", "auditoria", "rezagos", "moneda", "bootstrap"]


def limpio(o):
    """Convierte NaN/inf en null para que el JSON sea válido en el navegador."""
    if isinstance(o, float):
        return None if (np.isnan(o) or np.isinf(o)) else o
    if isinstance(o, dict):
        return {k: limpio(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [limpio(v) for v in o]
    return o


def construir_datos():
    df, info, filas, macro = d5.preparar_datos()
    rk = json.loads(d5.RUTA_RESULTADOS.read_text(encoding="utf-8"))
    res = {k: rk[k] for k in EXTRA if k in rk}
    res.update(d5.preparar_resultados())
    cuq = (df.groupby(["anio", "trimestre"])[["precio_cobre", "tipo_cambio"]].mean()
             .round(4).reset_index().values.tolist())
    cuq = [[int(a), int(t), c, x] for a, t, c, x in cuq]
    return limpio({"emp": info, "q": filas, "macro": macro, "cuq": cuq, "res": res,
                   "arch": d5.preparar_archivos(), "repo": d5.REPO})


def script(txt):
    return "<script>" + txt.replace("</script", "<\\/script") + "</script>"


LIMITE_MB = 25
SITIO = d5.BASE / "sitio_github"


def ruta_salida(rel):
    """Ubicación en el sitio de un archivo de salidas/ (carpetas pequeñas para la subida web)."""
    nombre = rel.split("/")[-1]
    if rel.startswith("dashboard_recursos/"):
        return rel
    if nombre.startswith("figura"):
        return "figuras/" + nombre
    if nombre.startswith("tabla"):
        return "tablas/" + nombre
    return "salidas/" + rel


def preparar_sitio():
    """Redirige los enlaces de d5 a rutas dentro de sitio_github/ y anota qué copiar."""
    copiar, omitidos = {}, []
    destinos = [(d5.BASE / "salidas", "salidas/"), (d5.C1, "productos/"), (d5.C2, "desarrollo/"), (d5.BASE, "proyecto/")]

    def ruta_sitio(p):
        p = Path(p)
        for base, pref in destinos:
            try:
                rel = p.relative_to(base).as_posix()
            except ValueError:
                continue
            return ruta_salida(rel) if pref == "salidas/" else pref + rel
        return None

    def enlace(p):
        p = Path(p)
        r = ruta_sitio(p)
        if r is None or not p.exists():
            return ""
        if p.is_dir():
            return ""  # GitHub Pages no lista carpetas
        if p.stat().st_size > LIMITE_MB * 1024 * 1024:
            omitidos.append((p, p.stat().st_size))
            return ""
        copiar[r] = p
        return urllib.parse.quote(r)

    d5.enlace = enlace
    d5.enlace_si = enlace
    return copiar, omitidos


def construir_html(datos_dict):
    datos = json.dumps(datos_dict, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    leer = lambda p: p.read_text(encoding="utf-8")
    app = leer(PLANTILLA / "app.js").replace("__DATA__", datos, 1)
    html = "\n".join([
        "<!doctype html>", '<html lang="es">', "<head>", '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">',
        '<meta name="claude:viewport-fit-sides" content="cover">',
        "<title>Nils Georgia Chavez Vilchez</title>",
        '<meta name="description" content="Apalancamiento y rentabilidad de las mineras peruanas, 2000–2025. Nils Georgia Chavez Vilchez, UNCP.">',
        '<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>',
        '<link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;600&family=Manrope:wght@400;500;700;800&family=Unbounded:wght@400;500;600;700&display=swap" rel="stylesheet">',
        "<style>" + leer(LIB / "leaflet.css") + "</style>",
        "<style>" + leer(PLANTILLA / "estilo.css") + "</style>",
        "</head>", "<body>",
        leer(PLANTILLA / "cuerpo.html"),
        script(leer(LIB / "three.min.js")),
        script(leer(LIB / "OrbitControls.js")),
        script(leer(LIB / "leaflet.js")),
        script(app),
        "</body>", "</html>"])
    return html


def main():
    SALIDA.write_text(construir_html(construir_datos()), encoding="utf-8")
    print(f"Presentación escrita en {SALIDA} ({SALIDA.stat().st_size / 1024:,.0f} KB)")


def main_sitio():
    copiar, omitidos = preparar_sitio()
    datos = construir_datos()
    sal = d5.BASE / "salidas"
    q = lambda r: urllib.parse.quote(r) if r else r
    for x in datos["arch"]["figuras"]:
        x["f"], x["svg"] = q(ruta_salida(x["f"])), q(ruta_salida(x["svg"]) if x["svg"] else "")
    for t in datos["arch"]["tablas"]:
        t["csv"], t["tex"] = q(ruta_salida(t["csv"])), q(ruta_salida(t["tex"]) if t["tex"] else "")
    # figuras, tablas y recursos que usa la página
    for f in list(sal.glob("figura*.*")) + list(sal.glob("tabla*.*")) + list((sal / "dashboard_recursos").glob("*")):
        if f.is_file():
            copiar[ruta_salida(f.relative_to(sal).as_posix())] = f
    if SITIO.exists():
        shutil.rmtree(SITIO)
    for rel, origen in sorted(copiar.items()):
        destino = SITIO / rel
        destino.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(origen, destino)
    (SITIO / "index.html").write_text(construir_html(datos), encoding="utf-8")
    (SITIO / ".nojekyll").write_text("", encoding="utf-8")
    total = sum(f.stat().st_size for f in SITIO.rglob("*") if f.is_file())
    print(f"Sitio escrito en {SITIO}: {len(copiar) + 1} archivos, {total / 1048576:,.1f} MB")
    for p, b in omitidos:
        print(f"  Omitido por pesar más de {LIMITE_MB} MB: {p.relative_to(d5.RAIZ)} ({b / 1048576:,.1f} MB)")


if __name__ == "__main__":
    main_sitio() if "--sitio" in sys.argv else main()
