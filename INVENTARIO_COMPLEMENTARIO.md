# Inventario complementario — OsintHunter v2.0

**Fecha:** 21-12-2026. **Referencia inmutable:** [commit 9b66033d14da803be0d3260ad1b60e9e22b73679](https://github.com/letox4/OsintHunter/commit/9b66033d14da803be0d3260ad1b60e9e22b73679). Complementa [INVENTARIO_REFERENCIAS.md](INVENTARIO_REFERENCIAS.md); no modifica las 21 etapas ni incorpora servidores privados. La revisión es estática: no se ejecutó OsintHunter ni se consultó a ninguna persona.

## 1. Conciliación del registro

| Clase | Cantidad comprobada | Evidencia |
|---|---:|---|
| Nombres estáticos distintos en 15 módulos Python | 61 | Las 15 familias funcionales de `app/modules/`, importadas por `__init__.py`, se releyeron a la revisión fijada. |
| Plugin declarativo distribuido identificado | 1 | `npm_package_author` en `plugins/example_plugin.yaml`. |
| Capacidades adicionales expuestas en metadatos | 2 | `photo_match` y `ai_verify` en `/api/meta`; no son entradas del registro de módulos. |
| Total de nombres de módulo identificados | 62 | 61 estáticos + 1 dinámico; límite inferior comprobado documentalmente. |
| Total de identificadores además de los módulos | 64 | 62 + 2 entradas extra de metadatos; no significa que todos funcionen o se integren en Betriax. |

El [cargador declarativo](https://github.com/letox4/OsintHunter/blob/9b66033d14da803be0d3260ad1b60e9e22b73679/app/modules/yaml_plugins.py), blob `a5e77958693cb16a3ddd6a523a833ec6510c03fe`, registra especificaciones YAML/YML/JSON que tengan nombre, URL y tipos de entrada. Por tanto, un catálogo instalado puede variar. [El ejemplo incluido](https://github.com/letox4/OsintHunter/blob/9b66033d14da803be0d3260ad1b60e9e22b73679/plugins/example_plugin.yaml), blob `337034f7438e14252b8a9c2181780ae97cd0bcdf`, declara `npm_package_author` para consultar el índice público de NPM. [La prueba upstream](https://github.com/letox4/OsintHunter/blob/9b66033d14da803be0d3260ad1b60e9e22b73679/tests/test_wave1.py) comprueba su registro. **Decisión Betriax:** fuente inventariada, no integrada; no se admitirán plugins arbitrarios ni se buscarán cuentas personales.

El conector oficial entregó archivos, diferencias del commit y búsquedas de código. En el commit, el único archivo cambiado dentro de `plugins/` es `example_plugin.yaml`; las búsquedas de código sobre las claves declarativas no revelaron otros candidatos. El listado completo de ese directorio no estuvo disponible por conector ni a través de la consulta de URL pública. Por ello **no se puede afirmar que haya exactamente un plugin en todo el árbol**, únicamente que se ha verificado uno. La cantidad de plugins adicionales es indeterminada.

### Referencias de presets no resueltas

En [app/engine.py](https://github.com/letox4/OsintHunter/blob/9b66033d14da803be0d3260ad1b60e9e22b73679/app/engine.py), blob `ff0d75433d51700908f6e001ff6bde5dad89b683`, se identifican seis perfiles de búsqueda: rápido, estándar, profundo, infraestructura, Chile y cripto. Tres perfiles enumeran 23 referencias (20 nombres distintos). De esos 20 nombres, 11 coinciden con los módulos identificados y **9 no coinciden literalmente**:

- Infraestructura: `whois_rdap`, `ssl_cert`, `crtsh`, `shodan_ip`, `virustotal_domain`, `urlscan_domain`.
- Chile: `rut_chile`, `phone_lookup`.
- Cripto: `crypto_balance`.

Son referencias de configuración, no nuevos módulos confirmados. No se las contabiliza como operativas ni se presupone equivalencia con nombres parecidos. Las funcionalidades personales o de criptorrastreo no se incorporan al alcance corporativo aprobado.

## 2. Capacidades no registradas y su tratamiento

Lectura del [README de referencia](https://github.com/letox4/OsintHunter/blob/9b66033d14da803be0d3260ad1b60e9e22b73679/README.md) y de las declaraciones HTTP de [app/main.py](https://github.com/letox4/OsintHunter/blob/9b66033d14da803be0d3260ad1b60e9e22b73679/app/main.py). Se hallaron **82 declaraciones de ruta HTTP**, 81 bajo `/api`, de las cuales nueve están bajo `/api/lab`. No se cuentan como conectores ni como 82 servicios externos.

| Familia | Capacidades técnicas identificadas | Etapa y decisión de Betriax |
|---|---|---|
| Forense de archivos gráficos | Señales de compresión, ruido, regiones repetidas, luminancia y datos anexos al final del archivo | 15: integridad PNG ya parcial; resto pendiente de evaluación local y validación documental. Sin identificación facial. |
| Forense documental | Estructura PDF, revisiones, redacciones, revisiones Office, contraste entre documentos, análisis estilístico | 14: huellas y comparación local parciales; estructura y formatos pendientes. No recuperación de datos privados. |
| Inteligencia financiera | CSV; señales de ciclos, fraccionamiento y concentración de flujos | 13: análisis de documentos autorizados; método y casos de validación pendientes de ampliar. No se incorpora rastreo de carteras. |
| Información geográfica | Geografía documental; contexto meteorológico histórico; geometría y tiempo de imágenes | 16: sedes corporativas acreditadas de forma documental; no seguimiento de personas, geolocalización de fotografías personales ni ampliación a fuentes ajenas. |
| Análisis de inteligencia | Contraste de hipótesis, resolución de nombres semejantes, comparación, cercanía temporal/espacial | 19: ACH inicial; contraste documentado de entidades corporativas pendiente. Sin asociación automática de individuos. |
| Identificadores de artefactos | Lectura estructural de identificadores y tokens | 14: solo formatos de documentos/identificadores corporativos pertinentes; no extracción de identificadores privados. |
| Grafo, historial y dossiers | Nodos, aristas, procedencia, rutas, historial y búsqueda cruzada de casos | 17–18: funcionalidad inicial, auditoría de evidencia pendiente de ampliación. |
| Ingesta autorizada | Imagen, PDF, Office, EML, audio/vídeo, ZIP y OCR | 14–15: ampliar solo formatos necesarios para auditoría y pruebas locales; sin exfiltración ni publicación de archivos privados. |
| Datos y búsqueda local | SQL analítico embebido, índice de búsqueda y reglas de archivos | 1/13/19: evaluar solo capacidades necesarias al proyecto; persistencia privada no se publica. |
| Seguimiento | Lista de seguimiento, verificaciones de disponibilidad, captura documental y alertas | 2/21: GitHub Actions para fuentes corporativas; no alertas sobre personas. |
| Integridad y control de privacidad | Huellas criptográficas, sellado temporal, reducción de datos, cifrado y reglas | 14/20/21: huellas y procedencia; cifrado y sellos adicionales solo si aplican al procesamiento local autorizado. |
| IA y reconocimiento | IA local, OCR, reconocimiento de entidades, transcripción | Evaluación de utilidad para documentos autorizados sin servidor privado; comparación de perfiles personales excluida. |
| Exportación | Diez formatos anunciados: HTML, PDF, PNG, JSON, CSV, GEXF, KML, GeoJSON, STIX 2.1, archivo ZIP de notas | 20: HTML, impresión PDF y JSON operativos; los demás se inventarían, no se declaran implementados. |
| Extensibilidad | CLI, servidor MCP y catálogo declarativo | 2: ejecución y tareas GitHub; se excluyen el servidor privado y plugins sin revisión. |

## 3. Cierre del inventario y límites

- Sherlock: las **572 plataformas** previamente catalogadas permanecen en `referencias_sherlock.json`; sin modificar ni afirmar integración masiva.
- OsintHunter: **62 nombres de módulos** documentalmente comprobados, **2** identificadores adicionales expuestos por metadatos, **6** perfiles de ejecución, **9** referencias de perfil sin coincidencia literal, **81** declaraciones HTTP de API y **14** familias de capacidades complementarias clasificadas arriba.
- No se conoce el número exacto de extensiones adicionales fuera del ejemplo YAML. Tampoco se ha verificado individualmente el catálogo combinado Sherlock/WhatsMyName/Maigret anunciado por el README (3.000+ sitios), los 45+ comprobadores de correo ni cada proveedor referido por las capacidades. Esos recuentos son afirmaciones del proyecto upstream y no acreditan disponibilidad; la cifra exacta de entradas pendientes no es determinable con lo obtenido.
- Las fuentes pertinentes se desarrollan después por etapa y se validan con casos corporativos autorizados. Las funciones excluidas por alcance no se convierten en tareas pendientes de seguimiento personal.
- **Etapa 3:** inventario ampliado y conciliado; no declarar cierre exhaustivo mientras no se obtenga el manifiesto completo de extensiones y catálogos de plataformas. El registro de incertidumbre permite continuar etapas independientes sin esperar el inventario absoluto.


## 4. Verificación posterior del árbol y catálogo local

- [Inventario automático](https://github.com/CarlosVargasM/Betriax-Intelligence/blob/main/INVENTARIO_ARBOL_OSINTHUNTER.json), revisión upstream fijada: 107 archivos, un único YAML de ejemplo en plugins y catálogo local presente. [Ejecución GitHub Actions](https://github.com/CarlosVargasM/Betriax-Intelligence/actions/runs/50951573345).
- El archivo `app/resources/sites.json` en esa revisión contiene 30 claves de primer nivel (blob `0e750a25c094deacc797fb53d22dcec050743ca0`), no 3.000 integraciones verificadas. No se han ejecutado búsquedas personales.
- Queda por verificar el catálogo combinado dinámico que anuncia el proyecto upstream; no se presume disponibilidad ni equivalencia.

## 5. Resolución del catálogo dinámico

Revisión estática de [username.py](https://github.com/letox4/OsintHunter/blob/9b66033d14da803be0d3260ad1b60e9e22b73679/app/modules/username.py): `load_sites` combina Sherlock, WhatsMyName, Maigret y el catálogo local. WhatsMyName se habilita por defecto; Maigret es opcional (perfil profundo). Las bases remotas tienen caché de siete días y el catálogo combinado caché de una hora. Existen filtros y deduplicación por dominio. Por ello el total combinado no es una constante ni equivale a integraciones verificadas. El inventario de mecanismos y fuentes queda identificado; no se requiere ejecutar búsquedas de cuentas ni incorporar catálogos masivos fuera del alcance corporativo. El conteo dinámico de plataformas activas no se declara validado.
