# Incorporación del soporte territorial anual

## Alcance

- Se añadió una vista mensual y anual para las 2 321 posiciones de la malla conservada. Cada punto indica horas con soporte / etiquetas del periodo, con conteo y porcentaje al seleccionarlo.
- La vista muestra puntos coloreados y contornos municipales sólo como orientación. El mapa, la leyenda y los textos distinguen soporte de concentración, precisión, riesgo, incertidumbre y porcentaje de superficie.
- Un punto de malla puede enviarse a la consulta horaria existente. NN e IDW p=2, las 32 estaciones, las reglas de donantes y la abstención siguen igual. Ridge permanece como experimento cerrado.

## Fuente y controles

- Fuente: `../diagnostico_red_anual_2023/soporte_punto_mes.csv`, únicamente columnas `principal_*`. SHA-256: `3e0c28bd4a3f4009b8178317e8d8b940cd9ce39f94d4f82d3191107d44e45bcc`.
- La red principal de la app coincide por UID y orden con `configuracion_red.json` (32 estaciones), y por código, red, fuente y coordenadas de ficha con `decisiones_estaciones.csv`. Se comprueban k=5, ausencia de radio máximo, la misma firma SHA-256 de reglas y el SHA-256 fijado de la malla `2a60000638b4383f96e99d68ba90af0036cad90c8a3cb3fd92ea10500d635669`.
- Se verifican 12 × 2 321 filas, coordenadas e identidad de punto, horas mensuales, partición de estados y porcentajes. La suma anual de la columna principal es 4 405 884 punto-horas, idéntica al resumen conservado. El escenario condicionado de 49 estaciones no se consulta.
- El respaldo anterior a las modificaciones está en `../app_zmvm_anual_respaldo_2026-11-03_pre_soporte`; sus 13 archivos se compararon con SHA-256 contra la app original.

## Verificación

- `py -3 -m unittest -v test_app.py`: cinco pruebas correctas. Compara los 2 321 puntos de enero y julio con la tabla conservada, denominadores de enero y febrero, total anual, puntos sin soporte y una abstención horaria; mantiene los contrastes de predicción y ausencia de fuga de referencia.
- `node --check static\app.js` y `py -3 -m py_compile data.py server.py test_app.py`: correctos.
- Navegador local: febrero muestra 672 etiquetas por punto; año 2023 muestra 8 760. La leyenda y el conteo de puntos cambian de mes. P00000 tiene 0/672 en febrero. P00010 tiene 8 094/8 760 (92,40 %) en el año y se abstiene el 2023-01-22 a las 00:00 por disponer sólo de dos donantes.

La sincronía física entre redes y fuentes continúa sin verificarse; el diagnóstico equipara etiquetas de fecha y hora publicadas. No se descargaron datos, ajustaron modelos ni habilitó extrapolación.
