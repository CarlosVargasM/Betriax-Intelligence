# Fuentes públicas de Betriax: Chile, Perú y China

El motor distingue la evidencia recuperada del alcance de la fuente. Un resultado vacío no acredita ausencia de contratación, relaciones o riesgo.

## Compras públicas

- Chile: ChileCompra, con ticket y RUT de proveedor; se conserva el módulo existente.
- Perú: [OECE/SEACE — datos abiertos](https://www.gob.pe/es/14272-acceder-al-portal-de-datos-abiertos-del-oece) y [política OCDS](https://contratacionesabiertas.osce.gob.pe/downloads/politica_publicacion.pdf). Se aceptan registros OCDS compilados en JSON o consultas puntuales por OCID en el API de OECE. El motor filtra proveedores dentro de los registros aportados, separa adjudicaciones activas de contratos y conserva moneda e identificadores. No hay filtro de proveedor por API cuya efectividad haya sido validada aquí.
- China: [CCGP — norma de interfaces](https://www.ccgp.gov.cn/sjbzjgf/202403/t20240304_21594369.htm) y [alcance de publicación](https://www.ccgp.gov.cn/news/202402/t20240227_21569854.htm). El módulo lee anuncios públicos específicos de adjudicación (párrafos o tablas) de CCGP; no accede a la interfaz de intercambio firmada ni evade controles de acceso. No extrae direcciones de proveedores o contactos. Los montos expresados en 万元 se convierten a CNY. Los formatos distintos de los soportados devuelven un error de cobertura.

Ejemplos de ejecución (ejemplos ficticios, suministrar archivos obtenidos legítimamente):

```sh
python betriax_integrated.py PE "Empresa ficticia" --procurement-export ocds.json --no-news
python betriax_integrated.py PE "Empresa ficticia" --procurement-ocid ocds-dgv273-sim-0001 --no-news
python betriax_integrated.py CN "Empresa ficticia" --procurement-export avisos.json --no-news
```

El manifiesto chino es un JSON que mapea URL HTTPS oficial de un aviso CCGP a un archivo HTML local. También se admite `--procurement-notice URL` para obtener explícitamente un aviso público. No se rastrea el portal ni se descarga la base completa; cada investigación está limitada a 25 referencias remotas.

## Personas: relaciones profesionales documentadas

Fuentes para obtener documentos antes de importar: [Registro de Empresas y Sociedades de Chile](https://www.registrodeempresasysociedades.cl/BuscarActuaciones2.aspx), [CMF](https://www.cmfchile.cl/), [SUNARP](https://vigenciaexpress.sunarp.gob.pe/vigenciaexpress/), [OECE](https://conosce.oece.gob.pe/buscador/), [SSE](https://star.sse.com.cn/disclosure/listedinfo/announcement/) y [GSXT](https://www.gsxt.gov.cn/). Cada servicio tiene sus propios requisitos de acceso y cobertura; esto no constituye una API de identificación de personas naturales. En particular, [SUNARP requiere referencias y pasos de acceso](https://www.gob.pe/50685-consultar-gratis-partidas-registrales).

`--official-role-export roles.csv` recibe los extractos autorizados con columnas country, authority, name, candidate_key, organization, organization_id, role, document_id, document_date (AAAA-MM-DD), source_url. La procedencia se valida contra el dominio oficial de la autoridad y se retienen exclusivamente los campos profesionales. Las claves se separan por país y autoridad; no se fusionan homónimos por nombre ni se acredita titularidad real a partir de un cargo. No es necesario ni procedente importar datos de contacto, domicilios o identificaciones civiles.

## Validación

`python -m unittest discover -p 'test_betriax_*.py' -v` ejecuta los 300 casos de regresión anteriores y comprueba los nuevos módulos sobre 100 empresas peruanas/chinas y las 150 personas ficticias de ese mismo conjunto. Los documentos/OCID de las pruebas son inventados y la red está interceptada para las consultas. La conectividad en vivo se valida por separado; no se afirma cobertura nacional ni recuperación real por nombre con estos ensayos.
