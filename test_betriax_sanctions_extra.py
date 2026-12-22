import unittest
from urllib.error import HTTPError
from xml.etree import ElementTree as ET
from betriax_core import Engine
from betriax_sanctions_extra import (
    CA_SOURCE, CanadaSanctionsConnector, FIELDS, parse_canada, validate_url
)

def fixture(*records):
    root = ET.Element("data-set")
    for record in records:
        row = ET.SubElement(root, "record")
        for key, value in record.items():
            ET.SubElement(row, FIELDS[key]).text = value
    return ET.tostring(root, encoding="utf-8")

ORG = {"programme": "Synthetic / Synthétique", "schedule": "1", "item": "1",
       "name": "FICTITIOUS COMPLIANCE CO", "alias": "Alias Uno, Alias Dos"}
PERSON = {"programme": "Synthetic / Synthétique", "schedule": "1", "item": "2",
          "given": "FICTITIOUS", "last": "PERSON", "alias": "FICTITIOUS COMPLIANCE CO"}
VESSEL = {"programme": "Synthetic / Synthétique", "schedule": "1", "item": "3",
          "name": "FICTITIOUS COMPLIANCE CO", "imo": "0000000", "title": "Synthetic vessel"}
RAW = fixture(ORG, PERSON, VESSEL)

class CanadaSanctionsTests(unittest.TestCase):
    def connector(self, raw=RAW):
        return CanadaSanctionsConnector("CL", loader=lambda _: raw, min_rows=1)
    def test_only_organization_exact_candidate(self):
        result = Engine([self.connector()]).investigate("fictitious compliance co", "CL")
        self.assertEqual(len(result["evidence"]), 1)
        payload = result["evidence"][0]["payload"]
        self.assertFalse(payload["identity_verified"])
        self.assertFalse(payload["sanction_status_verified"])
        self.assertTrue(payload["source_record_id_is_derived"])
        self.assertEqual(payload["source_record_locator"]["item"], "1")
        detail = result["coverage"][0]["detail"]
        self.assertEqual(detail["organization_rows"], 1)
        self.assertEqual(detail["person_rows_excluded"], 1)
        self.assertEqual(detail["vessel_rows_excluded"], 1)
        self.assertEqual(detail["status"], "completed")
    def test_no_alias_fragment_or_partial_query(self):
        self.assertEqual(list(self.connector().search("Alias Uno")), [])
        self.assertEqual(list(self.connector().search("Fictitious compliance")), [])
        self.assertEqual(len(list(self.connector().search("Alias Uno, Alias Dos"))), 1)
    def test_person_query_disabled(self):
        r=Engine([self.connector()]).investigate("FICTITIOUS PERSON","CL",subject_type="person")
        self.assertEqual(r["evidence"], [])
        self.assertEqual(next(x["status"] for x in r["coverage"] if x["category"]=="sanctions"),"not_connected")
    def test_schema_and_count_rejected(self):
        for raw in (b"<html/>", b"<!DOCTYPE r><data-set/>", fixture(ORG), fixture(PERSON)):
            with self.assertRaises(ValueError): parse_canada(raw,min_rows=1)
        with self.assertRaises(ValueError): parse_canada(RAW)
    def test_ambiguous_excluded_and_marked(self):
        ambiguous = {"programme":"Synthetic","item":"4","name":"FICTITIOUS COMPLIANCE CO","given":"FICTITIOUS"}
        c=self.connector(fixture(ORG,PERSON,VESSEL,ambiguous))
        self.assertEqual(len(list(c.search("FICTITIOUS COMPLIANCE CO"))),1)
        self.assertEqual(c.coverage_detail["status"],"partial_ambiguous_records")
    def test_missing_schedule_is_not_synthesized(self):
        org={**ORG,"schedule":""}
        c=self.connector(fixture(org,PERSON))
        result=list(c.search(ORG["name"]))
        self.assertEqual(result[0].payload["source_record_locator"]["schedule"],"")
        self.assertEqual(c.coverage_detail["missing_schedule_rows"],1)
    def test_http_error_preserved(self):
        def fail(url): raise HTTPError(url,429,"limited",{},None)
        c=CanadaSanctionsConnector("CL",loader=fail,min_rows=1)
        r=Engine([c]).investigate(ORG["name"],"CL")
        self.assertEqual(r["coverage"][0]["status"],"error")
        self.assertEqual(r["coverage"][0]["detail"]["http_status"],429)
    def test_url_restriction(self):
        self.assertEqual(validate_url(CA_SOURCE),CA_SOURCE)
        for url in ("http://www.international.gc.ca/path","https://international.gc.ca.invalid/path","https://www.international.gc.ca/path"):
            with self.assertRaises(ValueError):validate_url(url)
