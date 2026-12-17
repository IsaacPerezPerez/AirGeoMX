# AirGeoMX

Proyecto Integrador de la **Licenciatura en Ingeniería de Datos e Inteligencia Artificial, Universidad de Guanajuato**.

**Integrantes:** Isaac Pérez Pérez y Luis Arturo Hernández Guevara.

## Objetivo

Consultar e interpretar la contaminación atmosférica histórica en estaciones de la Zona Metropolitana del Valle de México. La aplicación integra observaciones RAMA 2023 de **O₃, CO, NO₂, SO₂, PM2.5 y PM10** y estimaciones experimentales de partículas en estaciones con soporte documentado.

La versión definitiva aprobada es **AirGeoMX_Entrega_Final_v8.zip**, entregada por separado. Su SHA-256 es `399820ddcd9de0e4566f34f68facac67fc6f8de3f43dd864b0431b39e53c8284`. Este repositorio conserva el código de v8 y sus resultados científicos ligeros; los archivos de aplicación son idénticos a los del paquete.

## Metodología y modelos

- Panel RAMA anual 2023: 32 estaciones y 280,320 claves estación-fecha-HORA previstas. Se conservan HORA 1–24 y las unidades documentadas; O₃, NO₂ y SO₂ se convierten de ppb a ppm. CO se expresa en ppm y partículas en µg/m³.
- Regresión C congelada para PM2.5 y PM10: cuatro gases, tiempo cíclico, ubicación y estación; seleccionada con validación de RAMA 2022. Se conservan sus métricas y reglas de abstención.
- Híbrido experimental: PM2.5 prioriza regresión con PM10 observada y cuatro gases, seguida de IDW; PM10 prioriza IDW, luego regresión con PM2.5 observada y gases, y finalmente multigás. Cada método aplica sus requisitos de soporte y entradas simultáneas válidas. NO/NOx, meteorología y PMco se estudiaron; no son predictores desplegados. PMco presenta riesgo de fuga de información.
- Validación temporal y espacial documentada en los informes y tablas conservados. La comparación del híbrido con 2023 es **diagnóstica y no ciega**, porque se revisaron resultados preliminares durante el desarrollo.
- Niveles bajo, medio y alto: percentiles históricos fijos P33.33/P66.67 de observaciones RAMA 2023 válidas y no negativas, por contaminante. No cambian con los filtros. Los faltantes y negativos no reciben nivel.

## Resultados conservados

| Comparación en las mismas claves externas 2023 | n | MAE regresión C | MAE híbrido |
|---|---:|---:|---:|
| PM2.5 | 60,967 | 6.547 µg/m³ | 5.526 µg/m³ |
| PM10 | 75,219 | 13.885 µg/m³ | 12.512 µg/m³ |

Estas cifras no sustituyen las métricas originales con sus denominadores propios. El híbrido encontró soporte potencial en 32,335 de 177,076 faltantes PM2.5 (18.26 %) y 41,208 de 161,625 faltantes PM10 (25.50 %). Donde falta la medición objetivo no puede comprobarse su error.

Disponibilidad de registros anuales: O₃ 75.623 %, CO 67.754 %, NO₂ 66.247 %, SO₂ 62.964 %, PM2.5 36.831 % y PM10 42.343 %. El denominador es estación-hora esperada; los negativos se identifican aparte. Disponibilidad de registros y soporte geométrico son medidas distintas.

| Contaminante | P33.33 | P66.67 | Unidad |
|---|---:|---:|---|
| O₃ | 0.013 | 0.037 | ppm |
| CO | 0.260 | 0.480 | ppm |
| NO₂ | 0.016 | 0.027 | ppm |
| SO₂ | 0.001 | 0.002 | ppm |
| PM2.5 | 13 | 23 | µg/m³ |
| PM10 | 27 | 47 | µg/m³ |

Los niveles son relativos a RAMA 2023; no son categorías oficiales del índice AIRE Y SALUD ni diagnósticos sanitarios. Consulte el [informe científico](INFORME_MEJORA_CIENTIFICA_HIBRIDO_2026-12-16.md) y la [configuración reproducible](app_zmvm_anual/config/niveles_concentracion_rama_2023.json).

## Instalación y ejecución

Se requiere **Python 3.11.9** y las versiones fijadas en `app_zmvm_anual/requirements.txt`.

1. Clone el repositorio y obtenga el paquete completo v8 entregado por los autores. Los datasets, modelos serializados, cartografía auxiliar e instalaciones no se distribuyen en GitHub.
2. Incorpore sus archivos locales, sin descargar datos ni entrenar modelos:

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

Abra **http://127.0.0.1:8766/**. Para instalación sin internet, use directamente el ZIP completo y `app_zmvm_anual/iniciar_windows.bat`, que utiliza su wheelhouse local. El repositorio solo, sin incorporar los activos, **no puede ejecutar la aplicación completa**. Consulte [datos, modelos y reproducción](docs/DATOS_Y_EJECUCION.md).

## Estructura y verificación

- `app_zmvm_anual/`: aplicación, interfaz aprobada y 31 pruebas conservadas.
- `desarrollo_modelo_particulas_2022_2023_2026-12-10/`: scripts, configuración y evaluación de la regresión C.
- `fase_ampliacion_RAMA_2022_2023_2026-12-16/`: estudios de predictores y política híbrida, validaciones y resultados.
- `evaluacion_espaciotemporal_viabilidad_2026-12-16_v1/`: soporte espacial y disponibilidad.
- Carpetas de O₃ y geometría: dependencias que utiliza la aplicación y resultados históricos necesarios.
- `docs/PROCEDENCIA_V8.json`: hashes de archivos publicados desde v8 y activos locales excluidos.

Las 31 pruebas se aprobaron previamente en v8 y en instalación limpia. Para reproducirlas después de incorporar los datos completos: `python -m unittest discover -s app_zmvm_anual -p "test_*.py" -v`. Este cierre de publicación no repite la suite ni modifica la interfaz, modelos o métricas.

## Fuentes, atribución y limitaciones

RAMA: **SEDEMA / SIMAT, Gobierno de la Ciudad de México**, [ficha oficial](https://www.datos.cdmx.gob.mx/es/dataset/red-automatica-de-monitoreo-atmosferico), que declara CC BY 4.0-ESP; [archivo anual 2023](https://aire.cdmx.gob.mx/descargas/Opendata/Bases_publicas/RAMA/23RAMA.zip). SINAICA/INECC y la cartografía referida a INEGI se conservan como fuentes auxiliares diferenciadas. No se atribuye una licencia común a todos los archivos: las bases y cartografía auxiliares se omiten del repositorio mientras sus condiciones particulares no estén verificadas.

Las estimaciones describen la misma etiqueta horaria; no son pronósticos. La cobertura y exactitud varían por estación y concentración. No se asignan valores a municipios completos ni se garantiza cobertura total de la ZMVM. No se emite un índice sanitario oficial: faltan condiciones suficientes para reconstruir los promedios y controles normativos. La equivalencia física de las etiquetas horarias entre redes no se presupone.

Se declara el [apoyo de herramientas de IA](docs/USO_DE_IA.md). La responsabilidad y validación académica corresponden a los integrantes.
