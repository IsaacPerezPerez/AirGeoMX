# AirGeoMX — viabilidad anual de Ridge por desnivel, sin entrenamiento

**03-11-2026. Dictamen:** la corrección de IDW por `Δz` tiene **89 711 casos anuales interiores con referencia y elevación comprobada**, repartidos entre **23 de 32 estaciones** bajo LOSO. La selección interna por estaciones tiene soporte geométrico: 701 de 992 pliegues internos tienen validación interior con referencia y al menos dos estaciones con filas interiores de entrenamiento; los 992 tienen ese mínimo de entrenamiento. Esto establece viabilidad de **conteo**, no beneficio de Ridge. No se calcularon predicciones ni errores nuevos.

## Por qué v2

El diseño v1 con temperatura se conserva en `viabilidad_loso_ambiental_2023_v1`. Sus 646 casos conjuntos interiores de la muestra quedaron todos en centro. Eso no justifica adquirir TMP anual para evaluar periferias. V2 elimina TMP y usa únicamente el desnivel estático CEM 3.0; no atribuye a la elevación una causa de los errores observados. Las reglas de O₃, los 32 UID y la geometría anual se reutilizan sin cambio. `configuracion_fijada.json` (SHA-256 `88b14a87276842d5e5b723f72a70129f1af1d3355eefb7b617446e4ecd077b17`) se fijó antes del conteo final.

## Elevación CEM 3.0

Se reutilizó el GeoTIFF conservado `cem3_consulta_interior.tif` para verificar la extracción: en 19.44, −99.16 corresponde **2 229 m** a fila 7, columna 7. La prosa v1 que decía 2 230 m era una discrepancia de límite de píxel ya documentada. Ese recorte no cubre ninguna de las 32 estaciones. Se obtuvieron **32 recortes WCS pequeños de 0.002° × 0.002°**, uno por estación, desde la [herramienta CEM del INEGI](https://www.inegi.org.mx/app/geo2/elevacionesmex/), de la **versión 3.0** y capa `cem30_workespace:cem3_r15`, no de la versión 4.0. Cada archivo tiene 14 × 14 píxeles y 917 bytes; los 32 suman 29 344 bytes. La petición usó EPSG:4326 y `resx=resy=0.0001388889°`; la transformación entregada tiene paso aproximado de 0.000142857°. El detalle de solicitud, coordenada, archivo, SHA-256, transformación, celda y valor está en `elevaciones_CEM3_32.json` y la tabla CSV homónima.

La extracción usa `ModelTransformationTag` del GeoTIFF, ajusta índices a entero si la diferencia es ≤1e−8 píxeles y aplica `floor`, asignando un límite al píxel este/sur. No interpola píxeles. El NoData publicado en los recortes es **−32768** y no apareció en los 32 puntos. Todos dieron Z finita, de **2 089 a 3 080 m**. La elevación nominal del producto es 15 m y Z está en metros; eso no es una precisión vertical de 15 m. [INEGI documenta CEM 3.0 y su marco ITRF92 época 1988.0](https://www.inegi.org.mx/contenidos/programas/entic/2013/doc/inf2013.pdf); el GeoTIFF solicitado declara EPSG:4326. La equivalencia con el marco de las coordenadas de ficha no está conciliada. En AJM, el CEM extraído da **2 597 m**, frente a **2 619 msnm** en la ficha citada por el antecedente: diferencia de 22 m sin causa establecida. No se dispone de una altitud de ficha comparable para todas las estaciones ni de coordenadas históricas definitivas.

## Elegibilidad anual

La base local tiene **280 320 posiciones** (32 × 8 760), **212 041 referencias numéricas** y **68 279 nulos publicados**, sin huecos de fila para estos UID. Todos los objetivos y donantes tienen Z válida; por tanto, la elegibilidad con `Δz` coincide con la geométrica interior de LOSO. El conteo reproduce exactamente los **384 pares estación–mes** de soporte de la evaluación anual conservada. `conteos_externos_estacion_mes_clase.csv` contiene **32 × 12 × 5 clases**, incluidas las combinaciones con cero.

| Zona de desglose | Referencias numéricas | Interior elegible | Exterior experimental con referencia |
|---|---:|---:|---:|
| Centro | 97 838 | 62 083 | 35 719 |
| Norte | 35 030 | 90 | 34 662 |
| Oriente | 14 116 | 636 | 13 477 |
| Poniente | 13 227 | 912 | 12 315 |
| Sur | 51 830 | 25 990 | 25 840 |
| **Total** | **212 041** | **89 711** | **122 013** |

Las 23 estaciones con algún caso interior son AJM, CAM, CCA, CUA, FAC, HGM, IZT, LPR, LLA, MER, NEZ, PED, SAG, MGH, TAH, TLA, TLI, UIZ, VIF, XAL, GAM, SAC y MON. Conservan **cero** ACO, ATI, CHO, UTTT, ATO, TPJ, TIZ, INN y AJU. El norte tiene solo **90** casos interiores, todos de VIF; no se presenta esto como validación de toda la periferia. Los 122 013 exteriores con referencia son exclusivamente diagnósticos y no habilitan extrapolación en la aplicación. Por estación y mes se entregan tablas completas, sin borrar grupos sin casos.

## Particiones internas y decisión

`viabilidad_particiones_internas_992.csv` cuenta para cada pareja externa/interna la validación de la estación interna y las filas de entrenamiento que excluyen además al pseudoobjetivo de sus donantes. Las **992** parejas tienen filas interiores en **19–23 estaciones de entrenamiento**. **701** tienen además validación interior con referencia; las otras 291 quedan con n=0, no con error cero. Cada pliegue externo tiene **21–23** estaciones internas viables para seleccionar `λ`. Los 23 objetivos externos con casos interiores también tienen esa selección interna viable; los otros nueve quedan sin evaluación interior aunque su ajuste interno sería geométricamente posible.

El [protocolo v2](PROTOCOLO_V2.md) fija fórmula residual, pesos iguales por estación, escalado solo con entrenamiento, `λ ∈ {0.01, 0.1, 1}`, métricas, truncamiento de negativos a cero y criterio pareado frente a NN e IDW reconstruidos. Separa mejora **interior** de comportamiento **exterior experimental**. El año **2023 es desarrollo ya inspeccionado**. Sigue pendiente verificar la vigencia histórica de coordenadas, el marco de referencia CEM–fichas y la igualdad de intervalo/huso entre redes O₃; las cifras de soporte no prueban precisión ni mejora. No se entrenó Ridge, no se adquirió TMP y no se modificó `app_zmvm_anual`.

## Reproducción local

Desde la raíz del proyecto: `python viabilidad_ridge_desnivel_2023_v2/preparar_conteo.py`; compilar `contar_soporte.cpp` con `g++ -std=c++17 -O3`; ejecutar el binario con la carpeta v2 como argumento; ejecutar `python viabilidad_ridge_desnivel_2023_v2/resumir_conteo.py`. `verificacion.json` guarda hashes y totales. `obtener_cem.py` reutiliza archivos v2 existentes; ante un fallo WCS registra la solicitud, se detiene y no reintenta automáticamente.
