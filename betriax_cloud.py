"""WSGI adapter for Cloud Run or any container host.

The service serves its own page, so no other web origin may call it unless BETRIAX_ALLOWED_ORIGINS lists it.
On Cloud Run it only investigates for people admitted by Identity-Aware Proxy: BETRIAX_IAP_AUDIENCE holds
the audience of the signed header and, without it, every investigation is refused.
BETRIAX_REPORTS_FOLDER is the private Google Drive folder that keeps the reports; none is kept when empty.
"""
import json
import os
import uuid
from pathlib import Path
from betriax_actions import build_report
from betriax_core import COUNTRIES
from betriax_crypto import screen_request

ORIGINS = {o.strip() for o in os.environ.get("BETRIAX_ALLOWED_ORIGINS", "").split(",") if o.strip()}


SECURITY = [("X-Content-Type-Options", "nosniff"), ("Referrer-Policy", "no-referrer"), ("X-Frame-Options", "DENY"),
            ("Strict-Transport-Security", "max-age=31536000")]


def verify_iap(token, audience):
    """Return the address of the person signed by Identity-Aware Proxy; an invalid signature raises ValueError."""
    from google.auth.exceptions import GoogleAuthError
    from google.auth.transport.requests import Request
    from google.oauth2 import id_token
    try:
        claims = id_token.verify_token(token, Request(), audience=audience, certs_url="https://www.gstatic.com/iap/verify/public_key")
    except GoogleAuthError as exc:
        raise ValueError(str(exc)) from None
    if claims.get("iss") != "https://cloud.google.com/iap" or not claims.get("email"):
        raise ValueError("Identidad no válida")
    return claims["email"]


def authorized(environ):
    audience = os.environ.get("BETRIAX_IAP_AUDIENCE")
    if not audience:
        # K_SERVICE is set by Cloud Run: there the engine never works without identity.
        return not os.environ.get("K_SERVICE")
    try:
        return bool(verify_iap(environ.get("HTTP_X_GOOG_IAP_JWT_ASSERTION", ""), audience))
    except Exception:  # Anything that prevents the check, a missing library included, denies access.
        return False


def keep(report):
    """Save the report when a private folder is configured; a failure never hides the result."""
    folder = os.environ.get("BETRIAX_REPORTS_FOLDER")
    if not folder:
        return "not_configured"
    try:
        from betriax_drive_store import default_session, save
        save(json.dumps(report, ensure_ascii=False).encode("utf-8"), report["report_id"], folder, default_session())
        return "saved"
    except Exception as exc:
        print("report storage failed:", type(exc).__name__, flush=True)
        return "failed"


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
                                ("Content-Length", str(len(body))), ("Cache-Control", "no-store")] + SECURITY + cors)
        return [body]
    path = environ.get("PATH_INFO")
    method = environ.get("REQUEST_METHOD")
    if method == "GET" and path in ("/", "/index.html", "/finance.html", "/cobertura.html", "/crypto.html", "/betriax_file_integrity.js"):
        name = "index.html" if path == "/" else path[1:]
        body = Path(__file__).with_name(name).read_bytes()
        if name == "index.html":
            body = body.replace(b'<a id="cryptoNav" hidden', b'<a id="cryptoNav"', 1)
        content_type = "application/javascript" if name.endswith(".js") else "text/html"
        start_response("200 OK", [("Content-Type", content_type + "; charset=utf-8"), ("Content-Length", str(len(body)))] + SECURITY)
        return [body]
    if path == "/api/health" and method == "GET":
        return respond("200 OK", {"status": "ready", "crypto_enabled": True, "countries": sorted(COUNTRIES)})
    if path in ("/api/investigate", "/api/crypto/screen") and method == "OPTIONS" and cors:
        start_response("204 No Content", cors + [("Access-Control-Allow-Methods", "POST"), ("Access-Control-Allow-Headers", "Content-Type"), ("Access-Control-Max-Age", "3600")])
        return [b""]
    if path not in ("/api/investigate", "/api/crypto/screen") or method != "POST":
        return respond("404 Not Found", {"error": "Ruta no disponible"})
    if not authorized(environ):
        return respond("403 Forbidden", {"error": "Acceso no autorizado"})
    try:
        length = int(environ.get("CONTENT_LENGTH") or 0)
        if length < 1:
            raise ValueError()
        data = json.loads(environ["wsgi.input"].read(length))
        report = screen_request(data) if path == "/api/crypto/screen" else investigate_request(data)
    except (ValueError, TypeError, KeyError):
        return respond("400 Bad Request", {"error": "Consulta inválida"})
    except Exception:
        return respond("500 Internal Server Error", {"error": "No se pudo completar la investigación"})
    return respond("200 OK", {**report, "storage": keep(report)})
