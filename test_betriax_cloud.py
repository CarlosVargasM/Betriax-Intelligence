import io
import json
import unittest
from unittest.mock import patch
from betriax_cloud import application

class CloudAdapterTests(unittest.TestCase):
    def call(self, path, method="GET", payload=None):
        raw = json.dumps(payload).encode() if payload is not None else b""
        status = []
        body = application({"PATH_INFO": path, "REQUEST_METHOD": method,
                            "CONTENT_LENGTH": str(len(raw)), "wsgi.input": io.BytesIO(raw)},
                           lambda s, h: status.append(s))
        return status[0], json.loads(b"".join(body))

    def test_health(self):
        status, result = self.call("/api/health")
        self.assertEqual(status, "200 OK")
        self.assertEqual(result["status"], "ready")

    def test_invalid(self):
        self.assertEqual(self.call("/api/investigate", "POST", {"entity": ""})[0], "400 Bad Request")

    @patch("betriax_cloud.build_report")
    def test_direct_engine(self, engine):
        engine.return_value = {"result": {"results": []}}
        status, result = self.call("/api/investigate", "POST", {"entity": "Synthetic", "country": "CL", "subject_type": "company"})
        self.assertEqual(status, "200 OK")
        self.assertEqual(result, engine.return_value)
        self.assertFalse(engine.call_args.kwargs["publish_report"])
        self.assertEqual(engine.call_args.kwargs["mode"], "filtered")

    @patch("betriax_cloud.build_report", side_effect=RuntimeError())
    def test_engine_error(self, engine):
        self.assertEqual(self.call("/api/investigate", "POST", {"entity": "Synthetic"})[0], "500 Internal Server Error")

    def test_cors_only_for_allowed_origins(self):
        def headers(method, origin):
            seen = {}
            application({"PATH_INFO": "/api/investigate", "REQUEST_METHOD": method, "HTTP_ORIGIN": origin, "wsgi.input": io.BytesIO()},
                        lambda s, h: seen.update(h, status=s))
            return seen
        allowed = headers("OPTIONS", "https://carlosvargasm.github.io")
        self.assertEqual(allowed["status"], "204 No Content")
        self.assertEqual(allowed["Access-Control-Allow-Origin"], "https://carlosvargasm.github.io")
        self.assertEqual(headers("POST", "https://carlosvargasm.github.io")["Access-Control-Allow-Origin"], "https://carlosvargasm.github.io")
        other = headers("OPTIONS", "https://example.invalid")
        self.assertEqual(other["status"], "404 Not Found")
        self.assertNotIn("Access-Control-Allow-Origin", other)

if __name__ == "__main__":
    unittest.main()
