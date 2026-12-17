# AirGeoMX

## Descripción

Aplicación académica para consultar la calidad del aire histórica en estaciones de la Zona Metropolitana del Valle de México. Integra observaciones RAMA 2023 de O₃, CO, NO₂, SO₂, PM2.5 y PM10, y estimaciones experimentales de partículas en estaciones con soporte documentado.

Proyecto Integrador de la **Licenciatura en Ingeniería de Datos e Inteligencia Artificial, Universidad de Guanajuato**.

**Integrantes:** Isaac Pérez Pérez y Luis Arturo Hernández Guevara.

## Instalación

Se requiere **Python 3.11.9** y las versiones fijadas en `app_zmvm_anual/requirements.txt`.

1. Clone el repositorio y solicite a los autores el paquete `AirGeoMX_Entrega_Final_v8.zip`, que contiene los datos, modelos y cartografía necesarios.
2. Incorpore los archivos locales del paquete:

   ```powershell
   python tools/incorporar_paquete_v8.py "RUTA/AL/AirGeoMX_Entrega_Final_v8.zip"
   ```

3. Instale las dependencias e inicie:

   ```powershell
   cd app_zmvm_anual
   py -3.11 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   .\.venv\Scripts\python.exe -B server.py --port 8766
   ```

Abra **http://127.0.0.1:8766/**. La aplicación completa requiere los activos del paquete v8. Para instalar sin conexión, extraiga el ZIP y ejecute `app_zmvm_anual/iniciar_windows.bat`, que utiliza las dependencias locales incluidas. Consulte [datos, modelos y ejecución](docs/DATOS_Y_EJECUCION.md).

El paquete se identifica por SHA-256 `399820ddcd9de0e4566f34f68facac67fc6f8de3f43dd864b0431b39e53c8284`. El importador verifica su integridad antes de incorporar los activos.

La suite de v8 contiene 31 pruebas verificadas también en instalación limpia. Con los datos completos puede ejecutarse desde la raíz:

```powershell
python -m unittest discover -s app_zmvm_anual -p "test_*.py" -v
```

## Metodología

- Panel RAMA 2023: 32 estaciones y 280,320 claves estación-fecha-HORA. Se conserva HORA 1–24; los gases se expresan en ppm (O₃, NO₂ y SO₂ convertidos desde ppb) y las partículas en µg/m³.
- Regresión C congelada para PM2.5 y PM10: cuatro gases, tiempo cíclico, ubicación y estación; seleccionada con validación de RAMA 2022. Aplica reglas de abstención ante entradas o salidas no válidas.
- Híbrido experimental: PM2.5 prioriza regresión con PM10 observada y cuatro gases, seguida de IDW; PM10 prioriza IDW, luego regresión con PM2.5 observada y gases, y finalmente multigás. Los métodos requieren soporte y entradas válidas. NO/NOx y meteorología se evaluaron sin incorporarse al sistema; PMco se excluyó por riesgo de fuga de información.
- La validación usa cortes temporales y estaciones reservadas de RAMA 2022. La comparación del híbrido con 2023 es **diagnóstica y no ciega**, porque se revisaron resultados preliminares durante el desarrollo.
- Niveles bajo, medio y alto: percentiles históricos fijos P33.33/P66.67 de observaciones RAMA 2023 válidas y no negativas, por contaminante. No cambian con los filtros. Los faltantes y negativos no reciben nivel.

## Resultados

| Comparación en las mismas claves externas 2023 | n | MAE regresión C | MAE híbrido |
|---|---:|---:|---:|
| PM2.5 | 60,967 | 6.547 µg/m³ | 5.526 µg/m³ |
| PM10 | 75,219 | 13.885 µg/m³ | 12.512 µg/m³ |

Las métricas originales conservan sus denominadores. El híbrido encontró soporte potencial en 32,335 de 177,076 faltantes PM2.5 (18.26 %) y 41,208 de 161,625 faltantes PM10 (25.50 %). Donde falta la medición objetivo no puede comprobarse su error.

Disponibilidad de registros anuales: O₃ 75.623 %, CO 67.754 %, NO₂ 66.247 %, SO₂ 62.964 %, PM2.5 36.831 % y PM10 42.343 %. El denominador es estación-hora esperada; los negativos se identifican aparte. Disponibilidad de registros y soporte geométrico son medidas distintas.

| Contaminante | P33.33 | P66.67 | Unidad |
|---|---:|---:|---|
| O₃ | 0.013 | 0.037 | ppm |
| CO | 0.260 | 0.480 | ppm |
| NO₂ | 0.016 | 0.027 | ppm |
| SO₂ | 0.001 | 0.002 | ppm |
| PM2.5 | 13 | 23 | µg/m³ |
| PM10 | 27 | 47 | µg/m³ |

Los umbrales se conservan en la [configuración de niveles](app_zmvm_anual/config/niveles_concentracion_rama_2023.json). Las comparaciones completas se documentan en el [informe científico](INFORME_MEJORA_CIENTIFICA_HIBRIDO_2026-12-16.md).

## Estructura del proyecto

| Carpeta o archivo | Contenido |
|---|---|
| `app_zmvm_anual/` | Aplicación y pruebas. |
| `desarrollo_modelo_particulas_2022_2023_2026-12-10/` | Regresión C: scripts, configuración y evaluación. |
| `fase_ampliacion_RAMA_2022_2023_2026-12-16/` | Estudios de predictores, política híbrida y validaciones. |
| `evaluacion_espaciotemporal_viabilidad_2026-12-16_v1/` | Soporte espacial y disponibilidad. |
| Carpetas de O₃ y geometría | Dependencias de la aplicación y resultados históricos. |
| `tools/incorporar_paquete_v8.py` | Incorporación de datos y modelos del paquete completo. |
| `docs/PROCEDENCIA_V8.json` | Inventario y hashes de los archivos de v8. |

## Fuentes

- **SEDEMA / SIMAT, Gobierno de la Ciudad de México:** [RAMA y licencia CC BY 4.0-ESP](https://www.datos.cdmx.gob.mx/es/dataset/red-automatica-de-monitoreo-atmosferico), [archivo anual 2023](https://aire.cdmx.gob.mx/descargas/Opendata/Bases_publicas/RAMA/23RAMA.zip).
- **SINAICA / INECC:** muestras auxiliares conservadas como antecedentes, separadas de RAMA.
- **INEGI:** cartografía de referencia documentada en el proyecto.

Las condiciones de uso se revisan por fuente. Los datos masivos, modelos serializados y cartografía auxiliar se entregan por separado; las condiciones particulares de redistribución de las bases auxiliares no están verificadas. Los detalles de adquisición y atribución están en [datos, modelos y ejecución](docs/DATOS_Y_EJECUCION.md).

## Alcance

Las estimaciones corresponden a la misma etiqueta horaria y no son pronósticos. La disponibilidad de registros, el soporte geométrico y la exactitud son medidas distintas. La cobertura y el error varían por estación y concentración; no se asignan concentraciones a municipios completos ni se garantiza cobertura total de la ZMVM.

Los niveles bajo, medio y alto describen la distribución histórica RAMA 2023. No representan categorías oficiales del índice AIRE Y SALUD ni diagnósticos sanitarios. La información disponible no permite acreditar todos los promedios y controles normativos, y no se presupone equivalencia física de las etiquetas horarias entre redes.

Se declara el [apoyo de herramientas de IA](docs/USO_DE_IA.md). La revisión y responsabilidad académica corresponden a los integrantes.
