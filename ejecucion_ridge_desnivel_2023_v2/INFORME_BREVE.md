# AirGeoMX — Ridge por desnivel, ejecución LOSO v2

**03-11-2026. Evaluación espacial de desarrollo de 2023.** Se ejecutó el único candidato fijado: residual de IDW p=2 corregido por `Δz` de INEGI CEM 3.0. No se incorporó temperatura, cambió k/p o ajustaron reglas según errores. NN, IDW y Ridge usan los mismos cinco donantes reconstruidos y los mismos casos de cada pliegue externo. El [manifiesto previo](MANIFIESTO_PRE_ERRORES.json) fijó **57 hashes** de código, configuración e insumos antes del ajuste y de calcular errores.

## Comprobaciones previas

Los **32** objetivos externos podían seleccionar `λ`: cada uno tenía **21–23** estaciones internas con validación interior y entrenamiento suficiente. De las **992** parejas externa/interna, **701** tenían casos de validación interior y al menos dos estaciones de entrenamiento; las 291 restantes conservaron `n=0`, sin asignarles error. Hay **23** objetivos externos con casos interiores y nueve sin ellos. [Detalle por objetivo](particiones_preajuste_32.csv).

El servicio [CEM 3.0 del INEGI](https://gaia.inegi.org.mx/geoserver/wcs?service=WCS&version=1.0.0&request=DescribeCoverage&coverage=cem30_workespace%3Acem3_r15) anuncia la capa `CEM30_R15m_WGS84` consultable en EPSG:4326; los 32 recortes conservados también declaran EPSG:4326 y dieron valores válidos en las celdas documentadas. Por ello no se detectó incompatibilidad **técnica de consulta**. El datum y la vigencia histórica de las coordenadas de ficha no constan, y el producto CEM 3.0 original declara ITRF92 época 1988.0: la equivalencia posicional exacta sigue sin certificar. La sensibilidad entre los cuatro píxeles vecinos alcanza 2 m en esta colección. Se usó **AJM = 2 597 m CEM**, sin sustituirlo por los 2 619 msnm de la ficha; la diferencia de 22 m permanece sin causa atribuida. [Comprobación previa](preajuste.json).

Las pruebas pequeñas contrastaron el código ejecutado con la geometría y los pesos originales: exclusiones anidadas, ausencia de autodonación, pesos IDW, `Δz`, escalado ponderado, selección de `λ`, faltantes y truncamiento negativo. En **ACO, 01-01-2023 hora 00**, retirar LLA cambió los cinco donantes de `LLA;SAG;MON;VIF;TIZ` a `SAG;MON;VIF;TIZ;LPR`. [Testigos](pruebas_donantes.csv) y [registro](pruebas_kernel.txt). Durante la ejecución se comprobaron **89 549 014** exclusiones de donantes. La cobertura geométrica reprodujo 89 711 casos interiores con referencia y 122 013 exteriores experimentales con referencia.

## Interior principal

**n = 89 711**, en **23/32 estaciones**. Cada `λ` se escogió solo por validación interna de estaciones y resultó **1** en los 32 pliegues externos. El entrenamiento final de cada pliegue usó 21–23 estaciones y 72 821–92 790 filas interiores. La transformación y el ajuste se recalcularon en cada máscara externa. Hubo **4** predicciones Ridge negativas antes del truncamiento (CAM 1, PED 3), conservadas como 0 en la comparación.

| Agregación | Modelo | MAE ppm | RMSE ppm | Sesgo ppm |
|---|---|---:|---:|---:|
| Igual por estación evaluable | NN | 0.006622027 | 0.009186927 | −0.001016627 |
| Igual por estación evaluable | IDW p=2 | 0.005315837 | 0.007227091 | −0.001085879 |
| Igual por estación evaluable | Ridge `Δz` | **0.005265442** | 0.007117169 | +0.000041424 |
| Por observaciones | NN | 0.006460233 | 0.009359211 | −0.000553979 |
| Por observaciones | IDW p=2 | 0.005246883 | 0.007587911 | −0.000409216 |
| Por observaciones | Ridge `Δz` | **0.005245623** | 0.007419571 | +0.000555772 |

La diferencia pareada Ridge − IDW en MAE es **−0.000050395 ppm** con igual peso por estación y **−0.000001259 ppm** por observaciones. Se cumple el criterio numérico preliminar de MAE macro menor. **Once de 23 estaciones empeoraron**: CAM, CCA, IZT, LPR, LLA, MER, PED, MGH, TAH, TLI y XAL. En centro, Ridge subió el MAE agrupado de **0.004606399** a **0.004779221 ppm**. Los casos interiores de norte son solo **90 en VIF**; ACO, ATI, CHO, UTTT, ATO, TPJ, TIZ, INN y AJU conservan `n=0` y métricas vacías. Una mejora media tan pequeña no acredita cobertura de toda la ZMVM ni mejora uniforme.

Las [predicciones interiores](/C:/Users/Isaac/Desktop/AirGeoMX/ejecucion_ridge_desnivel_2023_v2/predicciones_interiores.csv) incluyen UID/etiqueta, cinco donantes, O₃ y Z de cada donante, distancias, pesos, `Δz`, escalado, coeficientes, tres predicciones y truncamiento. La clave UID–fecha–hora enlaza de forma única con la base O₃ conservada. Las tablas de [estación](/C:/Users/Isaac/Desktop/AirGeoMX/ejecucion_ridge_desnivel_2023_v2/metricas_interior_estacion.csv), [mes](/C:/Users/Isaac/Desktop/AirGeoMX/ejecucion_ridge_desnivel_2023_v2/metricas_interior_mes.csv), [zona](/C:/Users/Isaac/Desktop/AirGeoMX/ejecucion_ridge_desnivel_2023_v2/metricas_interior_zona.csv) y [estación × mes](/C:/Users/Isaac/Desktop/AirGeoMX/ejecucion_ridge_desnivel_2023_v2/metricas_interior_estacion_mes.csv) conservan todos los grupos, incluso nulos.

## Exterior experimental separado

Se aplicó **el mismo modelo ajustado y seleccionado solo con interiores**, tal como fija v2. **n = 122 013**, en 32 estaciones; no hubo truncamientos. Su comportamiento fue peor que IDW:

| Agregación | Modelo | MAE ppm | RMSE ppm | Sesgo ppm |
|---|---|---:|---:|---:|
| Igual por estación | NN | 0.007130607 | 0.009878331 | −0.000498021 |
| Igual por estación | IDW p=2 | **0.005996817** | 0.008288018 | −0.000724930 |
| Igual por estación | Ridge `Δz` | 0.006141990 | 0.008405519 | +0.000861316 |
| Por observaciones | NN | 0.007609156 | 0.011093141 | +0.000460000 |
| Por observaciones | IDW p=2 | **0.006433609** | 0.009287609 | −0.000404544 |
| Por observaciones | Ridge `Δz` | 0.006613617 | 0.009633254 | +0.001419696 |

La diferencia Ridge − IDW de MAE es **+0.000145174 ppm** macro y **+0.000180009 ppm** agrupada. Las [predicciones exteriores](predicciones_exteriores_experimentales.csv), [métricas](metricas_exterior_estacion.csv) y [figura](figuras/03_exterior_experimental_mae_zona.png) permanecen separadas. No habilitan extrapolación ni modifican `app_zmvm_anual`.

## Verificación y límites

El posprocesamiento recalculó `Σw=1`, IDW, NN, `Δz`, escalado, Ridge bruto y truncado en todas las filas. NN e IDW interiores reprodujeron las métricas por estación de la evaluación anual conservada; el soporte coincidió con los conteos v2. La [reproducción desde carpeta limpia](verificacion_reproduccion_limpia.json) obtuvo **27 artefactos idénticos por SHA-256**, incluidas ambas tablas de predicciones, métricas y figuras.

El año **2023 ya fue inspeccionado** y solo sirve aquí como evaluación espacial de desarrollo. La equivalencia física de etiquetas horarias entre redes/fuentes de O₃, el datum y la ubicación histórica de estaciones siguen pendientes. El resultado no establece causalidad del desnivel ni valida puntos periféricos sin casos interiores. No se descargaron variables nuevas ni se cambió la aplicación.
