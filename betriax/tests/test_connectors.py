import unittest
from betriax.connectors import lookup, ingest
from betriax.engine import Engine

class ConnectorTests(unittest.TestCase):
    def test_lookup(self):
        self.assertEqual(lookup("PE","TEST").source,"SUNAT")
        self.assertEqual(lookup("CN","TEST").mode,"manual")
    def test_unsupported(self):
        with self.assertRaises(ValueError):
            lookup("XX","TEST")
    def test_ingest(self):
        e=Engine()
        try:
            entity=e.company("Synthetic","PE","TEST")
            ingest(e,entity,"Synthetic claim","https://example.org")
            self.assertEqual(e.assessment(entity)["evidence_counts"],{"unverified":1})
        finally:
            e.close()
