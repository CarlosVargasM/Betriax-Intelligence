# Plan de integración de Betriax Compliance

**Objetivo:** motor propio de investigación y cumplimiento, basado en las capacidades pertinentes de OsintHunter, Sherlock y fuentes oficiales, ejecutado íntegramente en GitHub. Alcance territorial: **Chile, Perú y China**. No ampliar alcance sin autorización.

## 1. Etapas de desarrollo

| Paso | Etapa | Estado actual |
|---:|---|---|
| 1 | Motor propio de consultas | Completado |
| 2 | Infraestructura GitHub y publicación web | Completado |
| 3 | Inventario completo de módulos y fuentes originales | Parcial: 62 módulos documentados OsintHunter (61 estáticos + 1 YAML); 572 plataformas Sherlock inventariadas |
| 4 | Registros societarios y tributarios | Parcial: SUNAT recupera 2 candidatos tras recorrer archivo; 1 fila excluida |
| 5 | Listas internacionales de sanciones | Parcial |
| 6 | Personas políticamente expuestas (PEP) | Parcial: fuentes oficiales de cargos públicos y revisión local de extractos; no clasificación automática |
| 7 | Antecedentes judiciales y concursales | Parcial: extractos judiciales y concursales con fuentes CL/PE/CN; búsqueda real automatizada pendiente |
| 8 | Contrataciones públicas | Parcial |
| 9 | Beneficiarios finales y relaciones societarias | Parcial |
| 10 | Integración de Sherlock | Parcial |
| 11 | Infraestructura digital y dominios | Parcial: DNS NS/MX de dominio empresarial declarado; prueba real aprobada en dominio de documentación |
| 12 | Noticias adversas | En corrección |
| 13 | Análisis financiero | Parcial |
| 14 | Análisis forense documental | Parcial |
| 15 | Análisis forense de imágenes | Parcial: integridad PNG local, pruebas aprobadas |
| 16 | Inteligencia geográfica empresarial | Operativa inicial: 10 evidencias geográficas derivadas reales en CL, PE y CN; cobertura LEI |
| 17 | Grafo de relaciones y evidencias | Versión inicial operativa |
| 18 | Cronología de evidencias | Versión inicial operativa |
| 19 | Evaluación de riesgos y contraste de hipótesis | Parcial: matriz manual local y exportación; riesgo integral pendiente |
| 20 | Generación de informes consolidados | Operativa: HTML, PDF por impresión, JSON y CSV |
| 21 | Validación integral con consultas reales | Parcial: pruebas reales por fuente y flujo integral automatizado en ejecución |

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
6. No utilizar servidores privados.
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
