import unittest
from unittest.mock import patch
from betriax_core import Evidence, CATEGORIES
from betriax_integrated import investigate

class Connector:
    def __init__(self,country,category="corporate"):
        self.country=country
        self.category=category
        self.name=category
    def search(self,entity):
        record=Evidence(self.country,self.category,entity,"https://example.org/record","1",{},"2026-12-19T00:00:00+00:00")
        yield record
        yield record

class IntegratedTests(unittest.TestCase):
    @patch("betriax_integrated.GleifConnector",side_effect=Connector)
    @patch("betriax_integrated.OwnershipConnector",side_effect=lambda c: Connector(c,"beneficial_ownership"))
    def test_integration(self,ownership,corporate):
        for country in ("CL","PE","CN"):
            result=investigate("Test Company",country,include_news=False)
            self.assertEqual(len(result["evidence"]),2)
            self.assertEqual({r["country"] for r in result["evidence"]},{country})
            self.assertEqual({r["category"] for r in result["coverage"] if r["status"]=="not_connected"},(CATEGORIES - {"corporate","beneficial_ownership","evidence_graph"}))
            self.assertTrue(all(r["source_url"].startswith("https://") for r in result["evidence"]))
    def test_invalid_country(self):
        with self.assertRaises(ValueError):
            investigate("Test Company","US")

if __name__=="__main__":
    unittest.main()
