import base64
import json
import tempfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from betriax_actions import (build_report, publish_report_file, report_id_from_environment,
                             REPORT_BRANCH, REPORT_REPOSITORY, validate_report_id)

class ActionsTests(TestCase):
    @classmethod
    def setUpClass(cls):
        from test_betriax_300_cases import run_suite
        cls.suite = run_suite()

    def test_synthetic_report_companies_and_people(self):
        with patch("test_betriax_300_cases.run_suite", return_value=self.suite):
            for case in ("SIM-CL-E001", "SIM-PE-E001", "SIM-CN-E001", "SIM-CL-P046"):
                r = build_report(synthetic_id=case)
                self.assertTrue(r["synthetic"])
                self.assertEqual(r["format"], "betriax-actions-report-v1")
                self.assertEqual(r["validation"]["matched"], 300)
                self.assertEqual(r["validation"]["mismatches"], 0)
                self.assertEqual(r["validation"]["selection"], case)
                self.assertTrue(r["result"]["evidence"])

    def test_consent_is_required_to_publish_not_to_query(self):
        with patch("betriax_actions.investigate", return_value={"coverage": [], "evidence": []}) as investigate:
            with self.assertRaises(ValueError):
                build_report("public_company", entity="Ficticia", publish_report=True,
                             report_id="12345678-1234-4abc-abcd-0123456789ab")
            investigate.assert_not_called()
            build_report("public_company", entity="Ficticia")
            investigate.assert_called_once()

    def test_company_calls_existing_engine(self):
        with patch("betriax_actions.investigate", return_value={"coverage": [], "evidence": []}) as engine:
            r = build_report("public_company", entity="Empresa ficticia", country="PE", confirm_public=True)
            self.assertFalse(r["synthetic"])
            engine.assert_called_once_with("Empresa ficticia", "PE", subject_type="company", include_news=False, include_regulator=True, include_sanctions=True, include_lists=True, include_registry=True, include_presence=True)


    def test_domain_passed_only_to_company_engine(self):
        with patch("betriax_actions.investigate", return_value={"coverage": [], "evidence": []}) as engine:
            build_report("public_company", entity="Empresa ficticia", country="PE", confirm_public=True, corporate_domain="example.org")
            self.assertEqual(engine.call_args.kwargs["corporate_domain"],"example.org")
        with self.assertRaises(ValueError):
            build_report(corporate_domain="example.org")

class PublicationTests(TestCase):
    report_id = "12345678-1234-4abc-abcd-0123456789ab"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.file = Path(self.tmp.name) / "report.json"
        self.file.write_text(json.dumps({
            "format": "betriax-actions-report-v1",
            "report_id": self.report_id,
            "mode": "synthetic", "synthetic": True,
            "result": {"subject_type": "company", "coverage": [], "evidence": []}
        }))

    def publish(self, request, **kwargs):
        args = dict(report_id=self.report_id, mode="synthetic",
                    confirm_public=False, token="test-only-token",
                    repository=REPORT_REPOSITORY,
                    request=request, retry_wait=lambda _: None)
        args.update(kwargs)
        return publish_report_file(self.file, **args)

    def test_canonical_report_id(self):
        self.assertEqual(validate_report_id(self.report_id), self.report_id)
        self.assertIsNone(validate_report_id(""))
        for invalid in ("../x", "x", "1234567812344abcabcd0123456789ab",
                        "00000000-0000-0000-0000-000000000000", self.report_id.upper()):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                validate_report_id(invalid)

    def test_push_demo_deterministic(self):
        with patch.dict("os.environ", {
            "BETRIAX_REPORT_ID": "", "GITHUB_EVENT_NAME": "push",
            "GITHUB_REF": "refs/heads/main", "GITHUB_RUN_ID": "12345",
            "GITHUB_RUN_ATTEMPT": "1"
        }, clear=True):
            first = report_id_from_environment()
            self.assertEqual(validate_report_id(first), first)
            self.assertEqual(report_id_from_environment(), first)
            with patch.dict("os.environ", {"GITHUB_RUN_ATTEMPT": "2"}):
                self.assertNotEqual(report_id_from_environment(), first)

    def test_publish_creates_only_expected_branch_path(self):
        from unittest.mock import Mock
        request = Mock(return_value=(201, {}))
        path = self.publish(request)
        self.assertEqual(path, f"reports/{self.report_id}.json")
        method, url, token, body = request.call_args.args
        self.assertEqual(method, "PUT")
        self.assertTrue(url.endswith(path))
        self.assertEqual(body["branch"], REPORT_BRANCH)
        self.assertEqual(base64.b64decode(body["content"]), self.file.read_bytes())
        self.assertNotIn("sha", body)
        self.assertEqual(token, "test-only-token")

    def test_publish_validates_before_work(self):
        from unittest.mock import Mock
        req = Mock()
        for bad in ({"mode": "public_company"}, {"report_id": None},
                    {"report_id": "../x"}, {"report_id": "aaaaaaaa-aaaa-4aaa-aaaa-aaaaaaaaaaaa"},
                    {"repository": "somebody-else/other"}, {"token": ""}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.publish(req, **bad)
        req.assert_not_called()
        with patch("betriax_actions.investigate") as investigate:
            with self.assertRaises(ValueError):
                build_report("public_company", country="CL", entity="Ficticia",
                             report_id=self.report_id, publish_report=True, confirm_public=False)
            investigate.assert_not_called()

    def test_publish_conflict_retries_for_distinct_paths(self):
        from unittest.mock import Mock
        req = Mock(side_effect=[(409, None), (404, None), (201,{})])
        self.assertEqual(self.publish(req), f"reports/{self.report_id}.json")
        self.assertEqual([c.args[0] for c in req.call_args_list], ["PUT","GET","PUT"])
        self.assertIn(f"ref={REPORT_BRANCH}", req.call_args_list[1].args[1])

    def test_publish_replay_allowed_without_overwriting(self):
        from unittest.mock import Mock
        same = {"encoding": "base64", "content": base64.b64encode(self.file.read_bytes()).decode()}
        req = Mock(side_effect=[(422, None), (200, same)])
        self.assertEqual(self.publish(req), f"reports/{self.report_id}.json")
        self.assertEqual(req.call_count, 2)

    def test_publish_never_overwrites_conflicting_id(self):
        from unittest.mock import Mock
        req = Mock(side_effect=[(422, None), (200, {"encoding":"base64","content":"e30="})])
        with self.assertRaisesRegex(RuntimeError, "no se sobrescribió"):
            self.publish(req)
        self.assertEqual(req.call_count, 2)

    def test_publish_failure_is_explicit_without_response_body(self):
        from unittest.mock import Mock
        req=Mock(return_value=(403, {"secret": "raw-secret-error"}))
        with self.assertRaisesRegex(RuntimeError, "HTTP 403") as caught:
            self.publish(req)
        self.assertNotIn("raw-secret-error", str(caught.exception))
