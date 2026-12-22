import unittest
from unittest.mock import patch
from dataclasses import asdict

from betriax_core import Evidence
from betriax_geography import enrich_geography, GLEIF_RECORD_ROOT
from betriax_integrated import investigate

LEI = "00000000000000000001"
STAMP = "2026-12-21T00:00:00+00:00"

def base_record(lei=LEI, category="GENERAL", headquarters=True):
    entity = {
        "legalName": {"name": "Empresa Ficticia"},
        "category": category,
        "legalAddress": {"country": "CL", "city": "Santiago", "region": "CL-RM", "addressLines": ["NO divulgar"], "postalCode": "999"},
    }
    if headquarters:
        entity["headquartersAddress"] = {"country": "PE", "city": "Lima", "region": "PE-LIM", "coordinates": [-12, -77], "postalCode": "123"}
    return Evidence("CL", "corporate", "Empresa Ficticia", GLEIF_RECORD_ROOT+lei, lei, {"entity": entity}, STAMP)

def report(*records, subject_type="company", error=False):
    return {"country": "CL", "subject_type": subject_type, "coverage": [
        {"category":"corporate", "source":"GLEIF", "status":"error" if error else "queried"},
        {"category":"geospatial", "status":"not_connected"}],
        "evidence":[asdict(r) for r in records]}

class GeographyTests(unittest.TestCase):
    def test_minimized_provenance_and_distinct_addresses(self):
        r = enrich_geography(report(base_record()))
        geo = [e for e in r["evidence"] if e["category"] == "geospatial"]
        self.assertEqual(len(geo), 2)
        self.assertEqual({e["payload"]["location_type"] for e in geo}, {"domicilio_legal", "sede_declarada"})
        self.assertEqual({e["payload"]["location_country"] for e in geo}, {"CL", "PE"})
        for e in geo:
            self.assertEqual(e["country"], "CL")
            self.assertEqual(e["retrieved_at"], STAMP)
            self.assertEqual(e["source_url"], GLEIF_RECORD_ROOT + LEI)
            self.assertEqual(e["payload"]["source_record_id"], LEI)
            self.assertFalse(e["payload"]["identity_verified"])
            self.assertNotIn("NO divulgar", str(e))
            for key in ("coordinates", "addressLines", "postalCode"):
                self.assertNotIn(key, e["payload"])
        self.assertEqual(r["coverage"][-1]["status"], "derived")
        self.assertEqual(r["coverage"][-1]["unique_records"], 2)

    def test_invalid_country_and_region_no_guess(self):
        r = report(base_record(headquarters=False))
        r["evidence"][0]["payload"]["entity"]["legalAddress"] = {"country": "CL", "region": "PE-LIM"}
        enrich_geography(r)
        self.assertEqual(len(r["evidence"]), 1)
        self.assertEqual(r["coverage"][-1]["status"], "not_available")

    def test_person_and_sole_trader_not_enriched(self):
        person = report(base_record(), subject_type="person")
        enrich_geography(person)
        self.assertEqual(len(person["evidence"]), 1)
        company = enrich_geography(report(base_record(category="SOLE_PROPRIETOR")))
        self.assertEqual(len(company["evidence"]), 1)

    def test_homonyms_are_separate_and_duplicate_derivation_idempotent(self):
        second = base_record("00000000000000000002")
        r = report(base_record(), second)
        enrich_geography(r)
        enrich_geography(r)
        geo = [e for e in r["evidence"] if e["category"] == "geospatial"]
        self.assertEqual(len(geo), 4)
        self.assertEqual(len({e["record_id"] for e in geo}), 4)

    def test_upstream_error_not_false_negative(self):
        r = enrich_geography(report(error=True))
        self.assertEqual(r["coverage"][-1]["status"], "error")
        self.assertEqual(r["coverage"][-1]["detail"]["source_errors"], 1)
        r = enrich_geography(report(base_record(), error=True))
        self.assertEqual(r["coverage"][-1]["status"], "derived")
        self.assertTrue(r["coverage"][-1]["detail"]["partial"])

    def test_integrated_no_additional_network_call(self):
        class Fixture:
            name = "GLEIF"
            category = "corporate"
            country = "CL"
            def search(self, entity):
                yield base_record()
        class Empty:
            name = "ownership"
            category = "beneficial_ownership"
            country = "CL"
            def search(self, entity):
                return iter(())
        with patch("betriax_integrated.GleifConnector", return_value=Fixture()), patch("betriax_integrated.OwnershipConnector", return_value=Empty()), patch("urllib.request.urlopen", side_effect=AssertionError("network not expected")):
            r = investigate("Empresa Ficticia", "CL", include_news=False)
        self.assertEqual(sum(e["category"] == "geospatial" for e in r["evidence"]), 2)

if __name__ == "__main__":
    unittest.main()
