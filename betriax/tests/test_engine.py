import unittest
import sqlite3
from betriax.engine import Engine

class EngineTests(unittest.TestCase):
    def setUp(self):
        self.e=Engine()
        self.a=self.e.company("Synthetic A","PE","TEST-1")
        self.b=self.e.company("Synthetic B","CN","TEST-2")
    def tearDown(self):
        self.e.close()
    def test_identity(self):
        self.assertEqual(self.a,self.e.company("Alternate name","pe","TEST-1"))
        self.assertNotEqual(self.a,self.b)
    def test_graph(self):
        ev=self.e.evidence(self.a,"Synthetic commercial relationship","https://example.org")
        self.e.relate(self.a,self.b,"trade_partner",ev)
        self.assertEqual(len(self.e.graph()["edges"]),1)
        self.assertIsNone(self.e.assessment(self.a)["risk_score"])
    def test_wrong_evidence(self):
        ev=self.e.evidence(self.b,"Synthetic claim","https://example.org")
        with self.assertRaises(ValueError):
            self.e.relate(self.a,self.b,"trade_partner",ev)
    def test_invalid_status(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.e.evidence(self.a,"Claim","https://example.org","invented")
