# Betriax Intelligence

Motor propio de inteligencia empresarial OSINT. Alcance de desarrollo: Chile, Perú y China. Objetivos: búsqueda empresarial, fuentes societarias y judiciales públicas, beneficiarios finales cuando sean accesibles legalmente, contratación pública, trazabilidad de evidencias y visor web. Caso de validación: Multitiendas Corona.

La implementación y publicación de estos módulos requieren verificación; este documento no certifica conectores operativos.

## Componentes heredados

### DeltaX-GeoVerify
Verificación geoespacial de evidencias de campo. Contrasta fotografías georreferenciadas con los límites de las parcelas y documenta los resultados para el expediente ambiental de DeltaX. Piloto inicial en San Carlos Dos, El Salvador.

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

## Visor GeoJSON 2D

Desde la raíz, ejecuta `python3 -m http.server 3000 --directory docs` y abre
`http://127.0.0.1:3000/`. Carga un archivo GeoJSON local o usa la demo
sintética. El visor muestra las geometrías y su estado, permite filtrar los
diagnósticos y descargar el informe desde el navegador.

Para probar el motor del visor, ejecuta `node --test test_engine.mjs`.
Consulta [el método de verificación](docs/metodo.md) para ver las reglas,
fuentes, límites y opciones de publicación.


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
GitHub Pages no ejecuta Python. Las consultas de usuarios deben utilizar el motor desplegado; GitHub Actions se reserva para pruebas de desarrollo.

Pruebas: `python3 -m unittest discover -p 'test_betriax_*.py' -v` incluye
peticiones HTTP al servidor con fuentes simuladas y regresión del motor.


## Ejecución de consultas

La interfaz web utiliza el motor desplegado para consultas de usuarios, sin solicitar un token personal de GitHub. La conectividad efectiva del despliegue debe verificarse. GitHub conserva el código y GitHub Actions ejecuta pruebas de desarrollo, no consultas de usuarios.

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
