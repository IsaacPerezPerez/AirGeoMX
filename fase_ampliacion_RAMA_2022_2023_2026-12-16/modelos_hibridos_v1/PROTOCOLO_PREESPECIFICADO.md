# Protocolo de candidatos multifuente RAMA/REDMET

Fecha de congelamiento: 16/12/2026. Este experimento es suplementario; no modifica los modelos ni los resultados congelados de v3/v4/v5.

## Datos y cortes

- Se leen los ZIP originales 22RAMA/23RAMA y 22REDMET/23REDMET preservados, con CRC, SHA-256, nombres de hoja y claves fecha-HORA-estación auditados.
- Selección y comparación de candidatos: RAMA 2022, entrenamiento 01/01–07/08 y validación temporal 08/08–19/10. Se excluye 20/10–31/12, periodo previamente revisado.
- Se preserva la reserva de ocho estaciones ACO, AJM, ATI, BJU, FAC, MON, SAG y TLI. Los cortes espacial (mismas fechas) y espacio-temporal se reportan como pruebas exploratorias de transferencia; no se reajusta el método con ellas.
- HORA 1–24 de ambas redes se coteja por etiqueta conservada, sin desplazamiento ni conversión de zona horaria. Si la instrumentación local no acredita co-ubicación física, la meteorología REDMET se considera covariable por código de estación y se documenta como supuesto.
- Intención original: reservar RAMA 2023 para un único cotejo externo descriptivo. La exposición posterior a métricas preliminares de candidatos se documenta en el addendum: los resultados finales de 2023 no son ciegos ni aceptación independiente.

## Candidatos

- Gases: base O3/CO/NO2/SO2; sustitución de NO2 por NO; sustitución de NO2 por NOx. NO y NOx no se combinan entre sí ni con NO2 en estos candidatos porque la relación observada es aproximadamente NOx = NO + NO2.
- Meteorología: base multigás más temperatura, humedad relativa, velocidad del viento y dirección codificada con seno/coseno.
- Partícula complementaria: base multigás más PM10 observado al estimar PM2.5, o PM2.5 observado al estimar PM10. Nunca se usa PMco. La predicción omite el objetivo en todos los casos; el componente compartido entre PM10 y PM2.5 se declara como fuente posible de asociación fuerte.
- Referencia espacial: IDW directo de la misma partícula observada en estaciones donantes a la misma etiqueta horaria, con el soporte geométrico congelado en el análisis previo. Excluye la estación objetivo y no produce superficies fuera del soporte.
- Regresiones: StandardScaler + regresión lineal. Todas agregan hora/mes cíclicos y latitud/longitud; sin imputación. Los casos de cada comparación pareada son idénticos y se informa la cobertura por separado.

## Regla híbrida evaluada

En ausencia de medición objetivo, evaluar tres órdenes de disponibilidad con métodos previamente definidos: (a) partícula complementaria, IDW, meteorología, multigás; (b) IDW, partícula complementaria, meteorología, multigás; (c) meteorología, partícula complementaria, IDW, multigás. Se selecciona el orden con MAE menor sólo en la validación temporal de 2022 y se reportan los cortes espaciales sin cambiarlo. No se extrapola a ubicaciones arbitrarias; los únicos casos son estaciones admitidas.

Los percentiles 90 para la cola alta se calculan sólo con el bloque de entrenamiento de 2022. Métricas externas 2023 no sustituyen las métricas científicas originales y no se utilizan para escoger el candidato.

## Addendum de selección final y evaluación temporal

Fecha: 16/12/2026. Se conserva arriba la especificación inicial. Antes de cerrar la fase se revisaron métricas preliminares RAMA 2023 de candidatos que incluían meteorología. Por ello, aunque la política final no se seleccionó con 2023 y no se ajustaron coeficientes con ese año, la lectura final de 2023 no es una validación ciega ni una aceptación externa independiente.

El orden final sin meteorología se seleccionó entre dos órdenes predefinidos sólo con validación temporal 2022 (08/08–19/10), después de revisar en esa fase los contrastes de predictores y soporte. Se admitió cada método/estación con al menos 500 salidas no negativas en un corte 2022. La selección de orden por MAE y desempate por RMSE se aplicó por objetivo. Las reservas espacial y espacio-temporal se reportaron sin usarlas para cambiar ese orden. PMco se excluyó por identidad aproximada PM10 − PM2.5.

Para reforzar la comprobación temporal, `forward_temporal_validation.py` ejecuta dos selecciones y pruebas cronológicas: el orden y la admisión por estación se eligen con abril–mayo y se prueban en junio–julio; después se eligen con junio–julio y se prueban en agosto–octubre. Los modelos se reajustan en cada corte usando sólo fechas anteriores. Estos cortes separan selección y prueba dentro de cada ejecución, pero el panel 2022 ya se había explorado en fases anteriores y no se presentan como reserva ciega del proyecto. En el segundo corte, el orden PM10 escogido con junio–julio difiere del orden de producción escogido con agosto–octubre; esa variación se conserva como limitación de estabilidad.
