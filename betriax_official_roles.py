"""Import professional/representative roles from authorized official documents.

The original document must be obtained through the publisher's permitted access path.
This module does not search private persons or bypass registration/CAPTCHA.
"""
import csv
from datetime import datetime, timezone
from urllib.parse import urlsplit
from betriax_core import Evidence, normalize

ROLE_SOURCES = {
    "CL": {
        "RES": ("registrodeempresasysociedades.cl","https://www.registrodeempresasysociedades.cl/BuscarActuaciones2.aspx","company_or_document_lookup"),
        "CMF": ("cmfchile.cl","https://www.cmfchile.cl/","issuer_public_disclosure"),
    },
    "PE": {
        "SUNARP": ("sunarp.gob.pe","https://vigenciaexpress.sunarp.gob.pe/vigenciaexpress/","registry_reference_and_authorized_lookup"),
        "OECE": ("oece.gob.pe","https://conosce.oece.gob.pe/buscador/","public_procurement_roles"),
    },
    "CN": {
        "SSE": ("sse.com.cn","https://www.sse.com.cn/disclosure/listedinfo/listedcompanies/","listed_company_disclosure"),
        "GSXT": ("gsxt.gov.cn","https://www.gsxt.gov.cn/","company_lookup"),
    },
}

def role_source_plan(country):
    return [{"authority":k,"url":v[1],"access":v[2],"status":"source_document_required"}
            for k,v in ROLE_SOURCES[country].items()]

def authorized_url(country, authority, url):
    if authority not in ROLE_SOURCES[country]:return False
    domain=ROLE_SOURCES[country][authority][0]
    p=urlsplit(url)
    return (p.scheme=="https" and p.hostname is not None and
            (p.hostname==domain or p.hostname.endswith("."+domain)) and
            not p.username and not p.password and p.port in (None,443))

class OfficialRoleConnector:
    category="entity_relationships"
    subject_types={"person"}
    name="Official role document extracts"
    fields={"country","authority","name","candidate_key","organization","organization_id","role","document_id","document_date","source_url"}
    def __init__(self,country,path):
        self.country=country;self.path=path
    def search(self,entity):
        with open(self.path,encoding="utf-8-sig",newline="") as f:
            reader=csv.DictReader(f)
            if not self.fields.issubset(reader.fieldnames or ()):raise ValueError("Missing professional role fields")
            for row in reader:
                if row["country"]!=self.country or normalize(row["name"])!=normalize(entity):continue
                if not all(row[k].strip() for k in self.fields):raise ValueError("Incomplete professional role")
                if not authorized_url(self.country,row["authority"],row["source_url"]):raise ValueError("Unexpected official publisher")
                datetime.strptime(row["document_date"],"%Y-%m-%d")
                candidate=f'{self.country}:{row["authority"]}:{row["candidate_key"]}'
                # Only carry professional facts; do not import contact/address fields or infer UBO.
                payload={"entity_type":"person","subject_id":candidate,"identity_verified":False,
                         "authority":row["authority"],"document_id":row["document_id"],
                         "document_date":row["document_date"],"organization":row["organization"],
                         "organization_id":row["organization_id"],"role":row["role"],
                         "acquisition":"authorized_official_document_extract","beneficial_owner_verified":False}
                rid=":".join((candidate,row["document_id"],row["organization_id"],row["role"]))
                yield Evidence(self.country,self.category,row["name"],row["source_url"],rid,payload,datetime.now(timezone.utc).isoformat())
