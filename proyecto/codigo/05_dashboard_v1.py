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
RUTA_SALIDA = BASE / "salidas" / "dashboard_apalancamiento.html"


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
<link href="https://fonts.googleapis.com/css2?family=Libre+Franklin:wght@400;500;700;800&display=swap" rel="stylesheet">
<style>
/* VOICE trabajo: mesa de gráficos de un diario financiero
   IDEA un informe de mina: el cobre como color guía, la pátina verde como contraste
   PICTURE el ROE anual grande con el precio del cobre como franja debajo, mismo eje
   COLOUR blanco cálido, tinta grafito, cobre #b4532a, pátina #2c7a72, gris piedra
   TYPE Libre Franklin 800 + Libre Franklin
   LAYOUT laptop: hallazgo y cifras arriba, gráfico grande + dispersión; móvil: todo en una columna */
:root{color-scheme:light dark;
--bg:light-dark(#fffdfa,#16130f);--panel:light-dark(#f7f2ec,#201b16);--ink:light-dark(#1c1a18,#f1ebe4);
--mut:light-dark(#6b635b,#a89f95);--rule:light-dark(#e3dbd2,#3a332b);
--cu:light-dark(#b4532a,#e37a4a);--cu2:light-dark(#e9b89c,#7c4a33);--pat:light-dark(#2c7a72,#5bb8ad);
--stone:light-dark(#a39a90,#6f675e);--pos:light-dark(#2c7a72,#5bb8ad);--neg:light-dark(#b23a3a,#e07070)}
:root[data-theme=light]{color-scheme:light}
:root[data-theme=dark]{color-scheme:dark}
*{box-sizing:border-box;min-width:0}
html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 "Libre Franklin",system-ui,-apple-system,"Segoe UI",sans-serif;overflow-x:clip}
.band{padding-block:clamp(20px,3vw,40px);padding-left:max(5vw,16px,env(safe-area-inset-left,0px));padding-right:max(5vw,16px,env(safe-area-inset-right,0px))}
.wrap{max-width:1240px;margin:0 auto}
h1{font-weight:800;font-size:clamp(28px,3.6vw,44px);line-height:1.05;letter-spacing:-.02em;margin:0 0 10px;max-width:22ch}
h2{font-weight:800;font-size:21px;line-height:1.15;letter-spacing:-.01em;margin:0 0 4px}
.sub{color:var(--mut);margin:0;max-width:70ch}
.note{color:var(--mut);font-size:13px;margin:6px 0 0}
.top{display:grid;grid-template-columns:minmax(0,1.4fr) minmax(0,1fr);gap:24px;align-items:end}
.ctrl{display:flex;flex-wrap:wrap;gap:12px;justify-content:flex-end}
.ctrl label{display:flex;flex-direction:column;font-size:13px;color:var(--mut);gap:4px}
select{font:inherit;font-size:16px;color:var(--ink);background:var(--bg);border:1px solid var(--rule);border-radius:6px;padding:8px 10px;min-height:44px}
select:focus-visible,button:focus-visible{outline:2px solid var(--cu);outline-offset:2px}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:0;border-top:2px solid var(--ink);border-bottom:1px solid var(--rule);margin-top:22px}
.kpi{padding:12px 14px 12px 0;border-right:1px solid var(--rule);margin-right:14px}
.kpi:last-child{border-right:0}
.kpi .l{font-size:13px;color:var(--mut)}
.kpi .v{font-size:clamp(24px,2.6vw,32px);font-weight:800;letter-spacing:-.02em;font-variant-numeric:tabular-nums;white-space:nowrap}
.kpi .v small{font-size:15px;font-weight:500;color:var(--mut)}
.kpi .c{font-size:13px;color:var(--mut);white-space:nowrap}
.grid2{display:grid;grid-template-columns:minmax(0,1.5fr) minmax(0,1fr);gap:28px}
.grid4{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:20px;margin-top:12px}
.card{border-top:1px solid var(--ink);padding-top:10px}
.fig{position:relative;min-height:340px}
.fig.sm{min-height:170px}
.fig.strip{min-height:110px}
.fig>svg{position:absolute;inset:0;width:100%;height:100%;overflow:visible}
svg text{font:13px "Libre Franklin",system-ui,sans-serif;fill:var(--mut);paint-order:stroke;stroke:var(--bg);stroke-width:4px}
svg .lab{fill:var(--ink);font-weight:700}
.legend{display:flex;flex-wrap:wrap;gap:14px;font-size:13px;color:var(--mut);margin:6px 0}
.legend i{display:inline-block;width:18px;height:3px;vertical-align:middle;margin-right:6px;border-radius:2px}
.legend b{display:inline-block;width:10px;height:10px;border-radius:50%;vertical-align:middle;margin-right:6px}
.alt{background:var(--panel)}
.rows{margin-top:10px}
.row{display:grid;grid-template-columns:150px minmax(0,1fr) 52px;gap:10px;align-items:center;padding:4px 0;font-size:13px;cursor:pointer}
.row:hover .nm{color:var(--cu)}
.row.sel .nm{color:var(--cu);font-weight:700}
.bar{display:flex;height:16px;border-radius:2px;overflow:hidden;background:var(--rule)}
.bar span{display:block;height:100%}
.num{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.shap{display:grid;grid-template-columns:110px minmax(0,1fr) 60px;gap:10px;align-items:center;margin:10px 0;font-size:14px}
.track{position:relative;height:22px;border-left:1px solid var(--ink)}
.track .b{position:absolute;top:3px;bottom:3px;left:0;border-radius:0 2px 2px 0}
.track .ci{position:absolute;top:10px;height:2px;background:var(--ink)}
.track .ci::before,.track .ci::after{content:"";position:absolute;top:-4px;width:1px;height:10px;background:var(--ink)}
.track .ci::before{left:0}.track .ci::after{right:0}
.scroll{overflow-x:auto}
table{border-collapse:collapse;width:100%;font-size:14px}
th,td{padding:7px 8px;border-bottom:1px solid var(--rule);text-align:right;font-variant-numeric:tabular-nums}
th{font-weight:700;border-bottom:2px solid var(--ink);cursor:pointer;white-space:nowrap;user-select:none}
th:first-child,td:first-child{text-align:left}
tr.sel td{background:color-mix(in srgb,var(--cu) 12%,transparent)}
tbody tr{cursor:pointer}
.hip td{text-align:left;vertical-align:top}
.hip td:first-child{width:38%}.hip td:nth-child(2){width:44%}
.tag{display:inline-block;padding:2px 8px;border-radius:10px;font-size:12px;font-weight:700;white-space:nowrap}
.tag.si{background:color-mix(in srgb,var(--pat) 18%,transparent);color:var(--pat)}
.tag.no{background:color-mix(in srgb,var(--stone) 25%,transparent);color:var(--mut)}
footer{font-size:13px;color:var(--mut)}
@media(max-width:900px){.top,.grid2{grid-template-columns:minmax(0,1fr)}.ctrl{justify-content:flex-start}.grid4{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:600px){.row{grid-template-columns:100px minmax(0,1fr) 44px}table{font-size:13px}th,td{padding:6px 4px}.hide-m{display:none}.kpi{margin-right:10px;padding-right:10px}}
</style>
</head>
<body>
<header class="band"><div class="wrap">
  <div class="top">
    <div>
      <p class="note" style="margin:0 0 8px">Universidad Nacional del Centro del Perú · Finanzas I (055D) · Unidad II, tema N.º 87 · Nils Georgia Chavez Vilchez</p>
      <h1 id="titulo">El ROE de las mineras sigue al margen y al cobre, no al apalancamiento</h1>
      <p class="sub">Descomposición DuPont de 17 mineras peruanas que reportan a la SMV, 2000T1–2025T4. ROE = margen neto × rotación de activos × multiplicador de capital.</p>
    </div>
    <div class="ctrl">
      <label for="selEmp">Empresa<select id="selEmp"></select></label>
      <label for="selDesde">Desde<select id="selDesde"></select></label>
      <label for="selHasta">Hasta<select id="selHasta"></select></label>
    </div>
  </div>
  <div class="kpis" id="kpis"></div>
  <p class="note" id="kpiNote"></p>
</div></header>

<section class="band" style="padding-top:0"><div class="wrap grid2">
  <div class="card">
    <h2 id="tEvo">ROE trimestral, mediana de cada año</h2>
    <div class="legend" id="legEvo"></div>
    <div class="fig" id="figRoe"></div>
    <p class="note" style="margin-top:14px">Precio del cobre LME (US$ por libra, promedio anual, BCRP)</p>
    <div class="fig strip" id="figCu"></div>
  </div>
  <div class="card">
    <h2>Más deuda no trae más rentabilidad</h2>
    <p class="note">Cada punto es una empresa: mediana del ROE frente a la mediana de pasivo/patrimonio en los años elegidos. Tamaño = activos. Toca un punto para elegir la empresa.</p>
    <div class="legend" id="legGrp"></div>
    <div class="fig" id="figSc" style="min-height:380px"></div>
  </div>
</div></section>

<section class="band alt"><div class="wrap">
  <h2>Los tres factores DuPont y el apalancamiento</h2>
  <p class="sub">Mediana anual de cada factor. La línea gris es el panel completo como referencia.</p>
  <div class="grid4">
    <div><b>Margen neto</b> <span class="note">%</span><div class="fig sm" id="fMar"></div></div>
    <div><b>Rotación de activos</b> <span class="note">veces</span><div class="fig sm" id="fRot"></div></div>
    <div><b>Multiplicador de capital</b> <span class="note">veces</span><div class="fig sm" id="fMul"></div></div>
    <div><b>Pasivo / patrimonio</b> <span class="note">veces</span><div class="fig sm" id="fApa"></div></div>
  </div>
</div></section>

<section class="band"><div class="wrap grid2">
  <div class="card">
    <h2>Estructura financiera: la mayor parte del pasivo no tiene costo</h2>
    <p class="note">Promedio en los años elegidos, como % de los activos totales.</p>
    <div class="legend"><span><i style="background:var(--cu)"></i>Deuda financiera</span><span><i style="background:var(--cu2)"></i>Pasivo sin costo</span><span><i style="background:var(--stone)"></i>Patrimonio</span></div>
    <div class="rows" id="rowsEst"></div>
  </div>
  <div class="card">
    <h2>El margen explica casi toda la variación del ROE</h2>
    <p class="note">Contribución de Shapley de cada factor a la varianza de las variaciones trimestrales del ROE, con IC 95 % bootstrap por bloques de empresa (tabla09).</p>
    <div id="shap"></div>
    <h2 style="margin-top:26px">Contraste de hipótesis</h2>
    <div class="scroll"><table class="hip"><thead><tr><th>Hipótesis</th><th>Resultado</th><th>Decisión</th></tr></thead><tbody id="hipBody"></tbody></table></div>
  </div>
</div></section>

<section class="band alt"><div class="wrap">
  <h2>Perfil DuPont por empresa</h2>
  <p class="note">Medianas trimestrales en los años elegidos. Toca un encabezado para ordenar y una fila para elegir la empresa.</p>
  <div class="scroll"><table id="tab"><thead><tr>
    <th data-k="nombre">Empresa</th><th data-k="grupo" class="hide-m">Grupo</th><th data-k="roe">ROE %</th><th data-k="mar">Margen %</th><th data-k="rot">Rotación</th><th data-k="mul">Multipl.</th><th data-k="apa">Pas./Pat.</th><th data-k="n" class="hide-m">Trim.</th>
  </tr></thead><tbody id="tabBody"></tbody></table></div>
</div></section>

<footer class="band"><div class="wrap">
  Fuentes: SMV (estados financieros individuales trimestrales), BCRPData (cobre, oro, tipo de cambio). Base: datos_procesados_2024200493L.csv, __NTOTAL__ observaciones empresa-trimestre; ROE y razones vacíos con patrimonio negativo. Las medianas usan las razones originales sin winsorizar. Generado por codigo/05_dashboard.py · Nils Georgia Chavez Vilchez, Finanzas I, UNCP 2026-II.
</div></footer>

<script>
{
const EMP = __EMPRESAS__;
const Q = __FILAS__;
const MACRO = __MACRO__;
const R = __RESULTADOS__;
// índices de columna en Q
const C = {e:0,a:1,t:2,roe:3,mar:4,rot:5,mul:6,apa:7,dfa:8,psc:9,pa:10,act:11};
const GCOL = {"Cobre":"var(--cu)","Oro":"#c49a1a","Polimetálica":"var(--pat)","Estaño y hierro":"#6f6a9a"};
const years = [...new Set(Q.map(r=>r[C.a]))].sort((a,b)=>a-b);
const $ = id => document.getElementById(id);
const st = {emp:-1, y0:years[0], y1:years[years.length-1], sort:"roe", dir:-1};
const esc = s => String(s).replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const med = a => { const v=a.filter(x=>x!==null&&isFinite(x)).sort((x,y)=>x-y); if(!v.length) return null; const m=v.length>>1; return v.length%2?v[m]:(v[m-1]+v[m])/2; };
const mean = a => { const v=a.filter(x=>x!==null&&isFinite(x)); return v.length? v.reduce((s,x)=>s+x,0)/v.length : null; };
const f = (x,d=1) => x===null||x===undefined||!isFinite(x) ? "–" : (Math.abs(x)<1e-9?0:x).toLocaleString("es-PE",{minimumFractionDigits:d,maximumFractionDigits:d});

// controles
$("selEmp").innerHTML = '<option value="-1">Panel completo (17 mineras)</option>' + EMP.map((e,i)=>`<option value="${i}">${esc(e.nombre)}</option>`).join("");
$("selDesde").innerHTML = years.map(y=>`<option>${y}</option>`).join("");
$("selHasta").innerHTML = years.map(y=>`<option>${y}</option>`).join("");
$("selHasta").value = st.y1;
$("selEmp").onchange = e => { st.emp = +e.target.value; render(); };
$("selDesde").onchange = e => { st.y0 = +e.target.value; if(st.y0>st.y1){st.y1=st.y0;$("selHasta").value=st.y1;} render(); };
$("selHasta").onchange = e => { st.y1 = +e.target.value; if(st.y1<st.y0){st.y0=st.y1;$("selDesde").value=st.y0;} render(); };
const elegir = i => { st.emp = (st.emp===i? -1 : i); $("selEmp").value = st.emp; render(); };

const enRango = r => r[C.a]>=st.y0 && r[C.a]<=st.y1;
const filas = emp => Q.filter(r => enRango(r) && (emp<0 || r[C.e]===emp));
const porAnio = (emp, k, fn=med) => years.filter(y=>y>=st.y0&&y<=st.y1).map(y => [y, fn(Q.filter(r=>r[C.a]===y && (emp<0||r[C.e]===emp)).map(r=>r[k]))]);

// ---------- gráfico de líneas genérico ----------
function lineas(el, series, opt={}){
  const draw = () => {
    const W = el.clientWidth, H = el.clientHeight, m = {l:44, r:opt.r??64, t:12, b:opt.noX?8:26};
    const pts = series.flatMap(s=>s.d.filter(p=>p[1]!==null));
    if(!pts.length || W<50){ el.innerHTML = '<svg><text x="0" y="20">Sin datos en este rango</text></svg>'; return; }
    const xs = years.filter(y=>y>=st.y0&&y<=st.y1), x0 = xs[0], x1 = Math.max(xs[xs.length-1], x0+1);
    let lo = Math.min(...pts.map(p=>p[1]), opt.zero?0:Infinity), hi = Math.max(...pts.map(p=>p[1]));
    if(hi===lo){hi+=1;lo-=1;}
    const pad=(hi-lo)*.08; lo-=pad; hi+=pad;
    const X = v => m.l + (v-x0)/(x1-x0)*(W-m.l-m.r), Y = v => m.t + (hi-v)/(hi-lo)*(H-m.t-m.b);
    const step = (()=>{const raw=(hi-lo)/(opt.ticks||4), p=10**Math.floor(Math.log10(raw)), n=raw/p; return (n<1.5?1:n<3?2:n<7?5:10)*p;})();
    let g = "";
    for(let v=Math.ceil(lo/step)*step; v<=hi; v+=step){ const y=Y(v); g += `<line x1="${m.l}" x2="${W-m.r}" y1="${y}" y2="${y}" stroke="var(--rule)" ${Math.abs(v)<1e-9?'stroke="var(--ink)"':''}/><text x="${m.l-6}" y="${y+4}" text-anchor="end">${f(v, step<1?(step<.1?2:1):0)}</text>`; }
    if(lo<0&&hi>0) g += `<line x1="${m.l}" x2="${W-m.r}" y1="${Y(0)}" y2="${Y(0)}" stroke="var(--ink)" stroke-width="1"/>`;
    if(!opt.noX){ const every = W<260? 1e9 : W<520? 10 : 5, yl = xs[xs.length-1]; xs.forEach(y=>{ if((y%every===0 && y-x0>=3 && yl-y>=3)||y===x0||y===yl) g += `<text x="${X(y)}" y="${H-6}" text-anchor="middle">${y}</text>`; }); }
    series.forEach(s=>{
      const segs=[]; let cur=[];
      s.d.forEach(p=>{ if(p[1]===null){ if(cur.length) segs.push(cur); cur=[]; } else cur.push(p); });
      if(cur.length) segs.push(cur);
      segs.forEach(sg=>{
        if(s.area){ g += `<path d="M${X(sg[0][0])},${Y(Math.max(lo,0))} ${sg.map(p=>`L${X(p[0])},${Y(p[1])}`).join(" ")} L${X(sg[sg.length-1][0])},${Y(Math.max(lo,0))}Z" fill="${s.c}" opacity=".12"/>`; }
        g += `<path d="${sg.map((p,i)=>(i?"L":"M")+X(p[0])+","+Y(p[1])).join(" ")}" fill="none" stroke="${s.c}" stroke-width="${s.w||2}" stroke-linejoin="round"/>`;
        if(sg.length===1) g += `<circle cx="${X(sg[0][0])}" cy="${Y(sg[0][1])}" r="3" fill="${s.c}"/>`;
      });
      const last = s.d.filter(p=>p[1]!==null).pop();
      if(last && s.label!==false){ g += `<circle cx="${X(last[0])}" cy="${Y(last[1])}" r="3.5" fill="${s.c}"/><text x="${X(last[0])+7}" y="${Y(last[1])+4}" class="${s.main?'lab':''}">${f(last[1], opt.dec??1)}</text>`; }
    });
    // capa de tooltip
    g += `<line id="hv" y1="${m.t}" y2="${H-m.b}" stroke="var(--ink)" stroke-dasharray="2 3" opacity="0"/><g id="hvt"></g><rect x="${m.l}" y="0" width="${W-m.l-m.r}" height="${H}" fill="transparent"/>`;
    el.innerHTML = `<svg>${g}</svg>`;
    const svg = el.firstChild, hv = svg.querySelector("#hv"), ht = svg.querySelector("#hvt");
    svg.onpointermove = ev => {
      const bx = svg.getBoundingClientRect(), px = ev.clientX-bx.left;
      const yr = Math.round(x0 + (px-m.l)/(W-m.l-m.r)*(x1-x0));
      if(yr<xs[0]||yr>xs[xs.length-1]) return;
      const xx = X(yr); hv.setAttribute("x1",xx); hv.setAttribute("x2",xx); hv.setAttribute("opacity",".6");
      const vals = series.map(s=>{const p=s.d.find(p=>p[0]===yr); return p&&p[1]!==null? `${s.n}: ${f(p[1],opt.dec??1)}`:null;}).filter(Boolean);
      const left = xx > W/2;
      ht.innerHTML = `<text x="${left?xx-8:xx+8}" y="${m.t+12}" text-anchor="${left?'end':'start'}" class="lab">${yr}</text>` + vals.map((v,i)=>`<text x="${left?xx-8:xx+8}" y="${m.t+28+i*15}" text-anchor="${left?'end':'start'}">${esc(v)}</text>`).join("");
    };
    svg.onpointerleave = () => { hv.setAttribute("opacity","0"); ht.innerHTML=""; };
  };
  el._draw = draw; draw();
}

// ---------- dispersión ROE vs pasivo/patrimonio ----------
function dispersion(el){
  const draw = () => {
    const W = el.clientWidth, H = el.clientHeight, m = {l:44,r:16,t:14,b:40};
    const d = EMP.map((e,i)=>{ const rs = filas(i); return {i, e, roe:med(rs.map(r=>r[C.roe])), apa:med(rs.map(r=>r[C.apa])), act:mean(rs.map(r=>r[C.act]))}; }).filter(p=>p.roe!==null&&p.apa!==null);
    if(!d.length){ el.innerHTML='<svg><text x="0" y="20">Sin datos en este rango</text></svg>'; return; }
    const xmax = Math.max(...d.map(p=>p.apa))*1.1, ylo = Math.min(0,...d.map(p=>p.roe))-1, yhi = Math.max(...d.map(p=>p.roe))+1.5;
    const X = v => m.l + v/xmax*(W-m.l-m.r), Y = v => m.t + (yhi-v)/(yhi-ylo)*(H-m.t-m.b);
    const amax = Math.max(...d.map(p=>p.act||0)), rad = a => 5 + 17*Math.sqrt((a||0)/amax);
    let g = "";
    const ys = (yhi-ylo)>20?5:2;
    for(let v=Math.ceil(ylo/ys)*ys; v<=yhi; v+=ys) g += `<line x1="${m.l}" x2="${W-m.r}" y1="${Y(v)}" y2="${Y(v)}" stroke="${v===0?'var(--ink)':'var(--rule)'}"/><text x="${m.l-6}" y="${Y(v)+4}" text-anchor="end">${v}</text>`;
    const xsx = xmax>3?1:xmax>1.2?0.5:0.25;
    for(let v=0; v<=xmax; v+=xsx) g += `<text x="${X(v)}" y="${H-m.b+16}" text-anchor="middle">${f(v, xsx<1?(xsx<.5?2:1):0)}</text>`;
    g += `<text x="${W-m.r}" y="${H-4}" text-anchor="end">Pasivo / patrimonio (veces) →</text><text x="${m.l}" y="${m.t-2}" >ROE % ↑</text>`;
    // línea de la mediana del panel
    const pr = filas(-1), pm = med(pr.map(r=>r[C.roe])), pa = med(pr.map(r=>r[C.apa]));
    if(pm!==null){ g += `<line x1="${m.l}" x2="${W-m.r}" y1="${Y(pm)}" y2="${Y(pm)}" stroke="var(--stone)" stroke-dasharray="4 4"/><line x1="${X(pa)}" x2="${X(pa)}" y1="${m.t}" y2="${H-m.b}" stroke="var(--stone)" stroke-dasharray="4 4"/>`; }
    d.sort((a,b)=>(b.act||0)-(a.act||0)).forEach(p=>{
      const sel = p.i===st.emp, dim = st.emp>=0 && !sel;
      g += `<circle data-i="${p.i}" cx="${X(p.apa)}" cy="${Y(p.roe)}" r="${rad(p.act)}" fill="${GCOL[p.e.grupo]}" fill-opacity="${dim?.18:.55}" stroke="${sel?'var(--ink)':GCOL[p.e.grupo]}" stroke-width="${sel?2.5:1}" style="cursor:pointer"><title>${esc(p.e.nombre)}: ROE ${f(p.roe)} %, pasivo/patrimonio ${f(p.apa,2)}</title></circle>`;
    });
    const nlab = W<520? 3 : 5;
    const lab = [...d].sort((a,b)=>(b.act||0)-(a.act||0)).slice(0,nlab);
    [...d].sort((a,b)=>b.apa-a.apa).slice(0,3).forEach(p=>{ if(!lab.includes(p)) lab.push(p); });
    if(st.emp>=0 && !lab.find(p=>p.i===st.emp)){ const s=d.find(p=>p.i===st.emp); if(s) lab.push(s); }
    lab.forEach(p=>{ const xx=X(p.apa)+rad(p.act)+3, right = xx > W-90; g += `<text x="${right?X(p.apa)-rad(p.act)-3:xx}" y="${Y(p.roe)+4}" text-anchor="${right?'end':'start'}" class="${p.i===st.emp?'lab':''}">${esc(p.e.nombre)}</text>`; });
    el.innerHTML = `<svg>${g}</svg>`;
    el.querySelectorAll("circle[data-i]").forEach(c => c.onclick = () => elegir(+c.dataset.i));
  };
  el._draw = draw; draw();
}

// ---------- KPIs ----------
function kpis(){
  const rs = filas(st.emp), pr = filas(-1);
  const defs = [
    ["ROE", C.roe, "%", 1, "trimestral"], ["Margen neto", C.mar, "%", 1, ""], ["Rotación", C.rot, "×", 3, ""],
    ["Multiplicador", C.mul, "×", 2, ""], ["Pasivo / patrimonio", C.apa, "×", 2, ""], ["Deuda financiera / activos", C.dfa, "%", 1, "promedio"]
  ];
  $("kpis").innerHTML = defs.map(([l,k,u,d,extra])=>{
    const isPct = k===C.dfa, fn = isPct? mean : med;
    let v = fn(rs.map(r=>r[k])), p = fn(pr.map(r=>r[k]));
    if(isPct){ v = v===null?null:v*100; p = p===null?null:p*100; }
    const cmp = st.emp>=0 ? `Panel: ${f(p,d)}${u==="%"?" %":"×"}` : (extra || "mediana");
    return `<div class="kpi"><div class="l">${l}</div><div class="v">${f(v,d)}<small>${u==="%"?" %":"×"}</small></div><div class="c">${cmp}</div></div>`;
  }).join("");
  const nm = st.emp<0? "Panel completo" : EMP[st.emp].nombre;
  const e = st.emp>=0? ` · ${EMP[st.emp].metal}, ${EMP[st.emp].situacion.toLowerCase()} en la SMV, datos ${EMP[st.emp].periodo}` : "";
  $("kpiNote").textContent = `${nm}, ${st.y0}–${st.y1}: ${rs.length} trimestres. Medianas de las razones trimestrales${e}.`;
}

// ---------- estructura financiera ----------
function estructura(){
  const d = EMP.map((e,i)=>{ const rs=filas(i); const df=mean(rs.map(r=>r[C.dfa])), pa=mean(rs.map(r=>r[C.pa])); return {i,e,df,ps:(pa!==null&&df!==null)?pa-df:null,pt:pa!==null?1-pa:null}; }).filter(p=>p.df!==null&&p.pt!==null);
  const pr = filas(-1), pdf = mean(pr.map(r=>r[C.dfa])), ppa = mean(pr.map(r=>r[C.pa]));
  d.sort((a,b)=>b.df-a.df);
  const fila = (p, nombre, extra="") => {
    const w = v => Math.max(0, Math.min(100, v*100)).toFixed(1);
    return `<div class="row ${p.i===st.emp?'sel':''}" ${p.i>=0?`data-i="${p.i}"`:''} title="Deuda financiera ${f(p.df*100)} %, pasivo sin costo ${f(p.ps*100)} %, patrimonio ${f(p.pt*100)} %"><div class="nm" ${extra}>${esc(nombre)}</div><div class="bar"><span style="width:${w(p.df)}%;background:var(--cu)"></span><span style="width:${w(p.ps)}%;background:var(--cu2)"></span><span style="width:${w(p.pt)}%;background:var(--stone)"></span></div><div class="num">${f(p.df*100)} %</div></div>`;
  };
  $("rowsEst").innerHTML = (pdf!==null? fila({i:-2,df:pdf,ps:ppa-pdf,pt:1-ppa}, "Panel", 'style="font-weight:700"') : "") + d.map(p=>fila(p,p.e.nombre)).join("");
  $("rowsEst").querySelectorAll(".row[data-i]").forEach(r=>r.onclick=()=>elegir(+r.dataset.i));
}

// ---------- tabla DuPont ----------
function tabla(){
  let d = EMP.map((e,i)=>{ const rs=filas(i); return {i, nombre:e.nombre, grupo:e.grupo, roe:med(rs.map(r=>r[C.roe])), mar:med(rs.map(r=>r[C.mar])), rot:med(rs.map(r=>r[C.rot])), mul:med(rs.map(r=>r[C.mul])), apa:med(rs.map(r=>r[C.apa])), n:rs.length}; }).filter(p=>p.n>0);
  const k = st.sort;
  d.sort((a,b)=>{ const x=a[k], y=b[k]; if(x===null) return 1; if(y===null) return -1; return (typeof x==="string"? x.localeCompare(y) : x-y)*st.dir; });
  $("tabBody").innerHTML = d.map(p=>`<tr data-i="${p.i}" class="${p.i===st.emp?'sel':''}"><td>${esc(p.nombre)}</td><td class="hide-m">${esc(p.grupo)}</td><td style="color:${p.roe<0?'var(--neg)':'inherit'}">${f(p.roe)}</td><td>${f(p.mar)}</td><td>${f(p.rot,3)}</td><td>${f(p.mul,2)}</td><td>${f(p.apa,2)}</td><td class="hide-m">${p.n}</td></tr>`).join("");
  $("tabBody").querySelectorAll("tr").forEach(r=>r.onclick=()=>elegir(+r.dataset.i));
  document.querySelectorAll("#tab th").forEach(th=>th.textContent = th.textContent.replace(/ [▲▼]$/,"") + (th.dataset.k===k? (st.dir>0?" ▲":" ▼") : ""));
}
document.querySelectorAll("#tab th").forEach(th=>th.onclick=()=>{ const k=th.dataset.k; st.dir = st.sort===k? -st.dir : (k==="nombre"||k==="grupo"?1:-1); st.sort=k; tabla(); });

// ---------- resultados estáticos ----------
function estaticos(){
  const lo = -10, hi = 110, P = v => ((Math.max(lo,Math.min(hi,v))-lo)/(hi-lo)*100).toFixed(2);
  $("shap").innerHTML = R.shapley.map(s=>`<div class="shap"><div>${esc(s.c)}</div><div class="track" style="border-left:none"><span style="position:absolute;left:${P(0)}%;top:0;bottom:0;border-left:1px solid var(--ink)"></span><div class="b" style="left:${P(Math.min(0,s.v))}%;width:${(P(Math.abs(s.v))-P(0)).toString()}%;background:${s.c==='Margen neto'?'var(--cu)':'var(--stone)'}"></div><div class="ci" style="left:${P(s.lo)}%;width:${P(s.hi)-P(s.lo)}%"></div></div><div class="num"><b>${f(s.v)} %</b></div></div>`).join("") +
    `<p class="note">IC 95 %: ${R.shapley.map(s=>`${esc(s.c)} [${f(s.lo)}; ${f(s.hi)}]`).join(" · ")}. N = 1409 variaciones.</p>`;
  const pv = p => p<0.001? "p < 0,001" : `p = ${f(p,3)}`;
  const H = [
    ["H1. Más pasivo/patrimonio eleva el ROE (β₁ > 0)", `β₁ = ${f(R.H1.b,3)} (EE ${f(R.H1.se,3)}), ${pv(R.H1.p1)}; IC 95 % [${f(R.H1.ic[0],2)}; ${f(R.H1.ic[1],2)}]`, R.H1.decision],
    ["Complemento. Deuda con costo financiero / patrimonio", `β = ${f(R.deuda_fin.b,3)} (EE ${f(R.deuda_fin.se,3)}), p = ${f(R.deuda_fin.p,3)}: la deuda que paga intereses se asocia con un ROE menor`, null],
    ["H2. El precio del cobre eleva el ROE (β₂ > 0)", `β₂ = ${f(R.H2.b,2)} por unidad de ln(cobre) (EE ${f(R.H2.se,2)}), ${pv(R.H2.p1)}`, R.H2.decision],
    ["H3. El margen aporta más a la varianza del ROE que la rotación y el multiplicador", `Diferencia de Shapley: ${f(R.H3.dif_rot)} p.p. frente a rotación y ${f(R.H3.dif_mult)} p.p. frente a multiplicador; p bootstrap = ${f(R.H3.p,4)}`, R.H3.decision],
    ["H4. El ROE pasado precede al pasivo/patrimonio (Granger, 4 rezagos)", `χ² = ${f(R.H4.chi2,2)}, ${pv(R.H4.p)}; suma de rezagos ${f(R.H4.suma,4)}. El ajuste ocurre por crecimiento del patrimonio, no por menos pasivo.`, R.H4.decision],
  ];
  $("hipBody").innerHTML = H.map(h=>`<tr><td><b>${esc(h[0])}</b></td><td>${esc(h[1])}</td><td>${h[2]===null?'<span class="tag no">Robustez</span>':h[2]?'<span class="tag si">Se rechaza H0</span>':'<span class="tag no">No se rechaza H0</span>'}</td></tr>`).join("") +
    `<tr><td colspan="3" class="note" style="text-align:left">Efectos fijos con errores Driscoll-Kraay, N = ${R.n_base}; R² intra = ${f(R.base.r2_within,3)}. α = 0,05. Fuente: tabla24 y resultados_clave.json.</td></tr>`;
}

// ---------- render ----------
function render(){
  kpis();
  const nm = st.emp<0? "Panel completo" : EMP[st.emp].nombre;
  const ser = k => { const s=[{n:nm, d:porAnio(st.emp,k), c:"var(--cu)", w:2.5, main:true}]; if(st.emp>=0) s.unshift({n:"Panel", d:porAnio(-1,k), c:"var(--stone)", w:1.5}); return s; };
  $("tEvo").textContent = st.emp<0? "ROE trimestral del panel, mediana de cada año" : `ROE trimestral de ${nm}, mediana de cada año`;
  $("legEvo").innerHTML = `<span><i style="background:var(--cu)"></i>${esc(nm)}</span>` + (st.emp>=0? '<span><i style="background:var(--stone)"></i>Panel completo</span>' : '');
  const roeS = ser(C.roe); roeS[roeS.length-1].area = true;
  lineas($("figRoe"), roeS, {zero:true, dec:1});
  lineas($("figCu"), [{n:"Cobre", d:MACRO.filter(m=>m[0]>=st.y0&&m[0]<=st.y1).map(m=>[m[0],m[1]]), c:"var(--pat)", w:2, main:true}], {dec:2, ticks:2, zero:false});
  lineas($("fMar"), ser(C.mar), {dec:1, r:48});
  lineas($("fRot"), ser(C.rot), {dec:3, r:48});
  lineas($("fMul"), ser(C.mul), {dec:2, r:48});
  lineas($("fApa"), ser(C.apa), {dec:2, r:48});
  dispersion($("figSc"));
  estructura(); tabla();
}
$("legGrp").innerHTML = Object.entries(GCOL).map(([g,c])=>`<span><b style="background:${c}"></b>${g}</span>`).join("");
estaticos(); render();
const ro = new ResizeObserver(ents => ents.forEach(en => en.target._draw && en.target._draw()));
document.querySelectorAll(".fig").forEach(el => ro.observe(el));
}
</script>
</body>
</html>
"""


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
            .replace("__NTOTAL__", str(len(df))))
    RUTA_SALIDA.write_text(html, encoding="utf-8", newline="\n")
    print(f"Dashboard escrito en {RUTA_SALIDA} ({RUTA_SALIDA.stat().st_size/1024:.0f} KB, "
          f"{len(df)} filas, {len(info)} empresas)")


if __name__ == "__main__":
    main()
