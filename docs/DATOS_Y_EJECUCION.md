# Paquete de ejecución, activos y atribución

## Descargar y ejecutar

La aplicación lista para uso está en el [release AirGeoMX v8](https://github.com/IsaacPerezPerez/AirGeoMX/releases/tag/v8). Descargue `AirGeoMX_v8_ejecucion_ligera.zip`, extraiga y siga `README_EJECUCION.md` dentro del archivo. No se requiere el ZIP académico completo ni copiar archivos de otra computadora.

El release adjunta `AirGeoMX_v8_ejecucion_ligera.zip.sha256`; el manifiesto incluido contiene el tamaño y SHA-256 de cada archivo. Python 3.11.9 e Internet se necesitan para instalar las dependencias fijadas en `app_zmvm_anual/requirements.txt`. Los datos y modelos se cargan desde la extracción local.

## Activos requeridos por la aplicación

- **Explorador y análisis:** aplicación web, base SQLite de O₃, serie RAMA 2023 preparada con las seis variables, catálogo/ubicación de estaciones y geometría de las 84 demarcaciones.
- **Evaluación:** modelos congelados de partículas, política híbrida, indicadores de validación y evaluación externa, configuración de niveles históricos y cuatro gráficas de resultados.
- **Cobertura y metodología:** métricas y disponibilidad O₃, tabla de soporte geográfico por punto y mes, tabla de estaciones y datos RAMA/SINAICA auxiliares que se muestran como antecedentes.

El paquete omite las predicciones históricas extensas, paneles completos de entrenamiento/validación, ZIP de bases originales, respaldos, wheelhouse y entornos virtuales. Estos materiales no son necesarios para abrir las secciones o consultar sus resultados guardados. El release conserva los datos preparados y las salidas científicas que consume la interfaz; no reentrena ni recalcula modelos al iniciar.

## Fuentes y licencias

- RAMA 2023: [Portal de Datos Abiertos CDMX](https://www.datos.cdmx.gob.mx/es/dataset/red-automatica-de-monitoreo-atmosferico), licencia CC BY 4.0-ESP; registros publicados por SEDEMA/SIMAT.
- Muestras auxiliares SINAICA: [INECC](https://sinaica.inecc.gob.mx/data.php?tipo=V) y conjunto oficial de concentraciones validadas [datos.gob.mx](https://www.datos.gob.mx/dataset/concentraciones_validadas_calidad_aire_entidad_federativa), Creative Commons Attribution 4.0.
- Cartografía: [Términos de Libre Uso del INEGI](https://www.inegi.org.mx/contenidos/inegi/doc/terminos_info.pdf), con crédito y fuente de extracción.

El archivo `ATRIBUCIONES_Y_LICENCIAS.md` del release detalla la atribución aplicable. Las fuentes oficiales pueden actualizarse; los hashes del paquete fijan exactamente los activos incluidos en v8.

## Reproducción científica

El release es para ejecutar y consultar. Para reproducir los experimentos completos se requieren los datos y predicciones históricos excluidos del paquete ligero. Las rutas, scripts, configuraciones y resultados científicos conservados en el repositorio documentan esa reproducción por separado.
