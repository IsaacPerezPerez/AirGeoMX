# AirGeoMX — acceso manual para la base anual 2023

No es necesario volver a obtener Merced ni Milpa Alta: sus muestras anuales ya se conservaron. Tampoco se pide repetir el ensayo de julio.

## SCICA: archivo CSV de la interfaz

Abrir: https://sinaica.inecc.gob.mx/scica/#descargas

Seleccionar la pestaña **Descargas**, no un indicador NOM ni una estadística. Elegir **Automáticas**, **O3**, **Concentraciones horarias** y **2023**. Primer lote futuro propuesto, en consultas separadas:

| SMCA | Red | Estación | Id SINAICA |
|---|---|---|---|
| Ciudad de México | Valle de México | AJU: Ajusco | 241 |
| Hidalgo | Tula | UTTT: Universidad Tecnológica de Tula Tepeji | 442 |
| Morelos | Ocuituco | PMNO: Palacio Municipal | 133 |

Después: **Buscar → Descargar CSV**. La interfaz genera un nombre semejante a `Datos SINAICA-O3-CH-2023.csv`. Conservar el nombre original en una carpeta por id de estación para evitar sobrescrituras. No elegir promedios móviles de 8 horas, máximos diarios, agregar estaciones o varios años para este primer lote.

Compartir el **CSV original**, una captura de los selectores y del encabezado/unidad, y cualquier nota de zona horaria, promedio horario, faltantes o validación que acompañe la exportación. El arreglo JSON oficial ya recuperado no incluye unidad ni huso en cada fila; el contexto debe acompañarlo.

Si las estaciones no aparecen tras seleccionar la red, compartir una captura del formulario y el mensaje visible. El código servido al asistente presenta una llamada a una función de selección que no aparece definida en los scripts recuperados y un catálogo interno devuelve un listado PHP; no se ha demostrado que el navegador del usuario se comporte igual. No insistir ni sustituir concentraciones por índices. La ruta de datos del formulario sí respondió en las dos muestras realizadas.

Para confirmar sólo la exportación CSV sin adquirir otra estación, se puede usar **Ciudad de México → Valle de México → MER: Merced → O3 → Concentraciones horarias → 2023**. Es una comprobación puntual de formato contra el JSON ya conservado, no una petición de repetir la evaluación de julio. No hacen falta las dos alternativas a la vez.

## Opciones oficiales de archivos en bloque

Datos.gob.mx: https://www.datos.gob.mx/es/dataset/concentraciones_validadas_calidad_aire_entidad_federativa

Elegir el recurso **Ciudad de México — CO, NO2, SO2 y O3**, o el recurso de la entidad necesaria (Hidalgo, Estado de México, Morelos, Puebla, Tlaxcala o Querétaro). Abrir su ficha antes de descargar. Recurso de gases de CDMX identificado:

https://www.datos.gob.mx/es/dataset/concentraciones_validadas_calidad_aire_entidad_federativa/resource/ca9335fb-a7fb-439f-90e9-a1f8e23a567d

La ficha devolvió 403 al asistente. Su descripción no demuestra qué años contiene el CSV. Compartir la ficha y el enlace de descarga que muestre, con tamaño y periodo si aparecen; no descargar varios años completos sólo por estar juntos. No se inspeccionó ningún archivo de este recurso en esta entrega.

SIMAT, directorio de datos horarios:

https://www.aire.cdmx.gob.mx/default.php?opc=%27aKBhnmI=%27&opcion=Zg==

El directorio conservado anuncia `contaminantes_2023.csv` y su versión comprimida. Las rutas anuales habían fallado y no se repitieron. Si abre en tu navegador, buscar **2023 → concentraciones horarias → CSV/CSV.gz**, no índice por zona. Compartir primero enlace, encabezados y notas de unidad/horario; si ya se tiene el original anual, compartirlo intacto. No asumir que coincide con SCICA: la consulta directa SIMAT observada anteriormente declara UTC.

## Ubicaciones históricas que resolverían decisiones espaciales

| Sitio | Ficha exacta | Documento requerido |
|---|---|---|
| MPA, Milpa Alta | https://sinaica.inecc.gob.mx/estacion.php?estId=299 | Catálogo o ficha con coordenadas vigentes durante 2023 y fecha de reubicación, si la hubo. SINAICA y SIMAT/INECC difieren unos 3.5 km. |
| CUT, Cuautitlán | https://sinaica.inecc.gob.mx/estacion.php?estId=249 | Historial de coordenadas y vigencia de 2023; diferencia de unos 8.45 km entre catálogos. |
| PGO, Cuernavaca | https://sinaica.inecc.gob.mx/estacion.php?estId=134 | Ficha histórica que determine cuál ubicación se usó en 2023; diferencia de unos 8.7 km con la capa INECC. |

Una captura actual sin fecha de vigencia no resuelve la ubicación histórica. Esto condiciona el uso como donante espacial, no impide conservar la serie identificada por estación.

No contactar instituciones ni enviar correos. No solicitar los años 2022/2024 todavía.
