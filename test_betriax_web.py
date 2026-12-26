"""HTTP integration tests; all requested identities and responses are synthetic."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from unittest import TestCase
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from betriax_web import make_server
from test_betriax_300_cases import request_gleif, request_parent, request_news, write_person_fixture


class WebTests(TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        person_path = Path(self.tmp.name) / "persons.csv"
        write_person_fixture(person_path, "CL")
        self.server = make_server(0, {"CL": {"person_export": str(person_path)}})
        self.thread = Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.server.server_port}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=3)
        self.tmp.cleanup()

    def request(self, path, data=None, headers=None):
        req = Request(self.base + path,
                      data=None if data is None else json.dumps(data).encode(),
                      headers={"Content-Type": "application/json", **(headers or {})})
        with urlopen(req, timeout=5) as r:
            return r.status, r.read()

    def investigate(self, data):
        with patch("betriax_corporate.urlopen", side_effect=request_gleif), \
             patch("betriax_ownership.urlopen", side_effect=request_parent), \
             patch("betriax_public_web.urlopen", side_effect=request_news):
            status, payload = self.request("/api/investigate", data)
        self.assertEqual(status, 200)
        return json.loads(payload)

    def test_health_and_page(self):
        status, body = self.request("/api/health")
        self.assertEqual(json.loads(body)["service"], "betriax-integrated")
        status, body = self.request("/")
        self.assertIn(b"<title>Betriax Compliance</title>", body)
        # Investigations go to the same-origin engine, never through GitHub Actions or a user token.
        self.assertNotIn(b"betriax-github-investigation.yml", body)
        self.assertNotIn(b"github_pat", body)

    def test_company_integrated_three_countries(self):
        for country in ("CL", "PE", "CN"):
            with self.subTest(country=country):
                r = self.investigate({"country": country, "entity": f"Brumaclara 1 {country} [FICTICIA]", "include_news": False})
                self.assertEqual(r["country"], country)
                self.assertTrue(any(e["category"] == "corporate" for e in r["evidence"]))
                self.assertTrue(any(c["status"] == "not_connected" for c in r["coverage"]))
                self.assertFalse(any(c["status"] == "error" for c in r["coverage"]))

    def test_form_of_the_page(self):
        report = {"format": "betriax-actions-report-v1"}
        with patch("betriax_cloud.build_report", return_value=report) as engine:
            status, body = self.request("/api/investigate", {"entity": "Ficticia", "country": "ALL", "subject_type": "ALL", "source_filter": "ALL", "include_news": True, "corporate_domain": "", "procurement_year": ""})
        self.assertEqual((status, json.loads(body)), (200, report))
        self.assertEqual(engine.call_args.kwargs["country"], "ALL")
        self.assertIn(b"Cobertura", self.request("/cobertura.html")[1])

    def test_person_homonyms(self):
        data = {"country": "CL", "entity": "Alex Nebulafaro CL [HOMÓNIMO FICTICIO]", "subject_type": "person", "include_news": False}
        r = self.investigate(data)
        self.assertEqual(r["identity"]["status"], "ambiguous")
        self.assertEqual(r["identity"]["candidate_count"], 5)
        r = self.investigate({**data, "subject_id": "SIM-CL-P046"})
        self.assertEqual(r["identity"]["status"], "identifier_matched")
        self.assertFalse(r["identity"]["identity_verified"])
        self.assertEqual(len(r["evidence"]), 2)

    def test_invalid_and_cross_origin(self):
        for data in ({"country":"AR","entity":"Ficticia"},
                     {"country":"CL","entity":"Ficticia","person_export":"/etc/passwd"},
                     {"country":"PE","entity":"Ficticia","supplier_rut":"SIM"},
                     {"country":"CL","entity":"Ficticia","subject_type":"person","supplier_rut":"SIM"}):
            with self.subTest(data=data), self.assertRaises(HTTPError) as ex:
                self.request("/api/investigate", data)
            self.assertEqual(ex.exception.code, 400)
        with self.assertRaises(HTTPError) as ex:
            self.request("/api/investigate", {"country":"CL","entity":"Ficticia"}, {"Origin":"https://example.invalid"})
        self.assertEqual(ex.exception.code, 403)
        with self.assertRaises(HTTPError) as ex:
            self.request("/api/health", headers={"Host":"example.invalid"})
        self.assertEqual(ex.exception.code, 403)
