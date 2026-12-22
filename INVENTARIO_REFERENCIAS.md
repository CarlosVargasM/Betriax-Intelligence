# Inventario de referencias — Betriax Compliance

Fecha de inventario: 21-12-2026. Alcance: capacidades de auditoría empresarial, Chile, Perú y China. No se realizan búsquedas de cuentas personales ni se copian interfaces.

## OsintHunter

Registro de imports verificado en [app/modules/__init__.py](https://github.com/letox4/OsintHunter/blob/main/app/modules/__init__.py), blob `61402b5e90c5df35add5ad6b96773b68aab1ff69`. Se leyeron los 16 archivos indicados. Identificados **61 nombres declarados estáticamente**; el módulo yaml_plugins admite extensiones dinámicas. El README anuncia 62+ módulos y 3.000+ sitios combinados; no equivale al número estático ni acredita conectividad. El endpoint meta además declara photo_match y ai_verify. No se ejecutó código de terceros.

| Familia de módulos | Nombres identificados | Tratamiento |
|---|---|---|
| [app/modules/username.py](https://github.com/letox4/OsintHunter/blob/main/app/modules/username.py) | `username_profiles`, `username_sweep`, `retry_blocked`, `username_variants` | Parcial: presencia de organizaciones en dos plataformas; no cuentas personales |
| [app/modules/email.py](https://github.com/letox4/OsintHunter/blob/main/app/modules/email.py) | `email_basics`, `gravatar`, `xposedornot`, `email_accounts`, `hibp`, `hunter_verify`, `pgp_keys`, `hudsonrock`, `email_dns_auth` | Pendiente: validación DNS de dominios corporativos; no enumeración de cuentas ni brechas personales |
| [app/modules/phone.py](https://github.com/letox4/OsintHunter/blob/main/app/modules/phone.py) | `phone_info`, `numverify` | Fuera del alcance de auditoría empresarial |
| [app/modules/domain.py](https://github.com/letox4/OsintHunter/blob/main/app/modules/domain.py) | `dns_records`, `rdap`, `subdomains`, `website`, `wayback` | Pendiente: DNS, RDAP y evidencia pública de dominio declarado |
| [app/modules/ip.py](https://github.com/letox4/OsintHunter/blob/main/app/modules/ip.py) | `ip_geo`, `internetdb`, `reverse_dns`, `shodan_host`, `abuseipdb`, `greynoise` | Pendiente: datos defensivos de infraestructura corporativa autorizada; sin rastreo de personas |
| [app/modules/web.py](https://github.com/letox4/OsintHunter/blob/main/app/modules/web.py) | `url_fetch`, `virustotal`, `urlscan`, `abusech` | Pendiente: reputación de dominios públicos autorizados |
| [app/modules/misc.py](https://github.com/letox4/OsintHunter/blob/main/app/modules/misc.py) | `hash_identify`, `malwarebazaar`, `crypto_wallet`, `person_search`, `dorks` | Parcial: huellas documentales; no búsqueda personal, malware ni rastreo de carteras |
| [app/modules/enrich.py](https://github.com/letox4/OsintHunter/blob/main/app/modules/enrich.py) | `discord_invite`, `geocode`, `flickr_geo`, `account_page` | Pendiente: ubicación empresarial documentada; no geolocalización de personas |
| [app/modules/deep.py](https://github.com/letox4/OsintHunter/blob/main/app/modules/deep.py) | `github_deep`, `wayback_profiles`, `forum_mentions` | Parcial: GitHub organizaciones; sin perfiles individuales |
| [app/modules/documents.py](https://github.com/letox4/OsintHunter/blob/main/app/modules/documents.py) | `doc_metadata` | Parcial: comparación y SHA-256; metadatos estructurales pendientes |
| [app/modules/people.py](https://github.com/letox4/OsintHunter/blob/main/app/modules/people.py) | `academic`, `wikidata` | No integración de perfiles personales; registros oficiales de cargos pendientes |
| [app/modules/websearch.py](https://github.com/letox4/OsintHunter/blob/main/app/modules/websearch.py) | `web_search` | Parcial: prensa corporativa GDELT pendiente prueba real |
| [app/modules/chile.py](https://github.com/letox4/OsintHunter/blob/main/app/modules/chile.py) | `rut_info`, `plate_info`, `nic_chile` | Parcial: CMF; otros registros corporativos pendientes, no matrículas |
| [app/modules/chile_data.py](https://github.com/letox4/OsintHunter/blob/main/app/modules/chile_data.py) | `infoprobidad`, `empresas_cl`, `tesis_latam` | Parcial: registros oficiales y fuentes corporativas pendientes |
| [app/modules/extra_free.py](https://github.com/letox4/OsintHunter/blob/main/app/modules/extra_free.py) | `link_aggregators`, `domain_deep_free`, `wayback_cdx`, `ip_bgp`, `dev_profiles`, `chile_extra`, `latam_ids`, `crypto_hops`, `ahmia_onion` | Parcial: presencia corporativa, contrataciones y validación de identificadores; demás capacidades pertinentes pendientes |
| [app/modules/yaml_plugins.py](https://github.com/letox4/OsintHunter/blob/main/app/modules/yaml_plugins.py) | Carga dinámica | Pendiente: inventario de plugins presentes; no ejecución de plugins de terceros |

## Sherlock

Se leyó el catálogo oficial [data.json](https://github.com/sherlock-project/sherlock/blob/master/sherlock_project/resources/data.json) (blob `72fa9c64662ba0508d5e91701cecd9c5f99dfda9`): **572 entradas de plataformas** sin contar metadatos de esquema. Véase [referencias_sherlock.json](referencias_sherlock.json). No equivale a plataformas accesibles, validadas ni integradas. Cada entrada está inventariada solamente. GitHub organizaciones y GitLab grupos son conectores propios, no una integración de los 572 sitios; se verificará individualmente cualquier nueva fuente corporativa pertinente.

## Capacidades fuera del registro de módulos

| Capacidad | Estado |
|---|---|
| FININT y análisis de documentos | Parcial; CSV y comparación SHA-256/texto locales. |
| Imagen forense | Pendiente: integridad y anomalías técnicas de archivos aportados. |
| GEOINT | Pendiente: sedes empresariales documentadas, sin seguimiento personal. |
| Grafo y cronología | Interfaz inicial operativa. |
| ACH | Pendiente: hipótesis y evidencia corporativa, sin clasificación automática de personas. |
| Exportación | HTML/PDF mediante impresión/JSON operativos; restantes formatos pendientes. |
| OCR, formatos Office, audio, búsqueda cruzada | Pendientes de evaluación de pertinencia y viabilidad local en navegador. |
| Servidor local, extensiones, API de terceros y alertas de escritorio | No se incorpora servidor privado; alternativas GitHub o navegador a evaluar. |

## Cierre de inventario

Paso 3 avanzado, no cerrado: inventario estático de módulos y catálogo Sherlock verificados; falta revisar extensiones YAML y capacidades fuera del registro con granularidad de fuente. No confundir inventario con integración operativa.
