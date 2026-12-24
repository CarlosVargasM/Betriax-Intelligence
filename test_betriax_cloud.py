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

if __name__ == "__main__":
    unittest.main()
