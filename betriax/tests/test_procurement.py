import unittest
from unittest.mock import patch
from betriax.procurement import chile_lookup,supplier_awards

class ProcurementTest(unittest.TestCase):
    def test_missing_ticket(self):
        with patch.dict("os.environ",{},clear=True):
            self.assertEqual(chile_lookup("licitaciones",{})["status"],"credential_required")
    def test_exact_match(self):
        a={"id":"a","suppliers":[{"id":"CL-1"}],"value":{"amount":10,"currency":"CLP"}}
        r={"ocid":"o","id":"r","awards":[a]}
        p={"uri":"https://example.org","releases":[r,r]}
        self.assertEqual(len(supplier_awards(p,"CL-1")),1)
        self.assertEqual(supplier_awards(p,"CL-2"),[])
