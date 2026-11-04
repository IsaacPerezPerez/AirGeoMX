# AirGeoMX

Sistema universitario de estimación geoespacial histórica de O₃ en la Zona Metropolitana del Valle de México. La aplicación local consulta una coordenada y etiqueta horaria publicada de 2023. Con la red principal fija de 32 estaciones, selecciona las cinco mediciones numéricas más cercanas, exige interior estricto de su envolvente convexa y, si hay soporte, calcula vecino más cercano (NN) e IDW p=2. Puede abstenerse.

## Contenido

- `app_zmvm_anual/`: aplicación HTTP local, interfaz y pruebas originales. `app_zmvm/data.py` aporta la comprobación territorial reutilizada.
- `AirGeoMX_Multisitio_Local_Ejecucion_v1/`: estimadores y geometría fijados, con pruebas.
- `base_anual_2023/`, `evaluacion_anual_o3_2023_v1/`, `evaluacion_temporal_o3_2024_v1/`: adquisición, construcción, evaluación, configuraciones y verificadores originales. `preparacion_temporal_o3_2024_v1/` conserva la congelación previa.
- `diagnostico_red_anual_2023/`, `AirGeoMX_Viabilidad_Anual_2023_v1/`: decisiones y tablas derivadas pequeñas que necesita el soporte de la app.
- `ejecucion_ridge_desnivel_2023_v2/` y `viabilidad_ridge_desnivel_2023_v2/`: código y métricas resumidas del experimento **cerrado** de Ridge con desnivel; no forma parte de la app.
- `resultados/` y `docs/evidencia_revisada/`: tablas, dos figuras de 2023 e informes preservados del paquete de revisión.

Las carpetas conservan los nombres relativos del espacio de trabajo original. Los informes históricos describen su ejecución original; [la guía de integración](docs/INTEGRACION_LOCAL.md) precisa lo que funciona desde este clon.

## Resultados conservados

| Año | Casos evaluables | Estaciones evaluables | MAE NN por observación (ppm) | MAE IDW por observación (ppm) |
|---|---:|---:|---:|---:|
| 2023 | 89 711 | 23 | 0.006460233 | 0.005246883 |
| 2024 | 95 387 | 21 | 0.006646545 | 0.005519307 |

NN e IDW comparten las claves evaluables de cada año. Las medias con igual peso por estación están separadas en las tablas. La disponibilidad, las horas y los donantes cambian entre años: esta comparación no aísla un efecto temporal. 2023 fue inspeccionado durante el desarrollo; 2024 se evaluó sin reajuste con **27 de 32 series recuperadas**. ACO, UTTT, ATO, TPJ y TIZ suman 43 920 etiquetas no recuperadas en 2024, que no son nulos publicados.

## Uso y reproducción

Python 3.9 o posterior sirve para la aplicación y adquisición; NumPy es necesario para la evaluación anual y temporal, y Matplotlib para sus figuras. La aplicación usa la biblioteca estándar. Las pruebas que no requieren originales se indican en [Instalación y verificación](docs/INTEGRACION_LOCAL.md).

### Demo desde un clon limpio

En la raíz del clon, con Python 3.9 o posterior:

```powershell
py -3 app_zmvm_anual/server.py --demo
```

Abra `http://127.0.0.1:8766`. También puede usar `iniciar_demo_windows.bat` o `./iniciar_demo_linux.sh` (en Linux, `python3 app_zmvm_anual/server.py --demo`). No se requiere red al ejecutar, ni base anual o índice SQLite. La demo usa la misma interfaz y función fijada `estimar` de NN/IDW p=2. Los valores O₃ son **sintéticos, no mediciones**: una sola fecha ficticia, 15 de julio de 2023, horas 10:00, 11:00 y 12:00, con 32 posiciones de estaciones y unidades ppm. El CSV versionado ocupa **3 305 bytes**. Permite ver interior, estación retenida, abstención exterior, faltantes, cero y escasez de donantes. Incluye 824 969 bytes de [cartografía geoestadística INEGI derivada](docs/CARTOGRAFIA_DEMO.md) sólo como contexto visual, sin mapa de cobertura anual. Véase [procedencia y alcance de los valores](app_zmvm_anual/demo/README.md).

### Modo completo

Para arrancar la app hay que aportar en la misma estructura local la base horaria 2023 verificada y la cartografía `ZMVM_84_INEGI_2025.geojson`. Después se genera `app_zmvm_anual/mediciones_2023.sqlite` con `preparar_indice.py` y se ejecuta `server.py` en `127.0.0.1:8766`. El índice y los originales no se distribuyen en Git. Las pruebas de la app que comparan predicciones guardadas requieren además los bloques de predicciones de 2023. La reproducción completa de 2024 y Ridge necesita sus originales y datos CEM conservados fuera del repositorio. No se descargaron ni recalcularon esos datos para esta entrega.

## Límites y trabajo pendiente

La equivalencia física de relojes e intervalos entre redes y fuentes, y la vigencia histórica de las coordenadas, siguen sin verificarse. Los 90 casos evaluables del norte en 2023 pertenecen sólo a VIF; en 2024 no hubo evaluación interior del norte. El soporte de la malla no es porcentaje de superficie ni precisión garantizada. Una estimación puntual no es promedio municipal, pronóstico futuro ni error local conocido. La extrapolación permanece fuera de la app.

Quedan pendientes la recuperación y cotejo de las cinco series de 2024, la comprobación de reloj y coordenadas históricas, la revisión de condiciones de redistribución de cartografía/datos y un paquete de reproducción independiente con originales permitidos. Ridge sigue cerrado y fuera de producción. Véanse [fuentes](docs/DATOS_Y_FUENTES.md), [revisión temporal](docs/evidencia_revisada/LEEME_REVISION.md) e [informe Ridge](ejecucion_ridge_desnivel_2023_v2/INFORME_BREVE.md).

## Derechos

Repositorio privado. No se asigna licencia al código ni a datos de terceros. La inclusión de código y tablas derivadas no concede permiso para redistribuir originales, cartografía o elevación CEM.
