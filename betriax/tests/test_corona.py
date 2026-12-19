import json
import unittest
from pathlib import Path
from betriax.engine import Engine
from betriax.due_diligence import JudicialCase, recipient_coverage

class CoronaAcceptance(unittest.TestCase):
    def test_documented_cases(self):
        data=json.loads((Path(__file__).resolve().parents[1]/"fixtures/corona.json").read_text())
        c=data["company"]
        e=Engine()
        try:
            ident=e.company(c["name"],c["country"],c["registry_id"])
            for case in data["cases"]:
                JudicialCase(c["country"],case["case_id"],c["registry_id"],case["stage"],case["source"],case["observed"])
                e.evidence(ident,case["case_id"]+": "+case["claim"],case["source"])
            self.assertEqual(len(e.graph()["evidence"]),2)
            self.assertEqual(data["beneficial_owner_status"],"unknown")
            self.assertEqual(recipient_coverage({})["payee"]["status"],"unknown")
        finally:
            e.close()
