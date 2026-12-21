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
GitHub Pages no ejecuta Python: su versión estática conserva una consulta GLEIF
limitada, señalada expresamente como tal. El servicio local no constituye un
despliegue de backend público.

Pruebas: `python3 -m unittest discover -p 'test_betriax_*.py' -v` incluye
peticiones HTTP al servidor con fuentes simuladas y regresión del motor.


## Ejecución íntegramente en GitHub (sin servidor privado)

1. Abra [Betriax | Investigación integrada](https://github.com/CarlosVargasM/Betriax-Intelligence/actions/workflows/betriax-github-investigation.yml).
2. Pulse **Run workflow**. El modo predeterminado `synthetic` ejecuta las pruebas
   y selecciona una entidad ficticia del conjunto de 300 casos.
3. Cuando termine, descargue el artefacto **betriax-report** desde el resumen de la
   ejecución (ZIP) y extraiga `betriax-report.json`.
4. Abra [Betriax Compliance](https://carlosvargasm.github.io/Betriax-Intelligence/),
   y seleccione el JSON en **Informe generado por GitHub Actions**.

El modo `public_company` requiere confirmación expresa porque el repositorio es
público. Solo para razones sociales públicas: nunca introducir nombres de personas
reales ni datos reservados. No se requiere ni se expone un token de GitHub en el
navegador. Los conectores que dependen de exportaciones autorizadas permanecen
sin conexión si esas fuentes no están configuradas. No se publican informes en
GitHub Pages; el usuario los descarga del artefacto y los abre en su navegador.
La ejecución local anterior es opcional y no se necesita para este flujo.
