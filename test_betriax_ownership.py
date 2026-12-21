import io
import json
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError
from betriax_core import Engine, Evidence
from betriax_ownership import OwnershipConnector


def company(lei, name):
    return Evidence("PE", "corporate", name, "https://api.gleif.org/api/v1/lei-records/" + lei,
                    lei, {}, "2026-12-21T00:00:00+00:00")


def response(data):
    return io.BytesIO(json.dumps({"data": data}).encode())


class OwnershipTests(unittest.TestCase):
    def test_abbreviated_name_unique_candidate(self):
        connector = OwnershipConnector("PE")
        child = company("SYNTHETIC-LEI-1", "Banco Ejemplo Peru SAA")
        parent = {"id": "SYNTHETIC-PARENT", "attributes": {"entity": {"legalName": {"name": "Grupo Ejemplo"}}}}
        with patch.object(connector.registry, "search", return_value=[child, child]), patch(
            "betriax_ownership.urlopen", side_effect=[response(parent), response(None)]
        ) as fetch:
            report = Engine([connector]).investigate("Ejemplo", "PE")
        self.assertEqual(fetch.call_count, 2)
        evidence = report["evidence"][0]
        self.assertEqual(evidence["entity"], child.entity)
        self.assertEqual(evidence["payload"]["child_lei"], child.record_id)
        self.assertEqual(evidence["payload"]["entity_match"], "unique_registry_candidate_unverified")
        self.assertFalse(evidence["payload"]["beneficial_owner_verified"])
        self.assertFalse(evidence["payload"]["identity_verified"])
        detail = report["coverage"][0]["detail"]
        self.assertEqual(detail["candidate_count"], 1)
        self.assertEqual([x["status"] for x in detail["parent_checks"]],
                         ["parent_record_returned", "no_parent_record_returned"])

    def test_ambiguous_candidates_not_merged(self):
        connector = OwnershipConnector("PE")
        with patch.object(connector.registry, "search", return_value=[
            company("LEI-1", "Ejemplo uno"), company("LEI-2", "Ejemplo dos")
        ]), patch("betriax_ownership.urlopen") as fetch:
            report = Engine([connector]).investigate("Ejemplo", "PE")
        fetch.assert_not_called()
        self.assertEqual(report["evidence"], [])
        self.assertEqual(report["coverage"][0]["detail"]["resolution"], "ambiguous_registry_candidates")

    def test_no_registry_candidate(self):
        connector = OwnershipConnector("PE")
        with patch.object(connector.registry, "search", return_value=[]), patch("betriax_ownership.urlopen") as fetch:
            report = Engine([connector]).investigate("Ejemplo", "PE")
        fetch.assert_not_called()
        self.assertEqual(report["coverage"][0]["detail"]["resolution"], "no_registry_candidate")

    def test_exact_preferred_and_404_distinguished_from_unavailable(self):
        connector = OwnershipConnector("PE")
        exact = company("LEI-1", "Ejemplo")
        other = company("LEI-2", "Ejemplo dos")
        with patch.object(connector.registry, "search", return_value=[exact, other]), patch(
            "betriax_ownership.urlopen", side_effect=[
                HTTPError("https://api.gleif.org/", 404, "Not Found", {}, None), URLError("network unavailable")
            ]
        ) as fetch:
            report = Engine([connector]).investigate("Ejemplo", "PE")
        self.assertEqual(fetch.call_count, 2)
        item = report["coverage"][0]
        self.assertEqual(item["status"], "error")
        detail = item["detail"]
        self.assertEqual(detail["candidate_lei"], exact.record_id)
        self.assertEqual(detail["resolution"], "exact_legal_name_candidate")
        self.assertEqual([x["status"] for x in detail["parent_checks"]],
                         ["no_parent_resource_returned", "source_unavailable"])

    def test_partial_parent_evidence_retained_and_flagged(self):
        connector = OwnershipConnector("PE")
        parent = {"id": "PARENT", "attributes": {"entity": {"legalName": {"name": "Grupo Ejemplo"}}}}
        with patch.object(connector.registry, "search", return_value=[company("LEI-1", "Ejemplo")]), patch(
            "betriax_ownership.urlopen", side_effect=[URLError("failed"), response(parent)]
        ):
            report = Engine([connector]).investigate("Ejemplo", "PE")
        self.assertEqual(len(report["evidence"]), 1)
        self.assertEqual(report["evidence"][0]["payload"]["relationship"], "ultimate_accounting_parent")
        self.assertTrue(report["coverage"][0]["partial_evidence_retained"])
        self.assertEqual(report["coverage"][0]["unique_records"], 1)

    def test_malformed_response_is_not_empty_response(self):
        connector = OwnershipConnector("PE")
        with patch.object(connector.registry, "search", return_value=[company("LEI-1", "Ejemplo")]), patch(
            "betriax_ownership.urlopen", side_effect=[io.BytesIO(b"{}"), response(None)]
        ):
            report = Engine([connector]).investigate("Ejemplo", "PE")
        self.assertEqual(report["coverage"][0]["status"], "error")
        self.assertEqual(report["coverage"][0]["detail"]["parent_checks"][0]["status"], "source_unavailable")


if __name__ == "__main__":
    unittest.main()
