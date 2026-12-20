import unittest
from betriax_core import Engine, Evidence, CATEGORIES

class Connector:
    country = "CL"
    category = "corporate"
    name = "synthetic-test"
    def search(self, entity):
        record = Evidence("CL", self.category, entity, "https://example.org/test", "1", {"synthetic": True}, "2026-12-19T00:00:00+00:00")
        return [record, record]

class Broken(Connector):
    name = "synthetic-error"
    def search(self, entity):
        raise RuntimeError("test")

class CoreTests(unittest.TestCase):
    def test_deduplication(self):
        result = Engine([Connector()]).investigate("Test Company", "CL")
        self.assertEqual(len(result["evidence"]), 1)
        self.assertEqual(len(result["coverage"]), len(CATEGORIES))
        self.assertEqual(result["coverage"][0]["records"], 2)
        self.assertEqual(result["coverage"][0]["unique_records"], 1)
    def test_error(self):
        result = Engine([Broken()]).investigate("Test Company", "CL")
        self.assertEqual(result["coverage"][0]["status"], "error")
    def test_missing(self):
        result = Engine().investigate("Test Company", "PE")
        self.assertTrue(all(x["status"] == "not_connected" for x in result["coverage"]))
    def test_country(self):
        with self.assertRaises(ValueError):
            Engine().investigate("Test Company", "US")
    def test_country_filter(self):
        self.assertEqual(Engine([Connector()]).investigate("Test Company", "CN")["evidence"], [])

if __name__ == "__main__":
    unittest.main()
