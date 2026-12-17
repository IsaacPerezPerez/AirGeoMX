# Mejora científica y funcional de AirGeoMX — 16/12/2026

## Estado

Se completó una ampliación experimental de los análisis y la aplicación. La aprobación manual del producto sigue pendiente. El ZIP v5 y sus archivos de respaldo no se modificaron: SHA-256 verificado de `AirGeoMX_Entrega_Final_v5.zip`: `f73d22f68fb069a24816f8ae0d12d95a7130d9ed9e9370a5bfcaf1192ae17881`.

La nueva política geográfica usa resultados evaluados con RAMA 2022 y una lectura externa descriptiva de RAMA 2023. No usa 2023 para seleccionar ni ajustar los modelos. Las métricas científicas congeladas A/B/C, sus modelos y predicciones se conservan sin cambios.

## Fuentes y reproducción

- Se verificaron los ZIP originales `22RAMA.zip` y `23RAMA.zip` por CRC y SHA-256 (`058ce560e5a99b535786d42392731c62c9be6f7805d462d0a02b70bb38b864f1` y `3e1cd7799a2f5d7c571455c2f10cc1eeca50558c046c93da3ef254bc5f4dc847`). El original 23RAMA contiene nueve hojas anuales: O3, CO, NO2, SO2, NO, NOX, PM25, PM10 y PMCO.
- También se consultaron y cotejaron sólo los ZIP anuales REDMET 2022 y 2023 (`57ebf94f88cd326b2e7bb8e9e3b2274b23366773dff40e29d2b11b35c96cd8d8` y `a692326c20ad22599975f4a986e2570bfdc96b56c971d734639aac87f32ffcd7`). SEDEMA publica bases anuales y especifica temperatura, humedad relativa, dirección y velocidad del viento como parámetros horarios [en su catálogo](https://www.aire.cdmx.gob.mx/datos.php) y [especificación REDMET](https://www.aire.cdmx.gob.mx/descargas/datos/excel/REDMETxls.pdf).
- El panel conserva las claves RAMA estación-fecha-HORA, con 32 estaciones y 8,760 etiquetas por estación y año. En 2022, 24 estaciones fueron de desarrollo y ocho se reservaron para validación espacial: ACO, AJM, ATI, BJU, FAC, MON, SAG y TLI. El entrenamiento se limita al 01/01–07/08; la validación temporal usa 08/08–19/10; el cuarto trimestre queda excluido.
- Scripts reproducibles: `fase_ampliacion_RAMA_2022_2023_2026-12-16/audit_rama_ampliada.py`, `modelos_hibridos_v1/run_hybrid_experiment.py`, `modelos_hibridos_v1/finalize_hybrid_policy.py` y `modelos_hibridos_v1/rolling_temporal_validation.py`. Resultados, protocolos, paneles, modelos y hashes están en la misma carpeta de fase.

## Auditoría ampliada RAMA 2023

Se reprodujeron los conteos proporcionados:

| Variable | Valores no negativos | Estaciones | Disponibilidad de 280,320 horas |
|---|---:|---:|---:|
| NO | 164,116 | 25 | 58.55 % |
| NOx | 164,116 | 25 | 58.55 % |
| PMco | 55,415 | 10 | 19.77 % |

NO y NOx no añaden ninguna clave de objetivo donde falta NO2. En las 164,116 claves donde NO, NO2 y NOx coinciden, NOx es aproximadamente la suma de NO y NO2; por ello no se combinan en un mismo modelo. PM10 ≈ PM2.5 + PMco al redondeo de 1 µg/m³ en las 55,414 claves con las tres observaciones. PMco se excluyó como predictor para evitar fuga de información.

En las mismas 280,320 claves anuales, faltan PM2.5 con PM10 observado en 55,905 casos; 10,377 de ellos no tienen simultáneamente los cuatro gases. Faltan PM10 con PM2.5 observado en 40,454 casos; 15,975 no tienen los cuatro gases. Hay 62,790 claves con ambas partículas observadas.

## Comparación de predictores en RAMA 2022

Las siguientes comparaciones usan claves comunes para los candidatos de cada fila; MAE y RMSE están en µg/m³. La validación espacial y espacio-temporal cubre pocos sitios en algunos grupos.

### Sustituir NO2 por NO o NOx

| Objetivo | Corte | n / sitios | 4 gases MAE | NO MAE | NOx MAE |
|---|---|---:|---:|---:|---:|
| PM2.5 | Temporal | 8,892 / 8 | 4.682 | 5.287 | 5.268 |
| PM2.5 | Espacial | 4,859 / 2 | 6.650 | 7.160 | 7.225 |
| PM2.5 | Espacio-temporal | 2,672 / 2 | 4.904 | 6.096 | 6.362 |
| PM10 | Temporal | 10,186 / 11 | 10.111 | 10.349 | 10.204 |
| PM10 | Espacial | 15,004 / 5 | 17.956 | 18.350 | 18.221 |
| PM10 | Espacio-temporal | 5,531 / 4 | 12.174 | 12.787 | 12.609 |

NO y NOx perdieron frente a los cuatro gases en los seis cortes pareados. No se incorporaron como sustitutos.

### Meteorología REDMET

La unión por estación-código y etiqueta HORA encuentra códigos compartidos (25 en 2022 y 23 en 2023), pero no acredita la co-ubicación física de cada sensor con cada monitor RAMA. La meteorología reduce el número de casos completos y no mejora de forma consistente el error: PM2.5 tuvo mayor MAE y RMSE en los tres cortes pareados; PM10 mejoró marginalmente el MAE espacial (13.505 a 13.403), pero empeoró su RMSE (17.897 a 18.140) y empeoró ambas métricas en los otros cortes. Por esa falta de ganancia consistente y de co-ubicación verificada, REDMET no se usa en la estimación entregada. Los cuatro ZIP y la auditoría permanecen como evidencia reproducible.

### Concentración observada de la otra partícula

| Objetivo | Corte pareado | n / sitios | Cuatro gases MAE | Cuatro gases + otra partícula MAE |
|---|---|---:|---:|---:|
| PM2.5 | Temporal | 6,164 / 6 | 4.790 | 4.160 |
| PM2.5 | Espacial | 6,837 / 2 | 5.335 | 4.140 |
| PM2.5 | Espacio-temporal | 2,330 / 2 | 4.334 | 3.486 |
| PM10 | Temporal | 6,164 / 6 | 9.347 | 6.432 |
| PM10 | Espacial | 6,837 / 2 | 11.714 | 7.842 |
| PM10 | Espacio-temporal | 2,330 / 2 | 8.857 | 5.747 |

La señal es favorable, pero ambas partículas comparten una relación física y la evidencia espacial independiente se concentra en dos sitios. La estimación con la partícula complementaria se etiqueta como experimental y condicionada a una medición observada; nunca se usa el objetivo como predictor.

## Política híbrida integrada

Se volvió a elegir el orden sólo con el bloque temporal de RAMA 2022, usando métodos admitidos por estación con al menos 500 casos evaluados en una partición 2022. Las salidas negativas se rechazan sin recorte y el método siguiente puede usarse si su propio soporte e insumos son válidos.

| Objetivo | Orden seleccionado | Validación temporal | Espacial retenida | Espacio-temporal retenida |
|---|---|---|---|---|
| PM2.5 | PM complementaria → IDW → multigás | n=12,701; MAE 4.229; RMSE 5.636 | n=11,786; MAE 5.207; RMSE 7.890 | n=4,607; MAE 3.987; RMSE 5.693 |
| PM10 | IDW → PM complementaria → multigás | n=11,331; MAE 8.019; RMSE 10.955 | n=23,042; MAE 13.490; RMSE 19.899 | n=7,528; MAE 9.456; RMSE 12.923 |

Las tres particiones son contiguas en tiempo y separan las estaciones retenidas donde aplica. Una validación temporal adicional de origen móvil se ejecutó con dos cortes previos y el corte de selección:

| Objetivo | Abr–may (entrena ene–mar) | Jun–jul (entrena ene–may) | Ago–oct (entrena ene–ago) |
|---|---|---|---|
| PM2.5 | n=13,350; MAE 5.713; RMSE 7.780 | n=12,317; MAE 4.388; RMSE 5.784 | n=13,569; MAE 4.312; RMSE 5.774 |
| PM10 | n=14,235; MAE 14.885; RMSE 21.972 | n=14,520; MAE 10.436; RMSE 14.650 | n=12,232; MAE 7.969; RMSE 10.912 |

Estas cifras muestran variación por temporada; los primeros bloques de PM10 tienen error elevado. IDW requiere punto dentro del soporte geométrico validado, hasta cinco donantes no objetivo de la misma etiqueta, radio máximo de 22.65 km y al menos tres lecturas PM no negativas. La regresión con gases requiere O3, CO, NO2 y SO2 simultáneos, numéricos y no negativos. Los modelos preservan hora/mes cíclicos y coordenadas. No se estima para estaciones sin soporte 2022 suficiente ni en ubicaciones arbitrarias.

## RAMA 2023: cotejo descriptivo no ciego y huecos

El orden final se escogió con la validación temporal 2022; 2023 no decidió ese orden ni ajustó coeficientes o parámetros. Sin embargo, durante esta fase ya se habían revisado métricas preliminares de candidatos que incluían meteorología. Por esa exposición, los resultados 2023 que siguen son diagnósticos descriptivos, no una prueba ciega ni aceptación externa independiente de la política final. No se volverán a usar para seleccionar métodos; hace falta un periodo o red no inspeccionado para validar independientemente el híbrido.

| Objetivo | Casos externos con objetivo observado | MAE | RMSE | R² | Cobertura de esos casos |
|---|---:|---:|---:|---:|---:|
| PM2.5 | 77,750 de 103,244 | 5.486 | 8.150 | 0.578 | 75.31 % |
| PM10 | 84,127 de 118,695 | 12.237 | 18.439 | 0.519 | 70.88 % |

En los casos comunes emitidos con la regresión C congelada, n=60,967 para PM2.5 y n=75,219 para PM10, el híbrido obtuvo MAE 5.526 y 12.512, frente a 6.547 y 13.885 de las predicciones congeladas C en esas mismas claves. Esta comparación no reemplaza las métricas originales: éstas siguen con sus denominadores originales y sin cambios. La comparación es descriptiva y no selecciona el híbrido.

La disponibilidad anual sugiere soporte del híbrido en 32,335 de 177,076 huecos PM2.5 (18.26 %) y 41,208 de 161,625 huecos PM10 (25.50 %). Es una cuenta de disponibilidad, no precisión de las estimaciones faltantes: no existe medición objetivo en esas filas para calcular error. No representa cobertura total de la ZMVM. El mapa comunica las estimaciones punto por punto y mantiene observación, estimación, faltante y abstención diferenciados.

## Integración en la aplicación

- El explorador principal continúa usando exclusivamente la tabla anual RAMA 2023 para los seis contaminantes; no depende de muestras SINAICA del 1 al 7 de julio. Las muestras cortas se conservan sólo en sus vistas históricas.
- El mapa de PM2.5 y PM10 y la consulta manual llaman al mismo nuevo endpoint `/api/rama/hybrid-estimate`. El servicio anterior `/api/rama/estimate` sigue ejecutando la regresión C congelada sin alteraciones. La ruta congelada conserva la abstención ante CO negativo; IDW no usa gases y sólo se selecciona cuando su soporte espacial y sus donantes PM son admisibles.
- Las fichas muestran medición, estimación, diferencia, método utilizado, entradas, donantes IDW, estación, fecha, etiqueta HORA, unidad, fuente y métricas agregadas. Las métricas se identifican como de conjunto, no como precisión de esa estación/hora.
- Evaluación incorpora selección 2022, cortes espaciales y temporales, comparación externa 2023 y una tabla separada de disponibilidad de huecos. Se conserva la evaluación C original.
- Las alcaldías/municipios describen pertenencia de estaciones a polígonos. No se les asignan concentraciones ni se dibujan superficies.

## Normativa y límite sanitario

La NOM-172-SEMARNAT-2019, publicada el 20/11/2019, entró en vigor 90 días naturales después (18/02/2020) y aplica al conjunto de 2023. La NOM-172-SEMARNAT-2023 se publicó el 25/01/2024 y entró en vigor el 23/07/2024; por fecha, no regula esas mediciones de 2023. Se verificó el [texto de 2019 en DOF](https://dof.gob.mx/nota_detalle_popup.php?codigo=5579387), el [texto de 2023 en DOF](https://www.dof.gob.mx/nota_detalle.php?codigo=5715154&fecha=25/01/2024) y la [fecha de vigencia en el catálogo oficial de normas](https://platiica.economia.gob.mx/normalizacion/nom-172-semarnat-2023/).

El índice AIRE Y SALUD y sus recomendaciones oficiales permanecen **no evaluables**. El CSV anual aporta concentraciones horarias y conserva HORA 1–24, pero no trae observaciones minuto a minuto, conteo de minutos válidos por promedio ni certificación de calidad suficiente para reconstruir los periodos y criterios de la norma. No se asigna riesgo sanitario a una predicción aislada.

## Pruebas y autoevaluación

La suite de la aplicación prueba estructura de vistas, fuentes RAMA, los seis contaminantes, selección y hashes de modelos, API/mapa híbrido, filtros, límites de estación, prevención de fuga PMco, disponibilidad externa, rechazo de CO negativo en la regresión C y preservación de métricas originales. Los resultados vigentes de pruebas y navegador se registran en `AUDITORIA_MEJORA_CIENTIFICA_2026-12-16.md`.

Limitaciones: validación espacial con soporte desigual y pocos sitios para los modelos de partícula complementaria; falta de co-ubicación documentada para REDMET; estabilidad temporal menor del orden PM10; cola alta con error; cobertura de faltantes baja después del filtro de soporte; faltan un segundo año o red externa no inspeccionados para validar independientemente el híbrido. La aplicación no estima fuera del panel RAMA 2023 ni ofrece interpretación sanitaria.

## Comprobación temporal hacia adelante añadida

La tabla de origen móvil anterior es un diagnóstico retrospectivo: aplica el orden final escogido en agosto–octubre a periodos anteriores, por lo que no es una validación independiente de la selección. Se añadió `modelos_hibridos_v1/forward_temporal_validation.py`: ajusta las regresiones sólo con el pasado, selecciona orden y admisión de método/estación (≥500 salidas admisibles) en una ventana, y mide en la ventana posterior.

| Objetivo | Orden elegido antes del corte | Prueba posterior | n / denominador observado | Cobertura | MAE | RMSE |
|---|---|---|---:|---:|---:|---:|
| PM2.5 | PM complementaria → IDW → multigás | Jun–jul 2022 | 12,317 / 13,525 | 91.07 % | 4.417 | 5.883 |
| PM2.5 | PM complementaria → IDW → multigás | Ago–oct 2022 | 14,079 / 15,317 | 91.92 % | 4.450 | 5.842 |
| PM10 | IDW → PM complementaria → multigás | Jun–jul 2022 | 14,520 / 15,902 | 91.31 % | 10.436 | 14.650 |
| PM10 | PM complementaria → IDW → multigás | Ago–oct 2022 | 12,786 / 16,827 | 75.99 % | 8.518 | 11.218 |

El orden PM2.5 se repite en ambas selecciones; PM10 cambia y no coincide en el segundo corte con el orden de producción IDW → PM complementaria → multigás seleccionado en agosto–octubre. Esto limita la estabilidad temporal del orden PM10. El segundo corte prueba el procedimiento seleccionado con junio–julio; no prueba el orden final de producción PM10.

Los resultados están separados por fold en `resultados/validacion_temporal_forward_2022.csv`. Son pruebas hacia adelante respecto a la selección de cada fold, pero los periodos de 2022 ya habían sido explorados durante fases anteriores; no son una reserva ciega del proyecto ni una validación externa independiente. La cobertura usa como denominador las observaciones objetivo de cada periodo en las estaciones de desarrollo.
