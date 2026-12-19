"""Judicial evidence from public corporate case records; no access-control bypass."""
import csv
from datetime import datetime, timezone
from betriax_core import Evidence, normalize

COURTS = {
    "CL": "https://oficinajudicialvirtual.pjud.cl/",
    "PE": "https://cej.pj.gob.pe/cej/",
    "CN": "https://wenshu.court.gov.cn/",
}

class JudicialExportConnector:
    category = "judicial"
    def __init__(self, country, path):
        self.country = country
        self.url = COURTS[country]
        self.name = "Official judicial records " + country
        self.path = path

    def search(self, entity):
        with open(self.path, encoding="utf-8-sig", newline="") as f:
            rows = csv.DictReader(f)
            required = {"company", "case_id", "court", "status"}
            if not required.issubset(rows.fieldnames or []):
                raise ValueError("Missing judicial record fields")
            for row in rows:
                if normalize(row["company"]) != normalize(entity):
                    continue
                if not row["case_id"].strip():
                    continue
                yield Evidence(self.country, self.category, row["company"], self.url, row["case_id"], {"court": row["court"], "status": row["status"], "acquisition": "official_export", "identity_verified": False}, datetime.now(timezone.utc).isoformat())

def judicial_search_route(country, entity):
    if not entity.strip():
        raise ValueError("Empty company")
    return {"country": country, "entity": entity, "url": COURTS[country], "status": "interactive_search_required"}
