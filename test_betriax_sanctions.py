import csv
import io
import unittest
from urllib.error import HTTPError
from betriax_core import Engine
from betriax_sanctions import (
    SOURCES, SanctionsConnector, sanctions_connectors,
    parse_ofac, parse_un, parse_uk,
)

OFAC = b'''<sdnList xmlns="https://sanctionslistservice.ofac.treas.gov/api/PublicationPreview/exports/XML">
<publshInformation><Publish_Date>12/19/2026</Publish_Date><Record_Count>2</Record_Count></publshInformation>
<sdnEntry><uid>101</uid><lastName>Ficticia Uno SA</lastName><sdnType>Entity</sdnType>
<programList><program>SIM-PROGRAM</program></programList><akaList>
<aka><category>strong</category><lastName>Uno Simulado</lastName></aka>
</akaList></sdnEntry>
<sdnEntry><uid>102</uid><firstName>Ficticia</firstName><lastName>Persona</lastName><sdnType>Individual</sdnType></sdnEntry>
</sdnList>'''
UN = b'''<CONSOLIDATED_LIST dateGenerated="2026-12-17T00:00:00">
<INDIVIDUALS><INDIVIDUAL><DATAID>2</DATAID><REFERENCE_NUMBER>XXi.001</REFERENCE_NUMBER>
<FIRST_NAME>Persona</FIRST_NAME><SECOND_NAME>Simulada</SECOND_NAME><THIRD_NAME>na</THIRD_NAME>
<INDIVIDUAL_ALIAS><QUALITY>Low</QUALITY><ALIAS_NAME>Ficticia Persona</ALIAS_NAME></INDIVIDUAL_ALIAS>
</INDIVIDUAL></INDIVIDUALS>
<ENTITIES><ENTITY><DATAID>1</DATAID><REFERENCE_NUMBER>XXe.001</REFERENCE_NUMBER>
<FIRST_NAME>Ficticia Uno SA</FIRST_NAME><UN_LIST_TYPE>SIM</UN_LIST_TYPE><LISTED_ON>2026-01-01</LISTED_ON>
<ENTITY_ALIAS><QUALITY>Good</QUALITY><ALIAS_NAME>Uno Simulado</ALIAS_NAME></ENTITY_ALIAS>
</ENTITY></ENTITIES></CONSOLIDATED_LIST>'''

def uk_csv(type_column="Designation Type"):
    stream = io.StringIO(newline="")
    writer = csv.writer(stream)
    writer.writerow(["Report Date: 20-Dec-2026"])
    writer.writerow(["Unique ID", "Name 6", "Name 1", "Name type", type_column, "Regime Name", "Alias strength", "Sanctions Imposed"])
    writer.writerow(["SIM001", "Ficticia Uno SA", "", "Primary Name", "Entity", "SIM Regime", "", "SIM Measure"])
    writer.writerow(["SIM001", "Uno Simulado", "", "Alias", "Entity", "SIM Regime", "", "SIM Measure"])
    writer.writerow(["SIM001", "Uno Simulado", "", "Alias", "Entity", "SIM Regime", "", "SIM Measure"])
    writer.writerow(["SIM002", "Persona", "Ficticia", "Primary Name", "Individual", "SIM Regime", "", "SIM Measure"])
    return stream.getvalue().encode("utf-8-sig")


def connector(index, raw, subject_type="company"):
    return SanctionsConnector("CL", *SOURCES[index], subject_type=subject_type, loader=lambda url: raw)


class SanctionsTests(unittest.TestCase):
    def test_ofac_alias_primary_and_type_filter(self):
        c = connector(0, OFAC)
        evidence = list(c.search("  UNO   SIMULADO "))
        self.assertEqual(len(evidence), 1)
        self.assertEqual(evidence[0].record_id, "101")
        self.assertEqual(evidence[0].payload["matched_names"], [{"name":"Uno Simulado","name_type":"alias:strong"}])
        self.assertEqual(evidence[0].payload["programs_or_regimes"], ["SIM-PROGRAM"])
        self.assertFalse(evidence[0].payload["identity_verified"])
        self.assertEqual(c.coverage_detail["source_designations_scanned"], 1)
        self.assertEqual(len(c.coverage_detail["source_sha256"]), 64)
        self.assertEqual(c.coverage_detail["source_publication_date"], "12/19/2026")
        self.assertEqual(list(c.search("Ficticia Persona")), [])
        self.assertEqual(list(c.search("Ficticia Uno")), [])
        self.assertEqual(len(list(c.search("Ficticia Uno SA"))), 1)

    def test_un_alias_reference_and_global_coverage(self):
        c = connector(2, UN)
        rows = list(c.search("Uno Simulado"))
        self.assertEqual(rows[0].record_id, "XXe.001")
        self.assertFalse(c.coverage_detail["country_filter"])
        self.assertEqual(rows[0].payload["listed_dates"], ["2026-01-01"])
        self.assertEqual(list(c.search("Persona Simulada")), [])
        person = connector(2, UN, "person")
        result = Engine([person]).investigate("Ficticia Persona", "CL", subject_type="person")
        self.assertEqual(result["identity"]["status"], "unresolved")
        self.assertFalse(result["identity"]["identity_verified"])
        self.assertEqual(result["unassigned_evidence"][0]["payload"]["matched_names"][0]["name_type"], "alias:Low")

    def test_uk_duplicate_alias_dedup_and_both_headers(self):
        for field in ("Designation Type", "Individual, Entity, Ship"):
            c = connector(3, uk_csv(field))
            records = list(c.search("Uno Simulado"))
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0].record_id, "SIM001")
            self.assertEqual(records[0].payload["source_measures"], ["SIM Measure"])
            self.assertEqual(c.coverage_detail["source_publication_date"], "20-Dec-2026")
            self.assertEqual(c.coverage_detail["source_rows"], 4)
            self.assertEqual(c.coverage_detail["source_designations_scanned"], 1)
            self.assertEqual(list(c.search("Ficticia Persona")), [])

    def test_source_errors_and_unknown_format_not_no_hit(self):
        for parse, raw in [(parse_ofac, b"<sdnList/>"), (parse_un, b"<CONSOLIDATED_LIST/>"), (parse_uk, b"<html>access denied</html>")]:
            with self.assertRaises(ValueError):
                parse(raw)
        c = connector(0, b"<html>access denied</html>")
        result = Engine([c]).investigate("Ficticia Uno SA", "CL")
        self.assertEqual(result["coverage"][0]["status"], "error")
        self.assertEqual(result["coverage"][0]["detail"]["status"], "source_unavailable")
        self.assertFalse(result["evidence"])
        with self.assertRaises(ValueError):
            parse_ofac(OFAC.replace(b"Record_Count>2", b"Record_Count>4"))
        with self.assertRaises(ValueError):
            parse_ofac(b'<!DOCTYPE foo [<!ENTITY bar "test">]><sdnList/>')

    def test_http_status_independent_coverage(self):
        def blocked(_):
            raise HTTPError(SOURCES[1][1], 403, "Forbidden", {}, None)
        c = SanctionsConnector("CL", *SOURCES[1], subject_type="company", loader=blocked)
        result = Engine([c, connector(0, OFAC)]).investigate("Ficticia Uno SA", "CL")
        self.assertEqual(result["coverage"][0]["detail"]["http_status"], 403)
        self.assertEqual(result["coverage"][0]["status"], "error")
        self.assertEqual(result["coverage"][1]["status"], "queried")
        self.assertEqual(len(result["evidence"]), 1)

    def test_no_match_only_for_valid_parsed_source(self):
        c = connector(0, OFAC)
        result = Engine([c]).investigate("No existe", "CL")
        self.assertEqual(result["coverage"][0]["status"], "queried")
        self.assertEqual(result["coverage"][0]["detail"]["status"], "completed")
        self.assertEqual(result["coverage"][0]["detail"]["matching_designations"], 0)
        self.assertIn("not establish absence", result["interpretation"])
        self.assertEqual(len(sanctions_connectors("CL", "company")), 5)
        self.assertEqual(len(sanctions_connectors("CL", "person")), 4)
        self.assertNotEqual(SOURCES[0][1], SOURCES[1][1])


if __name__ == "__main__":
    unittest.main()
