# Método de verificación del visor

El visor estático ejecuta `engine.mjs` y Canvas 2D en el navegador. La demo es
sintética. Una carga se lee localmente y el visor no envía coordenadas, nombres
de archivo ni propiedades. Los informes describen los resultados de las reglas,
con índices de entidad y rutas JSON Pointer, y excluyen coordenadas y propiedades.
No se calculan superficies, precisión posicional, ni confianza de la fuente.
La fecha de revisión corresponde a la sesión. La fecha de captura y la
procedencia de una carga no se autentican.

## Reglas reproducibles

- Dialecto basado en [RFC 7946, §§3 y 5](https://www.rfc-editor.org/rfc/rfc7946).
  Admite `Point`, `Polygon` y `MultiPolygon` directamente o dentro de
  `Feature` y `FeatureCollection`. La validación comprueba posiciones finitas,
  rangos, dimensión, cierre y vértices. Acepta ambos sentidos de los anillos.
  Las geometrías de línea, colecciones geométricas y geometrías nulas se señalan
  como fuera del alcance. La colección vacía se señala para revisión.
- Se calcula el doble del área firmada con determinantes respecto del primer
  vértice, en grados cuadrados internos. Se detectan cruces y traslapes
  colineales mediante signos de orientación y comprobaciones de caja. El cruce
  de un rayo horizontal determina la pertenencia a un anillo tras comprobar
  que los bordes no se intersectan.
- Se señalan huecos fuera del contorno, huecos anidados y piezas de un
  multipolígono que se cruzan, tocan o contienen. El contacto puntual entre
  anillos o piezas se señala de forma conservadora. Cada entidad se verifica de
  manera independiente. El visor no busca solapes entre entidades distintas.
- La vista representa longitud y latitud en un plano con ajuste de encuadre.
  No es un mapa base ni una proyección métrica. Un salto de más de 180° en una
  arista se señala para revisión del antimeridiano. Los determinantes usan
  IEEE 754 de JavaScript sin predicados exactos, por lo que los casos casi
  degenerados requieren revisión con un motor de referencia.
- La búsqueda de cruces es cuadrática por entidad. Se admiten hasta 500
  entidades, 2.000 posiciones de polígono por entidad y 10.000 por documento.

## Motores comparables

| Motor y referencia original | Licencia | Decisión |
|---|---|---|
| [Turf 7.5.1, `booleanValid`](https://github.com/Turfjs/turf/tree/v7.5.1/packages/turf-boolean-valid) | MIT | Referencia para comparar reglas de validación en JavaScript. Su API devuelve un booleano. El visor conserva su propio motor y devuelve rutas y códigos. |
| [GEOS 3.13.1, `IsValidOp`](https://github.com/libgeos/geos/blob/3.13.1/src/operation/valid/IsValidOp.cpp) | LGPL-2.1 | Candidato para contrastar casos límite y topología en un proceso independiente, con versión fija. |
| [Geo-Sleuth](https://github.com/Oldcircle/geo-sleuth) | MIT | La rama de planificación local referencia `4f62919e0df45241148ccdd681bf51521a644534` para investigación de fotografías. El visor geométrico no llama a ese motor ni reutiliza sus servicios. |

Estas referencias no se empaquetan. El motor no tiene dependencias de
terceros ni carga bibliotecas o mapas por CDN. Las pruebas sintéticas se
reproducen con Node.js 24 y Python 3.12. Queda pendiente un contraste
ejecutado con motores externos. El visor toma los territorios del maestro
de DeltaX-MRV y no fija coordenadas ni superficies propias.

## Publicación

GitHub Pages usa GitHub Actions. Al integrar en `main`, el flujo empaqueta
exclusivamente el HTML, CSS y los dos módulos JavaScript del visor. La prueba
posterior al despliegue comprueba la respuesta HTTP y los indicadores de la
demo renderizada en Chrome. El validador Python conserva sus propias pruebas
y se ejecuta fuera del sitio. El visor es una web adaptable sin instalación.

## Evidencia y territorio
- [NIST FIPS 180-4 Secure Hash Standard](https://csrc.nist.gov/pubs/fips/180-4/upd1/final): huella SHA-256 de los bytes originales, calculada localmente con Web Crypto. No es una firma, prueba de autoría ni validación de coordenadas. La huella, nombre de archivo, coordenadas y contexto territorial no salen en diagnósticos exportados.
- [Estándar territorial DeltaX](https://github.com/CarlosVargasM/DeltaX-FinancialIntelligence/blob/main/docs/designs/territorial-standard.json): país entre cuatro opciones y referencia declarada de región/municipio/distrito/cantón. No hay validación automática contra límites. Fecha de fuente declarada se exporta sin autenticar. El visor mantiene CSP sin conexiones y enlaces externos voluntarios sin contexto privado.


## Interoperabilidad predial (KML/KMZ)
- Referencias: [OGC KML 2.2](https://www.ogc.org/standard/kml/), [Google KMZ](https://developers.google.com/kml/documentation/kmzarchives).
- Importación local de polígonos y multipolígonos KML 2.2, incluidos huecos; KMZ con un único KML (ZIP almacenado o DEFLATE). Se verifica tamaño, CRC y estructura; no se siguen enlaces externos. Los formatos distintos se rechazan explícitamente. Se mantiene SHA-256 de los bytes originales.
- Exportación KML/KMZ de polígonos válidos, previa confirmación de coordenadas; sin nombres originales ni atributos. No certifica propiedad. SHP y catastro oficial pendientes. No se envían datos a terceros. Cuatro países: El Salvador, Perú, República Dominicana y Panamá.
