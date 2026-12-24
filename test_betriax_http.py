import json
import threading
import unittest
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from unittest.mock import patch
from http.server import ThreadingHTTPServer
from betriax_http import Handler

class TransportTests(unittest.TestCase):
    def setUp(self):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = "http://127.0.0.1:" + str(self.server.server_port)

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()

    def post(self, data):
        req = Request(self.base + "/api/investigate", data=json.dumps(data).encode(), headers={"Content-Type": "application/json"})
        with urlopen(req, timeout=5) as response:
            return json.load(response)

    def test_health(self):
        with urlopen(self.base + "/health", timeout=5) as response:
            self.assertEqual(json.load(response), {"status": "ok"})

    def test_html(self):
        with urlopen(self.base + "/", timeout=5) as response:
            self.assertIn(b"/api/investigate", response.read())

    @patch("betriax_http.build_report")
    def test_transport_without_credentials(self, engine):
        engine.return_value = {"format": "betriax-actions-report-v1", "mode": "filtered", "result": {"results": []}}
        data = self.post({"entity": "Example", "country": "ALL", "subject_type": "ALL", "source_filter": "ALL"})
        self.assertEqual(data, engine.return_value)
        self.assertEqual(engine.call_args.kwargs["entity"], "Example")
        self.assertEqual(engine.call_args.kwargs["country"], "ALL")
        self.assertFalse(engine.call_args.kwargs["publish_report"])

    @patch("betriax_http.build_report")
    def test_invalid_input(self, engine):
        with self.assertRaises(HTTPError) as error:
            self.post({"entity": "", "country": "ALL"})
        self.assertEqual(error.exception.code, 400)
        engine.assert_not_called()

    def test_real_gleif(self):
        req = Request(self.base + "/api/investigate", data=json.dumps({"entity":"SCOTIABANK PERÚ S.A.A.","country":"PE","subject_type":"company","source_filter":"gleif"}).encode(), headers={"Content-Type":"application/json"})
        with urlopen(req, timeout=180) as response:
            report = json.load(response)
        self.assertEqual(report["mode"], "filtered")
        items = report["result"]["results"]
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["country"], "PE")
        self.assertTrue(items[0]["coverage"])
        print("Real source coverage:", json.dumps(items[0]["coverage"], ensure_ascii=False))
        self.assertTrue(items[0]["evidence"], "No real evidence returned; inspect source coverage")

if __name__ == "__main__":
    unittest.main()
