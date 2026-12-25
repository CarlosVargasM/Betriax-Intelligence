# Plan de integración de Betriax Compliance

**Objetivo:** motor propio de investigación y cumplimiento, basado en las capacidades pertinentes de OsintHunter, Sherlock y fuentes oficiales, con código en GitHub, pruebas de desarrollo en GitHub Actions y consultas de usuarios en el motor desplegado. Alcance territorial: **Chile, Perú y China**. No ampliar alcance sin autorización.

## 1. Etapas de desarrollo

| Paso | Etapa | Estado actual |
|---:|---|---|
| 1 | Motor propio de consultas | Completado |
| 2 | Infraestructura GitHub y publicación web | Completado |
| 3 | Inventario completo de módulos y fuentes originales | Parcial: 62 módulos documentados OsintHunter, 107 archivos del árbol, 30 entradas de catálogo local; 572 plataformas Sherlock inventariadas; catálogo dinámico pendiente |
| 4 | Registros societarios y tributarios | Parcial: SUNAT recupera 2 candidatos tras recorrer archivo; 1 fila excluida |
| 5 | Listas internacionales de sanciones | Parcial: cinco fuentes oficiales integradas y verificadas en modo empresa; cobertura de personas parcial |
| 6 | Personas políticamente expuestas (PEP) | Parcial: fuentes oficiales de cargos públicos y revisión local de extractos; no clasificación automática |
| 7 | Antecedentes judiciales y concursales | Parcial: extractos judiciales y concursales con fuentes CL/PE/CN; búsqueda real automatizada pendiente |
| 8 | Compras públicas | Chile validado (63 coincidencias, 360196 filas, ejecución 51221678788); Perú validado (17 evidencias, ejecución 51151755517); China pendiente por restricciones de acceso, aplazado por instrucción del usuario. No repetir CL/PE. |
| 9 | Beneficiarios finales y relaciones societarias | Parcial |
| 10 | Integración de Sherlock | Validada en alcance institucional acotado: CSV, consultas GET, contenido, registro de redirecciones y reporte consolidado CL/PE/CN; candidatos sin verificación de titularidad. Ejecuciones 51220167906, 51220975050 y 51221080032. No implica cobertura de las 572 plataformas. |
| 11 | Infraestructura digital y dominios | Parcial: DNS NS/MX y RDAP de dominio empresarial declarado; pruebas reales aprobadas en dominio de documentación |
| 12 | Noticias adversas | En corrección |
| 13 | Análisis financiero | Parcial |
| 14 | Análisis forense documental | Parcial: SHA-256, diferencias de texto y estructura PDF local |
| 15 | Análisis forense de imágenes | Parcial: integridad PNG y JPEG local, pruebas aprobadas |
| 16 | Inteligencia geográfica empresarial | Operativa inicial: 10 evidencias geográficas derivadas reales en CL, PE y CN; cobertura LEI |
| 17 | Grafo de relaciones y evidencias | Versión inicial operativa |
| 18 | Cronología de evidencias | Versión inicial operativa |
| 19 | Evaluación de riesgos y contraste de hipótesis | Parcial: contraste de hipótesis y revisión documental por categoría; no puntuación automática |
| 20 | Generación de informes consolidados | Operativa: HTML, PDF por impresión, JSON, CSV y XLSX |
| 21 | Validación integral con consultas reales | Parcial: flujo integral real ejecutado en CL, PE, CN; 22 evidencias, cobertura incompleta |

## 2. Orden de ejecución

- **Fase A — Completar fuentes de referencia:** inventariar los módulos originales de [OsintHunter](https://github.com/letox4/OsintHunter) y [Sherlock](https://github.com/sherlock-project/sherlock), identificar duplicaciones y verificar las fuentes integrables.
- **Fase B — Compliance nacional e internacional:** registros empresariales, sanciones, PEP, antecedentes judiciales, insolvencias, contratación pública y beneficiarios finales.
- **Fase C — Inteligencia OSINT:** presencia digital empresarial, dominios, documentación pública y noticias.
- **Fase D — Inteligencia analítica:** completar análisis financiero, documental, forense, geográfico, relaciones y evaluación fundamentada de riesgos.
- **Fase E — Integración y validación final:** ejecutar consultas completas, comprobar resultados, corregir errores y publicar la versión definitiva.

## 3. Pruebas finales

| País | Personas ficticias | Empresas ficticias | Total |
|---|---:|---:|---:|
| Chile | 50 | 50 | 100 |
| Perú | 50 | 50 | 100 |
| China | 50 | 50 | 100 |
| **Total** | **150** | **150** | **300** |

Validar además cada fuente real por separado mediante consultas autorizadas. La aprobación de pruebas ficticias no acredita conectividad real. Un error de fuente nunca se interpretará como ausencia de riesgo.

## 4. Reglas de ejecución

1. Desarrollo en paralelo cuando las tareas sean independientes.
2. Conservar funcionalidades validadas.
3. No repetir pruebas superadas, salvo regresiones necesarias.
4. No incorporar fuentes duplicadas.
5. No ampliar alcance territorial.
6. GitHub conserva el código; no se exige GitHub Actions ni credenciales GitHub a los usuarios para consultar.
7. No declarar operativa ninguna fuente sin verificar su funcionamiento real.
8. Actualizar el estado de las 21 etapas en este mismo archivo conforme se validen sus entregables. Mantener numeración estable y evidencia de cambios en Git.

9. Ejecutar las 21 etapas en orden secuencial y en paralelo cuando sean independientes, hasta completar el 100 % del proyecto.
10. Ante un error, diagnosticar, corregir y validar la parte afectada. Si no existe una solución viable inmediata, registrar el bloqueo, causa, evidencia y próxima acción; continuar las demás etapas independientes y retomar posteriormente.
11. Priorizar finalización efectiva por sobre informes de avance; no solicitar confirmaciones ni emitir feedback innecesario. Informar únicamente entregables verificables y bloqueos que requieran intervención.
12. No falsear cobertura ni declarar avances sin pruebas; registrar cambios y resultados en GitHub.

13. Configurar continuidad automatizada en GitHub Actions para fuentes pendientes y guardar los resultados, sin intervención manual.
14. Guardar el punto exacto de continuación al alcanzar un límite de ejecución; no declarar completa una etapa hasta probarla con fuentes reales cuando corresponda.
15. Ejecutar no solo diagnósticos, sino soluciones verificables, y mantener las tareas de desarrollo no automatizables identificadas en el plan.

## 5. Criterio de término

Una consulta única que ejecute automáticamente todas las revisiones disponibles y entregue un informe consolidado con evidencias, fuentes, fechas y limitaciones de cobertura. Las coincidencias nominales no acreditan identidad, culpabilidad ni ausencia de riesgo. No publicar información privada ni datos de personas reales en ramas públicas de GitHub.

**Siguiente paso prioritario:** cerrar el paso 3 antes de declarar completa la integración de los proyectos de referencia.

Matriz operativa: [cobertura.html](cobertura.html).

## 6. Registro de ejecución

- 21-12-2026: [inventario de referencias](INVENTARIO_REFERENCIAS.md): 61 nombres de módulos estáticos y 572 entradas Sherlock verificadas como catálogo; quedan extensiones dinámicas y capacidades fuera del registro.
- SUNAT: validación de esquema y diagnóstico seguro por etapa de procesamiento; GDELT: uso de ventana predeterminada y diagnóstico de respuesta inválida. 65 pruebas Python y regresión de interfaz aprobadas localmente. Comprobación real pendiente de GitHub Actions; no se declaran conectores operativos todavía.
- Continuar con etapas independientes sin esperar resolución de fuentes que rechazan acceso.

- Laboratorio local: se implementó revisión PNG (firma, dimensiones, CRC, IEND, SHA-256) y contraste manual de dos hipótesis con referencias de evidencia y exportación JSON. Nueve verificaciones nuevas más regresión de interfaz y financiera aprobadas. No se afirma autenticidad, manipulación, clasificación de riesgo ni cobertura de otros formatos.

- Validación real [50947017492](https://github.com/CarlosVargasM/Betriax-Intelligence/actions/runs/50947017492): SUNAT descarga y abre el ZIP, falla al verificar el esquema de filas (nuevo diagnóstico estructural sin identificadores); GDELT HTTP 429; GitHub organizaciones devuelve dos candidatos parciales y luego HTTP 403; GitLab HTTP 500. Se conservan como pendientes, no como resultados negativos. Publicación web de laboratorio [50947284862](https://github.com/CarlosVargasM/Betriax-Intelligence/actions/runs/50947284862) completada.

- 21-12-2026: SUNAT: diagnóstico anterior encontró 15.141.403 filas válidas previo a una fila con RUC no numérico. Nuevo procesamiento conserva coincidencias válidas y descarta anomalías sin adivinar identificadores, con límite de 1.000 filas anómalas y proporción máxima en archivos grandes; marca respuesta parcial ante cualquier exclusión. Prueba real pendiente.
- Inventario complementario: [INVENTARIO_COMPLEMENTARIO.md](INVENTARIO_COMPLEMENTARIO.md) documenta 62 módulos, 2 nombres adicionales de metadatos, 81 rutas API y 14 familias complementarias. Paso 3 aún parcial por manifiesto exhaustivo de plugins/catálogos combinados.
- Etapa 16: geografía empresarial por ciudad, región y país de GLEIF derivada de evidencia existente, sin nuevos accesos ni geolocalización personal. 6 pruebas nuevas aprobadas; validación real pendiente.
- Continuidad: workflow [betriax-continuidad.yml](.github/workflows/betriax-continuidad.yml) ejecuta diariamente a las 08:17 UTC los cuatro conectores pendientes seleccionados (SUNAT, SBS, GitLab y GDELT) en paralelo, conserva aprobación acotada y reintenta errores/estados parciales. El punto de continuación se escribe en `ESTADO_FUENTES.json` en main; también hay ejecución manual y por cambios. No realiza programación de nuevas funciones ni sustituye intervención de desarrollo. Se respeta el límite de GitHub Actions y la programación puede desactivarse tras 60 días sin actividad del repositorio.
- Regresión: 75 pruebas Python, 300/300 casos ficticios y pruebas de interfaz y laboratorio aprobadas localmente.

- [Primer monitor automático 50948910356](https://github.com/CarlosVargasM/Betriax-Intelligence/actions/runs/50948910356) finalizado y checkpoint persistido: [ESTADO_FUENTES.json](ESTADO_FUENTES.json). SUNAT recorrió 18.598.490 filas válidas y excluyó una irregular; recuperó dos coincidencias sin confirmar identidad. SBS sigue inaccesible; GitLab HTTP 500, GDELT HTTP 429. El reintento automático diario continúa para fuentes bloqueadas; para SUNAT, si el archivo se recorrió y solo quedan anomalías del proveedor, cadencia semanal para evitar repetir descargas voluminosas. Revalidación manual posible.
- [50948910394](https://github.com/CarlosVargasM/Betriax-Intelligence/actions/runs/50948910394): geografía derivada de datos reales: Chile 6, Perú 2, China 0 con nombre en inglés. Se añadió el respaldo por nombres alternativos y transliterados de GLEIF cuando la razón social nativa no devuelve coincidencias, comparando exactitud normalizada y sin atribuir identidad. Nueva prueba real pendiente.
- Etapa 11: dominio empresarial público opcional en consulta integrada GitHub Actions. Conector DNS NS/MX limitado, no escaneo de IP, no enumeración de personas, no atribución automática de propiedad. 8 pruebas específicas; conexión real pendiente. Se conserva el punto de continuación en el monitor y en este plan.

- Validación real [50949423275](https://github.com/CarlosVargasM/Betriax-Intelligence/actions/runs/50949423275): DNS respondió correctamente para example.org (2 NS y 1 MX). No acredita titularidad empresarial. Primera alternativa de GLEIF para China causó HTTPError; se sustituyó por el filtro oficial `fulltext` y verificación exacta del nombre legal, alternativo o transliterado informado en el registro. Próxima prueba real en ejecución.
- Etapas 6 y 7: fuentes oficiales documentadas (InfoProbidad, CGR Perú, Consejo de Estado China; Superir, Indecopi IFCO, tribunales China). Importación local de extractos autorizados con referencias, separación de homónimos y revisión manual de cargos públicos, e insolvencia empresarial. No se automatiza clasificación PEP, no se publican resultados personales, no se eluden controles de acceso. Falta automatizar fuentes que admitan consulta y validar con casos reales autorizados.
- Regresión final local de este incremento: 91 pruebas Python, 300/300 casos ficticios, pruebas de interfaz y laboratorio aprobadas.

- [Validación 50949873410](https://github.com/CarlosVargasM/Betriax-Intelligence/actions/runs/50949873410): segunda corrección de GLEIF confirmada. China: 1 candidato de nombre alternativo y 2 evidencias geográficas derivadas. Geografía inicial validada en los tres países (10 evidencias totales de las consultas verificadas), cobertura LEI limitada.
- Etapa 20: CSV consolidado de evidencias y cobertura con neutralización de fórmulas de hoja de cálculo, generado localmente, además de HTML/PDF/JSON previos. 12 escenarios de interfaz aprobados. XLSX y otros formatos de referencia pendientes si son pertinentes.
- Etapa 21: [validación integral automatizada](.github/workflows/betriax-validacion-integral.yml) ejecuta el motor completo con una empresa pública de cada país (CL, PE, CN), en paralelo, guardando únicamente resumen de cobertura y cantidades; no publica registros originales. La primera ejecución ha de verificar las fuentes y distinguir las no conectadas, parciales o fallidas. No se considera completada la etapa 21.

- [Validación integral real 50950158656](https://github.com/CarlosVargasM/Betriax-Intelligence/actions/runs/50950158656): 3 de 3 ejecuciones completadas. Evidencias recuperadas CL 13, PE 6, CN 3 (22 total). GitLab y GitHub respondieron en las tres consultas con alcance acotado. SUNAT conservó 2 coincidencias pese a una fila excluida; SBS y GDELT continuaron con errores. Las coincidencias no confirman identidad ni ausencia de riesgo. Etapa 21 queda parcial debido a fuentes no conectadas o incompletas.
- Etapa 5: Canadá GAC integrado solamente en modo empresas. Validación real del XML: 5.830 filas, 1.542 designaciones de organizaciones, 3.557 personas y 731 buques excluidos; consulta ficticia sin coincidencias. Cuatro fuentes previamente validadas permanecen. [Catálogo oficial Canadá](https://open.canada.ca/data/en/dataset/ab076f2e-94b1-4039-bb3d-58002deb826d); nueva prueba GitHub pendiente.
- Etapa 8: archivo anual OECE/SEACE redistribuido por [Open Contracting Partnership](https://data.open-contracting.org/en/publication/135), CC BY 4.0, selección opcional de año en consulta de empresa Perú; coincidencia exacta y RUC jurídico, referencias de adjudicación/contrato. No acredita pago ni cubre contrataciones excluidas; validación real en GitHub pendiente.
- Etapas 14–15: comprobaciones estructurales PDF y JPEG sin OCR ni EXIF, procesamiento local y SHA-256, con once pruebas estructurales y siete comprobaciones de integración, incluyendo archivos generados válidos. No certifica autenticidad ni alteración deliberada.
- Etapas 17–19: índice de procedencia con huella SHA-256 de evidencias, cronología por recuperación y revisión documental por categoría, separando fuentes incompletas de candidatos. No genera clasificación automática de riesgo ni certifica ausencia.
- Etapa 3: workflow [inventario estático](.github/workflows/betriax-inventario.yml) recupera árbol completo del commit fijado de OsintHunter y persiste metadatos, sin ejecutar código upstream. Primera ejecución pendiente.
- Regresión local: 112 pruebas Python aprobadas y 13 pruebas Node (incluye 11 estructurales, suites de interfaz y laboratorio). Casos ficticios 300/300.

- Validación GitHub del commit [fbafabf](https://github.com/CarlosVargasM/Betriax-Intelligence/commit/fbafabf568184486e536d57b40c7e7dd9a5d68e0): siete workflows finalizados con éxito, incluida [publicación](https://github.com/CarlosVargasM/Betriax-Intelligence/actions/runs/50951573369) e [inventario](https://github.com/CarlosVargasM/Betriax-Intelligence/actions/runs/50951573345). Canadá integrado y validado. Árbol fijado: 107 archivos, un YAML de ejemplo y catálogo local de 30 claves (blob 0e750a25c094deacc797fb53d22dcec050743ca0). Catálogo combinado dinámico pendiente.
- Etapa 8: corregida redirección HTTP 302 del archivo OECE/OCP mediante lista estricta de URL del CDN observado, año y ruta. Consulta local real 2003: 8 registros, 20.789 bytes descomprimidos, archivo recorrido, sin coincidencias de entidad ficticia. No implica cobertura de otros años ni contrataciones excluidas.
- Etapa 11: metadatos RDAP mediante bootstrap oficial IANA con dominio declarado, sin datos de registrante/contacto ni prueba de titularidad. Prueba real example.org: un registro. Integrado en el motor y prueba de GitHub.
- Pruebas de regresión locales tras las correcciones: 116 Python y 13 Node aprobadas (300 casos sintéticos coincidentes); segunda validación GitHub pendiente al registrar este punto. Siguiente punto: verificar ejecución nueva y mantener reintentos programados de fuentes pendientes; continuar cobertura de registros nacionales, contratación, judicial y documentos.

- Segunda validación GitHub: los seis workflows del commit [baa11d1](https://github.com/CarlosVargasM/Betriax-Intelligence/commit/baa11d10776c69de350f88951f58fc0d97f78fbb) finalizaron con éxito, incluida [validación real](https://github.com/CarlosVargasM/Betriax-Intelligence/actions/runs/50952240771) y [publicación](https://github.com/CarlosVargasM/Betriax-Intelligence/actions/runs/50952240856). El éxito de un workflow no implica que todas las fuentes respondieran.
- Etapa 20: exportación local Excel XLSX, tres hojas (Resumen, Evidencias, Cobertura), referencias no atribuidas incluidas, valores como texto sin fórmulas ni enlaces externos. ZIP verificado y workbook abierto con openpyxl; Unicode y contenido con apariencia de fórmula correctamente tratados; 13 pruebas Node aprobadas. Límite de celda Excel explicitado y JSON original sin truncar. Publicación posterior a este registro.

- 22-12-2026: incorporación autorizada de [OpenSanctions](https://github.com/opensanctions/opensanctions) como fuente candidata en etapas 5 y 6, sin crear etapas nuevas. Pendiente verificar licencia de datos y condiciones de API por separado del código, identificar cobertura adicional frente a las cinco fuentes existentes, evitar duplicados, implementar conector solo bajo condiciones autorizadas y validar con casos sintéticos y fuentes reales permitidas. No clasificar automáticamente personas ni atribuir identidad por coincidencia nominal. No se declara integración operativa hasta completar pruebas.


### Ampliación SII autorizada: totalidad de campos públicos de las fuentes identificadas
- Nóminas oficiales: https://www.sii.cl/sobre_el_sii/nominapersonasjuridicas.html (ocho archivos: actividades, direcciones históricas, razón social, cinco bloques anuales 2005–2025).
- Composición societaria: https://www.sii.cl/sobre_el_sii/composicion_sociedades.html (conservar agrupación y supresión oficial).
- Estadísticas empresariales: https://www.sii.cl/sobre_el_sii/estadisticas_de_empresas.html (formato abierto y todas las dimensiones y medidas publicadas, 2005–2025).
- Portal complementario: https://www.sii.cl/destacados/ogp/descargainfo_estadisticas.html (inventariar tablas empresariales adicionales y evitar duplicación).
- Conservar todos los campos originales, diccionarios, períodos, procedencia y versiones. Relacionar registros empresariales por RUT; estadísticas agregadas por dimensiones y año, nunca por RUT individual. No reconstruir valores suprimidos. No publicar archivos masivos en repositorio público.
- Etapas existentes 4, 9, 13, 16, 17, 18, 19 y 20. Pendiente inventario de archivos, descarga, esquema, integración y pruebas específicas; conservar descarga de razón social ya validada.


### SUNAT: integración completa autorizada
Conservar todos los campos públicos, históricos, catálogos y metadatos de las fuentes empresariales y tributarias, sin repetir la prueba RUC aprobada. Inventariar y validar descargas de padrón y locales anexos, históricos, SEE, agentes de retención/percepción, operadores OEA, establecimientos autorizados, estadísticas tributarias y laborales, importaciones/exportaciones, bases de regímenes definitivos, partidas, países, valores FOB/CIF, cantidades, transporte y demás campos aduaneros publicados. Fuentes: https://www.sunat.gob.pe/descargaPRR/mrc137_padron_reducido.html ; https://www.sunat.gob.pe/operatividadaduanera/ ; https://www.sunat.gob.pe/estadisticasestudios/registro-baseTributaria.html ; https://www.sunat.gob.pe/estadisticasestudios/importaciones.html ; https://www.sunat.gob.pe/cuentassunat/informacionContribuyente/informaDisponible.html ; https://www.sunat.gob.pe/padronesnotificaciones/datataxfree/padronVigentes.html . Relacionar empresas por RUC, agregados por período y dimensiones; mantener documentos SOL exclusivamente mediante entrega autorizada, sin publicar datos confidenciales. Etapas 4, 9, 13, 16–20. Estado: inventario y conectores adicionales pendientes.

### Regla transversal de actualización de fuentes y modelos
Toda fuente activa y modelo dependiente de datos externos debe comprobar novedades como máximo cada 30 días naturales; mantener frecuencias diarias o semanales cuando correspondan. Descargar e incorporar versiones nuevas únicamente, conservar históricos, validar esquema e integridad y registrar última comprobación, última actualización oficial, última ingestión exitosa, versión, próxima revisión y errores. Si el proveedor no publica novedades, registrar comprobación sin cambios; si falla, reintentar y marcar fuente vencida al superar 30 días sin comprobación exitosa. No presentar datos antiguos como nuevos. Aplicar a SII, SUNAT y restantes fuentes activas, respetando aplazamientos explícitos. Implementación y validación de programaciones pendientes.

### Revisión semanal condicionada (instrucción del usuario)
Revisar todas las fuentes activas al menos semanalmente, incluidas las de publicación mensual o anual; conservar revisiones más frecuentes ya aprobadas. Comparar versión, fecha oficial, ETag/Last-Modified fiables o manifiesto; descargar únicamente novedades detectadas, validar hash/esquema, incorporar de forma idempotente y conservar versión anterior hasta confirmar éxito. Si no hay cambios, registrar y volver a comprobar la semana siguiente indefinidamente. Si no existen metadatos fiables, usar comprobación de contenido cuando sea necesaria y explicitar el costo. Reintentar fallos, alertar si pasan 30 días sin comprobación exitosa; distinguir antigüedad de publicación de antigüedad de revisión. Persistir estado entre ejecuciones. No reactivar fuentes aplazadas. Pendiente implementar y probar programación, persistencia y descarga condicional.


La procedencia de información financiera no determina su confidencialidad. Los registros no confidenciales se incorporan al informe sin exigir salida privada; solo los registros expresamente confidenciales requieren protección específica.
