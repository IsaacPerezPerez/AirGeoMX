# Datos y fuentes

O₃ proviene de productos oficiales SINAICA/INECC, rutas SCICA y datos validados. Las fuentes se fijaron por identidad; los originales anuales y sus registros de adquisición permanecen locales. La unidad contextual documentada es ppm; las etiquetas publicadas se conservan sin inventar conversión UTC.

- https://sinaica.inecc.gob.mx/scica/#descargas
- https://sinaica.inecc.gob.mx/data.php?tipo=V

La aplicación completa lee `ZMVM_84_INEGI_2025.geojson` desde la raíz del proyecto; ese archivo original permanece fuera de Git y debe aportarse sin sustituirlo por polígonos ficticios. La demo incluye un [derivado compacto de las mismas 84 áreas geoestadísticas](CARTOGRAFIA_DEMO.md) tras revisar los términos de libre uso del INEGI; conserva metadatos y vértices, con atribución y transformación documentadas. No se usa para declarar cobertura anual ni vigencia territorial en 2023. La elevación CEM 3.0 pertenece al experimento Ridge cerrado y no es requisito del NN/IDW de la app.

## Datos no incluidos

Los originales horarios de 2023/2024, las predicciones completas, las bases normalizadas y el índice SQLite no se suben a Git. Tampoco se recrean observaciones desde métricas. Los ejecutores y planes versionados describen la adquisición; la [guía de integración](INTEGRACION_LOCAL.md) indica las rutas locales necesarias. La ausencia de originales impide reproducir aquí las predicciones completas. Los hashes fijados pueden usarse para cotejar datos conservados localmente; una descarga nueva no garantiza igualdad con ellos.

En 2024 hay 191846 números, 45322 nulos publicados y 43920 etiquetas no recuperadas. Una descarga vacía no demuestra inexistencia de mediciones.
