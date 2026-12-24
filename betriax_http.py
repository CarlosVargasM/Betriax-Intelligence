"""HTTP transport for the existing Betriax investigation engine."""
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from uuid import uuid4
from betriax_actions import build_report

ROOT = Path(__file__).resolve().parent

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, status, data, content_type="application/json"):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8") if content_type == "application/json" else data
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/health":
            self.reply(200, {"status": "ok"})
        elif self.path.split("?")[0] in ("/", "/index.html"):
            self.reply(200, (ROOT / "index.html").read_bytes(), "text/html; charset=utf-8")
        else:
            self.reply(404, {"error": "Ruta no encontrada"})

    def do_POST(self):
        if self.path != "/api/investigate":
            self.reply(404, {"error": "Ruta no encontrada"})
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 16384:
                raise ValueError("Solicitud inválida")
            data = json.loads(self.rfile.read(size))
            entity = data.get("entity", "").strip()
            country = data.get("country", "ALL")
            subject = data.get("subject_type", "ALL")
            source = data.get("source_filter", "ALL")
            if not 1 <= len(entity) <= 180 or country not in ("ALL", "CL", "PE", "CN"):
                raise ValueError("Nombre o país inválido")
            report = build_report(mode="filtered", entity=entity, country=country,
                                  subject_type=subject, source_filter=source,
                                  include_news=data.get("include_news") is True,
                                  report_id=str(uuid4()), publish_report=False)
            self.reply(200, report)
        except (ValueError, TypeError, AttributeError):
            self.reply(400, {"error": "Parámetros de investigación inválidos"})
        except Exception:
            self.reply(500, {"error": "El motor no pudo completar la investigación"})

if __name__ == "__main__":
    ThreadingHTTPServer((os.environ.get("HOST", "127.0.0.1"), int(os.environ.get("PORT", "8080"))), Handler).serve_forever()
