# -*- coding: utf-8 -*-
"""
06_recursos_dashboard.py - Prepara el contenido de las carpetas N.º 1 y N.º 2
para el dashboard (05_dashboard.py).

Lee los productos de la Unidad II y escribe en salidas/dashboard_recursos/:
  - contenido.json : texto del artículo por secciones, los 20 antecedentes
                     (pósteres en español + tabla01), diapositivas del beamer,
                     LEEME de las fuentes Typst e inventario de las tres carpetas.
  - *.jpg          : miniaturas del artículo, del beamer, del póster, de los
                     20 pósteres y de la primera página de cada artículo original.

Uso (desde la carpeta N.º 3):  python codigo/06_recursos_dashboard.py
Necesita PyMuPDF (pip install pymupdf) además de pandas.
Después ejecutar:              python codigo/05_dashboard.py
"""
import json
import re
import zipfile
from pathlib import Path

import pandas as pd
import pymupdf

BASE = Path(__file__).resolve().parent.parent            # carpeta N.º 3
RAIZ = BASE.parent                                       # CHAVEZ_VILCHEZ_NILS_GEORGIA_UNIDAD-II
AUTORA = "Nils Georgia Chavez Vilchez"
C1 = RAIZ / f"Nº 1 Productos - {AUTORA}"
C2 = RAIZ / f"Nº 2 Desarrollo - {AUTORA}"
SAL = BASE / "salidas" / "dashboard_recursos"

ARTICULO = C1 / f"Articulo - {AUTORA}" / f"Articulo - {AUTORA}.pdf"
BEAMER = C1 / f"Beamer - {AUTORA}" / f"Beamer - {AUTORA}.pdf"
POSTER = C1 / f"Póster - {AUTORA}" / f"Póster - {AUTORA}.pdf"
POSTERES = C1 / f"Pósteres en español - {AUTORA}"
ART_EN = C1 / f"Artículos en inglés - {AUTORA}"
ART_ES = C1 / f"Artículos español - {AUTORA}"
ZIP_ART = C2 / f"Articulo - {AUTORA}" / f"Articulo - {AUTORA}.zip"


def miniatura(pdf, pagina, ancho, destino, calidad=78):
    """Guarda la página como JPEG de `ancho` píxeles."""
    doc = pymupdf.open(pdf)
    pg = doc[pagina]
    zoom = ancho / pg.rect.width
    pix = pg.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
    pix.save(SAL / destino, jpg_quality=calidad)
    return destino


def limpiar(t):
    t = re.sub("\xad\\s*", "", t).replace("≠≠", "≠")
    return re.sub(r"\s+", " ", t).strip()


# ----------------------------------------------------------------- artículo
def texto_articulo():
    """Secciones del artículo: los párrafos salen de main.typ (estructura) y su
    texto ya compilado (con las cifras) se toma del PDF."""
    typ = None
    with zipfile.ZipFile(ZIP_ART) as z:
        for n in z.namelist():
            if n.endswith("main.typ") and "plantilla" not in n:
                txt = z.read(n).decode("utf-8")
                if txt.strip():
                    typ = txt.split("\n")
    pdf = "\n".join(p.get_text() for p in pymupdf.open(ARTICULO))
    pdf = pdf.replace("­\n", "").replace("­", "")
    pdf = re.sub(r"Chavez Vilchez \(2026\) · Apalancamiento y rentabilidad de las mineras peruanas\s*\n\s*\d+\s*\n", "\n", pdf)
    pdf = re.sub(r"\n\s*\d{1,2}\s*\n", "\n", pdf)
    flat = re.sub(r"\s+", " ", pdf)

    def cl(s):
        s = s.replace("US\\$", "US$").replace("\\$", "$").replace("\\/", "/")
        s = re.sub(r"(?<![\w])_([^_]+)_", r"\1", s)
        s = re.sub(r"\*([^*]+)\*", r"\1", s)
        return s.replace("~", " ").strip()

    tok = re.compile(r"@[\w:.-]+|#[\w.]+(\((?:[^()]|\((?:[^()]|\([^()]*\))*\))*\))?(\.[\w]+)*|\$[^$]*\$|[\[\]]")
    cap = re.compile(r"(Tabla|Figura) \d+[a-z]? (?=[A-ZÁÉÍÓÚ¿])")

    def sin_flotantes(p):
        # quita títulos y notas de tablas/figuras que el PDF intercala en un párrafo
        for _ in range(5):
            i = p.find("Nota.")
            if i < 0:
                break
            caps = [m.start() for m in cap.finditer(p, 0, i)]
            m = re.search(r"Elaboración propia[^.]*?(\([^()]*\)[^.]*)*\.", p[i:])
            if not caps or not m:
                break
            p = re.sub(r"\s+", " ", p[:caps[-1]].rstrip() + " " + p[i + m.end():].lstrip()).strip()
        return re.sub(r"\s*(Tabla|Figura) \d+[a-z]?\s*$", "", p)

    secs, cur, sub, pos = [], None, None, 0
    for line in typ:
        L = line.strip()
        m = re.match(r"^(=+)\s+(.*)", L)
        if m:
            if len(m.group(1)) == 1:
                cur = {"t": m.group(2).strip(), "subs": []}
                secs.append(cur)
                sub = {"t": None, "p": []}
            else:
                sub = {"t": m.group(2).strip(), "p": []}
            cur["subs"].append(sub)
            continue
        if cur is None or len(L) < 120 or L.startswith(("#figure", "#table", "//", "$", "nota:", "#strong", "table.", "[", "]")):
            continue
        L2 = re.sub(r"^#n4\[([^\]]*)\]\s*", r"\1. ", L).replace("US\\$", "US$").replace("\\/", "/")
        if not tok.search(L2):
            sub["p"].append(cl(L2))
            continue
        partes = [cl(r) for r in tok.split(L2) if r and r.strip()]
        runs = [r for r in partes if len(r.split()) >= 4 and not r.startswith(("(", ")", ","))]
        cola = [r for r in partes if len(r.split()) >= 2]
        if not runs or not cola:
            continue
        w1, wn = " ".join(runs[0].split()[:5]), " ".join(cola[-1].split()[-4:])
        a = flat.find(w1, pos)
        a = a if a >= 0 else flat.find(w1)
        b = flat.find(wn, a) if a >= 0 else -1
        if a < 0 or b < 0 or b - a > 7000:
            continue
        k = flat.rfind(" " + L2.split()[0] + " ", max(0, a - 60), a + 1)
        st = k + 1 if k >= 0 and not L2.startswith(runs[0][:15]) else a
        seg = flat[st:b + len(wn)]
        if not re.search(r"[.:)]$", seg):
            e = flat.find(". ", b + len(wn))
            if 0 < e - (b + len(wn)) < 200:
                seg = flat[st:e + 1]
        sub["p"].append(sin_flotantes(seg))
        pos = st
    # resumen y abstract de la portada
    p1 = pymupdf.open(ARTICULO)[0].get_text()
    AB = r"A\s?B\s?S\s?T\s?R\s?A\s?C\s?T"
    res = re.search(r"RESUMEN\s*(.*?)\s*" + AB, p1, re.S)
    abs_ = re.search(AB + r"\s*(.*?)\s*(Keywords:|$)", p1, re.S)
    clave = re.search(r"Palabras clave:\s*(.*?)\s*Clasificación JEL:\s*([^\n]*)", p1, re.S)
    resumen = limpiar(res.group(1)) if res else ""
    todo = " ".join(t for sec in secs for sb in sec["subs"] for t in sb["p"])
    preg = re.search(r"la pregunta de investigación es ([^.]*\.)", todo)
    obj = re.search(r"El objetivo general consiste en (.*?)(?:, y los objetivos|\.)", todo)
    esp = re.search(r"objetivos específicos son \w+: (.*?\.)(?= [A-ZÁÉÍÓÚ])", todo)
    especificos = [re.sub(r"[;,]?\s*y$", "", limpiar(x).rstrip(";,. ")).rstrip(";, ") for x in re.split(r"\([a-e]\)", esp.group(1))[1:]] if esp else []
    return {"resumen": resumen,
            "pregunta": ("¿" + preg.group(1)[0].upper() + preg.group(1)[1:-1] + "?") if preg else "",
            "objetivo": (obj.group(1)[0].upper() + obj.group(1)[1:].strip().replace("esa relación", "la relación entre el apalancamiento financiero y el ROE") + ".") if obj else "",
            "especificos": [e[0].upper() + e[1:] + "." for e in especificos if e], "abstract": limpiar(abs_.group(1)) if abs_ else "",
            "palabras_clave": [limpiar(x) for x in clave.group(1).split("\n") if x.strip()] if clave else [],
            "jel": limpiar(clave.group(2)) if clave else "",
            "secciones": [s for s in secs if s["t"] != "Referencias"],
            "paginas": len(pymupdf.open(ARTICULO))}


# ----------------------------------------------------------- antecedentes
def poster_antecedente(n):
    pdf = POSTERES / f"Poster {n} - {AUTORA}.pdf"
    pg = pymupdf.open(pdf)[0]
    bloques = []
    for b in pg.get_text("dict")["blocks"]:
        if b["type"] != 0:
            continue
        lineas = [" ".join(s["text"] for s in l["spans"]).strip() for l in b["lines"]]
        tam = max(s["size"] for l in b["lines"] for s in l["spans"])
        bloques.append({"x": b["bbox"][0], "y": b["bbox"][1], "tam": tam, "lineas": [x for x in lineas if x]})
    cab = bloques[0]["lineas"]
    # título en español: líneas del primer bloque después del encabezado institucional
    titulo_es = limpiar(" ".join(cab[1:])) if len(cab) > 1 else ""
    titulo_en = limpiar(" ".join(bloques[1]["lineas"]))
    credito = next((limpiar(" ".join(b["lineas"])) for b in bloques[:5] if any(x.startswith(("Artículo:", "Autores:")) for x in b["lineas"])), "")
    # cifras grandes de la cabecera (tamaño 30 seguidas de su rótulo)
    cifras = []
    for i, b in enumerate(bloques):
        if b["tam"] >= 28 and b["y"] < 320 and i + 1 < len(bloques) and len(" ".join(b["lineas"])) <= 14:
            cifras.append({"v": limpiar(" ".join(b["lineas"])), "l": limpiar(" ".join(bloques[i + 1]["lineas"]))})
    # secciones numeradas: «01 · Título» o «01 Título»
    secciones, actual = [], None
    for b in sorted(bloques, key=lambda b: (round(b["x"] / 400), b["y"])):
        if not b["lineas"]:
            continue
        m = re.match(r"^(\d{2})\s*·?\s*([¿A-ZÁÉÍÓÚÑ].{3,})$", b["lineas"][0])
        if m and b["tam"] >= 20:
            actual = {"n": m.group(1), "t": limpiar(m.group(2)), "txt": [limpiar(" ".join(b["lineas"][1:]))]}
            secciones.append(actual)
        elif actual and b["tam"] >= 16 and not re.match(r"^[−+\-]?\d", b["lineas"][0]):
            actual["txt"].append(limpiar(" ".join(b["lineas"])))
    for s in secciones:
        s["txt"] = limpiar(" ".join(t for t in s["txt"] if t))
    texto = pg.get_text()
    apa = ""
    m = re.search(r"Referencia[^\n]*\n(.*?)(Elaborad|Póster elaborado|Finanzas I ·|$)", texto, re.S)
    if m:
        apa = limpiar(m.group(1))
    doi = re.search(r"(?:doi\.org/|DOI:?\s*)(10\.\d{4,}/[^\s,;]+)", texto)
    return {"titulo_es": titulo_es, "titulo_en": titulo_en, "credito": credito, "cifras": cifras[:3],
            "secciones": [s for s in secciones if s["txt"] and re.match(r"[¿A-ZÁÉÍÓÚÑ]", s["t"]) and len(re.findall(r"[A-Za-zÁ-ú]", s["t"])) >= 4
                          and not re.search(r"Fuentes? (y códigos|de datos)|Datos (y códigos|públicos)|códigos QR|Referencia", s["t"])],
            "apa": apa, "doi": doi.group(1).rstrip(".") if doi else ""}


def antecedentes():
    t01 = pd.read_csv(BASE / "salidas" / "tabla01_matriz_antecedentes.csv")
    lista = []
    for n in range(1, 21):
        p = poster_antecedente(n)
        txt = (p["credito"] + " " + p["apa"]).lower()
        fila = None
        for _, r in t01.iterrows():
            ap = r["Autores (año)"].split(" ")[0].lower().replace(",", "")
            if ap in txt:
                fila = r
                break
        p["n"] = n
        if fila is not None:
            p.update({"autores": fila["Autores (año)"], "revista": fila["Revista"], "linea": fila["Línea"],
                      "contexto": fila["Contexto y muestra"], "periodo": fila["Periodo"], "metodo": fila["Método"],
                      "hallazgo": fila["Hallazgo principal"], "aporte": fila["Aporte a este estudio"],
                      "n_tabla01": int(fila["N"])})
        p["poster_img"] = miniatura(POSTERES / f"Poster {n} - {AUTORA}.pdf", 0, 1100, f"poster_{n:02d}.jpg", 72)
        en = ART_EN / f"Paper {n} ingles - {AUTORA}.pdf"
        p["portada_img"] = miniatura(en, 0, 260, f"portada_{n:02d}.jpg", 70) if en.exists() else ""
        lista.append(p)
    return lista


# ----------------------------------------------------------------- beamer
def unir_espaciado(titulo, vocab):
    """El PDF del beamer separa letras por el interletrado (p. ej. «IN TRODUCCIÓN»);
    une 2 o 3 fragmentos contiguos cuando la unión es una palabra del artículo."""
    w = titulo.split()
    i = 0
    while i < len(w):
        for k in (3, 2):
            frag = w[i:i + k]
            if len(frag) == k and "".join(frag).upper() in vocab and \
                    not all(f.upper() in vocab and len(f) > 2 for f in frag):
                w[i:i + k] = ["".join(frag)]
                break
        i += 1
    t = " ".join(w)
    if t.isupper():
        t = t.capitalize().replace("dupont", "DuPont")
    return t


def beamer():
    doc = pymupdf.open(BEAMER)
    texto = " ".join(p.get_text() for p in pymupdf.open(ARTICULO)).replace("\xad\n", "").replace("\xad", "")
    vocab = set(re.findall(r"[A-ZÁÉÍÓÚÑ]+", texto.upper()))
    diapos = []
    for i, pg in enumerate(doc):
        lineas = [l.strip() for l in pg.get_text().split("\n") if l.strip()]
        titulo = next((l for l in lineas if len(l) > 12 and not l.startswith(("Universidad", "Facultad"))), "")
        diapos.append({"n": i + 1, "titulo": "Portada" if i == 0 else unir_espaciado(limpiar(titulo), vocab),
                       "texto": limpiar(" ".join(lineas))[:600],
                       "img": miniatura(BEAMER, i, 960, f"beamer_{i + 1:02d}.jpg", 76)})
    return diapos


# ------------------------------------------------------------- inventario
def inventario():
    out = []
    for carpeta in sorted(p for p in RAIZ.iterdir() if p.is_dir()):
        archivos, html_smv = [], 0
        for f in sorted(carpeta.rglob("*")):
            rel = f.relative_to(carpeta).as_posix()
            if not f.is_file() or any(x in rel.split("/") for x in (".git", "venv", ".venv", "__pycache__", "dashboard_recursos")):
                continue
            if "/smv_html/" in "/" + rel:
                html_smv += 1
                continue
            archivos.append({"r": rel, "kb": round(f.stat().st_size / 1024, 1)})
        out.append({"carpeta": carpeta.name, "archivos": archivos, "html_smv": html_smv})
    return out


def leemes():
    """Resumen de los zips fuente (Typst) de la carpeta N.º 2: n.º de archivos, tamaño y LEEME."""
    out = []
    for z in sorted(C2.rglob("*.zip"), key=lambda z: (z.parent.name, int(re.sub(r"\D", "", z.stem) or 0))):
        item = {"grupo": z.parent.name.replace(f" - {AUTORA}", ""), "nombre": z.stem.replace(f" - {AUTORA}", ""),
                "zip": z.relative_to(RAIZ).as_posix(), "kb": round(z.stat().st_size / 1024), "archivos": 0, "lista": [], "leeme": ""}
        try:
            with zipfile.ZipFile(z) as zz:
                nombres = [n for n in zz.namelist() if not n.endswith("/")]
                item["archivos"] = len(nombres)
                item["lista"] = nombres[:60]
                le = next((n for n in nombres if re.search(r"(LEEME|README)\.(md|txt)$", n, re.I)), None)
                if le:
                    item["leeme"] = zz.read(le).decode("utf-8", "replace")
        except zipfile.BadZipFile:
            pass
        out.append(item)
    return out


def main():
    SAL.mkdir(parents=True, exist_ok=True)
    contenido = {
        "articulo": texto_articulo(),
        "antecedentes": antecedentes(),
        "beamer": beamer(),
        "fuentes_typst": leemes(),
        "inventario": inventario(),
    }
    contenido["articulo"]["paginas_img"] = [miniatura(ARTICULO, i, 420, f"articulo_{i + 1:02d}.jpg", 74)
                                            for i in range(contenido["articulo"]["paginas"])]
    contenido["poster_img"] = miniatura(POSTER, 0, 1400, "poster_principal.jpg", 78)
    (SAL / "contenido.json").write_text(json.dumps(contenido, ensure_ascii=False, indent=1), encoding="utf-8")
    n_img = len(list(SAL.glob("*.jpg")))
    print(f"Recursos escritos en {SAL}: contenido.json y {n_img} imágenes")


if __name__ == "__main__":
    main()
