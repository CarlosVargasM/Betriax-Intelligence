import io
import json
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit
from betriax_core import Engine
from betriax_public_web import CorporateAdverseMedia, adverse_query


def row(url="https://publisher.example.org/article", **kwargs):
    return {"url": url, "title": "Artículo de prueba ficticio", "domain": "publisher.example.org", "seendate": "20261219T101112Z", "sourcecountry": "Chile", **kwargs}


def response(rows):
    return io.BytesIO(json.dumps({"articles": rows}).encode())


class AdverseMediaTests(unittest.TestCase):
    def setUp(self):
        # Provider pacing is real; simulated responses must not wait for it.
        patcher = patch("betriax_public_web.time.sleep")
        self.sleep = patcher.start()
        self.addCleanup(patcher.stop)
        for clean in (patch.dict("betriax_public_web._gdelt_recent", clear=True), patch("betriax_public_web._gdelt_limited", (0.0, None))):
            clean.start()
            self.addCleanup(clean.stop)

    @patch("betriax_public_web.urlopen")
    def test_query_and_evidence(self, fetch):
        fetch.return_value = response([row(), row(url="https://publisher.example.org/article#repeat")])
        result = Engine([CorporateAdverseMedia("CL")]).investigate("Empresa Ficticia", "CL")
        self.assertEqual(len(result["evidence"]), 1)
        evidence = result["evidence"][0]
        payload = evidence["payload"]
        self.assertEqual(payload["indexed_at"], "2026-12-19T10:11:12+00:00")
        self.assertNotIn("published", payload)
        self.assertFalse(payload["identity_verified"])
        self.assertFalse(payload["allegation_verified"])
        self.assertFalse(payload["article_reviewed"])
        self.assertEqual(evidence["source_url"], "https://publisher.example.org/article")
        item = next(c for c in result["coverage"] if c["category"] == "news")
        self.assertEqual(item["status"], "queried")
        self.assertEqual(item["detail"]["duplicate_links"], 1)
        self.assertFalse(item["detail"]["exhaustive"])
        req = fetch.call_args.args[0]
        parts = urlsplit(req.full_url)
        self.assertEqual(parts.hostname, "api.gdeltproject.org")
        query = parse_qs(parts.query)
        self.assertNotIn("timespan", query) # official default: last three months
        self.assertEqual(query["maxrecords"], ["250"])  # provider maximum
        self.assertIn('"Empresa Ficticia" (fraud OR corruption OR', query["query"][0])

    @patch("betriax_public_web.urlopen")
    def test_valid_zero_results(self, fetch):
        fetch.return_value = response([])
        result = Engine([CorporateAdverseMedia("PE")]).investigate("Empresa Ficticia", "PE")
        self.assertEqual(result["evidence"], [])
        item = next(c for c in result["coverage"] if c["category"] == "news")
        self.assertEqual(item["status"], "queried")
        self.assertEqual(item["detail"]["result"], "no_candidates_in_bounded_search")

    @patch("betriax_public_web.urlopen")
    def test_invalid_or_non_json_response(self, fetch):
        for value in (b'{"error":"rate limit"}', b'{}', b'too many requests', b'{"articles":{}}', b' ' * 2_000_001):
            with self.subTest(value=value[:30]):
                fetch.return_value = io.BytesIO(value)
                result = Engine([CorporateAdverseMedia("PE")]).investigate("Empresa Ficticia", "PE")
                item = next(c for c in result["coverage"] if c["category"] == "news")
                self.assertEqual(item["status"], "error")
                self.assertEqual(item["detail"]["access"], "invalid_or_unavailable_response")

    @patch("betriax_public_web.urlopen")
    def test_http_rejection(self, fetch):
        fetch.side_effect = HTTPError("https://api.gdeltproject.org/", 429, "rate limit", {}, None)
        result = Engine([CorporateAdverseMedia("CL")]).investigate("Empresa Ficticia", "CL")
        item = next(c for c in result["coverage"] if c["category"] == "news")
        self.assertEqual(item["status"], "error")
        self.assertEqual(item["detail"]["http_status"], 429)
        self.assertEqual(fetch.call_count, 3)
        self.assertEqual(item["detail"]["rate_limit_retries"], 2)
        self.assertLess(sum(c.args[0] for c in self.sleep.call_args_list), 60)
        self.assertEqual(item["outcome"], "rate_limited")

    @patch("betriax_public_web.urlopen")
    def test_unsafe_rows_and_partial_evidence(self, fetch):
        fetch.return_value = response([row(), row("http://example.org"), row("https://localhost.example.org@evil.example.org"),
                                       row("https://127.0.0.1/"), row(seendate="future"), row(title=None)])
        result = Engine([CorporateAdverseMedia("CL")]).investigate("Empresa Ficticia", "CL")
        self.assertEqual(len(result["evidence"]), 1)
        item = next(c for c in result["coverage"] if c["category"] == "news")
        self.assertEqual(item["status"], "error")
        self.assertTrue(item["partial_evidence_retained"])
        self.assertEqual(item["detail"]["skipped_unsafe_or_incomplete"], 5)

    @patch("betriax_public_web.urlopen")
    def test_corporate_scope_only(self, fetch):
        result = Engine([CorporateAdverseMedia("CL")]).investigate("Persona Ficticia", "CL", subject_type="person")
        fetch.assert_not_called()
        self.assertEqual(next(c for c in result["coverage"] if c["category"] == "news")["status"], "not_connected")

    def test_no_operator_injection(self):
        for invalid in ('Company" OR fraud OR "', 'Compañía\\', '123', 'Empresa\x00'):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                adverse_query(invalid)


if __name__ == "__main__":
    unittest.main()
