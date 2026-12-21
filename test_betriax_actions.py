from unittest import TestCase
from unittest.mock import patch
from betriax_actions import build_report

class ActionsTests(TestCase):
    @classmethod
    def setUpClass(cls):
        from test_betriax_300_cases import run_suite
        cls.suite = run_suite()

    def test_synthetic_report_companies_and_people(self):
        with patch("test_betriax_300_cases.run_suite", return_value=self.suite):
            for case in ("SIM-CL-E001", "SIM-PE-E001", "SIM-CN-E001", "SIM-CL-P046"):
                r = build_report(synthetic_id=case)
                self.assertTrue(r["synthetic"])
                self.assertEqual(r["format"], "betriax-actions-report-v1")
                self.assertEqual(r["validation"]["matched"], 300)
                self.assertEqual(r["validation"]["mismatches"], 0)
                self.assertEqual(r["validation"]["selection"], case)
                self.assertTrue(r["result"]["evidence"])

    def test_reject_unconfirmed_public(self):
        with patch("betriax_actions.investigate") as investigate:
            with self.assertRaises(ValueError):
                build_report("public_company", entity="Ficticia")
            investigate.assert_not_called()

    def test_company_calls_existing_engine(self):
        with patch("betriax_actions.investigate", return_value={"coverage": [], "evidence": []}) as engine:
            r = build_report("public_company", entity="Empresa ficticia", country="PE", confirm_public=True)
            self.assertFalse(r["synthetic"])
            engine.assert_called_once_with("Empresa ficticia", "PE", subject_type="company", include_news=False)
