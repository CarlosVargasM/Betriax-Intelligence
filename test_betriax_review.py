import unittest
from betriax_review import build_review
class ReviewTest(unittest.TestCase):
    def report(self):
        return {"subject_type":"company","evidence":[{"category":"sanctions","entity":"Fictional","record_id":"SIM-1","source_url":"https://example.org/r","retrieved_at":"2026-12-21T12:00:00+00:00","payload":{"identity_verified":False}}],"coverage":[{"category":"sanctions","source":"Example","status":"queried","records":1},{"category":"sanctions","source":"Another","status":"error","records":0},{"category":"evidence_graph","status":"not_connected"}]}
    def test_review_keeps_uncertainty(self):
        r=build_review(self.report());s=next(x for x in r["review_checklist"]["items"] if x["categories"]==["sanctions"])
        self.assertEqual(s["coverage"],"incomplete");self.assertEqual(s["errors"],1);self.assertEqual(len(s["evidence_references"]),1)
        self.assertEqual(r["evidence_index"]["count"],1);self.assertEqual(r["retrieval_timeline"]["events"][0]["record_id"],"SIM-1")
        self.assertEqual(r["coverage"][-1]["status"],"derived")
        self.assertEqual(len(r["evidence"]),1)
    def test_no_person_review(self):
        r=self.report();r["subject_type"]="person";self.assertNotIn("review_checklist",build_review(r))
    def test_empty_check_not_clearance(self):
        r=self.report();r["evidence"]=[];r["coverage"]=[{"category":"sanctions","source":"Example","status":"queried","records":0}]
        s=next(x for x in build_review(r)["review_checklist"]["items"] if x["categories"]==["sanctions"])
        self.assertIn("not proof",s["action"]);self.assertEqual(s["coverage"],"bounded_sources_checked")
