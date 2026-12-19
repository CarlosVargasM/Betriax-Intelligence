import unittest
import json
from betriax.evidence import Evidence, report

class EvidenceTest(unittest.TestCase):
    def test_default(self):
        e=Evidence("Synthetic company","Registration","https://example.org","2026-12-19")
        self.assertEqual(json.loads(report([e]))["verified"],0)
    def test_bad_source(self):
        with self.assertRaises(ValueError):
            Evidence("Synthetic company","Registration","file:///tmp/x","2026-12-19")
