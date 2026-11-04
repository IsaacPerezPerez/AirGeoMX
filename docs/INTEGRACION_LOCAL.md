# Instalación y verificación local

Esta copia contiene código real y resultados resumidos, pero excluye las bases horarias, originales de descarga, predicciones completas, índice SQLite, cartografía INEGI y datos CEM. Mantenga los nombres de carpetas tal como están: el código original usa rutas relativas entre carpetas hermanas y hashes fijos. No cambie archivos científicos para acomodar una reproducción.

## Windows

Instale Python 3.9 o posterior. Desde la raíz del clon, las comprobaciones sin datos externos son:

```powershell
Push-Location AirGeoMX_Multisitio_Local_Ejecucion_v1
py -3 -m unittest -v test_modelos.py
Pop-Location
Push-Location evaluacion_anual_o3_2023_v1
py -3 -m unittest -v test_evaluacion.py
Pop-Location
```

Para usar la app, coloque `base_anual_2023/base_o3_2023.csv` exactamente como la base verificada de origen y `ZMVM_84_INEGI_2025.geojson` sólo en su copia local tras obtenerlo conforme a sus condiciones. El resto de dependencias pequeñas de soporte está versionado. Ejecute:

```powershell
py -3 app_zmvm_anual/preparar_indice.py
py -3 app_zmvm_anual/server.py --port 8766
```

Abra `http://127.0.0.1:8766`. `app_zmvm_anual/iniciar_windows.bat` hace la preparación del índice cuando falta. El servidor escucha sólo en `127.0.0.1`. El código valida los SHA-256 fijados de base, reglas, red y decisiones. Las pruebas `app_zmvm_anual/test_app.py` necesitan adicionalmente `evaluacion_anual_o3_2023_v1/bloques/2023-MM/predicciones.csv` de los meses contrastados.

## Linux

El código Python de la app usa biblioteca estándar y rutas `pathlib`; con Python 3.9 o posterior los comandos equivalentes son `python3 app_zmvm_anual/preparar_indice.py` y `python3 app_zmvm_anual/server.py --port 8766`. No se hizo una ejecución de la app en Linux durante esta preparación. El `.bat` es sólo para Windows.

Para las evaluaciones se requiere NumPy, y para generar figuras Matplotlib. Los scripts de adquisición usan la biblioteca estándar. Ridge requiere además compilador C++17, originales CEM y sus datos binarios derivados. `ejecutar.py` de Ridge conserva una ruta local histórica a un entorno virtual de figuras; esa ruta debe resolverse en una copia de reproducción y su manifiesto de hashes debe verificarse antes de ejecutar. No se ejecutó Ridge desde este clon.

## Alcance comprobado

Desde esta copia se ejecutaron pruebas del estimador y de la selección anual. Las pruebas de geometría que usan sólo casos sintéticos pasan, pero la prueba que carga las máscaras de la muestra original requiere `protocolo/insumos/`, excluido por contener registros horarios. Las pruebas de la app, la evaluación 2023/2024 completa y la reproducción Ridge requieren datos externos excluidos. Los resultados versionados son salidas conservadas, no resultados recalculados durante la publicación.

## Datos y procedencia

La [guía de fuentes](DATOS_Y_FUENTES.md) documenta las rutas oficiales. Los planes de bloques, configuraciones fijadas, informes y decisiones se conservan en sus carpetas originales. La base 2023 de 221 MB, la 2024 de 67 MB, los originales anuales y los bloques de predicciones se mantienen fuera de Git. Para repetir las evaluaciones, obtenga los originales, preserve sus registros de procedencia y reconstrúyalos con los scripts incluidos en una copia separada. Una nueva adquisición puede entregar datos distintos: no debe presentarse como reproducción idéntica sin cotejar hashes y reglas.
