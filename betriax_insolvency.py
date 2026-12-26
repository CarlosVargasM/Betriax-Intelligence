"""Corporate insolvency records from authorized official extracts only."""
import csv
from datetime import date,datetime,timezone
from urllib.parse import urlsplit
from betriax_core import Evidence,normalize

SOURCES={
 "CL":("Superir","https://www.superir.gob.cl/tramites/solicitud-certificados/",("superir.gob.cl","boletinconcursal.cl")),
 "PE":("Indecopi IFCO","https://www.gob.pe/10366-obtener-informacion-de-deudores-acogidos-a-los-procedimientos-concursales-ifco",("gob.pe","indecopi.gob.pe")),
 "CN":("People's Courts","https://zxfw.court.gov.cn",("court.gov.cn",)),
}
FIELDS={"company","case_id","case_type","status","document_date","source_url"}
def insolvency_route(country):
    name,url,_=SOURCES[country]
    return {"source":name,"url":url,"status":"interactive_or_authorized_extract_required","scope":"corporate insolvency proceedings; no live search verified"}
def valid_url(country,url):
    try:
        p=urlsplit(url)
        return p.scheme=="https" and any(p.hostname==h or (p.hostname or "").endswith("."+h) for h in SOURCES[country][2]) and not p.username and not p.password and p.port in (None,443)
    except ValueError:return False
class InsolvencyExportConnector:
    category="judicial";subject_types={"company"}
    def __init__(self,country,path):self.country=country;self.path=path;self.name=SOURCES[country][0]+" — insolvency extract";self.coverage_detail={}
    def search(self,entity):
        self.coverage_detail={"provider_id":"insolvency_export","origin":SOURCES[self.country][1],"scope":"authorized corporate insolvency extracts only","identity_verified":False,"exhaustive":False}
        with open(self.path,encoding="utf-8-sig",newline="") as f:
            rows=csv.DictReader(f)
            if not FIELDS.issubset(rows.fieldnames or []):raise ValueError("Missing insolvency fields")
            count=0
            for row in rows:
                count+=1
                if normalize(row["company"] or "")!=normalize(entity):continue
                if any(not isinstance(row[k],str) or not row[k].strip() for k in FIELDS):raise ValueError("Invalid insolvency record")
                if not valid_url(self.country,row["source_url"]):raise ValueError("Unexpected insolvency publisher")
                date.fromisoformat(row["document_date"])
                yield Evidence(self.country,self.category,row["company"],row["source_url"],row["case_id"],{"provider_id":"insolvency_export","case_id":row["case_id"],"court":row.get("court"),"case_type":row["case_type"],"case_status":row["status"],"document_date":row["document_date"],"source_updated_at":row.get("source_updated_at"),"official":True,"origin":SOURCES[self.country][1],"identity_verified":False,"acquisition":"authorized_official_extract","scope":"case record; does not establish current insolvency or liability"},datetime.now(timezone.utc).isoformat())
            self.coverage_detail.update(status="local_extract_reviewed",rows_scanned=count)

