import unittest
from unittest.mock import patch
from betriax_integrated_probe import run
class TestProbe(unittest.TestCase):
    @patch("betriax_integrated_probe.investigate")
    def test_only_summary(self,investigate):
        investigate.return_value={"country":"PE","subject_type":"company","entity":"Not published","evidence":[{"payload":{"name":"RAW SECRET"},"source_url":"https://example.invalid"}],"coverage":[{"category":"corporate","status":"queried","source":"Official","unique_records":1},{"category":"news","status":"error","detail":{"http_status":429,"unknown_text":"RAW SECRET"}}]}
        r=run("PE")
        self.assertEqual(r["evidence_count"],1);self.assertFalse(r["full_coverage"])
        self.assertNotIn("RAW SECRET",str(r));self.assertNotIn("Not published",str(r))
        self.assertEqual(r["coverage"][1]["detail_http_status"],429)
        self.assertTrue(investigate.call_args.kwargs["include_sanctions"])
