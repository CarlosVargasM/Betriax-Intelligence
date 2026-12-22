import unittest
from betriax_upstream_inventory import inventory,REVISION
class TestInventory(unittest.TestCase):
    def test_complete_static_metadata(self):
        tree="a"*40
        def fetch(path):
            if "/commits/" in path:return {"sha":REVISION,"tree":{"sha":tree}}
            return {"sha":tree,"truncated":False,"tree":[{"type":"blob","path":"plugins/example.yaml","sha":"b"*40,"size":40},{"type":"blob","path":"README.md","sha":"c"*40,"size":1}]}
        r=inventory(fetch);self.assertEqual(r["blob_count"],2);self.assertEqual(len(r["plugin_spec_files"]),1);self.assertTrue(r["tree_complete"])
    def test_truncated_never_claimed_complete(self):
        tree="a"*40
        def fetch(path):
            return {"sha":REVISION,"tree":{"sha":tree}} if "/commits/" in path else {"sha":tree,"truncated":True,"tree":[]}
        with self.assertRaises(ValueError):inventory(fetch)
