"""Public organization-only presence search; no individual accounts or private enrichment."""
import json
import re
from datetime import datetime, timezone
from urllib.parse import urlencode, quote
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError
from betriax_core import Evidence, normalize

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None

def get_json(url):
    with build_opener(NoRedirect()).open(Request(url,headers={"Accept":"application/json","User-Agent":"Betriax-public-company/1.0"}),timeout=20) as res:
        raw=res.read(2_000_001)
    if len(raw)>2_000_000: raise ValueError("Response exceeds limit")
    return json.loads(raw)

def company_query(entity):
    name=" ".join(entity.split())
    if not 3<=len(name)<=180 or any(c in name for c in '\\"') or any(ord(c)<32 for c in name):
        raise ValueError("Invalid corporate name")
    return name

class GithubOrganizationConnector:
    category="public_web";name="GitHub · organizaciones públicas";subject_types={"company"}
    def __init__(self,country):self.country=country;self.coverage_detail={}
    def search(self,entity):
        self.coverage_detail={"scope":"first 10 organization candidates; exact displayed company name or organization handle only","identity_verified":False}
        try:
            name=company_query(entity)
            url="https://api.github.com/search/users?"+urlencode({"q":f'"{name}" in:login,name type:org',"per_page":10})
            data=get_json(url)
            if not isinstance(data,dict) or not isinstance(data.get("items"),list) or not isinstance(data.get("total_count"),int):raise ValueError("Invalid search response")
            self.coverage_detail.update(total_candidates=data["total_count"],bounded=True,incomplete=bool(data.get("incomplete_results")) or data["total_count"]>10)
            for row in data["items"][:10]:
                handle=row.get("login","")
                if row.get("type")!="Organization" or not re.fullmatch(r"[A-Za-z0-9-]{1,39}",handle):continue
                org=get_json("https://api.github.com/orgs/"+quote(handle,safe=""))
                if org.get("type")!="Organization" or org.get("login","").casefold()!=handle.casefold():raise ValueError("Unexpected organization record")
                display=org.get("name") or handle
                if not isinstance(display,str) or normalize(name) not in {normalize(display),normalize(handle)}:continue
                yield Evidence(self.country,self.category,display,"https://github.com/"+handle,str(org["id"]),{"platform":"GitHub","organization_handle":handle,"display_name":display,"organization_platform_verified":org.get("is_verified") is True,"identity_verified":False,"scope":"public organization account; exact label only, not proof of corporate ownership"},datetime.now(timezone.utc).isoformat())
            self.coverage_detail["status"]="partial" if self.coverage_detail["incomplete"] else "completed"
        except HTTPError as e:self.coverage_detail.update(status="error",http_status=e.code);raise
        except Exception:self.coverage_detail.update(status="error");raise

class GitlabGroupConnector:
    category="public_web";name="GitLab · grupos públicos";subject_types={"company"}
    def __init__(self,country):self.country=country;self.coverage_detail={}
    def search(self,entity):
        self.coverage_detail={"scope":"top-level public groups, first 20, exact display name or group path only","identity_verified":False}
        try:
            name=company_query(entity)
            data=get_json("https://gitlab.com/api/v4/groups?"+urlencode({"search":name,"visibility":"public","top_level_only":"true","per_page":20}))
            if not isinstance(data,list):raise ValueError("Invalid groups response")
            for row in data[:20]:
                handle=row.get("path","");display=row.get("name","")
                if row.get("visibility")!="public" or not isinstance(display,str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,100}",handle):continue
                if row.get("full_path")!=handle or normalize(name) not in {normalize(display),normalize(handle)}:continue
                yield Evidence(self.country,self.category,display,"https://gitlab.com/"+handle,str(row["id"]),{"platform":"GitLab","organization_handle":handle,"display_name":display,"identity_verified":False,"scope":"public top-level group; exact label only"},datetime.now(timezone.utc).isoformat())
            self.coverage_detail.update(status="partial" if len(data)>=20 else "completed",returned=len(data))
        except HTTPError as e:self.coverage_detail.update(status="error",http_status=e.code);raise
        except Exception:self.coverage_detail.update(status="error");raise

def organization_connectors(country):
    return [GithubOrganizationConnector(country),GitlabGroupConnector(country)]
