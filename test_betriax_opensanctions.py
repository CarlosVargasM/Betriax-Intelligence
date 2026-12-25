import json
import tempfile
import unittest
from pathlib import Path
from betriax_opensanctions import OpenSanctionsConnector

class OpenSanctionsTests(unittest.TestCase):
    def test_candidates_and_deduplication(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/"entities.jsonl"
            row = {"id":"synthetic-1","schema":"Company","properties":{"name":["Example Ltd"],"alias":["Example Alias"],"topics":["sanction"]}}
            other = dict(row,id="synthetic-2",properties={"name":["Example Ltd"],"topics":["other"]})
            path.write_text("\n".join(json.dumps(x) for x in [row,row,other]),encoding="utf-8")
            connector = OpenSanctionsConnector("CL",path)
            self.assertEqual(len(list(connector.search("example alias"))),1)
            self.assertEqual(connector.coverage_detail["matching_designations"],1)
            self.assertEqual(len(list(connector.search("unrelated"))),0)
    def test_empty_export(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/"empty.jsonl"
            path.touch()
            with self.assertRaises(ValueError):
                list(OpenSanctionsConnector("PE",path).search("Example"))

    def test_source_overlap(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/"sample.jsonl"
            base = {"schema":"Company","properties":{"name":["Example Ltd"],"topics":["sanction"]}}
            rows = [dict(base,id="old",datasets=["us_ofac_sdn"]),
                    dict(base,id="mixed",datasets=["us_ofac_sdn","new_source"])]
            path.write_text("\n".join(map(json.dumps,rows)),encoding="utf-8")
            connector = OpenSanctionsConnector("CL",path)
            self.assertEqual(len(list(connector.search("Example Ltd"))),1)
            self.assertEqual(connector.coverage_detail["overlapping_records_skipped"],1)

    def test_more_than_100_matches(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/"sample.jsonl"
            base={"schema":"Company","properties":{"name":["Synthetic Ltd"],"topics":["sanction"]}}
            path.write_text("\n".join(json.dumps(dict(base,id=str(i))) for i in range(101)))
            connector=OpenSanctionsConnector("CL",path)
            self.assertEqual(len(list(connector.search("Synthetic Ltd"))),101)
            self.assertEqual(connector.coverage_detail["status"],"completed")
