# Revisión temporal O₃ 2023–2024

Este paquete reúne resultados **conservados**. No contiene bases horarias, originales anuales, predicciones por caso, entornos ni la aplicación. Los dos PNG son figuras de la evaluación **2023**; no se generó una figura nueva para 2024. `MANIFIESTO_PAQUETE.json` identifica el SHA-256 y tamaño de cada miembro de esta entrega. Los manifiestos `2024/base_o3_2024.manifiesto.json` y `2024/SHA256_ENTREGA.json` documentan la ejecución completa de origen, incluidos archivos deliberadamente omitidos aquí.

## Denominadores y estaciones

| Comparación | Casos objetivo–etiqueta posibles | Emisiones | Evaluables NN e IDW | Estaciones con n>0 |
|---|---:|---:|---:|---:|
| 2023 completo | 32 × 8 760 = 280 320 | 118 869 | 89 711 | 23 |
| 2024 recuperado | 32 × 8 784 = 281 088 | 114 633 | 95 387 | 21 |

Cada estación conserva su UID fijo y cada hora publicada constituye una clave. **Evaluable** significa emisión con referencia numérica; NN e IDW comparten exactamente esas claves. Una emisión sin referencia no entra en MAE, RMSE o sesgo. Una abstención tampoco entra. Los errores se calculan como predicción menos observación en ppm.

- **Por observaciones:** MAE, RMSE y sesgo usan como denominador los 89 711 o 95 387 casos evaluables del año. La cobertura usa como denominador todos los casos objetivo–etiqueta de la fila correspondiente: estación, mes, zona o año.
- **Igual peso por estación:** primero se calcula la métrica de cada estación con `n>0`, luego se promedian sus métricas. El denominador del promedio es **23 estaciones en 2023** o **21 en 2024**, no el `n` total mostrado como contexto en las tablas. En una zona o un mes sólo entran sus estaciones con `n>0` en ese ámbito. Una estación con `n=0` conserva su fila y la métrica vacía; no aporta un cero.
- **Comparación de 21 estaciones compartidas:** `2024/resultados/comparacion_estaciones_compartidas.csv` fija el mismo conjunto de 21 UIDs evaluables en ambos años; sus casos son **88 985 en 2023** y **95 387 en 2024**. El promedio de igual peso divide entre 21 en cada año. Las horas y composiciones de donantes difieren, de modo que esto no empareja observaciones de fechas distintas.

Las 21 estaciones evaluables en ambos años son **AJM, CAM, CCA, CUA, FAC, HGM, IZT, LPR, LLA, MER, NEZ, PED, SAG, MGH, TAH, TLA, TLI, UIZ, XAL, GAM y SAC**. En 2023 también fueron evaluables **VIF y MON**. En 2024 quedan sin métrica **ACO, ATI, CHO, VIF, UTTT, ATO, TPJ, TIZ, MON, INN y AJU**. `2024/resultados/comparacion_estaciones_2023_2024.csv` conserva para los 32 UIDs la disponibilidad y los integrantes exactos de cada resumen.

## Norte: interpretación de los 90 casos

La zona norte predefinida para el desglose contiene **ATO, TPJ, TIZ, VIF y UTTT**. En 2023, sólo **VIF** tuvo casos evaluables: **145 emisiones**, de las cuales **90** tenían referencia numérica y entraron en las métricas; los otros 55 fueron emisiones sin referencia. Por tanto, “90 casos del norte” significa **90 pares objetivo VIF–hora**, no 90 estaciones, no 90 días independientes y no una media sobre cinco estaciones. El MAE norte 2023 con igual peso por estación tiene denominador **una estación**.

En 2024, ATO, TPJ, TIZ y UTTT no tuvieron serie recuperada en las dos rutas consultadas; sus **35 136 etiquetas** son no recuperadas, no nulos publicados. VIF conservó **6 918 referencias numéricas**, pero tuvo **cero emisiones interiores** con la red fija y los cinco donantes exigidos. La zona norte tuvo **cero casos evaluables** y su MAE, RMSE y sesgo quedan **sin definir**. La tabla `2024/resultados/comparacion_zonas_2023_2024.csv` muestra por zona el denominador, los integrantes con métrica y las dos agregaciones; el archivo `zonas/mascaras_loso_32.json` conserva la asignación previa de las 32 identidades. El cambio de soporte norte acompaña la pérdida de donantes; no se atribuye a un cambio del estimador.

## Disponibilidad, comparabilidad y límites

En 2024 se distinguieron **191 846 números**, **45 322 nulos publicados** y **43 920 etiquetas no recuperadas**. Las cinco series pendientes son ACO, UTTT, ATO, TPJ y TIZ. La guía manual extraída del informe está en `GUIA_MANUAL_5_SERIES_PENDIENTES.md`. El 29 de febrero de 2024 permanece dentro de las 8 784 etiquetas previstas por estación.

`2024/resultados/comparacion_mensual_2023_2024.csv` compara conteos con las diferentes duraciones de mes; `comparacion_donantes_2023_2024.csv` registra las selecciones por UID, y `donantes_anual.csv` detalla 2024. Los valores de 2023 y 2024 proceden de años con distinta disponibilidad y composición de estaciones evaluables. Además, parte de julio de 2023 se inspeccionó durante el desarrollo y el reloj físico común entre fuentes/redes sigue sin verificarse. Los resultados 2024 están condicionados a las 27 series anuales recuperadas y a esas reservas temporales.

## Ubicación de archivos

- `2024/INFORME_TEMPORAL_2024.md`: dictamen, métricas y límites completos.
- `2024/resultados/`: tablas 2024 por estación, mes, zona y global, con dos agregaciones; comparación 2023–2024 y donantes.
- `2023/resultados/`: tablas cerradas y dos figuras de 2023, incluidas las particiones de julio inspeccionado y resto del año.
- `2024/disponibilidad_mensual.csv`: números, nulos publicados y etiquetas no recuperadas por UID y mes.
- `2023/configuracion_fijada.json`, `2024/congelacion_preconsulta.json`, `2024/configuracion_2023_congelada.json` y `2024/configuracion_ejecucion.json`: reglas y hashes anteriores a la evaluación 2024.
- `2023/resultados/verificacion.json`, `2024/verificacion_casos.json` y `2024/verificacion_reproduccion.json`: verificaciones existentes. La reproducción limpia original obtuvo igualdad SHA-256 en 48 salidas.

El archivo `METODO_VERIFICACION.md` indica cómo comprobar CRC y SHA-256 del paquete sin ejecutar modelos.
