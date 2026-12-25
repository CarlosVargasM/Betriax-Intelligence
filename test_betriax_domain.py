import unittest
from unittest.mock import patch, Mock
from urllib.error import HTTPError
from urllib.parse import urlparse, parse_qs
from betriax_core import Engine
from betriax_domain import CorporateDNSConnector, validate_domain, _parse_reply, _query_url, _fetch_json

DOMAIN = "example.com"


def response(rrtype, records=None, status=0, tc=False, domain=DOMAIN):
    result = {"Status": status, "TC": tc, "AD": True,
              "Question": [{"name": domain + ".", "type": rrtype}]}
    if records is not None:
        result["Answer"] = records
    return result


def rr(rrtype, data, owner=DOMAIN, ttl=3600):
    return {"name": owner + ".", "type": rrtype, "TTL": ttl, "data": data}


class DomainTests(unittest.TestCase):
    def test_domain_validation(self):
        self.assertEqual(validate_domain("EXAMPLE.COM."), DOMAIN)
        self.assertEqual(validate_domain("xn--bcher-kva.de"), "xn--bcher-kva.de")
        for bad in ("localhost", "a.local", "foo.internal", "1.2.3.4",
                    "127.0.0.1", "10.1.1.1", "http://example.com",
                    "https://example.com", "xn--.com", "bad..example.com",
                    "a.com:443", "a@b.com", "*.example.com", " a.com",
                    "example.com\n", "bücher.de", "a.com?type=A", "a/b.com"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                validate_domain(bad)

    @patch("betriax_domain._fetch_json")
    def test_two_queries_and_filtered_evidence(self, fetch):
        fetch.side_effect = [
            response(2, [rr(2, "ns1.example.net."), rr(2, "ns1.example.net."),
                         rr(2, "unrelated.example.org.", owner="other.com"),
                         rr(1, "192.0.2.1"), rr(16, "private text must not persist")]),
            response(15, [rr(15, "10 mx.example.net.")]),
        ]
        result = Engine([CorporateDNSConnector("CL", DOMAIN)]).investigate("Empresa", "CL")
        self.assertEqual(len(result["evidence"]), 2)
        self.assertEqual({e["payload"]["record_type"] for e in result["evidence"]}, {"NS", "MX"})
        for e in result["evidence"]:
            self.assertFalse(e["payload"]["ownership_verified"])
            self.assertFalse(e["payload"]["identity_verified"])
            self.assertEqual(e["entity"], "Empresa")
        self.assertNotIn("192.0.2.1", str(result))
        self.assertNotIn("private text", str(result))
        self.assertNotIn("unrelated", str(result))
        self.assertEqual(result["coverage"][0]["detail"]["status"], "completed")
        self.assertEqual(fetch.call_count, 2)
        for call, kind in zip(fetch.call_args_list, ("NS", "MX")):
            u = urlparse(call.args[0])
            self.assertEqual((u.scheme, u.hostname, u.path), ("https", "dns.google", "/resolve"))
            self.assertEqual(parse_qs(u.query)["type"], [kind])

    @patch("betriax_domain._fetch_json")
    def test_partial_access_preserves_valid_records(self, fetch):
        fetch.side_effect = [HTTPError("https://dns.google/resolve", 429, "limit", {}, None),
                             response(15, [rr(15, "5 mail.example.net.")])]
        result = Engine([CorporateDNSConnector("PE", DOMAIN)]).investigate("Empresa", "PE")
        coverage = result["coverage"][0]
        self.assertEqual(coverage["status"], "error")
        self.assertTrue(coverage["partial_evidence_retained"])
        self.assertEqual(coverage["detail"]["status"], "partial")
        self.assertEqual(coverage["detail"]["queries"]["NS"]["http_status"], 429)
        self.assertEqual(len(result["evidence"]), 1)

    @patch("betriax_domain._fetch_json")
    def test_empty_nxdomain_and_alias_distinguished(self, fetch):
        fetch.side_effect = [response(2, status=3), response(15)]
        result = Engine([CorporateDNSConnector("CN", DOMAIN)]).investigate("Empresa", "CN")
        self.assertEqual(result["evidence"], [])
        q = result["coverage"][0]["detail"]["queries"]
        self.assertEqual(q["NS"]["status"], "nxdomain")
        self.assertEqual(q["MX"]["status"], "no_data")
        fetch.side_effect = [response(2, [rr(5, "alias.example.net.")]),
                             response(15, [rr(15, "0 .")])]
        result = Engine([CorporateDNSConnector("CN", DOMAIN)]).investigate("Empresa", "CN")
        self.assertEqual(result["coverage"][0]["detail"]["queries"]["NS"]["status"], "alias_not_followed")
        self.assertTrue(result["evidence"][0]["payload"]["null_mx"])

    @patch("betriax_domain._fetch_json")
    def test_person_never_queries(self, fetch):
        result = Engine([CorporateDNSConnector("CL", DOMAIN)]).investigate("Persona", "CL", subject_type="person")
        fetch.assert_not_called()
        self.assertEqual(result["evidence"], [])

    def test_malformed_and_truncated_replies(self):
        for reply in (response(2, domain="different.com"), response(15),
                      response(2, [rr(2, "http://bad.com")]),
                      response(2, [rr(2, "valid.example.net", ttl=-1)])):
            with self.assertRaises(ValueError):
                _parse_reply(reply, DOMAIN, "NS", 2)
        self.assertEqual(_parse_reply(response(2, tc=True), DOMAIN, "NS", 2)[1]["status"], "truncated")
        self.assertEqual(_parse_reply(response(2, status=2), DOMAIN, "NS", 2)[1]["status"], "dns_error")
        # Every returned record is kept: the former 100-answer ceiling was removed.
        records, detail = _parse_reply(response(2, [rr(2, f"ns{i}.example.net") for i in range(101)]), DOMAIN, "NS", 2)
        self.assertEqual(detail["status"], "records")
        self.assertEqual(len(records), 101)

    def test_scope_only_ns_mx(self):
        for kind in ("A", "AAAA", "TXT", "ANY"):
            with self.assertRaises(ValueError):
                _query_url(DOMAIN, kind)

    @patch("betriax_domain.build_opener")
    def test_large_malformed_response_rejected_without_truncation(self, opener):
        response_obj = Mock()
        response_obj.__enter__ = Mock(return_value=response_obj)
        response_obj.__exit__ = Mock(return_value=None)
        response_obj.read.return_value = b"x" * 65537
        opener.return_value.open.return_value = response_obj
        with self.assertRaises(ValueError):
            _fetch_json(_query_url(DOMAIN, "NS"))
        response_obj.read.assert_called_once_with()
        self.assertEqual(opener.return_value.open.call_args.kwargs["timeout"], 12)


if __name__ == "__main__":
    unittest.main()
