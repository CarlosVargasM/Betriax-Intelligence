import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from betriax_integrated import investigate

class PeopleTests(unittest.TestCase):
    def test_person_no_source(self):
        with patch("betriax_integrated.GleifConnector", side_effect=AssertionError("Company connector used")):
            r=investigate("Ficticia", "CL", subject_type="person")
            self.assertEqual(r["identity"]["status"],"no_evidence")
            self.assertTrue(all(c["status"]=="not_connected" for c in r["coverage"]))

    def test_homonyms_and_unassigned_news(self):
        from betriax_core import Evidence
        class News:
            country="CL"; category="news"; name="sim-news"; subject_types={"person"}
            def search(self, entity):
                yield Evidence("CL","news",entity,"https://example.invalid/news","SIM-NEWS",
                               {"identity_verified":False},"2026-12-19T00:00:00Z")
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"people.csv"
            with p.open("w",newline="",encoding="utf-8") as f:
                w=csv.writer(f)
                w.writerow(["country","name","subject_id","category","record_id","source_url","payload"])
                for country, key, rid in [("CL","SIM-A","1"),("CL","SIM-B","2"),("PE","SIM-C","3")]:
                    w.writerow([country,"Nombre Ficticio",key,"public_documents",rid,"https://example.invalid/doc",json.dumps({"identity_verified":True})])
            with patch("betriax_integrated.PublicNews",return_value=News()):
                r=investigate("  NOMBRE FICTICIO  ","CL",subject_type="person",person_export=p,include_news=True)
                self.assertEqual(r["identity"]["status"],"ambiguous")
                self.assertEqual(r["identity"]["candidate_count"],2)
                self.assertFalse(r["identity"]["identity_verified"])
                self.assertEqual(r["identity"]["unassigned_count"],1)
                self.assertTrue(all(not e["payload"]["identity_verified"] for e in r["evidence"]))
                for key in ["SIM-A","SIM-B"]:
                    r=investigate("Nombre Ficticio","CL",subject_type="person",subject_id=key,person_export=p,include_news=True)
                    self.assertEqual(r["identity"]["status"],"identifier_matched")
                    self.assertEqual([e["payload"]["subject_id"] for e in r["evidence"]],[key])
                    self.assertEqual(len(r["unassigned_evidence"]),1)
                r=investigate("Nombre Ficticio","CL",subject_type="person",subject_id="SIM-C",person_export=p)
                self.assertEqual(r["identity"]["status"],"identifier_not_found")
                self.assertEqual(r["evidence"],[])

    def test_malformed_export(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"bad.csv";p.write_text("name\nFicticia\n")
            r=investigate("Ficticia","PE",subject_type="person",person_export=p)
            self.assertEqual(len([c for c in r["coverage"] if c["status"]=="error"]),4)
            self.assertEqual(r["evidence"],[])

if __name__=="__main__":
    unittest.main()
