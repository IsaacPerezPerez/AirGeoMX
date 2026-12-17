# Datos, modelos y reproducción de v8

## Paquete funcional separado

Solicite a los autores el archivo **AirGeoMX_Entrega_Final_v8.zip** de la entrega académica. No se publica un enlace de descarga que no exista. Compruebe su SHA-256:

`399820ddcd9de0e4566f34f68facac67fc6f8de3f43dd864b0431b39e53c8284`

Desde la raíz del clon ejecute `python tools/incorporar_paquete_v8.py RUTA_AL_ZIP`. Este comando usa la biblioteca estándar: verifica el ZIP y cada activo omitido antes de extraerlo, conserva las rutas relativas y rechaza archivos locales distintos. No descarga información, instala dependencias ni reentrena modelos. Los archivos científicos y la interfaz publicados se conservan intactos.

Los activos incluyen la tabla RAMA preparada, el índice SQLite de O₃, modelos congelados `.joblib`, predicciones históricas voluminosas, geometría, muestras auxiliares y tablas requeridas. Se enumeran con tamaño y hash en `PROCEDENCIA_V8.json`. Se excluyen de Git mediante `.gitignore`. El wheelhouse y los respaldos no se importan; para instalación offline use la extracción completa del ZIP y su lanzador.

Los modelos se cargan únicamente desde la entrega conocida y validada. Las configuraciones, políticas y métricas ligeras se incluyen en GitHub. No debe intentarse sustituir un modelo ni regenerar resultados para iniciar el programa.

## Fuentes oficiales

- SEDEMA / SIMAT: [RAMA](https://aire.cdmx.gob.mx/rama.php), [23RAMA.zip](https://aire.cdmx.gob.mx/descargas/Opendata/Bases_publicas/RAMA/23RAMA.zip), [especificación RAMA](https://aire.cdmx.gob.mx/descargas/datos/excel/RAMAxls.pdf).
- Portal de Datos Abiertos CDMX: [ficha RAMA y licencia CC BY 4.0-ESP](https://www.datos.cdmx.gob.mx/es/dataset/red-automatica-de-monitoreo-atmosferico). Atribución: Secretaría del Medio Ambiente de la Ciudad de México, SIMAT, Red Automática de Monitoreo Atmosférico, registros horarios de 2023. La tabla preparada de esta entrega tiene SHA-256 `42d9ee3048ea70c327421cffe67e000ab8663ca87bffba709876d87f235e6779`. Las fuentes pueden cambiar retroactivamente; una descarga actual no garantiza el mismo hash.
- SINAICA / INECC y cartografía atribuida a INEGI: antecedentes auxiliares documentados en el informe y en las configuraciones. Sus archivos originales no se publican aquí; no se presupone autorización universal de redistribución.

La adquisición desde fuentes oficiales es una alternativa para investigar y preparar datos, pero no sustituye el paquete congelado al reproducir exactamente v8. Este repositorio no promete reconstruir toda la cadena histórica con una única descarga: los scripts científicos conservados requieren los insumos de sus fases. La entrega completa y los manifiestos documentan las entradas disponibles; cualquier insumo histórico adicional debe solicitarse a los autores. Para ejecutar la aplicación v8 se utiliza el paquete aprobado, sin nueva experimentación.

## Ejecución y pruebas conservadas

Instale las versiones de `app_zmvm_anual/requirements.txt` en Python 3.11.9 y ejecute `server.py --port 8766` desde esa carpeta. El servidor lee los datos y valida los hashes de los modelos. Las cuatro secciones son Explorador de calidad del aire, Análisis de contaminantes, Evaluación de modelos, y Cobertura y metodología.

La aprobación previa de v8 incluyó 31 pruebas, instalación limpia sin red y comparación de mapa/API. El cierre de GitHub se limita a hashes, contenido y coherencia documental; no repite esa suite. Las pruebas de auditoría que recomputan métricas requieren las predicciones históricas incluidas en los activos locales. No se afirma una revisión visual nueva durante la publicación.
