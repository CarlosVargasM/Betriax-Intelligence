"""Bounded connectivity check: public portal metadata and one deliberately fictional OCID.
No personal or company-name queries. Never writes remote response bodies.
"""
import json
from urllib.error import HTTPError
from urllib.request import Request, build_opener
from urllib.parse import urlencode
from betriax_procurement_international import PE_API, PE_HOSTS, NoRedirect, download, ocds_releases
from betriax_official_roles import role_source_plan
from betriax_peru_sbs import check_sbs_listing

def probe_page(url):
    try:
        with build_opener(NoRedirect()).open(Request(url,method="HEAD",headers={"User-Agent":"Betriax source validation/1.0"}),timeout=12) as res:
            return {"url":url,"http_status":res.status,"access":"reachable"}
    except HTTPError as e:
        return {"url":url,"http_status":e.code,"access":"not_confirmed"}
    except Exception as e:
        return {"url":url,"access":"not_confirmed","error_type":type(e).__name__}

def probe_pe():
    fake="ocds-dgv273-sim-betriax-nonexistent"
    url=PE_API+"?"+urlencode({"ocid":fake})
    try:
        data,encoding=download(url,PE_HOSTS,"/api/")
        obj=json.loads(data.decode(encoding))
        releases=list(ocds_releases(obj))
        if any(r.get("ocid")!=fake for r in releases) or (obj.get("links") or {}).get("next"):
            return {"url":url,"access":"filter_not_confirmed"}
        return {"url":url,"access":"json_response_confirmed","record_count":len(releases)}
    except HTTPError as e:
        return {"url":url,"http_status":e.code,"access":"not_confirmed"}
    except Exception as e:
        return {"url":url,"access":"not_confirmed","error_type":type(e).__name__}

if __name__=="__main__":
    pages=["https://www.ccgp.gov.cn/sjbzjgf/202403/t20240304_21594369.htm",
           "https://contratacionesabiertas.oece.gob.pe/api"]
    pages += [r["url"] for c in ("CL","PE","CN") for r in role_source_plan(c)]
    # Parallel HEAD calls reduce elapsed time; no response bodies are stored.
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=4) as pool:
        results=list(pool.map(probe_page,pages))
    results.append(probe_pe())
    results.append(check_sbs_listing())
    print(json.dumps({"probe":"metadata, synthetic OCID, and SBS directory structure only","results":results},ensure_ascii=False,indent=2))
