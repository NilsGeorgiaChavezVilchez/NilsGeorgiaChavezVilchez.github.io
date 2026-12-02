# Carpeta N.º 3 – Base de datos y código

- **Estudiante:** Nils Georgia Chavez Vilchez
- **Código de matrícula:** 2024200493L
- **Curso:** Finanzas I (055D), UNCP, 2026-II, Unidad II
- **Tema N.º 87:** Apalancamiento y rentabilidad de las mineras peruanas: descomposición DuPont
- **Periodo:** `FECHA_INICIO = 2000-01-01`, `FECHA_CORTE = 2025-12-31` (2000T1 a 2025T4, 104 trimestres)
- **Fecha de extracción:** 25 y 26 de noviembre de 2026 (ver `log_ejecucion.txt`)
- **Repositorio GitHub:** https://github.com/NilsGeorgiaChavezVilchez/Apalancamiento-y-rentabilidad-de-las-mineras-peruanas

## Base obtenida

`datos_procesados/datos_procesados_2024200493L.csv`: panel no balanceado de **17 mineras, 2000T1-2025T4, 1489 observaciones empresa-trimestre**, 47 columnas separadas por punto y coma (`;`), con punto decimal. Las primeras 29 columnas son las variables básicas del panel y las 18 últimas son derivadas (deuda financiera, gastos financieros, EBIT, EBT, DuPont de cinco factores, saldos promedio y marcas de calidad; ver `diccionario_variables.md`). La primera columna es `Id` (1, 2, 3...), seguida de `anio`, `periodo` y `trimestre`; las filas están ordenadas por año, trimestre y empresa. Llave común: `empresa` + `anio` + `trimestre`.

- 13 mineras vigentes en la SMV y 4 que ya dejaron de reportar (Raura, Condestable, Yanacocha y Gold Fields La Cima). Incluir a las retiradas reduce el sesgo de supervivencia.
- El único hueco interno del panel es Nexa Perú 2004T4: la SMV no lista ese documento. Cerro Verde empieza en 2000T4.
- Todas las filas son reales. Hay 31 trimestres con patrimonio negativo (Nexa Atacocha, Condestable y San Ignacio de Morococha) y 1 con activos totales en cero (Shougang 2005T1, inconsistencia de la fuente). En esas filas se conservan las cuentas, pero el ROE y las razones quedan vacías, así que la regresión usa **1457 observaciones**.
- Los estados de 2000-2010 siguen el plan contable anterior a las NIIF. Por eso `03_limpieza_datos.py` busca cada cuenta con varios nombres posibles (p. ej. "Ventas Netas (ingresos operacionales)" hasta 2010, "Ingresos de Actividades Ordinarias" desde 2011).

**SHA-256 de `datos_procesados_2024200493L.csv` (30 de noviembre de 2026; `03_limpieza_datos.py` lo calcula y lo escribe en el log):**

```
dcff5280d0460aa671c18dcf07809bf0af380e49785f90e9779cce8e08f8582f
```

El archivo se guarda con fin de línea `\n` para que el SHA-256 sea el mismo en Windows y en Linux. Los hashes anteriores están en «Historial de la base», al final.

## Tratamiento y calidad de los datos

- **Pasivo total ≠ deuda financiera.** `pasivos` es el pasivo total; `deuda_financiera` suma solo los pasivos con costo financiero (sobregiros, préstamos, obligaciones financieras, deudas de largo plazo y "otros pasivos financieros" corrientes y no corrientes). En promedio la deuda financiera es el 12.7 % de los activos y el pasivo sin costo el 25.3 %.
- **Trimestral frente a acumulado.** El ROE usa la columna "Específico" (flujo del trimestre). `datos_procesados/control_trimestral_vs_acumulado.csv` compara la suma de los trimestres con la columna "Acumulado" del año: coinciden el 91.8 % de los ingresos y el 88.0 % de las utilidades; las diferencias se concentran en 2000–2004, cuando coinciden el 61.1 % de los ingresos y el 59.3 % de las utilidades, frente al 98.8 % y el 94.6 % desde 2005; la fuente no registra la causa (posibles reexpresiones). De las 80 diferencias posteriores a 2004, 16 son de empresas que cambiaron de moneda de presentación durante 2006 (Southern Peru en 2006T2; Buenaventura, Corona, El Brocal, Nexa Perú y Raura en 2006T4). La mediana de las diferencias nuevas es 1.27 % del acumulado. El ROE usa el flujo trimestral ("Específico"), por lo que no depende del acumulado. Solo 1 trimestre tiene "Específico" igual al "Acumulado" (Gold Fields La Cima 2008T3, ingresos, con ventas nulas en los trimestres previos).
- **Saldos de cierre y promedio.** El ROE principal usa el patrimonio al cierre del trimestre (`roe`); `roe_prom` y `roa_prom` usan el promedio del cierre actual y el anterior (solo trimestres consecutivos en la misma moneda) y se usan como robustez.
- **Moneda.** 748 estados en US$ y 741 en soles, con 14 cambios de moneda dentro de una empresa. Las razones no dependen de la moneda; los activos se convierten a US$ con el tipo de cambio del trimestre.
- **Patrimonio negativo, ceros y logaritmos.** Con patrimonio ≤ 0 el ROE, el multiplicador y las razones de deuda quedan vacíos (`patrimonio_negativo = 1`). Los logaritmos solo se toman de valores positivos (función `log_seguro`).
- **Winsorización.** Solo se winsorizan (1 % y 99 %) las variables de la regresión (`roe_w`, `apalancamiento_w`, `deuda_fin_patrimonio_w`). La identidad DuPont se verifica y se descompone siempre con las razones originales (error máximo 1.4e-14, calculado antes de redondear; con los valores del CSV, redondeados a 6 decimales, el error máximo es 0.0014 p.p.).
- **Atípicos.** 42 ROE fuera de 3 rangos intercuartílicos se marcan (`atipico_roe`) y se conservan; la robustez reestima el modelo sin ellos.

## Fuentes y endpoints

| Vía | Fuente | Qué se extrae | Endpoint / URL |
|---|---|---|---|
| 1. API | BCRPData (BCRP) | Cobre LME (PN01652XM), oro LME (PN01654XM), tipo de cambio interbancario (PN01207PM); mensual | `https://estadisticas.bcrp.gob.pe/estadisticas/series/api/{codigo}/json/2000-1/2025-12` |
| 1. API | Yahoo Finance (yfinance) | Precio de cierre diario ajustado de 9 acciones (BVN.LM, CVERDEC1.LM, SCCO, MINSURI1.LM, VOLCABC1.LM, NEXAPEC1.LM, ATACOBC1.LM, BROCALI1.LM, CORAREI1.LM) | `yfinance.Ticker(t).history(start, end, interval="1d")` |
| 2. Scraping | SMV, Información Financiera | Estado de Situación Financiera y Estado de Resultados **individuales trimestrales** de 17 mineras (vigentes y retiradas) | `https://www.smv.gob.pe/SIMV/Frm_InformacionFinanciera?data=A70181B60967D74090DCD93C4920AA1D769614EC12` → `Frm_DetalleInfoFinanciera.aspx` |

Empresas (código SMV). **Vigentes:** Buenaventura (50), Cerro Verde (93832), Southern Peru Copper Corporation, Sucursal del Perú (194), Minsur (168), Volcan (46703), Nexa Resources Perú (59), Nexa Resources Atacocha (74), El Brocal (255), Poderosa (300), Shougang Hierro Perú (76984), Santa Luisa (77), San Ignacio de Morococha (61) y Corona (14668). **Retiradas** (se consultan marcando la casilla "Retiradas" del portal): Raura (76), Condestable (75), Minera Yanacocha (112759) y Gold Fields La Cima (112236). También se consultaron los códigos antiguos de Volcan (203) y El Brocal (20084), pero no aportaron filas: el 203 devolvió una página vacía en 2001T4 y el 20084 no lista documentos. Ambas series provienen de su código vigente.

Ninguna fuente necesita clave (`.env.example` se deja como plantilla). El scraping de la SMV usa una pausa de 1,5 s entre solicitudes y un User-Agent identificable. El `robots.txt` de www.smv.gob.pe redirige (301) a gob.pe/smv, y el de gob.pe no prohíbe la ruta `/SIMV/`. No hubo bloqueos, por eso no hay `incidencias_fuente.md`.

¿Por qué los estados financieros salen de la SMV y no de yfinance? yfinance solo entrega 4 o 5 trimestres de estados financieros, lo que no alcanza para los 104 trimestres del panel. Por eso yfinance se usa para los precios de las acciones (retorno trimestral: tablas 06 y 10a a 10c, figura 07).

## Orden de ejecución

Desde la carpeta del proyecto (Python 3.13):

```bash
pip install -r requirements.txt
python codigo/01_extraccion_api.py     # BCRP + yfinance  -> datos_crudos/api_*.csv / .json  (~30 s)
python codigo/02_scraping_web.py       # SMV              -> datos_crudos/smv_html/ y datos_crudos_2024200493L.csv (~3 a 4 h desde cero)
python codigo/03_limpieza_datos.py     # une y limpia     -> datos_procesados/datos_procesados_2024200493L.csv
python codigo/04_analisis.py           # tablas y figuras -> salidas/  (~1 a 3 min)
```

Si los crudos ya existen, `01_extraccion_api.py` no los sobrescribe: guarda la descarga nueva como `*_reejecucion_AAAAMMDD_HHMM` (Yahoo Finance puede recalcular los precios ajustados, por eso una descarga puede diferir un poco). Así el hash de la base declarada no cambia; para reemplazarlos, poner `PROTEGER_CRUDOS = False`.

`02_scraping_web.py` abre una sesión nueva del portal por empresa (si una consulta falla, la sesión ASP.NET queda inválida) y guarda cada página HTML descargada. Si los HTML ya existen en `datos_crudos/smv_html/`, no los vuelve a pedir (`USAR_CACHE = True`). Para una descarga completa desde cero, borra esa carpeta o pon `USAR_CACHE = False`.

## Estructura

```
codigo/            01_extraccion_api.py, 02_scraping_web.py, 03_limpieza_datos.py, 04_analisis.py
datos_crudos/      datos_crudos_2024200493L.csv (SMV, cuentas tal como aparecen en el portal, en texto)
                   smv_html/ (1490 páginas originales de la SMV), smv_indice_documentos.csv
                   api_bcrp_crudo.json / .csv, api_yfinance_crudo.csv
datos_procesados/  datos_procesados_2024200493L.csv (base final)
                   control_trimestral_vs_acumulado.csv (control de calidad que genera 03 y usa 04 en la tabla05)
salidas/           tabla01 a tabla28 (.csv y .tex), figura01 a figura15 (.svg y .png de 300 ppp),
                   resultados_clave.json, detalle_modelos.txt, resumen_resultados.txt
README.md, diccionario_variables.md, requirements.txt, .env.example, log_ejecucion.txt
```

La matriz de los 20 antecedentes (tabla01) va escrita dentro de `04_analisis.py`, así la carpeta solo tiene lo que pide la consigna.

## Modelo y análisis econométrico

La tabla21 incluye la heterogeneidad por moneda de presentación: un modelo con pendientes de pasivo/patrimonio y cobre propias de los estados en US$ y en soles (N = 1457). Pasivo/patrimonio: US$ 1.351 (p = 0.059) y soles −0.829 (p = 0.215); Wald de igualdad χ² = 5.11 (p = 0.024). Cobre: χ² = 0.06 (p = 0.800). Ninguna pendiente de pasivo/patrimonio es significativa al 5 %, aunque la diferencia entre monedas sí lo es (p = 0.024).

En la tabla18c (complemento de H4), el pasivo y el patrimonio están en la moneda de presentación, así que su crecimiento excluye los 14 trimestres en que una empresa cambia de moneda (`cambio_moneda` = 1), donde la variación mezclaría el cambio de moneda con el crecimiento real. El ROE pasado anticipa el crecimiento del patrimonio (χ² = 88.45, p < 0.001) y no el del pasivo (χ² = 2.60, p = 0.627).

Modelo central (identidad contable): **ROE = margen neto × rotación de activos × multiplicador de capital**.

Modelo de panel (definido antes de ver los resultados):

ROE_it = a_i + b1·(Pasivo/Patrimonio)_it + b2·ln(Cobre)_t + b3·ln(Activos)_it + b4·TC_t (o ln Oro_t) + e_it

El margen, la rotación y el multiplicador nunca entran como regresores del ROE (su producto es el ROE); se usan como variables dependientes en los canales DuPont.

**Hipótesis** (las cuatro originales, sin cambios de enunciado; tabla 24 con H0, H1, prueba, α = 0.05, estimación, EE, estadístico, p, IC 95 %, decisión e interpretación):

- H1: β1 > 0 (t unilateral, efectos fijos con errores Driscoll-Kraay). **No se rechaza H0.**
- H2: β2 > 0 (t unilateral). **Se rechaza H0.**
- H3: la contribución de Shapley del margen a la varianza de las variaciones del ROE supera a la de la rotación y a la del multiplicador (dos contrastes unilaterales con 1999 réplicas bootstrap por bloques de empresa y por bloques de 5 trimestres comunes, con sensibilidad a 4 y 8; p = el mayor; intersección-unión). **Se rechaza H0.**
- H4: los rezagos del ROE preceden al pasivo/patrimonio (Wald de Granger, 4 rezagos). **Se rechaza H0**; se interpreta como precedencia predictiva, no como causalidad económica. La tabla18c muestra que el ajuste ocurre por crecimiento del patrimonio y no por reducción del pasivo.

| Paso | Salidas | Contenido |
|---|---|---|
| Marco | tabla01 a tabla05, figuras 01 y 02 | Matriz de antecedentes, operacionalización, fundamentación de hipótesis, caracterización de empresas, auditoría y control de calidad, disponibilidad de datos |
| Descriptivos | tabla06 a tabla08, figuras 03 a 06 y 13 | Estadísticos del panel y por empresa, perfil DuPont de 3 y 5 factores, evolución, estructura financiera, mapas de calor, matriz rentabilidad-apalancamiento |
| Contribuciones (H3) | tabla09, tabla09b, figura 08 | Shapley trimestral (incluye pérdidas) con IC bootstrap por bloques de empresa y de trimestres, episodios 2011→2016 y 2016→2025, y la descomposición de la varianza de ln(ROE) como comparación |
| Correlaciones | tabla10a a tabla10d, tabla11, figuras 07 y 12 | Pearson, Spearman, intra-empresa, parciales; cobre con rezagos y adelantos; rezagos distribuidos |
| Pruebas previas | tabla12a, tabla12b, tabla13 | VIF; Fisher-ADF, CIPS de Pesaran y ADF en niveles y diferencias; F, Breusch-Pagan LM y Hausman; tabla28: sensibilidad de Driscoll-Kraay al ancho de banda (0 a 12) |
| Resultados | tabla14 a tabla17, figura 09 | Siete estimadores; diagnóstico (justifica Driscoll-Kraay); canales DuPont; deuda financiera, saldos promedio, cobre en diferencias, cíclico y con rezagos; modelo en primeras diferencias |
| Endogeneidad | tabla18a, tabla18b, tabla18c, figura 10 | Precedencia de Granger y sus canales (pasivo, patrimonio, deuda financiera); EF con variables instrumentales (dos juegos de instrumentos; Sargan rechaza ambos) y Anderson-Hsiao |
| Robustez | tabla19 a tabla23, figuras 10, 11 y 14 | 13 especificaciones, leave-one-out, heterogeneidad por metal y por moneda (tabla21), magnitud y coeficientes estandarizados, bootstrap por bloques |
| Hipótesis | tabla24 | Contraste consolidado |
| Monte Carlo | tabla25a, figura 15 | Solo validación de supuestos y fuera de muestra (2022-2025). **No se valida** (cobertura del ROE 56 % < 80 %; Ljung-Box rechaza), así que no se generan escenarios |
| Fuentes y muestras | tabla26, tabla27 | Fuentes con fecha de consulta; muestra efectiva de cada análisis |

Semilla aleatoria del bootstrap y del Monte Carlo: **493**, los últimos cuatro dígitos del código de matrícula (0493), como pide la consigna. `resultados_clave.json` guarda los números que cita el artículo.

## Uso de cada fuente en los resultados

- SMV: todas las tablas y figuras (ROE, DuPont, pasivo y deuda financiera, tamaño).
- BCRP: cobre, oro y tipo de cambio en las tablas 06, 10 a 25 y en las figuras 03, 07, 09, 10, 12, 14 y 15.
- Yahoo Finance: retorno de la acción en las tablas 06 y 10a a 10c y en la figura 07.

## Versiones

`04_analisis.py` produce los mismos resultados con Python 3.13.18 y con Python 3.14.0 (ejecución del 1 de diciembre de 2026). Las librerías, con su versión exacta, están en `requirements.txt`.

## Historial de la base

El hash vigente es el de arriba (`dcff5280...582f`). Los anteriores se conservan para trazabilidad:

- `66efc57b...c54d`: primera base, con 29 columnas.
- `d48d0c8a...88b9`: base con las 18 columnas derivadas, construida con una descarga anterior de Yahoo Finance.
- `dcff5280...582f` (30 de noviembre de 2026): misma base regenerada con los datos crudos entregados (extracción de Yahoo Finance del 26 de noviembre a las 14:21, la última del log). Frente a la anterior solo cambian `precio_accion` (hasta 0.000015) y `retorno_accion` (hasta 0.000163 puntos porcentuales).

Del 30 de noviembre al 1 de diciembre de 2026 solo se modificó y volvió a ejecutar `04_analisis.py`: bootstrap por bloques de trimestres comunes para H3, prueba CIPS, modelo en primeras diferencias, tabla28, separación de H4 en la tabla18c (con exclusión de los cambios de moneda), heterogeneidad por moneda en la tabla21 y Monte Carlo reducido a su validación. La base y su SHA-256 no cambiaron.

## Citas (APA 7)

- Banco Central de Reserva del Perú. (2026). *BCRPData: Series estadísticas mensuales* [Base de datos]. Consultado el 26 de noviembre de 2026, de https://estadisticas.bcrp.gob.pe/estadisticas/series/api/
- Superintendencia del Mercado de Valores. (2026). *Información financiera de empresas emisoras* [Base de datos]. Consultado el 25 de noviembre de 2026, de https://www.smv.gob.pe/SIMV/Frm_InformacionFinanciera?data=A70181B60967D74090DCD93C4920AA1D769614EC12
- Yahoo Finance. (2026). *Historical prices* [Base de datos, vía la librería yfinance 1.8.0]. Consultado el 26 de noviembre de 2026, de https://finance.yahoo.com/
