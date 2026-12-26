"""WSGI adapter for Cloud Run or any container host.

BETRIAX_ALLOWED_ORIGINS lists the web origins allowed to call the engine from a browser.
"""
import json
import os
import uuid
from pathlib import Path
from betriax_actions import build_report
from betriax_core import COUNTRIES

ORIGINS = {o.strip() for o in os.environ.get("BETRIAX_ALLOWED_ORIGINS", "https://carlosvargasm.github.io").split(",") if o.strip()}


def investigate_request(data):
    """Run the investigation asked by the web form; invalid input raises ValueError or TypeError."""
    if not isinstance(data, dict):
        raise ValueError()
    entity = data.get("entity")
    news = data.get("include_news", False)
    if not isinstance(entity, str) or not entity.strip() or not isinstance(news, bool):
        raise ValueError()
    return build_report(mode="filtered", entity=entity, country=data.get("country", "ALL"),
                        subject_type=data.get("subject_type", "ALL"), source_filter=data.get("source_filter", "ALL"),
                        include_news=news, corporate_domain=data.get("corporate_domain", ""),
                        procurement_year=data.get("procurement_year", ""),
                        report_id=data.get("report_id") or str(uuid.uuid4()), publish_report=False)


def application(environ, start_response):
    origin = environ.get("HTTP_ORIGIN")
    cors = [("Access-Control-Allow-Origin", origin), ("Vary", "Origin")] if origin in ORIGINS else []
    def respond(status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        start_response(status, [("Content-Type", "application/json; charset=utf-8"),
                                ("Content-Length", str(len(body))), ("Cache-Control", "no-store")] + cors)
        return [body]
    path = environ.get("PATH_INFO")
    method = environ.get("REQUEST_METHOD")
    if method == "GET" and path in ("/", "/index.html", "/finance.html", "/cobertura.html", "/betriax_file_integrity.js"):
        name = "index.html" if path == "/" else path[1:]
        body = Path(__file__).with_name(name).read_bytes()
        content_type = "application/javascript" if name.endswith(".js") else "text/html"
        start_response("200 OK", [("Content-Type", content_type + "; charset=utf-8"), ("Content-Length", str(len(body)))])
        return [body]
    if path == "/api/health" and method == "GET":
        return respond("200 OK", {"status": "ready", "countries": sorted(COUNTRIES)})
    if path == "/api/investigate" and method == "OPTIONS" and cors:
        start_response("204 No Content", cors + [("Access-Control-Allow-Methods", "POST"), ("Access-Control-Allow-Headers", "Content-Type"), ("Access-Control-Max-Age", "3600")])
        return [b""]
    if path != "/api/investigate" or method != "POST":
        return respond("404 Not Found", {"error": "Ruta no disponible"})
    try:
        length = int(environ.get("CONTENT_LENGTH") or 0)
        if length < 1:
            raise ValueError()
        report = investigate_request(json.loads(environ["wsgi.input"].read(length)))
    except (ValueError, TypeError, KeyError):
        return respond("400 Bad Request", {"error": "Consulta inválida"})
    except Exception:
        return respond("500 Internal Server Error", {"error": "No se pudo completar la investigación"})
    return respond("200 OK", report)
