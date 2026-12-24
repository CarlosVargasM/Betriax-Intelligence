"""Cloud Run WSGI adapter; deploy behind authenticated ingress."""
import json
import uuid
from betriax_actions import build_report
from betriax_core import COUNTRIES

def application(environ, start_response):
    def respond(status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        start_response(status, [("Content-Type", "application/json; charset=utf-8"),
                                ("Content-Length", str(len(body))), ("Cache-Control", "no-store")])
        return [body]
    path = environ.get("PATH_INFO")
    method = environ.get("REQUEST_METHOD")
    if path == "/api/health" and method == "GET":
        return respond("200 OK", {"status": "ready", "countries": sorted(COUNTRIES)})
    if path != "/api/investigate" or method != "POST":
        return respond("404 Not Found", {"error": "Ruta no disponible"})
    try:
        length = int(environ.get("CONTENT_LENGTH") or 0)
        if not 1 <= length <= 8192:
            raise ValueError()
        data = json.loads(environ["wsgi.input"].read(length))
        if not isinstance(data, dict):
            raise ValueError()
        entity = data.get("entity")
        if not isinstance(entity, str) or not 1 <= len(entity.strip()) <= 180:
            raise ValueError()
        news = data.get("include_news", False)
        if not isinstance(news, bool):
            raise ValueError()
        report = build_report(mode="filtered", entity=entity,
                              country=data.get("country", "ALL"),
                              subject_type=data.get("subject_type", "ALL"),
                              source_filter=data.get("source_filter", "ALL"),
                              include_news=news,
                              report_id=data.get("report_id") or str(uuid.uuid4()),
                              publish_report=False)
    except (ValueError, TypeError, KeyError):
        return respond("400 Bad Request", {"error": "Consulta inválida"})
    except Exception:
        return respond("500 Internal Server Error", {"error": "No se pudo completar la investigación"})
    return respond("200 OK", report)
