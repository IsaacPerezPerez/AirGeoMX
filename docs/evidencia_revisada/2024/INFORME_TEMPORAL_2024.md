# AirGeoMX — evaluación temporal adicional O₃ 2024

**Estado al 3 de noviembre de 2026 (hora de Ciudad de México): evaluación ejecutada y reproducida, condicionada a 27 series recuperadas.** Se aplicó la configuración 2023 `1524e7cf088fced9b0e029051594e13fb21ea435e0816cc845d11c0789b8f8fb` sin reajustar NN, IDW p=2, k=5, geometría, desempates, horas o abstenciones. La red conserva sus 32 UIDs. No se ejecutó Ridge, extrapolación ni cambio de aplicación.

## Adquisición y base

Se verificaron 37 solicitudes anuales de estación y fuente: 32 de la fuente fijada por UID en 2023 y una ruta alternativa para cada una de las cinco respuestas vacías. Cada solicitud tuvo **un intento HTTP 200**; no hubo repetición de una descarga válida. Veintisiete originales contienen las 8 784 etiquetas de 2024; diez respuestas fueron listas vacías, correspondientes a las dos rutas de ACO, UTTT, ATO, TPJ y TIZ. Una lista vacía demuestra ausencia de filas en esa ruta y consulta, **no ausencia física de medición ni un año de nulos publicados**. Cada original y su respuesta, URL, parámetros, fecha UTC, cabeceras, tamaño, SHA-256, unidad contextual y validación están en `originales_anuales/` y `procedencia/`. El mecanismo reanuda con verificación de hash y limita a dos intentos por bloque.

La base tiene **281 088 claves fijas** (32 × 8 784): 191 846 numéricas, 45 322 nulos publicados y 43 920 etiquetas no recuperadas de las cinco estaciones sin serie. Ningún fallo se rellenó como nulo. El 29 de febrero conserva 768 claves: 567 numéricas, 81 nulos publicados y 120 no recuperadas. Los 27 originales con filas pasaron identidad, O₃, fecha, hora, unicidad, finitud, no negatividad y conteo. La unidad contextual del portal actual es ppm; las filas individuales carecen de unidad propia. Las 2 592 filas comunes con la muestra diaria previa de SINAICA V coinciden exactamente con los originales anuales, incluidos nulos, aun cuando 26 UIDs usan SCICA actual como fuente anual fijada. Esto respalda la compatibilidad numérica de ese solapamiento; no prueba identidad de reloj físico fuera de él.

La tabla `disponibilidad_mensual.csv` conserva los 384 pares estación–mes y separa los tres estados. `base_o3_2024.csv` registra por clave el estado, concentración si existe, fuente y hash del original. La base y sus entradas fueron verificadas **antes** de ejecutar los modelos.

## Resultados en los mismos casos

Se generaron 281 088 decisiones objetivo–etiqueta: 114 633 emisiones, 95 387 evaluables para **ambos modelos**, 19 246 emisiones sin referencia y 166 455 abstenciones. Hubo 7 309 abstenciones por menos de cinco donantes y 159 146 por exterioridad. Veintiuna estaciones tienen al menos un caso evaluable; las otras once quedan sin MAE, RMSE ni sesgo, no con error cero. Los errores son predicción menos observación, en ppm.

| Método | Agregación | n | Estaciones con n>0 | MAE ppm | RMSE ppm | Sesgo ppm |
|---|---|---:|---:|---:|---:|---:|
| NN | Por observación | 95 387 | 21 | 0.006646545 | 0.009720227 | −0.000396490 |
| IDW p=2 | Por observación | 95 387 | 21 | 0.005519307 | 0.008068831 | −0.000109821 |
| NN | Igual peso por estación | 95 387 | 21 | 0.006626354 | 0.009380115 | −0.000441117 |
| IDW p=2 | Igual peso por estación | 95 387 | 21 | 0.005500331 | 0.007585402 | −0.000172166 |

Las tablas de `resultados/` conservan precisión completa, `n`, MAE, RMSE, sesgo y cobertura por estación, mes y zona; en zonas y global se separan ambas agregaciones. La división descriptiva de zonas proviene de `viabilidad_loso_ambiental_2023_v1/mascaras_loso_32.json`; no cambia donantes ni geometría.

## Comparación descriptiva con 2023

2023 tuvo 212 041 referencias numéricas, 118 869 emisiones, 89 711 casos evaluables y 23 estaciones con métricas, sobre 280 320 claves. En 2024 hay menos referencias numéricas (191 846) y menos estaciones evaluables (21), aunque el número de casos evaluables es mayor (95 387). El día bisiesto agrega 768 claves. Las cantidades reflejan **otros patrones de disponibilidad y soporte**: no se atribuye su variación exclusivamente al método ni se comparan las dos agregaciones como si fueran intercambiables.

En las **21 estaciones evaluables en ambos años**, el MAE con igual peso por estación pasó de 0.006595409 a 0.006626354 ppm para NN, y de 0.005212054 a 0.005500331 ppm para IDW. Son comparaciones descriptivas entre años con horas y mezclas de donantes distintas. El 1–14 de julio de 2023 había servido al desarrollo; el año 2023 completo no era una prueba temporal independiente. 2024 conserva el diseño congelado, pero sus métricas están condicionadas a las series recuperadas y al supuesto no verificado de reloj común entre redes y fuentes.

**Norte:** de las cinco identidades del grupo previo (ATO, TPJ, TIZ, VIF, UTTT), cuatro carecen de cualquier etiqueta recuperada en 2024. VIF sí tiene 6 918 referencias numéricas, pero sus emisiones interiores pasan de 145 en 2023 a **0 en 2024**; los evaluables del grupo pasan de 90 a 0. No se calcula error norte 2024. Como donantes en casos emitidos, ATO, TPJ, TIZ y UTTT pasan respectivamente de 90, 351, 577 y 9 selecciones a cero; VIF pasa de 10 381 a 6 636. En oriente, ACO pasa de 5 048 selecciones como donante a cero y los 636 casos evaluables de MON en 2023 pasan a cero en 2024. Estas pérdidas muestran por qué el total global no representa cobertura espacial constante.

`comparacion_estaciones_2023_2024.csv`, `comparacion_mensual_2023_2024.csv`, `comparacion_zonas_2023_2024.csv`, `comparacion_donantes_2023_2024.csv` y `comparacion_estaciones_compartidas.csv` documentan miembros, conteos y métricas. En 2024 ACO, ATI, CHO, VIF, UTTT, ATO, TPJ, TIZ, MON, INN y AJU quedan sin métrica por ausencia de referencia y/o de soporte; ATI, CHO, INN y AJU tampoco tenían casos evaluables en 2023.

## Recuperación manual pendiente

Las dos rutas oficiales consultadas son [SCICA Descargas](https://sinaica.inecc.gob.mx/scica/#descargas) y [SINAICA Datos validados](https://sinaica.inecc.gob.mx/data.php?tipo=V). En SCICA usar **Automáticas → SMCA → red → estación exacta → O3 → Concentraciones horarias, indicador 0 → año 2024 → CSV**. En Datos validados elegir **estación exacta → O3 → dato base concentración horaria → fecha inicial 2024-01-01 → fecha final 2024-12-31**. No elegir promedios de 8 h, máximos ni varias estaciones. Filtros por identidad:

| UID | SMCA | Red | Estación exacta |
|---|---|---|---|
| `SINAICA:119:240` | Ciudad de México | Valle de México | ACO, Acolman |
| `SINAICA:58:442` | Hidalgo | Tula | UTTT, Universidad Tecnológica de Tula Tepeji |
| `SINAICA:52:83` | Hidalgo | Atotonilco | ATO, Primaria Revolución |
| `SINAICA:56:87` | Hidalgo | Tepeji | TPJ, Primaria Melchor Ocampo |
| `SINAICA:60:96` | Hidalgo | Tizayuca | TIZ, Biblioteca |

Para ACO, el [directorio horario de SIMAT](https://www.aire.cdmx.gob.mx/default.php?opc=%27aKBhnmI=%27&opcion=Zg==) es otra alternativa documentada, pero hoy devuelve una página de mantenimiento; no se obtuvo archivo 2024 por esa vía. Si vuelve a estar disponible, seleccionar **2024 → contaminantes, concentraciones horarias → estación ACO → O3**, y conservar CSV original, encabezado, unidad, convención horaria, fecha de consulta y evidencia de identidad. Para las cuatro de Hidalgo, solicitar al responsable del SMCA un original horario O₃ 2024 por el mismo UID/código y las mismas pruebas de unidad, ubicación y horario. La [ficha oficial de la red Atotonilco](https://sinaica.inecc.gob.mx/red.php?redId=52) identifica el SMCA; no se envió ningún mensaje. Un archivo manual o de otra fuente requeriría una **nueva versión derivada de la base y resultados**, con fuente y cotejo explícitos, sin sobrescribir estos originales ni cambiar el método.

## Integridad y límites

`verificar_casos.py` recalculó diez casos representativos: bisiesto h00/h12/h23, cero numérico, nulo, etiqueta no recuperada, emisión sin referencia, exterioridad, menos de cinco donantes y caso evaluable. Comprobó exclusión del objetivo, selección, pesos, predicción y error. La reproducción desde `reproduccion_limpia_temporal_o3_2024_v1/` regeneró base, 12 meses y tablas sin red; **48 salidas tienen SHA-256 idéntico**. La configuración de ejecución y el adaptador conservan sus hashes anteriores a la predicción.

Las coordenadas actuales de las 32 fichas coincidían con las fijadas para 2023, pero no certifican vigencia histórica ni ausencia de reubicación durante 2024. Las etiquetas publicadas 00–23 se usaron sin UTC ni desplazamiento; la equivalencia de intervalo físico y reloj entre redes/fuentes sigue sin verificar. Estos resultados describen estimación histórica en sitios observados y soporte geométrico según las reglas fijadas; no validan exactitud territorial universal ni pronóstico futuro.
