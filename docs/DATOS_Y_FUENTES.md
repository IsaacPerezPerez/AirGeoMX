# Datos y fuentes

O₃ proviene de productos oficiales SINAICA/INECC, rutas SCICA y datos validados. Las fuentes se fijaron por identidad; los originales anuales y sus registros de adquisición permanecen locales. La unidad contextual documentada es ppm; las etiquetas publicadas se conservan sin inventar conversión UTC.

- https://sinaica.inecc.gob.mx/scica/#descargas
- https://sinaica.inecc.gob.mx/data.php?tipo=V

La aplicación original lee `ZMVM_84_INEGI_2025.geojson` desde la raíz del proyecto. Este archivo de 84 demarcaciones procede de cartografía municipal INEGI; se omite de Git mientras se revisan sus manifiestos y condiciones de redistribución. La copia local que ejecute la app debe aportar ese mismo archivo auténtico, sin sustituirlo por polígonos ficticios. La elevación CEM 3.0 pertenece al experimento Ridge cerrado y no es requisito del NN/IDW de la app.

## Datos no incluidos

Los originales horarios de 2023/2024, las predicciones completas, las bases normalizadas y el índice SQLite no se suben a Git. Tampoco se recrean observaciones desde métricas. Los ejecutores y planes versionados describen la adquisición; la [guía de integración](INTEGRACION_LOCAL.md) indica las rutas locales necesarias. La ausencia de originales impide reproducir aquí las predicciones completas. Los hashes fijados pueden usarse para cotejar datos conservados localmente; una descarga nueva no garantiza igualdad con ellos.

En 2024 hay 191846 números, 45322 nulos publicados y 43920 etiquetas no recuperadas. Una descarga vacía no demuestra inexistencia de mediciones.
