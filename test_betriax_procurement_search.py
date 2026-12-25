import gzip
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from betriax_core import Engine
from betriax_procurement_search import PeruOCDSAnnualConnector, corporate_ruc, download_url, LICENSE, permitted_archive_url


def legal(prefix):
    total = sum(int(x) * w for x, w in zip(prefix, (5, 4, 3, 2, 7, 6, 5, 4, 3, 2)))
    return prefix + str((11 - total % 11) % 10)


RUC = legal("2099912345")
OTHER = legal("2099912346")
ENTITY = "EMPRESA FICTICIA S.A."


def release(ocid="ocds-dgv273-seacev3-123", name=ENTITY, ruc=RUC, party_name=None, status=None):
    key = "PE-RUC-" + ruc
    return {
        "ocid": ocid,
        "parties": [{"id": key, "name": party_name if party_name is not None else name,
                     "identifier": {"scheme": "PE-RUC", "id": ruc},
                     "contactPoint": {"email": "NOT COLLECTED"}, "address": {"streetAddress": "NOT COLLECTED"}}],
        "awards": [{"id": "A-1", "status": status, "suppliers": [{"id": key, "name": name}],
                    "date": "2026-01-01", "value": {"amount": 120, "currency": "PEN"}}],
        "contracts": [{"id": "C-1", "awardID": "A-1", "value": {"amount": "100.50", "currency": "PEN"}},
                      {"id": "UNRELATED", "awardID": "A-2"}],
    }


def coverage(result):
    return next(r for r in result["coverage"] if r["category"] == "procurement")


class ProcurementSearchTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "sample.jsonl.gz"

    def write(self, *records):
        with gzip.open(self.path, "wb") as fp:
            for obj in records:
                fp.write((json.dumps(obj) if not isinstance(obj, str) else obj).encode() + b"\n")
        return self.path

    def run_query(self, *records, ruc=None):
        c = PeruOCDSAnnualConnector(2026, ruc, self.write(*records))
        return Engine([c]).investigate(ENTITY, "PE")

    def test_match_and_contract_link(self):
        result = self.run_query(release(), release(), ruc=RUC)
        self.assertEqual(2, len(result["evidence"]))
        self.assertEqual({"published_award_reference", "published_contract_reference"},
                         {e["payload"]["record_type"] for e in result["evidence"]})
        self.assertIsNone(result["evidence"][0]["payload"]["reported_status"])
        self.assertIn("whole published", result["evidence"][0]["payload"]["amount_scope"])
        self.assertFalse(result["evidence"][0]["payload"]["identity_verified"])
        self.assertEqual(LICENSE, result["evidence"][0]["payload"]["license"])
        self.assertNotIn("NOT COLLECTED", str(result))
        self.assertNotIn("UNRELATED", str(result))
        self.assertEqual("completed_bounded", coverage(result)["detail"]["status"])
        self.assertEqual(2, coverage(result)["detail"]["records_scanned"])
        self.assertFalse(coverage(result)["detail"]["exhaustive"])

    def test_exclude_individual_and_wrong_company(self):
        result = self.run_query(release(ruc="10999123456"), release(name="EMPRESA DISTINTA"),
                                release(ruc=OTHER), release(party_name="NOMBRE DISTINTO"), ruc=RUC)
        self.assertEqual([], result["evidence"])
        self.assertTrue(coverage(result)["detail"]["archive_traversed"])
        self.assertFalse(coverage(result)["detail"]["exhaustive"])

    def test_conflicting_company_identifiers_excluded(self):
        obj = release()
        obj["parties"][0]["identifier"]["id"] = OTHER
        self.assertEqual([], self.run_query(obj)["evidence"])

    def test_malformed_line_keeps_evidence_and_flags_partial(self):
        result = self.run_query(release(), "{invalid json")
        self.assertEqual(2, len(result["evidence"]))
        self.assertEqual("error", coverage(result)["status"])
        self.assertTrue(coverage(result)["partial_evidence_retained"])
        self.assertEqual("partial", coverage(result)["detail"]["status"])

    def test_every_matching_release_is_kept(self):
        # More matches than the former 500-evidence ceiling.
        rows = []
        for i in range(300):
            row = release()
            row["ocid"] = f"{row['ocid']}-{i}"
            rows.append(row)
        result = self.run_query(*rows)
        self.assertEqual(600, len(result["evidence"]))
        self.assertNotEqual("error", coverage(result)["status"])

    def test_structural_ruc_and_year(self):
        self.assertEqual(RUC, corporate_ruc("PE-RUC-" + RUC))
        self.assertIsNone(corporate_ruc(RUC[:-1] + str((int(RUC[-1]) + 1) % 10)))
        with self.assertRaises(ValueError):
            PeruOCDSAnnualConnector(True)
        with self.assertRaises(ValueError):
            PeruOCDSAnnualConnector(1900)
        with self.assertRaises(ValueError):
            PeruOCDSAnnualConnector(2026, "10999123456")
        self.assertEqual("https://data.open-contracting.org/en/publication/135/download?name=2026.jsonl.gz",
                         download_url(2026))

    def test_only_observed_publisher_cdn_exact_year(self):
        url="https://fastly.data.open-contracting.org/downloads/peru_oece_bulk/4263/2003.jsonl.gz"
        self.assertTrue(permitted_archive_url(url,2003))
        self.assertFalse(permitted_archive_url(url,2004))
        self.assertFalse(permitted_archive_url(url+"?redirect=https://example.org",2003))
        self.assertFalse(permitted_archive_url(url.replace("fastly.data.open-contracting.org","fastly.data.open-contracting.org.invalid"),2003))
        self.assertFalse(permitted_archive_url(url.replace("peru_oece_bulk","other_dataset"),2003))
    def test_remote_one_fixed_archive_and_no_person_query(self):
        def fake(year, target, deadline):
            self.assertEqual(2026, year)
            target.write(gzip.compress((json.dumps(release()) + "\n").encode()))
            target.seek(0)
        with patch("betriax_procurement_search.fetch_archive", side_effect=fake) as mocked:
            engine = Engine([PeruOCDSAnnualConnector(2026, RUC)])
            result = engine.investigate(ENTITY, "PE")
            self.assertEqual(2, len(result["evidence"]))
            self.assertEqual("registry_download", result["evidence"][0]["payload"]["snapshot_mode"])
            self.assertEqual([], engine.investigate("PERSONA FICTICIA", "PE", subject_type="person")["evidence"])
            mocked.assert_called_once()


if __name__ == "__main__":
    unittest.main()
