# Evaluación de viabilidad y resultados preliminares — 16/12/2026

## Dictamen de esta fase

**Viabilidad parcial para análisis académico puntual en estaciones RAMA; insuficiente para afirmar cobertura territorial amplia o para aprobar v5 como herramienta final.** RAMA 2023 ofrece seis contaminantes anuales, pero la suficiencia de partículas es baja y sólo 24 de 84 demarcaciones tienen una ubicación de estación. La validación espacial más estricta cubre sólo 2 estaciones con PM2.5 y 3 con PM10 en el periodo combinado de prueba.

La comparación reproducida no confirma, bajo exclusión estricta de estaciones, que la regresión lineal con gases interpolados supere al IDW directo de partículas. El IDW de PM obtuvo menor MAE en los seis cortes de validación comparables. Los modelos de gases pueden cubrir otros huecos donde hay gases medidos, pero su mejora observada sigue siendo **soporte potencial**, sin una evaluación externa independiente para PM.

No se modificó la aplicación ni se generó un ZIP nuevo. No se declara aprobado el proyecto. Esta es la primera evaluación científica para decidir qué adquisiciones y validaciones hacen falta antes de rediseñar la interfaz.

## Datos, cobertura y trazabilidad

Se preparó una copia de trabajo separada en la carpeta originales/ de los ZIP RAMA 2022 y 2023. Ambos pasaron CRC. Sus SHA-256 son 058ce560e5a99b535786d42392731c62c9be6f7805d462d0a02b70bb38b864f1 y 3e1cd7799a2f5d7c571455c2f10cc1eeca50558c046c93da3ef254bc5f4dc847. El hash de rama_2022_desarrollo.csv coincide con la partición congelada (bfd803…); el de rama_2023_externo.csv coincide con el manifiesto ya congelado (42d9ee…). Todos los originales previos permanecen en sus carpetas; la copia v5 no se sobrescribió.

La base RAMA 2023 contiene 280,320 claves estación-hora (32 sitios × 8,760 etiquetas) con seis columnas de contaminantes. Se preservaron datos crudos y valores estandarizados; O₃, NO₂ y SO₂ se convierten de ppb a ppm con factor 0.001; CO queda en ppm; PM2.5 y PM10 en µg/m³. Blancos y −99 son faltantes; se retuvieron ceros. Las etiquetas RAMA HORA 1–24 se preservan sin desplazamiento de fecha. El portal actual de concentraciones especifica UTC, pero los límites físicos de cada etiqueta RAMA siguen sin estar explicados en el libro de datos.

| Contaminante | Horas numéricas / 280,320 | Cobertura anual | Sitios con algún dato | Sitios con ≥75% |
|---|---:|---:|---:|---:|
| O₃ | 211,987 | 75.62% | 31/32 | 23/32 |
| CO | 189,928 | 67.75% | 28/32 | 19/32 |
| NO₂ | 185,703 | 66.25% | 28/32 | 18/32 |
| SO₂ | 176,501 | 62.96% | 28/32 | 14/32 |
| PM10 | 118,695 | 42.34% | 21/32 | 11/32 |
| PM2.5 | 103,244 | 36.83% | 17/32 | 10/32 |

Las cifras son suficiencia de registros por sitio, no representatividad espacial. La cobertura mensual y por estación está en resultados/disponibilidad_mensual_estacion_contaminante_2023.csv y disponibilidad_estacion_contaminante_2023.csv.

El cotejo cartográfico ubica los 32 sitios RAMA en 24 de las 84 demarcaciones de la geometría INEGI. Las otras 60 no tienen una ubicación RAMA. El CSV resultados/cobertura_demarcacion_84_2023.csv nombra a cada una; figuras/cobertura_territorial_RAMA_2023.png colorea solo presencia de estación, nunca concentración municipal.

Demarcaciones con estación: Álvaro Obregón, Azcapotzalco, Benito Juárez, Coyoacán, Cuajimalpa de Morelos, Cuauhtémoc, Gustavo A. Madero, Iztacalco, Iztapalapa, Miguel Hidalgo, Tláhuac, Tlalpan, Venustiano Carranza, Acolman, Atizapán de Zaragoza, Coacalco de Berriozábal, Cuautitlán Izcalli, Chalco, Ecatepec de Morelos, Naucalpan de Juárez, Nezahualcóyotl, Texcoco, Tlalnepantla de Baz y Tultitlán. La estación representa un punto monitorizado, no la superficie completa de su demarcación.

El soporte simultáneo de PM observado y los cuatro gases completos es 72,506 horas en 15 sitios para PM2.5 y 93,555 en 20 sitios para PM10. Una combinación de tres gases O₃/CO/NO₂ eleva esos casos a 79,039/15 y 97,951/20, respectivamente. Esos conteos describen disponibilidad de predictores y etiquetas; las métricas del externo 2023 existente no se reabrieron para seleccionar ni evaluar los candidatos nuevos.

## Diseño del experimento reproducido

Se usó RAMA 2022, con entrenamiento del 1 de enero al 7 de agosto y validación del 8 de agosto al 19 de octubre. El periodo 20 de octubre–31 de diciembre quedó excluido porque ya se había examinado. La partición espacial fija reserva ACO, AJM, ATI, BJU, FAC, MON, SAG y TLI; las otras 24 estaciones son el único conjunto de ajuste y donantes.

Se compararon vecino más cercano, IDW directo de PM (p=2, hasta 5 vecinos), regresión con gases observados en el sitio, regresión con gases IDW interpolados excluyendo el sitio objetivo, configuraciones de 3 y 4 gases, regresión lineal, Ridge (α=1), Random Forest y Gradient Boosting. Las regresiones incluyen hora y mes cíclicos y coordenadas; no usan código de estación para que un sitio reservado no se convierta en una categoría vista. Para los sitios de entrenamiento, la superficie gaseosa se calcula dejando fuera el sitio objetivo.

La regla de soporte espacial exige estar dentro de la envolvente convexa de los donantes de desarrollo, un mínimo de tres donantes disponibles y distancia al quinto donante no mayor a 22.65 km (percentil 95 de distancias en leave-one-out de desarrollo, fijado con coordenadas). El modelo y los métodos espaciales nunca reciben gases ni PM del sitio que están estimando, excepto el candidato explícito de regresión con gases observados, que requiere dichos gases locales como entrada y nunca usa el PM objetivo local.

Se reportan tres cortes por separado: temporal en las estaciones de desarrollo; espacial, con sitios retenidos en el mismo periodo de entrenamiento; y combinado espacio-tiempo, con sitios retenidos en fechas posteriores. Los tres validan patrones distintos. Para cada corte se compararon todos los métodos en idénticas filas completas; la cobertura individual se informa aparte. La cola alta se define por el percentil 90 de PM del entrenamiento de desarrollo, nunca por los datos 2023.
## Métricas en casos comunes de validación 2022

Error de concentración en µg/m³; sesgo = estimado − observado. R² no es porcentaje de precisión. “Lineal gases sitio” usa cuatro gases medidos localmente; “Lineal gases IDW” interpola los gases desde los donantes y excluye el sitio objetivo.

| Corte | Objetivo | n / sitios | Vecino más cercano MAE/RMSE | IDW PM MAE/RMSE (R²; sesgo) | Lineal gases sitio MAE/RMSE | Lineal gases IDW MAE/RMSE |
|---|---|---:|---:|---:|---:|---:|
| Temporal, sitio conocido | PM2.5 | 9,523 / 9 | 5.06 / 7.01 | **4.23 / 5.85** (.561; +0.39) | 4.74 / 6.17 | 4.78 / 6.31 |
| Temporal, sitio conocido | PM10 | 6,262 / 7 | 8.20 / 11.65 | **6.66 / 9.23** (.602; +1.22) | 8.16 / 10.85 | 8.15 / 10.86 |
| Espacial, mismas fechas | PM2.5 | 6,793 / 2 | 5.54 / 7.74 | **4.19 / 5.78** (.737; +0.21) | 5.33 / 7.70 | 5.51 / 7.92 |
| Espacial, mismas fechas | PM10 | 13,710 / 4 | 15.94 / 24.16 | **12.37 / 19.41** (.621; −1.00) | 15.96 / 26.37 | 16.43 / 26.40 |
| Combinado espacio-tiempo | PM2.5 | 2,294 / 2 | 5.33 / 7.54 | **3.99 / 5.65** (.656; −1.14) | 4.32 / 6.18 | 4.49 / 6.41 |
| Combinado espacio-tiempo | PM10 | 3,685 / 3 | 8.61 / 12.23 | **6.62 / 9.52** (.611; +1.14) | 7.92 / 10.98 | 8.17 / 11.20 |

En esta partición estricta, el IDW de PM tiene menor MAE y RMSE que vecino más cercano y que las regresiones en los seis cortes. La ventaja no autoriza a extrapolarlo a cualquier punto: PM2.5 espacial usa solo dos sitios retenidos y PM10 cuatro; en el corte combinado son dos y tres. Es una señal local de viabilidad para análisis puntual en sitios dentro del soporte, no una validación amplia de la ZMVM.

El antecedente favorable de regresión con gases interpolados no se reproduce como superioridad frente al IDW directo. En el corte combinado, la regresión lineal de gases IDW da PM2.5 MAE 4.49/RMSE 6.41 y PM10 8.17/11.20, frente a 3.99/5.65 y 6.62/9.52 del IDW de partículas. El resultado anterior puede depender de otra selección de sitios, reglas o casos; con solo 2–3 estaciones evaluables no se debe concluir que la hipótesis general quedó refutada, pero tampoco integrarla como método superior.

Ridge y lineal resultan casi idénticos. Random Forest y Gradient Boosting no mejoran el baseline IDW en estos cortes. La reducción de cuatro gases a tres no mostró una ganancia estable: en las comparaciones lineales conjuntas el mejor conjunto de tres empeora MAE entre 0.11 y 0.37 µg/m³; varias combinaciones quedan prácticamente empatadas. La tabla completa por familia, modo y combinación está en resultados/comparacion_3_vs_4_gases_2022.csv.

### Concentraciones altas y sesgo

La subestimación en la cola alta continúa en todos los métodos. Para el IDW de PM2.5, el MAE alto fue 10.28 en el corte temporal, 7.77 en espacial y 13.49 en combinado; sesgo alto combinado −13.49 µg/m³. Para PM10 fueron 21.34, 28.12 y 24.07, con sesgo alto combinado −22.76 µg/m³. La regresión lineal con gases IDW tuvo MAE alto/sesgo alto de 17.09/−16.96 para PM2.5 y 35.28/−35.28 para PM10 en el corte combinado. No debe presentarse una estimación de partículas como sustituto de medición en episodios altos.

La cobertura individual en el corte combinado, relativa a horas con objetivo observado en sitios retenidos, fue: PM2.5 81.6% para regresión lineal con cuatro gases locales y 66.1% para regresión con gases espaciales; PM10 85.8% y 58.8%. El IDW de PM cubrió 66.6% y 58.7%. Las diferencias de soporte importan, pero más entradas disponibles no compensan el peor error en los casos comparables.

Las 252 filas de métricas abarcan 42 métodos × 2 objetivos × 3 cortes. El archivo comprimido de 1,775,214 predicciones reproduce las métricas guardadas con diferencia cero en MAE/RMSE; todos los métodos comparten exactamente el mismo tamaño de cohorte dentro de cada objetivo y corte. Véanse resultados/metricas_comparacion_comun_2022.csv, cobertura_individual_2022.csv, metricas_por_estacion_2022.csv y predicciones_casos_comunes_2022.csv.gz.

## Información potencialmente recuperable en RAMA 2023

Este cálculo mide disponibilidad de entrada para completar horas faltantes, no el error de estimación ni el número de predicciones ya emitidas. El externo 2023 solo se usó para conteos de huecos y soporte; no se volvió a usar para elegir modelos ni se publican aquí métricas de su evaluación anterior.

| Objetivo | Medido directo | Faltantes | Faltantes con 4 gases locales | Faltantes con IDW de PM soportado | Unión de faltantes con soporte de algún método | Medidos + soportados |
|---|---:|---:|---:|---:|---:|---:|
| PM2.5 | 103,244 (36.8%) | 177,076 | 83,657 (47.2% de huecos) | 107,042 (60.4%) | 147,187 (83.1%) | 250,431/280,320 (89.3%) |
| PM10 | 118,695 (42.3%) | 161,625 | 62,608 (38.7% de huecos) | 120,387 (74.5%) | 132,874 (82.2%) | 251,569/280,320 (89.7%) |

La unión evita doble conteo entre métodos. Los valores soportados no se escribieron como observaciones y no se califican como nuevas mediciones. La cuenta cubre huecos estación-hora dentro del año y el soporte espacial definido; no demuestra que todos esos valores sean suficientemente exactos para uso en una ficha sin revisión.

La validación de puntos retenidos, no la disponibilidad 2023, es la evidencia de error. Su cobertura útil fue de 2/3 sitios disponibles para PM2.5 y 3/5 para PM10 en el corte espacio-tiempo; los demás sitios/hours se abstuvieron por soporte geométrico, falta de datos o predictores. Por tanto, aún no es defendible pintar valores estimados por todo el municipio ni ofrecer estimaciones para coordenadas arbitrarias. En la app se tendría que mostrar punto consultado, medición/estimación, predictores, donantes, distancia, método y abstención; el mapa no debe rellenar demarcaciones enteras.

## Fuentes adicionales y posibilidad de evaluación externa

La documentación oficial de RAMA y REDMET ofrece bases anuales horarias; el portal de concentraciones declara UTC. SINAICA mantiene descarga histórica validada de los seis contaminantes y las redes de Hidalgo, Estado de México y Morelos están catalogadas. Sin embargo, no hay un archivo RAMA 2024 de PM con hash verificado en esta ejecución, y el archivo local O₃ 2024 no puede evaluar modelos de PM. Los intentos locales de consulta a 24RAMA.zip y 24REDMET.zip fueron rechazados por la política de sockets; el fallo quedó registrado en documentacion/REVISION_FUENTES_2026-12-16.md. No se incluyeron variables meteorológicas porque no hay una serie REDMET local con cobertura/horario cotejables.

Prioridad práctica:

1. Recuperar y validar los originales oficiales 24RAMA y 24REDMET, con CRC/hash, unidades, metadatos y cobertura por estación. Reservar PM de 2024 para una sola evaluación externa de candidatos definidos en 2022.
2. Cotejar SINAICA 2024 por estación y parámetro como alternativa o verificación; resolver UTC vs hora centro y HORA 1–24 vs 0–23 antes de unir.
3. Añadir estaciones de Hidalgo cercanas al noreste solo en una rama de datos separada hasta fijar UID, unidad, reloj y solapamiento. Las estaciones estatales de Morelos y la red Toluca pueden servir a un dominio megalopolitano ampliado, pero no son evidencia de cobertura de esta geometría ZMVM.
4. Incluir meteorología REDMET después de medir simultaneidad entre variables y demostrar que las estaciones de desarrollo y evaluación tienen cobertura suficiente.

## Alcance defendible y decisión de producto

La región defendible hoy son **sitios RAMA con soporte horario local o espacial comparable al de los 2–4 sitios retenidos en 2022**. No hay evidencia de cobertura completa de 84 demarcaciones. La disponibilidad 2023 sugiere oportunidad de recuperar bastantes horas perdidas, pero no cambia los datos originales ni prueba precisión en todas las zonas, niveles o estaciones.

Para recuperar faltantes de PM en sitios que ya tienen gases, la regresión lineal con gases observados tiene más filas con entrada que su versión con gases espacialmente interpolados, pero pierde ante IDW directo en los casos comunes. En puntos sin sensores, la evidencia actual favorece evaluar IDW de partículas antes que integrar un regresor de gases; su error alto y su soporte limitado deben quedar visibles. Ningún método se aprueba para comunicación sanitaria ni pronóstico.

El proyecto avanza a adquisición y evaluación externa; no al rediseño final de la GUI ni a la publicación. No se generó un ZIP nuevo y no se tocó AirGeoMX_Entrega_Final_v5.zip.

## Reproducibilidad y archivos

Carpeta de experimento: evaluacion_espaciotemporal_viabilidad_2026-12-16_v1/

- run_experiments.py: genera disponibilidad RAMA 2023, cobertura por estación/mes/demarcación, predicciones 2022, métricas comunes, coberturas individuales y comparación 3/4 gases.
- configuracion_experimento.json: cortes, estaciones reservadas, exclusión de donantes y regla de soporte.
- manifiesto_fuentes.json: tamaños, hashes, CRC, unidades y reloj nativo.
- resultados/: tablas de cobertura, huecos con soporte, errores por estación, estimaciones/predicciones de validación, resumen y estado de fuentes.
- originales/: copias de 22RAMA.zip y 23RAMA.zip; las fuentes anteriores originales siguen intactas.
- figuras/cobertura_territorial_RAMA_2023.png: mapa de presencia de estaciones.
- documentacion/REVISION_FUENTES_2026-12-16.md: fuentes oficiales, periferias e intentos fallidos de acceso.
- documentacion/EVALUACION_VIABILIDAD_Y_RESULTADOS_PRELIMINARES.md: este informe.

Reproducción desde la raíz AirGeoMX con el entorno Python existente:

    .\desarrollo_modelo_particulas_2026-12-10\.venv\Scripts\python.exe .\evaluacion_espaciotemporal_viabilidad_2026-12-16_v1\run_experiments.py

La validación de métricas se hizo recalculando MAE, RMSE y sesgo desde las predicciones guardadas; las diferencias de MAE/RMSE fueron cero.