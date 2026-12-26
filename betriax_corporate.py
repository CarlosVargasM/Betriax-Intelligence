"""Public GLEIF legal entity registry connector; coverage limited to LEI holders."""
import json
from datetime import datetime, timezone
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from betriax_core import Evidence, COUNTRIES
from betriax_national_public import match, tokens

LEGAL_FORMS = {"ltd", "limited", "inc", "corp", "corporation", "company", "llc", "plc", "ltda", "limitada",
               "sac", "saa", "sociedad", "anonima", "cerrada", "abierta", "the", "and", "del", "los", "las"}


def key_words(entity):
    """Distinctive words of the name. The registry matches any of the words it receives, so a legal
    form such as "Co., Ltd." alone returns hundreds of unrelated companies."""
    every = tokens(entity)
    return [w for w in every if (len(w) > 2 or w.isdigit()) and w not in LEGAL_FORMS] or every


def named(entity, names):
    """How the first compatible name matches, or None when a distinctive word is missing."""
    needed = set(key_words(entity))
    kinds = [match(entity, n) or "all_key_words" for n in names
             if needed <= set(tokens(n)) or match(entity, n)]
    return min(kinds, key=("normalized_label_exact", "normalized_label_candidate", "all_key_words").index, default=None)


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
        fields=["entity.legalName","fulltext"]
        search=" ".join(key_words(entity))
        self.coverage_detail["search_words"]=search
        for field in fields:
            self.coverage_detail["fields_checked"].append(field)
            found=0
            query=urlencode({"filter["+field+"]":search,"filter[entity.legalAddress.country]":self.country,"page[size]":100})
            url="https://api.gleif.org/api/v1/lei-records?"+query
            pages=0
            while url:
                if not url.startswith("https://api.gleif.org/"):raise ValueError("Unexpected pagination host")
                pages+=1
                try:
                    with urlopen(Request(url,headers={"Accept":"application/vnd.api+json"}),timeout=30) as response:
                        data=json.load(response)
                except HTTPError as exc:
                    self.coverage_detail.update(status="error",http_status=exc.code,failed_field=field)
                    raise
                for row in data["data"]:
                    attrs=row["attributes"];info=attrs["entity"]
                    if info["legalAddress"]["country"]!=self.country:continue
                    # Both searches return approximate results: keep only the names compatible with the query.
                    sources=[("entity.legalName",[info["legalName"]])]+[("entity."+k+".name",info.get(k) or []) for k in ("otherNames","transliteratedOtherNames")]
                    name_field,kind=next(((label,k) for label,items in sources if (k:=named(entity,[x["name"] for x in items if isinstance(x,dict) and isinstance(x.get("name"),str)]))),(None,None))
                    if kind is None:
                        self.coverage_detail["unrelated_discarded"]=self.coverage_detail.get("unrelated_discarded",0)+1
                        continue
                    found+=1
                    payload=dict(attrs)
                    payload["betriax_name_match"]={"field":name_field,"search_field":field,"match":kind,"identity_verified":False,"query_name":entity}
                    yield Evidence(self.country,self.category,info["legalName"]["name"],"https://api.gleif.org/api/v1/lei-records/"+row["id"],row["id"],payload,datetime.now(timezone.utc).isoformat())
                url=data.get("links",{}).get("next")
            if found:
                self.coverage_detail.update(status="matches",match_field=field,records=found)
                return
        self.coverage_detail["status"]="no_candidates_in_checked_fields"

def corporate_connectors():
    return [GleifConnector(country) for country in sorted(COUNTRIES)]
