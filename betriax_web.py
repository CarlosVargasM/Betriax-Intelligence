"""Local web adapter for the existing Betriax evidence engine.

Run on loopback only. This is not a production Internet-facing service.
Configured export paths are set by the local operator, not web requests.
"""
import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from betriax_cloud import investigate_request
from betriax_core import COUNTRIES
from betriax_crypto import screen_request
from betriax_integrated import investigate

ROOT = Path(__file__).resolve().parent
COMPANY_CONFIG = {"registry_export", "judicial_export", "procurement_export",
                  "procurement_ocids", "procurement_notices", "procurement_supplier_id"}
PERSON_CONFIG = {"person_export", "official_role_export"}


def run_investigation(data, sources):
    if not isinstance(data, dict) or set(data) - {"entity", "country", "subject_type", "include_news", "supplier_rut", "subject_id"}:
        raise ValueError("Solicitud inválida")
    entity, country = data.get("entity"), data.get("country")
    kind = data.get("subject_type", "company")
    news = data.get("include_news", kind == "company")
    if not isinstance(entity, str) or not entity.strip():
        raise ValueError("Nombre inválido")
    if not isinstance(country, str) or country not in COUNTRIES or kind not in ("company", "person") or not isinstance(news, bool):
        raise ValueError("País, tipo o noticias inválidos")
    for key in ("supplier_rut", "subject_id"):
        item = data.get(key)
        if item is not None and (not isinstance(item, str) or not item.strip()):
            raise ValueError("Identificador inválido")
    if (kind == "person" and data.get("supplier_rut") is not None) or (kind == "company" and data.get("subject_id") is not None):
        raise ValueError("Identificador incompatible con el tipo")
    if country != "CL" and data.get("supplier_rut") is not None:
        raise ValueError("RUT de proveedor solo para Chile")
    allowed = COMPANY_CONFIG if kind == "company" else PERSON_CONFIG
    config = {k: v for k, v in sources.get(country, {}).items() if k in allowed}
    return investigate(entity.strip(), country, supplier_rut=data.get("supplier_rut"),
                       subject_type=kind, subject_id=data.get("subject_id"),
                       include_news=news, **config)


class Handler(BaseHTTPRequestHandler):
    server_version = "BetriaxLocal/1.0"

    def log_message(self, fmt, *args):
        # Avoid recording investigation names or identifiers in server logs.
        pass

    def respond(self, status, payload, content_type="application/json; charset=utf-8"):
        if not isinstance(payload, bytes):
            payload = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        self.wfile.write(payload)

    def valid_host(self):
        # Reject DNS rebinding and cross-site form submissions to loopback.
        allowed = {"127.0.0.1:" + str(self.server.server_port),
                   "localhost:" + str(self.server.server_port)}
        return self.headers.get("Host") in allowed

    def do_GET(self):
        if not self.valid_host():
            return self.respond(403, {"error": "Host no permitido"})
        path = urlsplit(self.path).path
        if path == "/api/health":
            return self.respond(200, {"service": "betriax-integrated", "status": "ready", "crypto_enabled": True,
                                      "countries": sorted(COUNTRIES)})
        if path in ("/", "/index.html"):
            body = (ROOT / "index.html").read_bytes().replace(b'<a id="cryptoNav" hidden', b'<a id="cryptoNav"', 1)
            return self.respond(200, body, "text/html; charset=utf-8")
        if path in ("/finance.html", "/cobertura.html", "/crypto.html"):
            return self.respond(200, (ROOT / path[1:]).read_bytes(), "text/html; charset=utf-8")
        if path == "/betriax_file_integrity.js":
            return self.respond(200, (ROOT / path[1:]).read_bytes(), "application/javascript; charset=utf-8")
        self.respond(404, {"error": "Ruta no disponible"})

    def reject(self, status, body):
        """Read what was sent before answering: Windows discards the answer when the connection is closed with unread data."""
        try:
            self.connection.settimeout(2)
            self.rfile.read(min(max(int(self.headers.get("Content-Length", "0")), 0), 65536))
        except (ValueError, OSError):
            pass
        self.respond(status, body)

    def do_POST(self):
        if not self.valid_host():
            return self.reject(403, {"error": "Host no permitido"})
        if self.headers.get("Origin") not in {None, "http://" + self.headers["Host"]}:
            return self.reject(403, {"error": "Origen no permitido"})
        if self.path not in ("/api/investigate", "/api/crypto/screen"):
            return self.reject(404, {"error": "Ruta no disponible"})
        if self.headers.get_content_type() != "application/json":
            return self.reject(415, {"error": "Se requiere JSON"})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length < 1:
                raise ValueError("Tamaño inválido")
            data = json.loads(self.rfile.read(length))
            # The form of the page asks for a consolidated report; other clients ask for one country.
            web_form = isinstance(data, dict) and "source_filter" in data
            result = (screen_request(data) if self.path == "/api/crypto/screen" else
                      investigate_request(data) if web_form else run_investigation(data, self.server.sources))
        except (ValueError, UnicodeError, TypeError, KeyError):
            return self.respond(400, {"error": "Consulta inválida. Revise los campos."})
        except Exception:
            return self.respond(500, {"error": "No se pudo completar la investigación"})
        self.respond(200, result)


def make_server(port=8765, sources=None):
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.sources = sources or {}
    return server


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--sources", type=Path, help="JSON local de exportaciones oficiales autorizadas")
    args = parser.parse_args()
    sources = json.loads(args.sources.read_text(encoding="utf-8")) if args.sources else {}
    if not isinstance(sources, dict) or any(c not in COUNTRIES or not isinstance(v, dict) or set(v) - (COMPANY_CONFIG | PERSON_CONFIG) for c, v in sources.items()):
        parser.error("Configuración de fuentes inválida")
    with make_server(args.port, sources) as server:
        print(f"Betriax Compliance: http://127.0.0.1:{server.server_port}", flush=True)
        server.serve_forever()
