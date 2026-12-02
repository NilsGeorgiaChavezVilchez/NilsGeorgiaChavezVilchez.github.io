# Diccionario de variables

Archivo: `datos_procesados/datos_procesados_2024200493L.csv`. Separador: punto y coma (`;`), punto decimal. Orden de columnas: Id; anio; periodo; trimestre; empresa; cod_smv; moneda; activos; pasivos; patrimonio; ingresos; utilidad_neta; roe; roa; margen_neto; rotacion; multiplicador; apalancamiento; activos_musd; ln_activos; roe_w; apalancamiento_w; precio_cobre; precio_oro; tipo_cambio; ln_cobre; ln_oro; precio_accion; retorno_accion; deuda_financiera; gastos_financieros; ebit; ebt; deuda_fin_patrimonio; deuda_fin_patrimonio_w; deuda_fin_activos; pasivo_sin_costo_activos; carga_tributaria; carga_intereses; margen_operativo; activos_prom; patrimonio_prom; roe_prom; roa_prom; patrimonio_negativo; cambio_moneda; atipico_roe (47 columnas; las 18 últimas se agregaron en la versión 2 al final, para no alterar el orden de la versión 1).
Unidad de observación: empresa minera × trimestre. Llave común: `empresa` + `anio` + `trimestre` (o `periodo`).
Frecuencia: trimestral, de 2000T1 a 2025T4, panel no balanceado de 17 mineras y 1489 filas (`FECHA_INICIO = 2000-01-01`, `FECHA_CORTE = 2025-12-31`).

URL de la SMV (vía 2, scraping): `https://www.smv.gob.pe/SIMV/Frm_InformacionFinanciera?data=A70181B60967D74090DCD93C4920AA1D769614EC12`, y la página de detalle `Frm_DetalleInfoFinanciera.aspx` (tablas `grdBalanceGeneral` y `grdEstadoGP`).
Endpoint del BCRP (vía 1, API): `https://estadisticas.bcrp.gob.pe/estadisticas/series/api/{codigo}/json/2000-1/2025-12`.
Yahoo Finance (vía 1, API): `yfinance.Ticker(ticker).history(start, end, interval="1d", auto_adjust=True)`.

| Variable | Definición | Unidad | Frecuencia | Fuente exacta | URL / endpoint |
|---|---|---|---|---|---|
| Id | Número correlativo de la fila (1, 2, 3, ...), ordenado por año, trimestre y empresa | número | – | construido en 03_limpieza_datos.py | – |
| empresa | Nombre corto de la minera | texto | – | SMV, combo "Denominación Social" | URL de la SMV |
| cod_smv | Código interno de la empresa en el portal de la SMV | texto | – | SMV | URL de la SMV |
| periodo | Año y trimestre (p. ej. 2019T3) | texto | trimestral | construido | – |
| anio | Año | número | trimestral | SMV | – |
| trimestre | Trimestre (1 a 4) | número | trimestral | SMV | – |
| moneda | Moneda en que la empresa presenta sus estados (USD o PEN) | texto | trimestral | SMV, encabezado "(EN MILES DE ...)" | página de detalle |
| activos | "TOTAL DE ACTIVOS" / "TOTAL ACTIVO" al cierre del trimestre | miles de la moneda | trimestral | SMV, Estado de Situación Financiera individual | grdBalanceGeneral, columna 1 |
| pasivos | "Total Pasivos" / "Total Pasivo" al cierre del trimestre | miles de la moneda | trimestral | SMV, Estado de Situación Financiera individual | grdBalanceGeneral, columna 1 |
| patrimonio | "Total Patrimonio" / "Total Patrimonio Neto" al cierre del trimestre | miles de la moneda | trimestral | SMV, Estado de Situación Financiera individual | grdBalanceGeneral, columna 1 |
| ingresos | Ingresos del trimestre (columna "Específico"): "Ingresos de Actividades Ordinarias" (2016-2025), "Total de Ingresos de Actividades Ordinarias" (2011-2015) o "Ventas Netas (ingresos operacionales)" (2000-2010) | miles de la moneda | trimestral | SMV, Estado de Resultados individual | grdEstadoGP, columna 1 |
| utilidad_neta | "Ganancia (Pérdida) Neta del Ejercicio" / "Utilidad (Pérdida) Neta del Ejercicio" del trimestre (columna "Específico") | miles de la moneda | trimestral | SMV, Estado de Resultados individual | grdEstadoGP, columna 1 |
| roe | Rentabilidad del patrimonio = utilidad_neta / patrimonio × 100 | % trimestral | trimestral | cálculo con datos SMV | – |
| roa | Rentabilidad del activo = utilidad_neta / activos × 100 | % trimestral | trimestral | cálculo con datos SMV | – |
| margen_neto | Componente DuPont 1 = utilidad_neta / ingresos × 100 | % | trimestral | cálculo con datos SMV | – |
| rotacion | Componente DuPont 2 = ingresos / activos | veces | trimestral | cálculo con datos SMV | – |
| multiplicador | Componente DuPont 3 = activos / patrimonio | veces | trimestral | cálculo con datos SMV | – |
| apalancamiento | Pasivo total / patrimonio = pasivos / patrimonio (incluye pasivos sin costo: proveedores, provisiones, impuestos diferidos) | veces | trimestral | cálculo con datos SMV | – |
| activos_musd | Activos totales en millones de US$ (si la empresa reporta en soles se divide entre tipo_cambio) | millones de US$ | trimestral | SMV + BCRP | – |
| ln_activos | Tamaño = logaritmo natural de activos_musd | log | trimestral | SMV + BCRP | – |
| roe_w | ROE winsorizado al 1 % y 99 % (variable dependiente de la regresión) | % trimestral | trimestral | cálculo | – |
| apalancamiento_w | Deuda / patrimonio winsorizado al 1 % y 99 % (regresor) | veces | trimestral | cálculo | – |
| precio_cobre | Cobre LME, promedio de los 3 meses del trimestre (serie PN01652XM ÷ 100) | US$ por libra | mensual → trimestral | BCRPData | `.../api/PN01652XM/json/2000-1/2025-12` |
| precio_oro | Oro LME, promedio de los 3 meses del trimestre (serie PN01654XM) | US$ por onza troy | mensual → trimestral | BCRPData | `.../api/PN01654XM/json/2000-1/2025-12` |
| tipo_cambio | Tipo de cambio interbancario, promedio del trimestre (serie PN01207PM) | S/ por US$ | mensual → trimestral | BCRPData | `.../api/PN01207PM/json/2000-1/2025-12` |
| ln_cobre | Logaritmo natural de precio_cobre | log | trimestral | BCRPData | – |
| ln_oro | Logaritmo natural de precio_oro | log | trimestral | BCRPData | – |
| precio_accion | Precio de cierre ajustado del último día hábil del trimestre | moneda de cotización | diario → trimestral | Yahoo Finance (yfinance) | tickers en `01_extraccion_api.py` |
| retorno_accion | Variación porcentual de precio_accion respecto del trimestre anterior | % | trimestral | Yahoo Finance (yfinance) | – |
| deuda_financiera | Deuda con costo: suma de las líneas que devengan interés. 2011-2025: "Otros pasivos financieros" (corriente + no corriente, incluye arrendamientos NIIF 16); 2006-2010: "Sobregiros bancarios" + "Obligaciones financieras"; 2003-2005: "Sobregiros bancarios" + "Préstamos bancarios" + "Parte corriente de las deudas a largo plazo" + "Deudas a largo plazo"; 2000-2002: "Sobregiros y pagarés bancarios" + las dos de deudas a largo plazo | miles de la moneda | trimestral | SMV, Estado de Situación Financiera individual | grdBalanceGeneral, columna 1 |
| gastos_financieros | "Gastos financieros" del trimestre, en valor absoluto | miles de la moneda | trimestral | SMV, Estado de Resultados individual | grdEstadoGP, columna 1 |
| ebit | Utilidad operativa: "Utilidad operativa" (2000-2010) o "Ganancia (pérdida) operativa" / "por actividades de operación" (NIIF) | miles de la moneda | trimestral | SMV, Estado de Resultados individual | grdEstadoGP, columna 1 |
| ebt | Utilidad antes de impuestos: "Resultado antes de participaciones y del impuesto a la renta", "Ganancia (pérdida) antes de impuestos" o equivalentes | miles de la moneda | trimestral | SMV, Estado de Resultados individual | grdEstadoGP, columna 1 |
| deuda_fin_patrimonio | Deuda financiera / patrimonio (apalancamiento con costo) | veces | trimestral | cálculo con datos SMV | – |
| deuda_fin_patrimonio_w | deuda_fin_patrimonio winsorizada al 1 % y 99 % (regresor de la especificación complementaria) | veces | trimestral | cálculo | – |
| deuda_fin_activos | Deuda financiera / activos | proporción | trimestral | cálculo con datos SMV | – |
| pasivo_sin_costo_activos | (pasivos − deuda_financiera) / activos | proporción | trimestral | cálculo con datos SMV | – |
| carga_tributaria | DuPont de 5 factores, factor 1 = utilidad_neta / ebt (solo si ebt > 0, ebit > 0, ingresos > 0 y patrimonio > 0) | veces | trimestral | cálculo | – |
| carga_intereses | DuPont de 5 factores, factor 2 = ebt / ebit (misma condición) | veces | trimestral | cálculo | – |
| margen_operativo | DuPont de 5 factores, factor 3 = ebit / ingresos × 100 (misma condición) | % | trimestral | cálculo | – |
| activos_prom | Activos promedio = (cierre del trimestre + cierre del trimestre anterior) / 2; solo si el trimestre anterior es consecutivo y está en la misma moneda | miles de la moneda | trimestral | cálculo | – |
| patrimonio_prom | Patrimonio promedio, misma regla que activos_prom | miles de la moneda | trimestral | cálculo | – |
| roe_prom | utilidad_neta / patrimonio_prom × 100 (ROE con saldo promedio; se compara con roe en el análisis) | % trimestral | trimestral | cálculo | – |
| roa_prom | utilidad_neta / activos_prom × 100 | % trimestral | trimestral | cálculo | – |
| patrimonio_negativo | 1 si patrimonio ≤ 0 (la fila se conserva, pero roe, multiplicador y apalancamiento quedan vacíos) | indicador 0/1 | trimestral | cálculo | – |
| cambio_moneda | 1 si la empresa cambió de moneda de presentación respecto del trimestre anterior | indicador 0/1 | trimestral | cálculo | – |
| atipico_roe | 1 si el ROE está fuera de [Q1 − 3·RIC, Q3 + 3·RIC]; se marca y NO se elimina | indicador 0/1 | trimestral | cálculo | – |

Notas:
- La identidad DuPont se cumple fila por fila: roe = margen_neto × rotacion × multiplicador (03 y 04 lo verifican).
- Los valores de activos, pasivos, patrimonio, ingresos y utilidad_neta están en las unidades del portal, para que se puedan cotejar directamente con la SMV.
- Las razones (roe, multiplicador, apalancamiento, etc.) quedan vacías cuando el patrimonio es negativo o el total de activos es cero; margen_neto queda vacío cuando los ingresos son cero o negativos.
- `retorno_accion` solo existe para las 9 mineras con ticker en Yahoo Finance y desde que Yahoo tiene precios (las acciones de la BVL, desde 2008 aprox.). Para Southern Peru se usa la acción de su matriz, Southern Copper (SCCO).
- Versión 2: la winsorización se aplica solo a las columnas `*_w` de la regresión. Margen, rotación y multiplicador nunca se winsorizan, así que la identidad DuPont se cumple con las razones originales (error máximo en el log: 1.42e-14 p.p., calculado antes de redondear; con los valores del CSV, redondeados a 6 decimales, el error máximo es 0.0014 p.p.).
- Versión 2: los logaritmos se calculan con `log_seguro()`, que deja vacío (no −inf) cualquier valor cero o negativo.
- Versión 2: `datos_procesados/control_trimestral_vs_acumulado.csv` compara la suma de los trimestres "específicos" con la columna "acumulado" de la SMV, para confirmar que los flujos son trimestrales y no acumulados.
