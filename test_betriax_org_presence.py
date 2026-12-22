import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from betriax_core import Engine
from betriax_org_presence import GithubOrganizationConnector, GitlabGroupConnector

class OrgTests(unittest.TestCase):
    def test_github_exact_org_not_individual(self):
        search={"total_count":2,"items":[{"type":"User","login":"mock-person"},{"type":"Organization","login":"fictional"}]}
        org={"type":"Organization","login":"fictional","name":"Empresa Ficticia","id":1,"email":"private@example.invalid","is_verified":True}
        with patch("betriax_org_presence.get_json",side_effect=[search,org]):
            r=Engine([GithubOrganizationConnector("CL")]).investigate("Empresa Ficticia","CL")
        self.assertEqual(len(r["evidence"]),1);self.assertFalse(r["evidence"][0]["payload"]["identity_verified"]);self.assertNotIn("private@",str(r))
    def test_gitlab_public_exact_only(self):
        data=[{"id":2,"name":"Empresa Ficticia","path":"fictional","full_path":"fictional","visibility":"public"},{"id":3,"name":"Empresa Ficticia Otro","path":"other","full_path":"other","visibility":"public"},{"id":4,"name":"Empresa Ficticia","path":"private","full_path":"private","visibility":"private"}]
        with patch("betriax_org_presence.get_json",return_value=data):
            r=Engine([GitlabGroupConnector("PE")]).investigate("Empresa Ficticia","PE")
        self.assertEqual(len(r["evidence"]),1);self.assertEqual(r["evidence"][0]["record_id"],"2")
    def test_error_no_false_negative(self):
        with patch("betriax_org_presence.get_json",side_effect=HTTPError("https://gitlab.com",403,"",{},None)):
            r=Engine([GitlabGroupConnector("CN")]).investigate("Empresa Ficticia","CN")
        self.assertEqual(r["coverage"][0]["status"],"error");self.assertEqual(r["coverage"][0]["detail"]["http_status"],403)
if __name__=="__main__":unittest.main()
