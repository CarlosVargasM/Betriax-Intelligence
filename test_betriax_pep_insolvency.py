import tempfile,unittest,csv
from pathlib import Path
from betriax_core import Engine
from betriax_pep import PublicOfficeReviewConnector,pep_source_plan
from betriax_insolvency import InsolvencyExportConnector,insolvency_route
class Tests(unittest.TestCase):
    def file(self,rows):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);p=Path(t.name)/"fixture.csv"
        with p.open("w",encoding="utf-8",newline="") as f:
            w=csv.writer(f);w.writerows(rows)
        return p
    def test_role_no_classification(self):
        p=self.file([["authority","name","candidate_key","role","organization","document_id","document_date","source_url"],["INFOPROBIDAD","Ficticio Uno","REF-001","Cargo ficticio","Org ficticia","DOC-1","2026-01-01","https://www.infoprobidad.cl/example"]])
        r=Engine([PublicOfficeReviewConnector("CL",p)]).investigate("Ficticio Uno","CL",subject_type="person")
        self.assertEqual(len(r["evidence"]),1);self.assertFalse(r["evidence"][0]["payload"]["pep_status_verified"])
        self.assertFalse(r["identity"]["identity_verified"])
        self.assertEqual(Engine([PublicOfficeReviewConnector("CL",p)]).investigate("Ficticio Uno","CL")["evidence"],[])
    def test_role_bad_host(self):
        p=self.file([["authority","name","candidate_key","role","organization","document_id","document_date","source_url"],["CGR","Ficticio Uno","REF-001","Cargo ficticio","Org ficticia","DOC-1","2026-01-01","https://datosabiertos.gob.pe.invalid/example"]])
        r=Engine([PublicOfficeReviewConnector("PE",p)]).investigate("Ficticio Uno","PE",subject_type="person")
        self.assertEqual(next(c for c in r["coverage"] if c["category"]=="pep")["status"],"error")
    def test_insolvency_document_not_current_status(self):
        p=self.file([["company","case_id","case_type","status","document_date","source_url"],["Empresa Ficticia","A-1","Reorganización","Publicado","2026-01-01","https://www.superir.gob.cl/test"]])
        r=Engine([InsolvencyExportConnector("CL",p)]).investigate("Empresa Ficticia","CL")
        self.assertEqual(len(r["evidence"]),1);self.assertFalse(r["evidence"][0]["payload"]["identity_verified"])
        self.assertEqual(r["evidence"][0]["payload"]["acquisition"],"authorized_official_extract")
    def test_routes(self):
        for c in ("CL","PE","CN"):
            self.assertTrue(pep_source_plan(c)[0]["url"].startswith("https://"))
            self.assertEqual(insolvency_route(c)["status"],"interactive_or_authorized_extract_required")
