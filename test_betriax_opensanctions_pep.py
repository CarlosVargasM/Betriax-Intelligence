import json
import tempfile
import unittest
from pathlib import Path
from betriax_opensanctions_pep import OpenSanctionsPublicOfficeConnector

class PublicOfficeTests(unittest.TestCase):
    def test_three_countries(self):
        for country in ("CL","PE","CN"):
            with self.subTest(country=country), tempfile.TemporaryDirectory() as directory:
                path=Path(directory)/"sample.jsonl"
                rows=[{"id":"person","schema":"Person","properties":{"name":["Synthetic "+country]}},
                      {"id":"post","schema":"Position","properties":{"name":["Synthetic public office"]}},
                      {"id":"occupancy","schema":"Occupancy","properties":{"holder":["person"],"post":["post"],"startDate":["2020-01-01"]}}]
                path.write_text("\n".join(map(json.dumps,rows)),encoding="utf-8")
                connector=OpenSanctionsPublicOfficeConnector(country,path)
                self.assertEqual(len(list(connector.search("Synthetic "+country))),1)
                self.assertFalse(connector.coverage_detail["pep_status_verified"])
                self.assertEqual(len(list(connector.search("Unrelated"))),0)
