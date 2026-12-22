"""Documented public-office evidence for manual PEP review, not a PEP decision.
Authorized, source-scoped local extracts only; never publish real-person reports.
"""
import csv
import re
from datetime import date, datetime, timezone
from urllib.parse import urlsplit
from betriax_core import Evidence, normalize

SOURCES={
 "CL":{"INFOPROBIDAD":("infoprobidad.cl","https://www.infoprobidad.cl/DatosAbiertos/Catalogos")},
 "PE":{"CGR":("datosabiertos.gob.pe","https://www.datosabiertos.gob.pe/dataset/declaraciones-juradas-de-intereses-presentadas-ante-la-contralor%C3%ADa")},
 "CN":{"STATE_COUNCIL":("english.www.gov.cn","https://english.www.gov.cn/institutions/")},
}
FIELDS={"authority","name","candidate_key","role","organization","document_id","document_date","source_url"}
def pep_source_plan(country):
    return [{"authority":key,"url":v[1],"status":"authorized_source_extract_required","scope":"public office evidence only; not an exhaustive PEP register"} for key,v in SOURCES[country].items()]
def valid_url(country,authority,url):
    if authority not in SOURCES[country]:return False
    try:
        p=urlsplit(url);host=SOURCES[country][authority][0]
        return p.scheme=="https" and (p.hostname==host or (p.hostname or "").endswith("."+host)) and not p.username and not p.password and p.port in (None,443)
    except ValueError:return False
class PublicOfficeReviewConnector:
    category="pep";name="Public office documentation — review required";subject_types={"person"}
    def __init__(self,country,path):self.country=country;self.path=path;self.coverage_detail={}
    def search(self,entity):
        self.coverage_detail={"scope":"authorized local extracts of public office; name matches only","pep_status_verified":False,"identity_verified":False,"exhaustive":False}
        with open(self.path,encoding="utf-8-sig",newline="") as f:
            rows=csv.DictReader(f)
            if not FIELDS.issubset(rows.fieldnames or set()):raise ValueError("Missing public office record fields")
            count=0;accepted=0
            for row in rows:
                count+=1
                if count>100000:raise ValueError("Public office extract exceeds row limit")
                if normalize(row["name"] or "")!=normalize(entity):continue
                if any(not isinstance(row[k],str) or not row[k].strip() or len(row[k])>1000 for k in FIELDS):raise ValueError("Invalid public office record")
                if not valid_url(self.country,row["authority"],row["source_url"]):raise ValueError("Unexpected public office publisher")
                if not re.fullmatch(r"[A-Z0-9_-]{1,80}",row["candidate_key"]) or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,100}",row["document_id"]):raise ValueError("Opaque documentary reference required")
                date.fromisoformat(row["document_date"])
                key=self.country+":"+row["authority"]+":"+row["candidate_key"]
                accepted+=1
                yield Evidence(self.country,self.category,row["name"],row["source_url"],key+":"+row["document_id"],{"entity_type":"person","subject_id":key,"role":row["role"],"organization":row["organization"],"document_date":row["document_date"],"document_id":row["document_id"],"authority":row["authority"],"identity_verified":False,"pep_status_verified":False,"review_status":"manual_review_required","scope":"public office evidence only; no automated PEP classification or negative clearance"},datetime.now(timezone.utc).isoformat())
            self.coverage_detail.update(status="local_extract_reviewed",rows_scanned=count,accepted=accepted)
