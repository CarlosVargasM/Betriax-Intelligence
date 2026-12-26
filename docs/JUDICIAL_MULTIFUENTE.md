# Betriax Judicial Intelligence — CL, PE, CN

## Entrada y arquitectura

La búsqueda empresarial existente en `betriax_integrated.investigate`, incluida la interfaz y API web que invocan ese motor, ejecuta los conectores judiciales habilitados en paralelo mediante `Engine`. Ningún resultado positivo, vacío, parcial o fallo cancela las otras fuentes. Se conserva el informe original de cobertura y se agrega `judicial_consolidation`: casos por país/tribunal/identificador, referencias por proveedor y origen, movimientos por cuaderno/folio, desacuerdos, antigüedad, historial opcional. No se interpreta un expediente como condena ni se infiere identidad o responsabilidad de una coincidencia de nombre.

Fuentes consultadas: solo las que estén habilitadas y accesibles de forma autorizada. `judicial_sources` cataloga rutas oficiales y proveedores candidatos en los tres países; listar una ruta no significa que funcione en vivo. Los conectores existentes de exportación judicial/concursal siguen funcionando. No se traen por fuerza datos reservados, ni se evita un CAPTCHA o un límite de acceso; se conserva la evidencia anterior y se consultan otros orígenes legítimos.

## Adaptadores concretos

| Adaptador | Mecanismo | Activación y límites |
|---|---|---|
| Causalert Chile | API v1 documentada, GET causas, detalle y movimientos paginados | `CAUSALERT_KEY` de producción, plan autorizado; únicamente la cartera propia registrada. Sin compras ni alta automática. Clave sandbox no es evidencia. |
| Juris-PJ-MCP Perú | MCP stdio `buscar_resoluciones`, paginación documentada, URL PDF | Instalar upstream Apache-2.0 y SDK Python MCP en el entorno, configurar comando local. Jurisprudencia publicada, no búsqueda de partes ni CEJ reservado. |
| CNCases China | API de búsqueda JSON `/api/search?q=...&offset=...` | Configurar una instancia HTTPS autorizada tras verificar derechos del corpus y fecha de actualización. Historia, no cobertura actual de Wenshu. |
| CSV/CSV.GZ / JSON | Lectura de exportaciones autorizadas y de APIs normalizadas en los tres países | Configurar proveedor, URL/origen, esquema y credencial si procede. Sin esquemas inventados para portales oficiales. Puede conectar múltiples extractores independientes u orígenes nuevos. |

Referencias primarias: https://www.causalert.cl/docs ; https://www.causalert.cl/docs/referencia ; https://github.com/pipaacebedo/juris-pj-mcp ; https://github.com/cncases/cases ; https://github.com/notluquis/mcp-pjud-cl (licencia PolyForm Strict: no se incorporó código; permiso requerido para usos comerciales). Causalert es un tercero, OJV el origen. Los conectores que comparten origen no cuentan como corroboración independiente. CNCases tiene licencia de código MPL-2.0, distinta de los derechos de sus datos.

CEJ Perú aplica validación de identidad y exige datos del expediente; no se incorpora un extractor indiscriminado. REDJUM, IFCO, Superir, portales chinos de ejecución/quiebra y GSXT quedan catalogados para habilitar con interfaces o extractos oficiales verificados; sanciones regulatorias no se representan como fallos judiciales. Causalert no muestra datos de expedientes reservados. No se ha acreditado aquí ninguna conexión real ni adquirido credenciales.

## Configuración segura

Copiar `judicial_sources.example.json` fuera del repositorio; ajustar rutas y habilitar solo fuentes permitidas. Los ejemplos están desactivados porque contienen rutas inexistentes o condiciones de licencia/acceso pendientes.

```sh
export BETRIAX_JUDICIAL_SOURCES=/ruta/segura/judicial_sources.json
export BETRIAX_JUDICIAL_DB=/ruta/segura/judicial_history.sqlite
# Si existe una cuenta: definir CAUSALERT_KEY mediante el gestor de secretos;
# no incluir el secreto en GitHub, JSON, argumentos de CLI ni logs.
python -m betriax_integrated CL "Empresa Ejemplo SpA"
```

No se publican automáticamente las bases, los expedientes ni la lista de empresas. El historial SQLite es opcional: cada versión diferente se conserva localmente y no se borra con un fallo. Las referencias ausentes en cualquier versión previa permanecen como `historical_not_revalidated` hasta que reaparezcan, incluso tras varias consultas parciales consecutivas. El DB no representa una nueva fuente.

Contrato para CSV: columnas obligatorias `company,case_id,court,source_url`. Opcionales: `record_id,status,record_type,source_updated_at,document_date,cuaderno,folio,event_type`. Para JSON, el API configurado recibe parámetros `entity,country,cursor` (cursor cuando exista) y devuelve `{"data":[...],"has_more":false,"next_cursor":null}` con los mismos campos. El host de cada enlace de evidencia debe ser el del origen o el proveedor. `family: insolvency` hace que el filtro concursal lo incluya. No se admiten configuraciones ni rutas ingresadas por el formulario web.

`source_updated_at` debe ser la fecha publicada por el origen o la fecha comprobada de lectura completa, jamás la hora de descarga de un espejo. Si no existe se marca desconocida; pasados 30 días, obsoleta. La fecha de sentencia es diferente a la fecha de actualización. Aun un resultado fresco no implica cobertura nacional. Múltiples coincidencias se complementan, sin sumar doblemente el mismo número/tribunal; juzgados con la misma numeración no se fusionan.

## Monitoreo de cartera

`betriax_judicial_monitor.py` recibe una lista corporativa local de objetos `{"country":"CL","company":"Nombre legal","interval_days":1}` (intervalo de 1–7 días). Ejecutar diariamente desde el scheduler del host, con checkpoint local:

```sh
python -m betriax_judicial_monitor /ruta/segura/cartera.json /ruta/segura/checkpoint.json
```

Las consultas exitosas se revalidan semanalmente por defecto (o diariamente para causas activas); cualquier error, salida parcial o referencia obsoleta/desconocida vuelve a la cola en la siguiente ejecución, aunque otro proveedor del mismo expediente esté actualizado. Se conserva último éxito. No se inicia el scheduler por sí mismo en GitHub ni se publica información de empresas. El workflow judicial comprueba regresiones sintéticas, no disponibilidad de portales ni validación funcional de producción.

## Validaciones

```sh
python -m unittest test_betriax_judicial_multisource test_betriax_core test_betriax_integrated test_betriax_pep_insolvency test_betriax_monitor test_betriax_review -v
```

Pruebas con respuestas sintéticas: paginación, caída, 429, fuente vacía, complementación, cuadernos y folios, conflictos, antigüedad, historial, aislamiento de configuración, Causalert, Perú MCP y CNCases. La siguiente fase operacional requiere ensayos con un expediente legítimo y las fuentes autorizadas de cada país, no datos inventados ni pruebas de acceso que se confundan con consultas reales.
