# Diccionario de la base anual O₃ 2023

## `base_o3_2023.csv`

Una fila representa **una etiqueta de fecha y hora publicada para una estación**. El archivo está en UTF-8 con BOM. Un campo de concentración vacío corresponde a un nulo publicado; el número `0` sigue siendo una medición numérica. No se agregaron horas ni se asignó UTC.

| Campo | Definición |
|---|---|
| `estacion_uid` | Clave `SINAICA:<red_id>:<id_sinaica>`; impide unir sitios distintos por compartir código o nombre. |
| `id_sinaica`, `codigo` | ID oficial y código publicado de la estación. El código por sí solo no es clave: ATI corresponde a IDs 82 y 243 en redes distintas. |
| `red_id`, `red`, `smca` | Identidad de red y sistema tomada del plan y del inventario conservado. |
| `fuente` | `SINAICA_V` o `SCICA_actual`, según el original seleccionado. MER usa SINAICA_V; el puente SCICA de MER queda separado. |
| `fecha_publicada`, `hora_publicada` | Etiquetas originales de 2023 y hora entera 0–23. No representan un instante UTC demostrado. |
| `concentracion_original` | Valor de O₃ tal como aparece en el campo numérico de la respuesta; vacío si `null`. |
| `unidad_original` | Unidad respaldada por el plan y el contexto de la versión de la fuente. Los 66 bloques actuales están documentados como `ppm`. |
| `factor_a_ppm` | 1 para ppm; 0.001 sólo si una fuente futura documenta ppb. |
| `concentracion_ppm` | `concentracion_original × factor_a_ppm` si hay número; vacío si el original es nulo. Ningún valor actual necesitó cambio de escala. |
| `id_registro_original` | ID de fila de SINAICA_V, cuando existe. |
| `bandO_original`, `val_original` | Campos de SINAICA_V preservados sin reinterpretarlos como banderas equivalentes a SCICA. |
| `numEstaciones_original` | Campo de SCICA preservado. `1` no implica valor disponible: también acompaña nulos. |
| `parametro_original` | Parámetro publicado, O3. |
| `fila_original_json` | Fila fuente completa en JSON, incluidos campos que no tienen columna dedicada. |
| `archivo_fuente`, `sha256_fuente` | Ruta relativa al proyecto y huella SHA-256 del original exacto. |
| `contexto_unidad` | Archivo de código/unidad que documenta la escala de O₃ o plan conservado. |
| `zona_horaria_verificada` | Vacío; no se certificó huso, intervalo físico ni sincronización entre redes. |

## Tablas auxiliares

`disponibilidad_mensual.csv` tiene una fila por estación y mes: `esperados` (horas del calendario de 2023), `filas` publicadas, `numericos`, `nulos_publicados`, `etiquetas_ausentes`, `ceros`, `negativos`, `duplicados` y `disponibilidad_pct = numericos / esperados × 100`. `estado_bloque` distingue original recuperado de pendiente o cuarentena. Una etiqueta presente con `null` cuenta en `nulos_publicados`, no en `etiquetas_ausentes`.

`huecos.csv` agrupa tramos contiguos de `nulo_publicado`, `etiqueta_ausente` o `bloque_no_normalizado`. `periodos_con_numeros.csv` agrupa tramos contiguos con valores numéricos. Ambos usan **orden de etiquetas publicadas** para calcular `inicio_etiqueta`, `fin_etiqueta` y `horas`; eso no presupone duración física certificada ni conversión de huso.

`bloques_pendientes.csv` separa faltas de archivo o cuarentenas; `conflictos_y_cuarentena.csv` registra problemas estructurales. Actualmente ambos sólo contienen encabezado. No se eliminan duplicados conflictivos: el bloque se detiene y su original permanece. `revisiones_metodologicas.csv` conserva reservas por sitio y deja `aprobacion_como_donante=pendiente` para todos.

`manifiesto_adquisicion.json` registra cada bloque, su ruta, fuente, estado, hash, fecha documentada cuando existe, unidad, conteos y reservas metodológicas. Los JSON de procedencia junto a los 56 originales adquiridos conservan URL, parámetros, fecha UTC de recuperación, HTTP, SHA-256 y contexto de unidad. Los 53 registros creados por `adquirir_reanudar.py` incluyen además tamaño y cabeceras sin cookie; los tres del lote inicial conservan el formato del ejecutor previo, sin campo de tamaño explícito. Para el original reutilizado ATO (83) no hay fecha de recuperación demostrable en el paquete; el campo permanece nulo.
