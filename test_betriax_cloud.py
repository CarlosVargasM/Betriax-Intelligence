import io
import json
import unittest
from unittest.mock import patch
import betriax_cloud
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
        self.assertEqual(result, {**engine.return_value, "storage": "not_configured"})
        self.assertFalse(engine.call_args.kwargs["publish_report"])
        self.assertEqual(engine.call_args.kwargs["mode"], "filtered")

    @patch("betriax_cloud.build_report", side_effect=RuntimeError())
    def test_engine_error(self, engine):
        self.assertEqual(self.call("/api/investigate", "POST", {"entity": "Synthetic"})[0], "500 Internal Server Error")

    @patch("betriax_cloud.build_report")
    def test_cloud_run_refuses_without_identity(self, engine):
        engine.return_value = {"result": {"results": []}}
        query = {"entity": "Synthetic"}
        with patch.dict("os.environ", {"K_SERVICE": "betriax"}):
            self.assertEqual(self.call("/api/investigate", "POST", query)[0], "403 Forbidden")
        with patch.dict("os.environ", {"K_SERVICE": "betriax", "BETRIAX_IAP_AUDIENCE": "service"}):
            # A header without a valid signature is refused by the real verification.
            self.assertEqual(self.call("/api/investigate", "POST", query)[0], "403 Forbidden")
            engine.assert_not_called()
            with patch("betriax_cloud.verify_iap", return_value="synthetic@example.invalid"):
                self.assertEqual(self.call("/api/investigate", "POST", query)[0], "200 OK")

    @patch("betriax_cloud.build_report")
    def test_a_storage_failure_keeps_the_result(self, engine):
        engine.return_value = {"report_id": "7f1d3a52-6c1f-4f0e-9d0a-2b8f4f6f3a11", "result": {"results": []}}
        with patch.dict("os.environ", {"BETRIAX_REPORTS_FOLDER": "folder"}), \
             patch("betriax_drive_store.default_session", side_effect=RuntimeError()):
            status, result = self.call("/api/investigate", "POST", {"entity": "Synthetic"})
        self.assertEqual((status, result["storage"]), ("200 OK", "failed"))

    def test_no_other_origin_is_allowed_by_default(self):
        self.assertEqual(betriax_cloud.ORIGINS, set())

    @patch("betriax_cloud.ORIGINS", {"https://carlosvargasm.github.io"})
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
