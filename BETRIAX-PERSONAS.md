# Betriax: búsqueda de empresas y personas

El motor integrado admite CL, PE y CN. La ruta por defecto sigue siendo empresarial.

## Consultas

- Empresa: `python betriax_integrated.py CL "Nombre de empresa"`.
- Persona con exportación pública obtenida lícitamente: `python betriax_integrated.py PE "Nombre" --type person --person-export personas.csv`.
- Para separar homónimos, añade `--subject-id CLAVE_DE_CANDIDATO`. La clave debe ser estable y no inferida del nombre; el resultado no equivale a una identidad civil verificada.
- Noticias de personas: opt-in con `--include-news`. Los artículos sin identificador quedan sin atribuir a una persona concreta. Para empresas se incluyen por defecto; `--no-news` los desactiva.
- Empresas: `--registry-export registro.csv --registry-source "SUNAT"` y/o `--judicial-export casos.csv` incorporan archivos oficiales obtenidos previamente.
- ChileCompra requiere un RUT de proveedor aportado y previamente verificado y el ticket configurado en el entorno. Perú y China admiten consultas acotadas de compras públicas; consulta [fuentes oficiales](BETRIAX-FUENTES-PUBLICAS.md).

## Exportación de personas

CSV UTF-8 con columnas `country,name,subject_id,category,record_id,source_url,payload`. Categorías admitidas: public_documents, entity_relationships, judicial, beneficial_ownership. `payload` es un objeto JSON; adjunta solamente hechos públicos pertinentes, con enlace HTTPS a la evidencia, no datos privados de contacto. La clave `subject_id` identifica un candidato dentro de la procedencia de la exportación; no representa una verificación independiente. No se da por hecho que una mención, relación societaria o expediente constituye una condena o titularidad real.

Sin exportación disponible el motor registra las categorías como no conectadas; no deduce que la persona esté libre de riesgos. No se ha añadido descarga automatizada de registros personales de los tres países. Las consultas externas requieren verificar el acceso y sus resultados por separado.

## Regresión sin red

`python -m unittest discover -p 'test_betriax_*.py' -v`

`python test_betriax_300_cases.py` escribe los resultados completos de 300 sujetos ficticios, 50 personas y 50 empresas por país, procesados por ambos caminos. Además verifica selección individual de 15 sujetos homónimos. Las respuestas HTTP están interceptadas; todas las personas, empresas, documentos y expedientes son simulados y no corresponden a sujetos reales.
