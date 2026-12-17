# Validación de modelos de partículas con RAMA 2022 y evaluación externa 2023

**Cierre:** 10 de diciembre de 2026  
**Objetivo principal:** PM2.5; PM10 se conserva como complemento.  
**Ámbito:** análisis experimental para el prototipo académico; la aplicación no se modificó.

## Dictamen

La descarga oficial `23RAMA.zip` se recuperó en un intento. La estructura anual fue coherente, y se pudo reservar 2023 como evaluación externa. En la selección hecha sólo con validación temporal de 2022 ganó una regresión lineal con gases, tiempo cíclico y ubicación/estación (configuración C) para ambos objetivos. En 2023, la configuración C volvió a superar a la B, que usa hora, mes, coordenadas y estación sin gases, en las mismas filas externas; la mejora de MAE fue 21.5% para PM2.5 y 17.9% para PM10. El resultado es prometedor para continuar el prototipo, pero los errores altos de concentración y la cobertura desigual impiden presentarlo como medición o pronóstico.

Los valores de 2023 se evaluaron una vez después de congelar el conjunto externo y guardar los modelos. Ninguna métrica de 2023 se usó para modificar el modelo, variables, hiperparámetros ni selección. El bloque de prueba 2022 del trabajo previo no se volvió a usar.

## Adquisición, validación de fuente y territorio

El archivo se obtuvo por la [misma ruta anual de descarga RAMA](https://aire.cdmx.gob.mx/descargas/Opendata/Bases_publicas/RAMA/23RAMA.zip) usada para 2022. La [página RAMA](https://aire.cdmx.gob.mx/rama.php) describe datos horarios; la [página de datos derivados](https://www.aire.cdmx.gob.mx/datos.php) describe ZIP anuales con hojas Excel; la [especificación RAMA](https://aire.cdmx.gob.mx/descargas/datos/excel/RAMAxls.pdf) documenta estructura, etiquetas `HORA` 1–24, abreviaturas y unidades.

| Contaminante | Hoja | Filas/clave fecha-hora | Códigos en hoja | Unidad publicada | Unidad modelada |
|---|---|---:|---:|---|---|
| O₃ | `2023O3.xls` | 8,760 / 8,760 | 34 | ppb | ppm |
| CO | `2023CO.xls` | 8,760 / 8,760 | 32 | ppm | ppm |
| NO₂ | `2023NO2.xls` | 8,760 / 8,760 | 34 | ppb | ppm |
| SO₂ | `2023SO2.xls` | 8,760 / 8,760 | 32 | ppb | ppm |
| PM2.5 | `2023PM25.xls` | 8,760 / 8,760 | 22 | µg/m³ | µg/m³ |
| PM10 | `2023PM10.xls` | 8,760 / 8,760 | 26 | µg/m³ | µg/m³ |

Las seis hojas cubren 2023-01-01 a 2023-12-31. El ZIP pasó `testzip`/CRC. Contiene nueve hojas en total; NO, NOX y PMCO se preservaron dentro del ZIP, pero no entraron al experimento. El hash SHA-256 del original es `3e1cd7799a2f5d7c571455c2f10cc1eeca50558c046c93da3ef254bc5f4dc847`.

Se retuvo sólo la RAMA, sin mezclar Hidalgo. El cruce combinó el padrón RAMA y las ubicaciones con respaldo del [catálogo oficial SIMAT](https://www.aire.cdmx.gob.mx/descargas/publicaciones/simat-entornos.pdf) o el inventario AirGeoMX previamente contrastado con la geometría de 84 municipios/demarcaciones. De 34 códigos del padrón, se incluyeron 32. INN se excluyó por ubicarse fuera del ámbito. MPA se excluyó porque la coordenada publicada (longitud −99.990309) queda fuera de la geometría; se conservó el dato fuente sin corregirlo y no se infirió otra coordenada. Las estaciones sin ubicación territorial respaldada no se usaron.

El conjunto RAMA 2023 preparado tiene 280,320 filas estación-hora (32 × 8,760). `-99` y blancos se trataron como ausentes; se conservaron ceros y todos los extremos válidos. No se imputaron datos. O₃, NO₂ y SO₂ se convirtieron de ppb a ppm multiplicando por 0.001; CO ya estaba en ppm; PM2.5 y PM10 permanecieron en µg/m³. Hay casos en que el contaminante objetivo y los cuatro gases coinciden simultáneamente en 15 estaciones para PM2.5 (72,506 filas) y 20 para PM10 (93,555 filas). La cobertura depende del contaminante y la estación; las tablas están en `../datos/`.

La especificación RAMA conserva `HORA` 1–24, pero el libro no explica con precisión los límites temporales de cada etiqueta. Se preservó el valor original, sin convertirlo a 0–23 ni desplazar fecha/huso horario. Para el modelo, la etiqueta se trata como una de 24 posiciones cíclicas: `sin/cos(2π × (HORA−1)/24)`. El mes se codificó como `sin/cos(2π × (mes−1)/12)`. Por ser una sola red, se evita el conflicto de convención entre redes; la semántica exacta de intervalo RAMA aún debe confirmarse antes de interpretar una estimación como tiempo real.

## Diseño bloqueado antes de los modelos

La preparación de 2022 reutilizó el conjunto ancho de la primera evaluación, filtrado a RAMA y a estaciones con ubicación acreditada. Sólo se incluyeron 2022-01-01 a 2022-10-19: entrenamiento 2022-01-01 a 2022-08-07 y validación 2022-08-08 a 2022-10-19. El periodo 2022-10-20 a 2022-12-31 quedó fuera del nuevo experimento porque ya se había examinado en el anterior.

Para cada objetivo, todas las comparaciones usan los mismos casos completos con PM y O₃, CO, NO₂ y SO₂. Se predefinieron:

| Configuración | Variables |
|---|---|
| A | O₃, CO, NO₂ y SO₂ |
| B | Hora y mes cíclicos, latitud, longitud y código categórico de estación |
| C | Cuatro gases + hora/mes cíclicos + latitud/longitud + estación |

Cada configuración se comparó con regresión lineal, Random Forest y Gradient Boosting, con los parámetros del primer experimento donde aplicaban (80 árboles, profundidad máxima 10/2, hoja mínima 8, tasa de aprendizaje 0.05 para Gradient Boosting). No se realizó búsqueda extensa de hiperparámetros. También se compararon una mediana constante y una referencia de mediana histórica por estación y etiqueta `HORA`; ambas se ajustaron sólo con el bloque de entrenamiento. Para la referencia histórica, los grupos faltantes recurren a la mediana de la estación, luego a la mediana global por hora y por último a la mediana global de entrenamiento.

La selección fue mínimo MAE en validación temporal de 2022 y, en empate, RMSE; se excluyó de la selección un grupo espacial de ocho estaciones (`ACO, AJM, ATI, BJU, FAC, MON, SAG, TLI`). De ese modo se midió por separado la transferencia a estaciones sin participación en el ajuste. El umbral alto se fijó con el percentil 90 de los casos de entrenamiento de cada objetivo en estaciones de desarrollo, sin consultar validación o datos 2023: **35 µg/m³ para PM2.5** y **73 µg/m³ para PM10**.

La [preselección congelada](../config/preseleccion_congelada.json) guarda el diseño, el hash de 2023, los límites, variables, candidatos, estaciones reservadas y criterios. Su SHA-256 es `27ec6d200db43283942a11c0318a1a21612f268e3102c1f2c8831055007a322e`. Los archivos `conjunto_externo_2023_claves_PM25.csv` y `...PM10.csv` fijaron las filas completas antes de calcular métricas.

## Selección temporal de 2022

| Objetivo | Casos en validación | Selección por 2022 | MAE | RMSE | R² | Sesgo estimado − observado |
|---|---:|---|---:|---:|---:|---:|
| PM2.5 | 9,714 | Lineal, C | 4.77 | 6.23 | 0.499 | +1.00 |
| PM10 | 10,186 | Lineal, C | 10.30 | 13.15 | 0.269 | −2.06 |

Errores en µg/m³. Ajustes finales antes de 2023: PM2.5 utilizó 60,131 casos de train+validación en 13 estaciones; PM10, 78,205 casos en 19 estaciones. Estos conteos reflejan la disponibilidad simultánea de objetivo y los cuatro gases, no la cantidad total de horas de RAMA.

La comparación A/B/C con la familia lineal seleccionada dio:

| Objetivo | A gases MAE | B hora/espacio/estación MAE | C combinada MAE | Mejora C vs. B MAE | Mejora C vs. B RMSE |
|---|---:|---:|---:|---:|---:|
| PM2.5 | 5.96 | 6.44 | 4.77 | 25.9% | 26.2% |
| PM10 | 14.41 | 11.70 | 10.30 | 12.0% | 15.4% |

Por tanto, los gases añadieron valor en la validación temporal de 2022, junto con tiempo, ubicación y estación. Aislados (A), no superaron de forma general a B/C.

### Evaluación de estación reservada

El modelo lineal C se ajustó sólo con las 24 estaciones de desarrollo durante entrenamiento y se midió en las ocho estaciones reservadas en las fechas de validación. Hubo casos comunes en tres estaciones para PM2.5 y cinco para PM10; el resto no tuvo soporte completo en esa ventana. Resultados agrupados:

| Objetivo | Estaciones con casos | n | MAE | RMSE | R² | Sesgo |
|---|---:|---:|---:|---:|---:|---:|
| PM2.5 | 3 de 8 reservadas | 3,801 | 4.64 | 6.69 | 0.495 | −0.52 |
| PM10 | 5 de 8 reservadas | 6,660 | 9.94 | 12.81 | 0.213 | +1.81 |

La cobertura espacial es parcial y el resultado agrupado oculta diferencias entre estaciones. Las métricas por sitio están en [`metricas_validacion_2022_por_estacion.csv`](../resultados/metricas_validacion_2022_por_estacion.csv); esta evaluación adicional no influyó en la selección.

## Evaluación externa congelada de 2023

Los artefactos finalistas, seleccionados en 2022 y ajustados con entrenamiento+validación 2022, se aplicaron a las claves externas congeladas. Las referencias se mantuvieron ajustadas con entrenamiento solamente.

| Objetivo | Selección 2022 | n externo | Estaciones | MAE | RMSE | R² | Sesgo |
|---|---|---:|---:|---:|---:|---:|---:|
| PM2.5 | Lineal, C | 72,506 | 15 | 6.38 | 9.41 | 0.405 | +0.07 |
| PM10 | Lineal, C | 93,555 | 20 | 13.46 | 19.86 | 0.441 | −0.76 |

| Objetivo | Referencia constante MAE/RMSE | Referencia histórica estación-hora MAE/RMSE | Modelo C MAE/RMSE |
|---|---:|---:|---:|
| PM2.5 | 8.74 / 12.30 | 8.35 / 11.66 | **6.38 / 9.41** |
| PM10 | 18.99 / 26.72 | 17.54 / 24.65 | **13.46 / 19.86** |

La cobertura externa incluye algunas estaciones con casos completos que no aparecieron en el entrenamiento+validación final de 2022: **AJM, HGM y SAC para PM2.5**; **AJM y HGM para PM10**. Sus coordenadas estaban respaldadas y dentro del ámbito. El pipeline ignora la categoría one-hot desconocida y usa las coordenadas; los resultados por estación están en el CSV correspondiente. Es evidencia limitada de transferencia espacial y no acredita estaciones sin evaluación.

### Valor de los gases en la cohorte externa

Se evaluaron las variantes A/B/C de la misma familia lineal, seleccionada previamente mediante 2022. Las tres usan exactamente las mismas claves externas dentro de cada objetivo. Esta comparación estaba prevista antes de abrir las métricas externas; no cambia el campeón ni se utiliza para ajustar.

| Objetivo | A gases MAE/RMSE | B sin gases MAE/RMSE | C combinada MAE/RMSE | Reducción de MAE C vs. B | Reducción de RMSE C vs. B |
|---|---:|---:|---:|---:|---:|
| PM2.5 | 6.97 / 9.90 | 8.12 / 11.67 | **6.38 / 9.41** | 21.5% | 19.4% |
| PM10 | 15.75 / 22.61 | 16.39 / 23.69 | **13.46 / 19.86** | 17.9% | 16.2% |

En este año externo, gases + contexto temporal/espacial superaron tanto a sólo gases como a tiempo/espacio/estación. La conclusión queda acotada a RAMA 2022–2023 y a la cobertura completa disponible; no prueba mejora para otra red o periodo.

### Meses, estaciones y concentraciones altas

MAE mensual de la configuración seleccionada:

- **PM2.5:** desde 5.22 µg/m³ en agosto hasta 8.30 en diciembre. El RMSE más alto fue 13.29 en diciembre; los valores extremos aportan al error.
- **PM10:** desde 10.33 en julio hasta 18.03 en marzo; RMSE de 13.58 en julio a 29.72 en marzo.

El MAE externo por estación varió de 4.85 (AJM) a 7.40 (UAX) para PM2.5, y de 7.19 (AJM) a 23.55 (VIF) para PM10. La dispersión por estación refuerza la necesidad de mostrar soporte y desempeño del sitio, no sólo una métrica global.

| Objetivo | Corte alto (p90 de entrenamiento) | Casos externos altos | MAE alto | RMSE alto | Sesgo alto |
|---|---:|---:|---:|---:|---:|
| PM2.5 | ≥35 µg/m³ | 7,015 | 15.32 | 21.56 | −13.87 |
| PM10 | ≥73 µg/m³ | 9,652 | 33.66 | 44.97 | −31.59 |

Los sesgos negativos muestran subestimación fuerte en la cola alta; el R² dentro del subconjunto alto fue negativo para ambos. No se eliminaron esos valores para mejorar resultados. La mejora global promedio frente a los baselines no compensa ese límite.

El ajuste lineal produjo algunas estimaciones negativas, físicamente no válidas: 30/72,506 (0.041%) para PM2.5 y 115/93,555 (0.123%) para PM10. Los MAE/RMSE/R² globales anteriores conservan todas las salidas crudas, también éstas. El adaptador futuro se abstiene cuando la salida es negativa y no la recorta a cero; el costo de esa abstención debe mantenerse visible. El detalle se entrega en `../resultados/estimaciones_negativas_externas_2023.csv` y su resumen.

## Archivos para revisar

- Métricas y diagnósticos: `../resultados/metricas_validacion_2022_*.csv`, `metricas_externas_2023_*.csv`, `comparacion_AB_C_externa_2023.csv`, `predicciones_externas_2023.csv`.
- [Selección 2022](../resultados/seleccion_validacion_2022.json); [manifiesto de evaluación externa](../resultados/manifiesto_evaluacion_externa_2023.json).
- Gráficas: `../graficas/seleccion_validacion_PM25.png`, `error_mensual_validacion_PM25.png`, `mae_mensual_externo_2023_PM25.png`, `observado_estimado_externo_2023_PM25.png` y equivalentes PM10.
- Modelos y configuraciones: `../modelos/modelo_seleccionado_PM25_2022_2023.joblib`, `modelo_seleccionado_PM10_2022_2023.joblib`, configuraciones JSON, tres variantes A/B/C de la familia lineal por objetivo y sus hashes.
- Adaptador de integración futura: `../src/estimacion_experimental.py`; su demostración carga sólo una fila de estación/hora/gases, no el objetivo, mediante `../scripts/demo_adapter_prediction.py`.
- Fuente y calidad: [`manifest_preparacion.json`](../datos/manifest_preparacion.json), [`cobertura_RAMA_2023_por_estacion_variable.csv`](../datos/cobertura_RAMA_2023_por_estacion_variable.csv), [`estaciones_rama_incluidas.csv`](../datos/estaciones_rama_incluidas.csv).

## Límites y recomendación

Es una estimación contemporánea basada en concentraciones de la misma hora, no un pronóstico. Sólo se validó un año externo (2023), con casos completos y 15 estaciones PM2.5/20 PM10. Las 8 estaciones reservadas tuvieron soporte para tres/cinco estaciones en su validación 2022. La hora RAMA requiere confirmación de límites de intervalo, y los valores altos se subestiman. No hay intervalos de predicción calibrados.

Los artefactos son adecuados para preparar una sección de demostración **Estimación experimental** en el prototipo académico, con las condiciones de abstención y presentación descritas en [`CONTRATO_INTEGRACION_ESTIMACION_EXPERIMENTAL.md`](CONTRATO_INTEGRACION_ESTIMACION_EXPERIMENTAL.md). No se hizo ninguna integración en la aplicación.

