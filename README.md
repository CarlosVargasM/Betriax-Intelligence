# Betriax Intelligence

Motor propio de inteligencia empresarial OSINT. Alcance de desarrollo: Chile, Perú y China. Objetivos: búsqueda empresarial, fuentes societarias y judiciales públicas, beneficiarios finales cuando sean accesibles legalmente, contratación pública, trazabilidad de evidencias y visor web. Caso de validación: Multitiendas Corona.

La implementación y publicación de estos módulos requieren verificación; este documento no certifica conectores operativos.

## Componentes heredados

### DeltaX-GeoVerify
Verificación geoespacial de evidencias de campo. Contrasta fotografías georreferenciadas con los límites de las parcelas y documenta los resultados para el expediente ambiental de DeltaX. Funciona con cualquier territorio del maestro de DeltaX-MRV.

## Validación GeoJSON básica

`geoverify.py` expone dos funciones que reciben valores de JSON ya decodificados
y devuelven `True` o `False`.

- `validar_coordenada(posicion)` acepta una lista `[longitud, latitud]` en
  grados o `[longitud, latitud, altitud]`. Los números deben ser finitos.
  La longitud admite de −180 a 180 y la latitud de −90 a 90, ambos inclusive.
- `validar_poligono(geometria)` acepta un objeto GeoJSON de tipo `Polygon`
  con un anillo exterior y, opcionalmente, anillos interiores. Cada anillo
  requiere al menos cuatro posiciones, tres vértices horizontales distintos
  y un cierre que repite la primera posición completa. Todas las posiciones
  del polígono deben tener la misma dimensión.

El alcance es estructural. El área, la orientación, las autointersecciones,
la ubicación de los huecos y el cruce de fotografías con parcelas quedan
para incrementos posteriores.

Ejecuta las pruebas con datos sintéticos desde la raíz del repositorio usando
Python 3 y su biblioteca estándar.

```sh
python3 -B -m unittest discover -v
```

Las reglas y sus límites están en [el método de verificación](docs/metodo.md). El visor territorial
vigente es el de [DeltaX-Territory3D](https://github.com/CarlosVargasM/DeltaX-Territory3D).


## Interfaz web integrada de Betriax Compliance

El servidor local ejecuta el motor Python existente; no requiere instalar un framework web.

```sh
python3 betriax_web.py
```

Abra http://127.0.0.1:8765 en el navegador. Consulte empresas en CL, PE o CN y revise
la evidencia y cobertura por fuente. Las consultas de personas utilizan las
exportaciones profesionales autorizadas configuradas por el operador; por defecto
no se consultan noticias de personas ni se afirma verificación de identidad.

Opcionalmente, configure fuentes locales con `--sources fuentes.json`. Ejemplo de
estructura (rutas ficticias: reemplazar por documentos obtenidos legítimamente):

```json
{
  "CL": {
    "registry_export": {
      "source_name": "Registro de Empresas y Sociedades",
      "path": "/ruta/autorizada/registro.csv",
      "name_column": "name",
      "id_column": "id"
    },
    "person_export": "/ruta/autorizada/personas.csv"
  },
  "PE": {
    "official_role_export": "/ruta/autorizada/cargos.csv",
    "procurement_export": "/ruta/autorizada/ocds.json"
  }
}
```

Los argumentos aceptados corresponden al motor integrado. ChileCompra requiere el
ticket configurado en el entorno y un RUT de proveedor aportado y verificado.
No se aceptan rutas de archivos desde el formulario web. El servicio escucha solamente
en loopback, no registra consultas y no está diseñado para exposición pública.
GitHub Pages no ejecuta Python. Las consultas se hacen con el motor local (`betriax_web.py`), en el equipo del propietario; GitHub Actions se reserva para pruebas de desarrollo.

Pruebas: `python3 -m unittest discover -p 'test_betriax_*.py' -v` incluye
peticiones HTTP al servidor con fuentes simuladas y regresión del motor.


## Ejecución de consultas

La página envía las consultas al motor y nunca pide un token de GitHub. GitHub Actions solo ejecuta pruebas de desarrollo.

| Dónde se abre la página | Qué consulta |
|---|---|
| `python3 betriax_web.py` o el contenedor (`Dockerfile`) | Todas las fuentes del motor |
| Página estática sin motor (GitHub Pages) | Solo el registro LEI de GLEIF; el informe declara las demás fuentes como no consultadas |

El contenedor sirve también la página: quien lo use abre su dirección y no hace falta configurar nada más. Por defecto
no acepta llamadas de otras páginas; `BETRIAX_ALLOWED_ORIGINS` permite añadirlas.

El despliegue privado en Google Cloud, sus costes y las alternativas gratuitas están en
[docs/DESPLIEGUE.md](docs/DESPLIEGUE.md). En Cloud Run el motor rechaza toda consulta sin una identidad autorizada.

Cada fuente termina en una de estas situaciones, que la página, el CSV y el Excel distinguen:

| `outcome` | Significado |
|---|---|
| `matches` / `no_matches` | Se leyó completa, con o sin coincidencias |
| `partial` | Se leyó, pero el archivo oficial contiene filas inválidas o la respuesta quedó incompleta |
| `source_error` / `rate_limited` | No respondió, o alcanzó su límite de uso |
| `not_connected` | No se consultó |

El rojo del semáforo significa falta de información o un hallazgo adverso documentado; por sí solo no indica conducta ilícita.

### Listas públicas y copia local

Las fuentes se consultan en paralelo. Los padrones (SII, SUNAT) y las listas de sanciones y cargos públicos se descargan
una vez y se comparten durante seis horas en `BETRIAX_CACHE_DIR` (por defecto, la carpeta temporal del sistema); el
informe indica la fecha de la copia. De SUNAT se conserva para las búsquedas un índice que contiene solo personas
jurídicas. El primer uso descarga cerca de 750 MB: en Cloud Run, donde la carpeta temporal ocupa memoria, reserve al menos 4 GiB.

[OpenSanctions](https://www.opensanctions.org/) publica sus datos con licencia CC BY-NC 4.0: uso no comercial con
atribución. Las coincidencias de sanciones y de cargos públicos son candidatos por nombre exacto, no identificaciones.

### Tratamiento de información

La información pública no se clasifica como confidencial por su origen. Los resultados se entregan al usuario sin publicación automática en ramas públicas. Las credenciales y la información expresamente confidencial conservan sus protecciones correspondientes.

Las fuentes que dependen de exportaciones autorizadas o credenciales propias
permanecen sin conexión si estas no están disponibles. La información de GLEIF
no equivale a una identificación universal, titularidad real o ausencia de riesgo.
La interfaz distingue resultados recuperados, errores de fuente y falta de cobertura.
Las pruebas de regresión no constituyen prueba de conectividad real.

Pruebas: `python3 -m unittest discover -p 'test_betriax_*.py' -v`
y `node test_betriax_ui.mjs`.

### Investigación integrada: sanciones, medios y exportación

Las consultas reales de empresas activan las listas OFAC SDN, OFAC Non-SDN, ONU y Reino Unido; los nombres se comparan localmente contra la lista oficial y no acreditan identidad. El directorio CMF de bancos chilenos, SBS peruana y el padrón de personas jurídicas SUNAT se consultan cuando corresponde. SUNAT procesa el padrón por bloques sin topes artificiales de tamaño o duración total; conserva coincidencias válidas y declara cobertura parcial si excluye filas defectuosas. Un fallo no es ausencia de registros. Las modificaciones requieren validación funcional posterior. Las noticias potencialmente adversas se buscan en GDELT, con alcance temporal limitado y sin inferencia de culpabilidad. Se mantiene Chile, Perú y China como alcance territorial. PEP, beneficiarios finales naturales y búsquedas judiciales exhaustivas no se consideran conectados por las fuentes anteriores.

El informe consolidado permite descargar HTML y JSON y exportar PDF mediante impresión del navegador. La exportación no envía credenciales. El workflow `betriax-live-check.yml` mide el acceso efectivo por fuente; los resultados de simulaciones no validan conectividad externa.

### Módulos visuales y análisis local

El informe incorpora grafo de referencias y cronología. Los módulos locales de finanzas y comparación de documentos están en finance.html; requieren archivos autorizados, no los envían al servidor ni al repositorio. El motor consulta organizaciones públicas de GitHub y grupos de GitLab sin concluir identidad corporativa; no equivale a ejecutar el catálogo integral Sherlock. cobertura.html documenta los límites por fuente y familia funcional.


La información financiera pública o no confidencial se importa y se incorpora al informe sin clasificación automática por origen ni obligación de salida privada. La confidencialidad explícita se conserva cuando corresponda.


### Inteligencia judicial multifuente (Chile, Perú y China)

El filtro judicial y las investigaciones empresariales integradas usan los
conectores habilitados mediante `BETRIAX_JUDICIAL_SOURCES` y, cuando se configure,
la API autorizada de Causalert. Conservan cobertura por proveedor, consolidan
referencias y movimientos sin sobrescribir la evidencia, discriminan fecha de
actualización, y permiten historial local y revalidación periódica. Véase el
[manual de integración](docs/JUDICIAL_MULTIFUENTE.md) y la
[plantilla de fuentes](judicial_sources.example.json). La presencia en el
catálogo no certifica conectividad real.
