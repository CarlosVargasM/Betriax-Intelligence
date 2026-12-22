import io,json,unittest
from unittest.mock import patch
from betriax_core import Engine
from betriax_corporate import GleifConnector
from urllib.parse import parse_qs,urlsplit

class AliasTests(unittest.TestCase):
    def test_alternate_native_name(self):
        def response(req,**kw):
            q=parse_qs(urlsplit(req.full_url).query)
            row={"id":"12345678901234567890","attributes":{"entity":{"legalName":{"name":"虚构公司股份有限公司"},"legalAddress":{"country":"CN"},"otherNames":[{"name":"Fictional Company","type":"ALTERNATIVE_LANGUAGE_LEGAL_NAME"}]}}}
            return io.BytesIO(json.dumps({"data":[row] if "filter[entity.otherNames.name]" in q else [],"links":{"next":None}}).encode())
        with patch("betriax_corporate.urlopen",side_effect=response) as mock:
            r=Engine([GleifConnector("CN")]).investigate("Fictional Company","CN")
        self.assertEqual(mock.call_count,2)
        self.assertEqual(len(r["evidence"]),1)
        self.assertFalse(r["evidence"][0]["payload"]["betriax_name_match"]["identity_verified"])
        self.assertEqual(r["coverage"][0]["detail"]["match_field"],"entity.otherNames.name")
    def test_unrelated_alternate_excluded(self):
        row={"id":"12345678901234567890","attributes":{"entity":{"legalName":{"name":"虚构公司股份有限公司"},"legalAddress":{"country":"CN"},"otherNames":[{"name":"Not Requested"}]}}}
        with patch("betriax_corporate.urlopen",side_effect=lambda req,**kw:io.BytesIO(json.dumps({"data": [] if "legalName" in req.full_url else [row]}).encode())):
            r=Engine([GleifConnector("CN")]).investigate("Fictional Company","CN")
        self.assertEqual(r["evidence"],[])
        self.assertEqual(r["coverage"][0]["status"],"queried")
