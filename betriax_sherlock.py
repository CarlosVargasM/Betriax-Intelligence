"""Review explicitly declared institutional accounts from Sherlock CSV exports."""
import csv
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit
from betriax_core import Evidence

class SherlockInstitutionalConnector:
    category="public_web"
    name="Sherlock — declared institutional accounts"
    subject_types={"company"}
    def __init__(self,country,path,declared_urls):
        self.country=country
        self.path=Path(path)
        self.urls=set(declared_urls)
        if not self.urls or len(self.urls)>100:raise ValueError("Supply 1–100 declared institutional account URLs")
        for url in self.urls:
            p=urlsplit(url)
            if p.scheme!="https" or not p.hostname or p.username or p.password or p.query or p.fragment:raise ValueError("Invalid institutional URL")
        self.coverage_detail={}
    def search(self,entity):
        self.coverage_detail={"scope":"declared institutional URLs in supplied Sherlock export only","identity_verified":False,"live_validated":False}
        if self.path.stat().st_size>10_000_000:raise ValueError("Export too large")
        seen=set()
        with self.path.open(encoding="utf-8-sig",newline="") as f:
            reader=csv.DictReader(f)
            fields=set(reader.fieldnames or [])
            if not {"name","url_user","exists"}.issubset(fields):raise ValueError("Unsupported Sherlock CSV schema")
            for count,row in enumerate(reader,1):
                if count>10000:raise ValueError("Export row limit")
                url=row["url_user"]
                if url not in self.urls or row["exists"].strip().casefold() not in {"claimed","yes","true"} or url in seen:continue
                seen.add(url)
                yield Evidence(self.country,self.category,entity,url,url,{"platform":row["name"],"acquisition":"supplied_sherlock_export","identity_verified":False,"account_status":"reported_present_not_independently_verified"},datetime.now(timezone.utc).isoformat())
        self.coverage_detail.update(status="export_reviewed",matches=len(seen))


class SherlockInstitutionalLiveConnector:
    category="public_web"
    name="Sherlock catalog — institutional URL checks"
    subject_types={"company"}
    def __init__(self,country,declared_urls):
        self.country=country
        self.urls=tuple(dict.fromkeys(declared_urls))
        self.coverage_detail={}
        if not self.urls or len(self.urls)>25:raise ValueError("Supply 1–25 institutional URLs")
    def search(self,entity):
        from urllib.request import Request,build_opener,HTTPRedirectHandler
        from urllib.error import HTTPError
        import json,re
        class NoRedirect(HTTPRedirectHandler):
            def redirect_request(self,*args,**kwargs):return None
        catalog=json.loads((Path(__file__).parent/"original-engine/app/resources/sherlock-data.json").read_text(encoding="utf-8"))
        allowed={}
        for name,row in catalog.items():
            if not isinstance(row,dict) or name.startswith("$"):continue
            template=row.get("url","")
            if not isinstance(template,str) or template.count("{}")!=1:continue
            if row.get("errorType") not in ("status_code","message","response_url"):continue
            if row.get("isNSFW") or row.get("urlProbe") or row.get("request_method","GET")!="GET":continue
            if row.get("errorType")=="message" and not row.get("errorMsg"):continue
            pattern=re.escape(template).replace(re.escape("{}"),r"[A-Za-z0-9_.-]{1,100}")
            for url in self.urls:
                if re.fullmatch(pattern,url) and urlsplit(url).scheme=="https":allowed[url]=(name,row)
        self.coverage_detail={"scope":"declared institutional URLs; supported GET catalog entries; redirects not followed","requested":len(self.urls),"checks":[],"identity_verified":False}
        for url in self.urls:
            if url not in allowed:
                self.coverage_detail["checks"].append({"url":url,"status":"unsupported"});continue
            try:
                with build_opener(NoRedirect()).open(Request(url,headers={"User-Agent":"Betriax institutional account check"}),timeout=15) as r:status=r.status; body=r.read(1000001) if allowed[url][1]["errorType"]=="message" else b""
            except HTTPError as e:
                status=e.code; body=b""
                if status in (301,302,303,307,308):
                    from urllib.parse import urljoin
                    target=urljoin(url,e.headers.get("Location",""))
                    self.coverage_detail["checks"].append({"url":url,"http_status":status,"redirect_target":target,"status":"redirect_unconfirmed"})
                    continue
            except Exception:
                self.coverage_detail["checks"].append({"url":url,"status":"unavailable"});continue
            self.coverage_detail["checks"].append({"url":url,"http_status":status})
            name,row=allowed[url]
            if status==200 and row["errorType"]=="message":
                markers=row["errorMsg"] if isinstance(row["errorMsg"],list) else [row["errorMsg"]]
                if len(body)>1000000 or not body or any(m in body.decode("utf-8",errors="replace") for m in markers):continue
            if status==200:
                yield Evidence(self.country,self.category,entity,url,url,{"platform":name,"detection_method":row["errorType"],"identity_verified":False,"account_status":"http_200_candidate","scope":"declared URL response; not proof of ownership"},datetime.now(timezone.utc).isoformat())
        self.coverage_detail["status"]="bounded_checks_completed"
