# Noticias potencialmente adversas — GDELT DOC 2.0

Conector corporativo automático, separado de la búsqueda neutral de noticias para personas. No requiere cuenta, llave ni servidor adicional.

## Alcance y límites

- API pública documentada por GDELT: https://blog.gdeltproject.org/gdelt-doc-2-0-api-debuts/
- Devuelve enlaces y metadatos de prensa registrados en su índice. Consulta una frase exacta (nombre solicitado) junto con términos en inglés relacionados con fraude, corrupción, lavado de dinero, soborno y sanciones. GDELT busca entre medios internacionales y contenido traducido; no exige coincidencia con el país declarado por el usuario.
- Ventana explícita de tres meses, hasta 100 artículos en una consulta. No es una revisión exhaustiva: los resultados dependen del índice, el idioma, los alias y el ranking. No se amplía el alcance temporal ni se recorren publicaciones individualmente.
- Solo URLs HTTPS y metadatos de artículos válidos; se deduplican enlaces. Fecha GDELT `seendate` significa fecha de indexación observada y **no** fecha de publicación verificada.
- Cada coincidencia es una pista de revisión, nunca un hallazgo de infracción. No confirma identidad, acusación, sentencia, ni determina riesgo por coincidencia textual. No se descargan artículos ni se reenvían credenciales.
- Los errores HTTP, respuestas no JSON, respuestas deformadas y filas inválidas se reportan como error, conservando posibles evidencias parciales. Una respuesta válida vacía únicamente indica cero coincidencias en esta consulta.
- Una prueba real desde este entorno obtuvo HTTP 503 (21-dic-2026); por ello el servicio no está confirmado operacionalmente hasta que la prueba en GitHub Actions tenga una respuesta válida. No se intentan evadir límites ni controles de acceso.

Ejecutar pruebas sin red: `python -m unittest -v test_betriax_adverse_media`. Para probar disponibilidad real, con el consentimiento que corresponda: `python betriax_public_web.py` (consulta sintética, sin nombre real).
