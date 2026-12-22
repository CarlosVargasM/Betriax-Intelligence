"""Bounded public registration metadata of an explicitly declared corporate domain.
IANA bootstrap maps TLD to authoritative RDAP service. No registrant/contact data,
ownership claim, IP queries, or following referral links.
"""
import json,re
from datetime import datetime,timezone
from urllib.parse import quote,urlsplit
from urllib.request import Request,build_opener,HTTPRedirectHandler
from urllib.error import HTTPError
from betriax_domain import validate_domain
from betriax_core import Evidence,COUNTRIES

BOOTSTRAP="https://data.iana.org/rdap/dns.json"
ALLOWED_EVENTS={"registration","expiration","last changed","last update of RDAP database","transfer","reregistration","reinstantiation"}
ALLOWED_STATUS={"active","inactive","locked","ok","pending create","pending delete","pending renew","pending transfer","pending update","client delete prohibited","client renew prohibited","client transfer prohibited","client update prohibited","server delete prohibited","server renew prohibited","server transfer prohibited","server update prohibited","client hold","server hold","redemption period","renew period","transfer period","auto renew period","add period","associated","validated","proxy","private","removed","obscured"}
MAX_BYTES=2*1024*1024
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None
def fetch_json(url):
    req=Request(url,headers={"Accept":"application/rdap+json, application/json","User-Agent":"Betriax corporate-domain metadata"})
    with build_opener(NoRedirect()).open(req,timeout=20) as r:raw=r.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:raise ValueError("Exceeded bounded RDAP response")
    data=json.loads(raw)
    if not isinstance(data,dict):raise ValueError("Invalid RDAP response")
    return data
def select_base(data,tld):
    services=data.get("services")
    if not isinstance(services,list) or len(services)>10000:raise ValueError("Invalid IANA bootstrap")
    candidates=[]
    for item in services:
        if not isinstance(item,list) or len(item)!=2 or not isinstance(item[0],list) or not isinstance(item[1],list):raise ValueError("Invalid IANA service")
        if tld not in item[0]:continue
        for url in item[1]:
            try:
                p=urlsplit(url)
                if p.scheme!="https" or p.username or p.password or p.port not in (None,443) or p.query or p.fragment:continue
                validate_domain(p.hostname)
                if not re.fullmatch(r"/[A-Za-z0-9_./~-]*",p.path or "/") or ".." in p.path.split("/"):continue
                candidates.append(url.rstrip("/")+"/")
            except (ValueError,TypeError):continue
    return sorted(set(candidates))[0] if candidates else None
def parse_record(data,domain):
    if data.get("objectClassName")!="domain" or validate_domain(data.get("ldhName"))!=domain:raise ValueError("Unexpected RDAP domain record")
    status=data.get("status",[]);events=data.get("events",[])
    if not isinstance(status,list) or len(status)>100 or not isinstance(events,list) or len(events)>100:raise ValueError("Unexpected RDAP metadata")
    dates=[]
    for e in events:
        if not isinstance(e,dict) or e.get("eventAction") not in ALLOWED_EVENTS:continue
        value=e.get("eventDate")
        if not isinstance(value,str) or len(value)>40:continue
        try:
            parsed=datetime.fromisoformat(value.replace("Z","+00:00"))
            if parsed.tzinfo is None:continue
        except ValueError:continue
        dates.append({"action":e["eventAction"],"date":parsed.isoformat()})
    return {"domain":domain,"registration_status":[x for x in status if isinstance(x,str) and x in ALLOWED_STATUS],
            "registration_events":dates,"identity_verified":False,"ownership_verified":False,
            "scope":"Public domain registry metadata only; no registrant or contact fields, not proof of corporate ownership."}
class CorporateRDAPConnector:
    category="public_web";name="IANA / RDAP · registro público de dominio";subject_types={"company"}
    def __init__(self,country,domain,loader=fetch_json):
        if country not in COUNTRIES:raise ValueError("Unknown country")
        self.country=country;self.domain=validate_domain(domain);self.loader=loader;self.coverage_detail={}
    def search(self,entity):
        self.coverage_detail={"bootstrap":BOOTSTRAP,"scope":"One exact declared public domain; registrant/contact fields omitted","ownership_verified":False}
        base=select_base(self.loader(BOOTSTRAP),self.domain.rsplit(".",1)[1])
        if not base:
            self.coverage_detail["status"]="no_https_registry_in_bootstrap"
            raise ValueError("No eligible IANA registry")
        url=base+"domain/"+quote(self.domain,safe="")
        try:data=self.loader(url)
        except HTTPError as e:
            self.coverage_detail.update(status="http_error",http_status=e.code)
            if e.code==404:
                self.coverage_detail["status"]="registry_no_record"
                return
            raise
        record=parse_record(data,self.domain)
        self.coverage_detail.update(status="completed",records=1)
        yield Evidence(self.country,self.category,entity,url,"RDAP:"+self.domain,record,datetime.now(timezone.utc).isoformat())
