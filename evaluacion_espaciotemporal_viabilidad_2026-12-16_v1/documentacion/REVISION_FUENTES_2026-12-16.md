# Revisión de fuentes periféricas y meteorología — 16/12/2026

## RAMA y REDMET, Ciudad de México

- La página oficial RAMA informa que hay datos horarios desde enero de 1986 y permite elegir año para descargar una base anual: https://aire.cdmx.gob.mx/rama.php
- La página oficial REDMET ofrece la misma estructura temporal anual desde enero de 1986: https://aire.cdmx.gob.mx/redmet.php
- El portal de datos abiertos de CDMX describe las variables REDMET: temperatura, humedad relativa, dirección y velocidad del viento; señala que hay datos completos desagregados por fecha, hora y estación: https://www.datos.cdmx.gob.mx/es/dataset/redmet
- La página oficial de descargas indica que las bases se organizan por año y subsistema, se actualizan cada mes y se publican comprimidas: https://www.aire.cdmx.gob.mx/datos.php
- La consulta oficial de concentraciones indica que sus registros están en UTC y que los datos del mes actual están en validación: https://www.aire.cdmx.gob.mx/estadisticas-consultas/concentraciones/

La documentación institucional demuestra que existen rutas oficiales adecuadas para ampliar la serie, pero no acredita que un archivo concreto de 2024 haya sido descargado y validado en esta ejecución. Los dos HEAD a los archivos anuales 24RAMA.zip y 24REDMET.zip fueron bloqueados localmente por la política de sockets de este entorno. No se fabricó un hash ni se consideraron fuentes descargadas.

## SINAICA y estados vecinos

SINAICA documenta descarga histórica validada de los seis contaminantes criterio y recibe datos de sistemas estatales y municipales: https://sinaica.inecc.gob.mx/scica/ y https://sinaica.inecc.gob.mx/data.php?tipo=V

- **Hidalgo (noreste):** el catálogo oficial lista redes en Atitalaquia, Atotonilco, Tepeji, Tizayuca, Tula, Pachuca y otros municipios: https://sinaica.inecc.gob.mx/smca.php?sid=40. El archivo local INECC hidalgo_8.csv cubre 2022; el manifiesto de la preparación anterior registra 9 estaciones y 4 dentro de la geometría de 84 demarcaciones. El formato local usa etiquetas horarias 0–23; RAMA conserva HORA 1–24. No se mezclaron las redes ni se supuso que coinciden los intervalos físicos.
- **Estado de México:** SINAICA muestra el SMCA de México y la red Toluca, con estaciones en Almoloya de Juárez, Calimaya, Metepec, Toluca Centro y otras: https://sinaica.inecc.gob.mx/smca.php?sid=43. Es una fuente relevante para un estudio mayor del Estado, pero no extiende directamente la cobertura de la ZMVM definida por esta geometría. La red RAMA ya incluye sitios periféricos metropolitanos, incluidos ACO, ATI, CHO, CUT, LLA, MON, SAG, TLI y VIF.
- **Morelos:** SINAICA lista el sistema estatal y estaciones de Cuautla, Cuernavaca, Ocuituco y Zacatepec: https://sinaica.inecc.gob.mx/smca.php?sid=45. No se encontró una serie horaria local compatible y verificada. Cuautla, Cuernavaca y Zacatepec no deben usarse como donantes de la superficie ZMVM sin definir otro dominio y validar la escala espacial. La ubicación de esas redes podría apoyar un estudio regional distinto.

El catálogo SINAICA registra tanto contaminantes como meteorología en estaciones, pero las series históricas varían por SMCA, estación, parámetro y año. Cada descarga adicional requiere identidad de estación, contaminante, unidad, reloj, ubicación, estado de validación y hash propios.

## Orden de adquisición recomendado

1. 24RAMA.zip y 24REDMET.zip oficiales, conservados como originales; cotejar unidades, etiquetas temporales, cobertura y CRC antes de transformar. RAMA 2024 permitiría una evaluación externa PM si contiene esos parámetros y pasa la validación de fuente.
2. Series SINAICA validadas 2024 de las estaciones RAMA/periféricas relevantes, como alternativa o cotejo por UID; no concatenar sin verificar unidad y reloj.
3. Hidalgo 2024 para estaciones cercanas al noreste y 2024 de Morelos/Edomex sólo si el dominio de estudio se amplía explícitamente. Usar predictores meteorológicos REDMET después de confirmar cobertura temporal simultánea en las estaciones de desarrollo y prueba.

## Intentos y resultados de acceso local

El 16/12/2026, PowerShell intentó HEAD a:
- https://aire.cdmx.gob.mx/descargas/Opendata/Bases_publicas/RAMA/24RAMA.zip
- https://aire.cdmx.gob.mx/descargas/Opendata/Bases_publicas/REDMET/24REDMET.zip

Ambas solicitudes devolvieron “Intento de acceso a un socket no permitido”. La página de datos oficial sí pudo consultarse por búsqueda web; el archivo binario no fue recuperado desde el entorno local. El conjunto O₃ 2024 existente en AirGeoMX (27 series recuperadas, cinco identidades sin serie en las rutas consultadas) no contiene los objetivos PM y no sustituye una evaluación externa PM.