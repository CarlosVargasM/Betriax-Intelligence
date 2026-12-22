"""Public GLEIF legal entity registry connector; coverage limited to LEI holders."""
import json
from datetime import datetime, timezone
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from betriax_core import Evidence, COUNTRIES, normalize

class GleifConnector:
    category = "corporate"
    name = "GLEIF"
    def __init__(self, country):
        if country not in COUNTRIES:
            raise ValueError("Unsupported country")
        self.country = country

    def search(self, entity):
        # Native legal names can differ from a Latin-script search (notably CN).
        # Alternate-name fallback runs only after zero legal-name candidates.
        self.coverage_detail={"scope":"LEI holders; legal name and, if empty, alternate source names", "identity_verified":False,"fields_checked":[]}
        fields=["entity.legalName","entity.otherNames.name","entity.transliteratedOtherNames.name"]
        for field in fields:
            self.coverage_detail["fields_checked"].append(field)
            found=0
            query=urlencode({"filter["+field+"]":entity,"filter[entity.legalAddress.country]":self.country,"page[size]":100})
            url="https://api.gleif.org/api/v1/lei-records?"+query
            pages=0
            while url:
                if not url.startswith("https://api.gleif.org/"):raise ValueError("Unexpected pagination host")
                pages+=1
                if pages>10:raise ValueError("GLEIF pagination limit")
                with urlopen(Request(url,headers={"Accept":"application/vnd.api+json"}),timeout=30) as response:
                    data=json.load(response)
                for row in data["data"]:
                    attrs=row["attributes"];info=attrs["entity"]
                    if info["legalAddress"]["country"]!=self.country:continue
                    if field!="entity.legalName":
                        alt_key="otherNames" if field=="entity.otherNames.name" else "transliteratedOtherNames"
                        # Exact normalized alternative only; never conflate similar company names.
                        if not any(isinstance(x,dict) and isinstance(x.get("name"),str) and normalize(x["name"])==normalize(entity) for x in (info.get(alt_key) or [])):continue
                    found+=1
                    payload=dict(attrs)
                    if field!="entity.legalName":payload["betriax_name_match"]={"field":field,"identity_verified":False,"query_name":entity}
                    yield Evidence(self.country,self.category,info["legalName"]["name"],"https://api.gleif.org/api/v1/lei-records/"+row["id"],row["id"],payload,datetime.now(timezone.utc).isoformat())
                url=data.get("links",{}).get("next")
            if found:
                self.coverage_detail.update(status="matches",match_field=field,records=found)
                return
        self.coverage_detail["status"]="no_candidates_in_checked_fields"

def corporate_connectors():
    return [GleifConnector(country) for country in sorted(COUNTRIES)]
