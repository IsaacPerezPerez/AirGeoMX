# Guía manual existente: cinco series pendientes

Extracto literal de `evaluacion_temporal_o3_2024_v1/INFORME_TEMPORAL_2024.md`, SHA-256 del informe de origen: `365e7e47075bd6b117e1c85d89a72f93b5d99756f4b8449b8059043b8adb607d`.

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
