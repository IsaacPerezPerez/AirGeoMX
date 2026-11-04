# AirGeoMX — cierre de construcción de la base anual O₃ 2023

**Estado local: 31 de octubre de 2026 (Ciudad de México).** Esta entrega sólo adquiere, conserva, normaliza y audita datos. No ejecuta modelos, no calcula errores y no modifica los ensayos ni `app_zmvm`.

## Resultado comprobado

| Concepto | Resultado |
|---|---:|
| Bloques estación–O₃–2023 inventariados | 66 |
| Originales anuales reutilizados | 10 |
| Bloques adquiridos por SCICA | 56 |
| Bloques pendientes de descarga | 0 |
| Estaciones con al menos una concentración numérica | 66 |
| Estaciones con cero números en todo 2023 | 0 |
| Filas publicadas en la base | 578 160 = 66 × 8 760 |
| Concentraciones numéricas | 451 032 |
| Nulos publicados | 127 128 |
| Ceros numéricos conservados | 1 864 |
| Etiquetas horarias ausentes | 0 |
| Duplicados y conflictos detectados | 0 |

La tabla mensual contiene 792 filas (66 estaciones × 12 meses). **Ochenta meses estación tienen cero números**, aunque el archivo anual y sus etiquetas sí están presentes; eso no es un fallo de descarga. `huecos.csv` registra 3 430 tramos de nulos publicados y `periodos_con_numeros.csv` 3 468 tramos con números. No se exigió simultaneidad completa de la red.

AJU (241) tiene 8 213 números, UTTT (442) 3 982 y PMNO (133) 2 421. Sus tres originales se conservaron antes de continuar con el resto. El original anual de MER obtenido por SCICA en el paquete anterior sigue como puente de contraste; la base usa su original SINAICA_V y no duplica esa estación. Hay dos códigos `ATI` para IDs 82 y 243: la clave incluye red e ID, por lo que siguen siendo sitios distintos.

Los 66 archivos pasaron lectura estructural, identidad estación/parámetro, rejilla 2023, finitud, unicidad de etiquetas y hash. Los diez reutilizados coinciden con los hashes previos del paquete; los 56 nuevos coinciden con sus registros de procedencia y con el contexto de unidad guardado. `verificar_base.py` terminó con código 0 y su salida está en `verificacion_final.json`. Comprueba además cada fila de la tabla contra su JSON original, los factores, los conteos mensuales y las sumas de periodos y huecos. No se reconstruyeron mediciones desde resúmenes.

## Uso provisional y reservas

Las **66 series** tienen números y unidad `ppm` documentada, así que pueden usarse provisionalmente para inventario y disponibilidad descriptiva. Todos los factores a ppm son 1; no se aplicó conversión ppb. **Ninguna estación nueva está aprobada como donante espacial** por el hecho de haber sido descargada. Siguen pendientes coordenadas y vigencia durante 2023, intervalo y reloj físico de cada red, calidad por observación y representatividad entre valles. La etiqueta 00:00 se conserva como publicada, sin desplazamiento ni UTC inferido.

MPA conserva ambas ubicaciones discrepantes de las fuentes previas: ficha SINAICA **19.200711, −99.011306** y catálogo/capa **19.176880, −98.990175**. No se escogió una para modelar. También permanecen reservas de ubicación en CUT, PGO y SJR, y de identidad u horario histórico en UAX, BJU y FAR. `revisiones_metodologicas.csv` documenta la reserva de cada bloque.

La fecha de recuperación del original reutilizado **ATO (83)** no consta en los archivos previos y permanece nula en el manifiesto; su contenido y SHA-256 sí se verificaron. Es una reserva de procedencia, no un bloque pendiente de descarga. El contrato de huso y promedio horario entre redes y la revisión instrumental individual siguen sin verificar.

## Productos

- `base_o3_2023.csv`: tabla derivada, con valor original, unidad, factor, ppm, fila JSON original y referencia SHA-256.
- `manifiesto_adquisicion.json`: estado de los 66 bloques y reservas.
- `disponibilidad_mensual.csv`, `huecos.csv`, `periodos_con_numeros.csv`: disponibilidad y periodos por etiquetas publicadas.
- `bloques_pendientes.csv`, `conflictos_y_cuarentena.csv`: vacíos salvo encabezado; distinguen faltas futuras de archivos válidos sin números.
- `revisiones_metodologicas.csv`: revisión pendiente para uso como donante.
- `verificacion_final.json`: resultado fechado de la comprobación independiente.
- `adquirir_reanudar.py`: sólo solicita bloques cuyo original falta y registra cada intento; los existentes se vuelven a comprobar sin descargarse.

Los originales están en `AirGeoMX_Viabilidad_Anual_2023_v1/originales_reutilizados`, `originales_nuevos` y `adquisicion`. El paquete previo, las pruebas multisitio y la aplicación territorial no fueron incorporados ni reentrenados.
