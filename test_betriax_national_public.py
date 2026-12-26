import tempfile, unittest, zipfile
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
import betriax_core
from betriax_core import Engine
from betriax_national_public import *

class NationalSources(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        isolated=patch.dict("os.environ",{"BETRIAX_CACHE_DIR":self.temp.name+"/cache"});isolated.start();self.addCleanup(isolated.stop)
    def arch(self,member,rows):
        path=Path(self.temp.name)/"fixture.zip"
        with zipfile.ZipFile(path,"w") as out:out.writestr(member,rows.encode("latin-1"))
        return path
    def test_cmf(self):
        html="<ul>"+"".join(f"<li> BANCO FICTICIO {i} (Código SBIF: {i:03} - <a>Ficha</a>)<ul><li>Marca diferente</li></ul></li>" for i in range(11))+"</ul>"
        with patch("betriax_national_public.html_page",return_value=html):
            c=ChileCMFBanksConnector()
            result=Engine([c]).investigate("Banco Ficticio 3","CL")
            self.assertEqual(result["evidence"][0]["record_id"],"CMF-SBIF-003")
            self.assertEqual(len(result["evidence"]),1)
            self.assertFalse(result["evidence"][0]["payload"]["identity_verified"])
            result=Engine([c]).investigate("inexistente","CL")
            self.assertEqual(result["coverage"][0]["detail"]["status"],"no_match_in_bounded_list")
    def test_cmf_incomplete(self):
        with patch("betriax_national_public.html_page",return_value="<html>Access Denied</html>"):
            result=Engine([ChileCMFBanksConnector()]).investigate("Bank","CL")
            self.assertEqual(result["coverage"][0]["status"],"error")
    def test_sunat(self):
        p=self.arch("padron_reducido_ruc.txt","RUC|NOMBRE|ESTADO|DOMICILIO|\n20123456789|Compañía Ficticia|ACTIVO|HABIDO|address\n10123456789|Compañía Ficticia Personal|ACTIVO|HABIDO|private\n")
        result=Engine([PeruSUNATConnector(p)]).investigate("Compañia Ficticia","PE")
        self.assertEqual(len(result["evidence"]),1)
        self.assertEqual(result["evidence"][0]["payload"]["taxpayer_status"],"ACTIVO")
        self.assertNotIn("address",str(result))
        self.assertNotIn("private",str(result))
    def test_schema_error_is_not_clearance(self):
        p=self.arch("padron_reducido_ruc.txt","RUC|NOMBRE|ESTADO|DOMICILIO|\n123456789|Invalid|ACTIVO|HABIDO|\n")
        result=Engine([PeruSUNATConnector(p)]).investigate("Invalid","PE")
        detail=result["coverage"][0]["detail"]
        self.assertEqual(detail["failure_stage"],"scan_archive")
        self.assertEqual(detail["reason"],"Unexpected tax directory schema")
        self.assertEqual(detail["schema_diagnostic"],{"rows_valid_before_error":0,"field_count":5,"identifier_length":9,"identifier_ascii_digits":True})
        self.assertNotIn("123456789",str(detail))
        self.assertEqual(result["coverage"][0]["status"],"error")
    def test_sunat_isolated_anomaly_preserves_valid_evidence(self):
        p=self.arch("padron_reducido_ruc.txt","RUC|NOMBRE|ESTADO|DOMICILIO|\n20123456789|Compañía Ficticia|ACTIVO|HABIDO|\n20X23456789|Malformed|ACTIVO|HABIDO|\n20987654321|Compañía Ficticia|ACTIVO|HABIDO|\n")
        result=Engine([PeruSUNATConnector(p)]).investigate("Compañía Ficticia","PE")
        self.assertEqual(len(result["evidence"]),2)
        detail=result["coverage"][0]["detail"]
        self.assertEqual(detail["rows_scanned"],2)
        self.assertEqual(detail["rows_rejected"],1)
        self.assertTrue(detail["archive_traversed"])
        self.assertEqual(detail["status"],"partial_malformed_rows")
        self.assertEqual(result["coverage"][0]["status"],"error")
        self.assertTrue(result["coverage"][0]["partial_evidence_retained"])
        self.assertNotIn("20X23456789",str(result))
        absent=Engine([PeruSUNATConnector(p)]).investigate("Nonexistent","PE")
        self.assertEqual(absent["coverage"][0]["status"],"error")
        self.assertEqual(absent["evidence"],[])
    def test_403(self):
        with patch("betriax_national_public.download_zip",side_effect=HTTPError(SUNAT_URL,403,"Forbidden",{},None)):
            result=Engine([PeruSUNATConnector()]).investigate("Compañía Ficticia","PE")
            self.assertEqual(result["coverage"][0]["status"],"error")
            self.assertEqual(result["coverage"][0]["detail"]["http_status"],403)
        self.assertEqual(result["coverage"][0]["detail"]["failure_stage"],"download")
if __name__=="__main__":unittest.main()
