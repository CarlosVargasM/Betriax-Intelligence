"""Live public GLEIF corporate name lookup, with explicit candidate status."""
import json
from urllib.parse import urlencode
from urllib.request import Request,urlopen

def search(name,country,opener=urlopen):
    if not name.strip() or country not in {"CL","PE","CN"}:
        raise ValueError("Name and supported country required")
    url="https://api.gleif.org/api/v1/lei-records?"+urlencode({"filter[entity.legalName]":name,"filter[entity.legalAddress.country]":country,"page[size]":100})
    with opener(Request(url,headers={"Accept":"application/vnd.api+json"}),timeout=30) as response:
        payload=json.load(response)
    return {"source":url,"status":"candidates" if payload["data"] else "no_match_in_gleif","records":payload["data"],"pagination":payload.get("links",{}),"identity_verified":False}

if __name__=="__main__":
    print(json.dumps(search("Multitiendas Corona","CL"),ensure_ascii=False))
