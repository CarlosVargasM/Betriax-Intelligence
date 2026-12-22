import unittest
from urllib.error import HTTPError
from betriax_rdap import CorporateRDAPConnector,BOOTSTRAP,select_base
from betriax_core import Engine
class Test(unittest.TestCase):
    def test_metadata_only(self):
        def fetch(url):
            if url==BOOTSTRAP:return {"services":[[["org"],["https://rdap.example.org/"]]]}
            return {"objectClassName":"domain","ldhName":"EXAMPLE.ORG","status":["active","untrusted field"],"events":[{"eventAction":"registration","eventDate":"2020-01-01T00:00:00Z","eventActor":"SECRET"}],"entities":[{"vcardArray":["SECRET"]}],"links":[{"href":"http://127.0.0.1"}]}
        r=Engine([CorporateRDAPConnector("CL","example.org",fetch)]).investigate("Empresa Ficticia","CL")
        self.assertEqual(len(r["evidence"]),1);v=r["evidence"][0]["payload"];self.assertEqual(v["registration_status"],["active"]);self.assertFalse(v["ownership_verified"]);self.assertNotIn("SECRET",str(r))
    def test_no_private_endpoint(self):
        self.assertIsNone(select_base({"services":[[["org"],["https://127.0.0.1","https://localhost","http://rdap.example.org","https://user@rdap.example.org"]]]},"org"))
    def test_error_not_negative(self):
        def fetch(url):
            if url==BOOTSTRAP:return {"services":[[["org"],["https://rdap.example.org/"]]]}
            raise HTTPError(url,429,"",{},None)
        r=Engine([CorporateRDAPConnector("PE","example.org",fetch)]).investigate("Empresa Ficticia","PE")
        self.assertEqual(r["coverage"][0]["status"],"error")
        self.assertEqual(r["coverage"][0]["detail"]["http_status"],429)
