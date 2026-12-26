# Despliegue privado de Betriax

Betriax está preparado para Google Cloud, pero no está desplegado: activarlo requiere una cuenta de facturación y la
decisión de su propietario. Ningún paso de esta guía lo publica de forma abierta.

## Qué necesita

| Elemento | Uso |
|---|---|
| Cloud Run | Ejecuta el contenedor (`Dockerfile`): página y motor en la misma dirección |
| Identity-Aware Proxy (IAP) | Pide iniciar sesión con Google y admite solo a las personas indicadas |
| Artifact Registry y Cloud Build | Guardan y construyen la imagen |
| Google Drive, unidad `Betriax-Data` | Guarda los informes; ya existe y la cuenta `betriax-data-sync` tiene acceso |
| Secret Manager | Solo si se añade el ticket de ChileCompra |

No hace falta una base de datos. Las listas públicas (unos 750 MB) se descargan con la primera consulta y se conservan
seis horas en la memoria del servicio, por eso se reservan 4 GiB.

## Protección incluida en el código

- En Cloud Run (`K_SERVICE`), el motor rechaza toda consulta mientras no exista `BETRIAX_IAP_AUDIENCE`, y después
  comprueba la firma de IAP en cada una. Un despliegue abierto por error no entrega investigaciones.
- No acepta llamadas de otras páginas y envía cabeceras contra la inserción en marcos y la filtración de direcciones.
- No escribe nombres consultados en los registros. `BETRIAX_REPORTS_FOLDER` guarda cada informe en Drive y comprueba lo guardado.
- `betriax-container.yml` prueba el contenedor, sus límites y el rechazo sin identidad en cada cambio.

## Pasos

Con el proyecto `betriax-data`, que ya contiene la cuenta de servicio:

```
gcloud config set project betriax-data
gcloud services enable run.googleapis.com iap.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com
gcloud run deploy betriax --source . --region southamerica-west1 --memory 4Gi --cpu 2 --timeout 300 --concurrency 4 --max-instances 1 --no-allow-unauthenticated --iap --service-account betriax-data-sync@betriax-data.iam.gserviceaccount.com --set-env-vars BETRIAX_IAP_AUDIENCE=/projects/1072556894210/locations/southamerica-west1/services/betriax,BETRIAX_REPORTS_FOLDER=0AChwpjd37IVvUk9PVA
gcloud iap web add-iam-policy-binding --resource-type=cloud-run --service=betriax --region=southamerica-west1 --member=user:PERSONA@DOMINIO --role=roles/iap.httpsResourceAccessor
```

1. Si el proyecto no pertenece a una organización de Google, active IAP la primera vez desde la consola de Cloud Run
   ([documentación](https://docs.cloud.google.com/run/docs/securing/identity-aware-proxy-cloud-run)).
2. Repita la última orden por cada persona autorizada.
3. Cree un presupuesto con aviso en Facturación antes de abrir el servicio.
4. Compruebe: una ventana privada debe pedir la cuenta de Google; una persona no autorizada debe ver un rechazo; una
   autorizada debe obtener un informe y encontrarlo en `Betriax-Data`.

`gcloud run services delete betriax --region southamerica-west1` lo retira.

## Coste mensual estimado

Tarifas de [Cloud Run](https://cloud.google.com/run/pricing) consultadas el 26-12-2026, con cobro por consulta: 0,000024 USD por
vCPU-segundo y 0,0000025 USD por GiB-segundo en las regiones de nivel 1; 180.000 vCPU-segundos y 360.000 GiB-segundos
gratuitos al mes. Santiago es de nivel 2: se estima un 40 % más, que debe confirmarse en la calculadora de Google. Supuesto: 60
segundos por consulta, sin consultas simultáneas.

| Uso | Iowa (`us-central1`) | Santiago (`southamerica-west1`) |
|---|---|---|
| Hasta 1.000 consultas | 0 USD | 0 a 2 USD |
| 5.000 consultas | unos 12 USD | unos 19 USD |
| Mantener una instancia siempre preparada (`--min-instances 1`) | unos 39 USD más | unos 55 USD más |

La imagen puede superar los 0,5 GiB gratuitos de Artifact Registry; el exceso cuesta céntimos. IAP y Drive no añaden coste.
`--max-instances 1` limita el gasto posible.

## Alternativas

| Opción | Coste | Límite |
|---|---|---|
| `python3 betriax_web.py` en un equipo propio | 0 | Solo quien usa ese equipo. **Es la forma recomendada mientras no haya varios usuarios** |
| El mismo contenedor en un servidor propio, detrás de un túnel con inicio de sesión | 0 más el equipo | El equipo debe permanecer encendido |
| Máquina gratuita `e2-micro` de Google | 0 | Tiene 1 GiB de memoria: insuficiente para las listas |
| Hugging Face Spaces privado | Variable | Su documentación exige un plan de pago para contenedores; las consultas pasarían por un tercero |
| GitHub Pages | 0 | No ejecuta el motor y es público: solo consulta GLEIF |
| GitHub Actions | 0 | Descartado: las entradas y los registros de un repositorio público son públicos |

## Mantenimiento

- Mensual: revisar las personas con acceso y el gasto.
- Con cada cambio del código: repetir `gcloud run deploy`; las pruebas del contenedor deben estar correctas antes.
- Trimestral: actualizar las versiones fijadas en `Dockerfile`.
