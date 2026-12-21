"""Synthetic fixtures only: live access to SBS is not asserted by these tests."""
from email.message import Message
from io import BytesIO
from unittest.mock import patch
from urllib.error import HTTPError
import unittest

from betriax_core import Engine
from betriax_peru_sbs import PeruSBSConnector, SBS_URL, check_sbs_listing

HTML = """<html><body>
<h4>Bancos</h4><ul>
<li><a href="#">BANCO EJEMPLO PERÚ</a></li>
<li>BANCO EJEMPLO DEL SUR</li>
<li>BANCO FICTICIO S.A.</li>
</ul>
<h4>Financieras</h4><ul><li>FINANCIERA INVENTADA</li></ul>
<h4>Cajas municipales de ahorro y crédito</h4><ul><li>CAJA MUNICIPAL FICTICIA</li></ul>
<h4>Cajas rurales de ahorro y crédito</h4><ul><li>CAJA RURAL INVENTADA</li></ul>
<h4>Cooperativas de ahorro y crédito - Coopac</h4><ul><li>COOPERATIVA FICTICIA</li></ul>
</body></html>"""


class Response(BytesIO):
    def __init__(self, html=HTML):
        super().__init__(html.encode())
        self.headers = Message()
        self.headers["Content-Type"] = "text/html; charset=utf-8"

    def geturl(self):
        return SBS_URL


class PeruSBSTests(unittest.TestCase):
    def test_legal_suffix_and_accent_normalization(self):
        with patch("betriax_peru_sbs.urlopen", return_value=Response()) as request:
            result = list(PeruSBSConnector().search("Banco Ejemplo Perú S.A.A."))
        self.assertEqual(len(result), 1)
        item = result[0]
        self.assertEqual(item.entity, "BANCO EJEMPLO PERÚ")
        self.assertEqual(item.source_url, SBS_URL)
        self.assertFalse(item.payload["identity_verified"])
        self.assertEqual(item.payload["query_match"], "normalized_label_exact")
        self.assertEqual(item.payload["listed_category"], "Bancos")
        self.assertEqual(item.payload["candidate_count"], 1)
        self.assertEqual(request.call_args.args[0].full_url, SBS_URL)

    def test_abbreviated_multiple_are_candidates(self):
        with patch("betriax_peru_sbs.urlopen", return_value=Response()):
            records = list(PeruSBSConnector().search("Ejemplo"))
        self.assertEqual(len(records), 2)
        self.assertTrue(all(r.payload["candidate_count"] == 2 for r in records))
        self.assertTrue(all(not r.payload["identity_verified"] for r in records))
        self.assertTrue(all(r.payload["query_match"] == "normalized_label_candidate" for r in records))

    def test_coopac_not_public_deposit_scope(self):
        with patch("betriax_peru_sbs.urlopen", return_value=Response()):
            records = list(PeruSBSConnector().search("Cooperativa Ficticia"))
        self.assertEqual(records, [])

    def test_generic_query_no_false_candidate(self):
        with patch("betriax_peru_sbs.urlopen", return_value=Response()):
            records = list(PeruSBSConnector().search("Banco"))
        self.assertEqual(records, [])

    def test_health_probe_reports_only_counts(self):
        with patch("betriax_peru_sbs.urlopen", return_value=Response()):
            report = check_sbs_listing()
        self.assertEqual(report["status"], "queried")
        self.assertEqual(report["rows"], 6)
        self.assertEqual(report["groups"]["Bancos"], 3)
        self.assertNotIn("EJEMPLO", str(report))
        with patch("betriax_peru_sbs.urlopen", side_effect=HTTPError(SBS_URL, 503, "Unavailable", {}, None)):
            failure = check_sbs_listing()
        self.assertEqual(failure["status"], "error")
        self.assertEqual(failure["http_status"], 503)

    def test_coverage_distinguishes_no_match_from_failure(self):
        engine = Engine([PeruSBSConnector()])
        with patch("betriax_peru_sbs.urlopen", return_value=Response()):
            no_match = engine.investigate("Empresa Ausente", "PE")
        self.assertEqual(no_match["coverage"][0]["status"], "queried")
        self.assertEqual(no_match["coverage"][0]["records"], 0)
        with patch("betriax_peru_sbs.urlopen", return_value=Response("<html>Servicio no disponible</html>")):
            broken = engine.investigate("Banco Ejemplo", "PE")
        self.assertEqual(broken["coverage"][0]["status"], "error")
        self.assertEqual(broken["coverage"][0]["error_type"], "ValueError")
        with patch("betriax_peru_sbs.urlopen", side_effect=HTTPError(SBS_URL, 503, "Unavailable", {}, None)):
            inaccessible = engine.investigate("Banco Ejemplo", "PE")
        self.assertEqual(inaccessible["coverage"][0]["status"], "error")
        self.assertEqual(inaccessible["coverage"][0]["error_type"], "HTTPError")


if __name__ == "__main__":
    unittest.main()
