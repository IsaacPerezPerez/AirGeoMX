# AirGeoMX — evaluación anual exploratoria O₃ 2023

Configuración fijada **antes** de predicciones: `AirGeoMX-O3-2023-principal32-NN-IDWp2-v1`, firma SHA-256 `1524e7cf088fced9b0e029051594e13fb21ea435e0816cc845d11c0789b8f8fb`. La [configuración](configuracion_fijada.json) identifica los 32 UID y códigos, la proyección, reglas, tolerancias, hipótesis horaria, hashes de insumos y versiones exactas de código. No se ajustaron k=5 ni p=2 según los errores.

## Alcance y resultados

Hay **280 320** casos objetivo–etiqueta (32 × 8 760); **118 869 emisiones**, **89 711 evaluables**, **29 158 emisiones sin referencia** y **161 451 abstenciones**. De las abstenciones, 2 976 se deben a menos de cinco donantes y 158 475 a objetivo exterior; ninguna a borde o geometría degenerada. NN e IDW p=2 comparten exactamente los casos por objetivo. Hay 212 041 referencias numéricas, pero muchas carecen de soporte local. El cero numérico se conserva como observación, nunca como falta.

| Resumen anual | Estaciones con n>0 | n agrupado | MAE NN | MAE IDW p=2 | RMSE NN | RMSE IDW p=2 | Sesgo NN | Sesgo IDW p=2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Igual peso entre estaciones evaluables | 23/32 | — | 0.006622 | 0.005316 | 0.009187 | 0.007227 | −0.001017 | −0.001086 |
| Agrupado por observaciones, separado | — | 89 711 | 0.006460 | 0.005247 | 0.009359 | 0.007588 | −0.000554 | −0.000409 |

Todas las métricas están en **ppm**; sesgo = predicción menos observación. El RMSE de igual peso es la media de los RMSE por estación, mientras que el RMSE agrupado usa todos los errores. El promedio de 32 estaciones **no está definido**: nueve tienen n=0. Los 23 integrantes de igual peso son **AJM, CAM, CCA, CUA, FAC, HGM, IZT, LPR, LLA, MER, NEZ, PED, SAG, MGH, TAH, TLA, TLI, UIZ, VIF, XAL, GAM, SAC y MON**. Sin evaluación: **ACO, ATI, CHO, UTTT, ATO, TPJ, TIZ, INN y AJU**. Permanecen como objetivos y constan sus abstenciones; ninguna se descartó por error alto.

IDW p=2 tuvo menor MAE anual en 22 de las 23 estaciones evaluables; **AJM** es la excepción (NN 0.010909; IDW 0.011257 ppm, n=6 282). La comparación es pareada en los mismos casos de cada estación. No prueba desempeño regional sin estación ni precisión operativa. VIF (n=90), SAG (n=290) y TLI (n=458) tienen cobertura anual limitada. Hay **168 pares estación–mes sin casos evaluables** y **22 con 1≤n<30**; sus errores quedan vacíos, no en cero.

## Antecedente de julio y resto del año

Las fechas **1–14 de julio** son antecedente ya inspeccionado; el protocolo local multisitio se desarrolló usando parte de julio. En esas fechas hay n=3 109 y 13 estaciones evaluables: MAE de igual peso NN 0.005511, IDW 0.004651 ppm; MAE agrupado NN 0.005084, IDW 0.004466 ppm. En el **resto del año** (1 de enero–30 de junio y 15 de julio–31 de diciembre), n=86 602 y 23 estaciones evaluables: MAE de igual peso NN 0.006634, IDW 0.005345 ppm; MAE agrupado NN 0.006510, IDW 0.005275 ppm. RMSE y sesgo de ambos periodos, con integrantes y n, están en [resumen.json](resultados/resumen.json) y las tablas `metricas_periodos.csv`. Estos resúmenes tienen diferentes conjuntos de estaciones evaluables; no se interpreta su diferencia como efecto temporal aislado. **Todo 2023 no es una prueba completamente independiente.**

## Distancias, trazabilidad y límites

Cada fila de los [bloques de predicciones](bloques) conserva objetivo UID, fecha y hora publicadas, disponibilidad de referencia, lista de donantes y sus UID, valores, distancias completas, pesos, estimaciones, errores o motivo de abstención. Las distancias al primer y quinto donante en casos evaluables se resumen por estación y mes en `distancias_mensual.csv`, por estación y año en `distancias_anual.csv`, y por los dos periodos en `distancias_periodos.csv`. No se impuso radio máximo ni se amplió el prefijo de cinco para conseguir emisión. Las [tablas mensuales](resultados/metricas_mensual.csv), [anuales](resultados/metricas_anual.csv) y de cobertura conservan n y campos vacíos donde no hay evaluación.

![Errores, sesgo y cobertura por estación](resultados/01_territorio_errores_sesgo_cobertura.png)

![Errores, sesgo y cobertura mensual](resultados/02_meses_errores_sesgo_cobertura.png)

Las figuras muestran ubicaciones puntuales de ficha, sin interpolar errores a polígonos. En las métricas, gris representa n=0 y punto blanco 1≤n<30. Las ubicaciones de ficha no certifican la permanencia de las estaciones en 2023.

Se unen **etiquetas de fecha y hora publicadas**, incluida 00:00, sin conversión UTC ni desplazamiento. La igualdad de intervalo físico y huso entre redes/fuentes no está verificada. Por tanto, las 174 evaluaciones con algún donante de otra red y las 76 251 con alguna fuente distinta de la del objetivo dependen expresamente del supuesto de reloj común. Cualquier comparación de soporte con la red anterior de 16 estaciones depende también de ese supuesto; aquí **no se calcularon errores de la red de 16**, por lo que no se atribuyen cambios de error a algoritmo, donantes o casos. El diagnóstico previo sólo comparó soporte geométrico.

La selección de la principal es exploratoria; calidad individual, equivalencia horaria y vigencia histórica de coordenadas siguen pendientes. El soporte interior de cinco estaciones no garantiza continuidad espacial ni representatividad de O₃. La [verificación](resultados/verificacion.json) confirmó 384 pares estación–mes con el diagnóstico previo y recalculó 1 536 casos con el estimador comprobado, además de pruebas sintéticas de exclusión, selección, pesos y abstenciones.
