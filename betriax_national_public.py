"""Bounded official public company datasets. Raw downloads stay in temporary files."""
import csv
import io
import re
import tempfile
import time
import unicodedata
import zipfile
from datetime import datetime, timezone
from hashlib import sha256
from html.parser import HTMLParser
from urllib.parse import urlparse, urljoin
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError
from pathlib import Path
from betriax_core import Evidence

CMF_URL = "https://www.cmfchile.cl/cmf/principal/Entidades-Fiscalizadas/Bancos-e-Instituciones-Financieras/Bancos/"
SUNAT_URL = "https://www2.sunat.gob.pe/padron_reducido_ruc.zip"
def now(): return datetime.now(timezone.utc).isoformat()

def words(s):
    bare="".join(c for c in unicodedata.normalize("NFKD",s.casefold()) if not unicodedata.combining(c))
    return tuple(re.findall(r"\w+",bare))

def match(query, name):
    q,n=words(query),words(name)
    if not q or q in {("banco",),("bank",),("sociedad",),("empresa",),("chile",),("peru",)}:
        return None
    if q==n: return "normalized_label_exact"
    if len(q)<len(n) and (len(q)>1 or len(q[0])>=5) and any(n[i:i+len(q)]==q for i in range(len(n)-len(q)+1)):
        return "normalized_label_candidate"
    return None

class SafeRedirect(HTTPRedirectHandler):
    def __init__(self,hosts): self.hosts=hosts; super().__init__()
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        validate(newurl,self.hosts)
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def validate(url,hosts):
    u=urlparse(url)
    if u.scheme!="https" or u.hostname not in hosts or u.username or u.password or u.port not in (None,443):
        raise ValueError("Unexpected official publisher URL")
    return url

def fetch(url,hosts):
    validate(url,hosts)
    res=build_opener(SafeRedirect(hosts)).open(Request(url,headers={"User-Agent":"Betriax public company record reader/1.0"}),timeout=30)
    try: validate(res.geturl(),hosts)
    except Exception: res.close();raise
    return res

def html_page(url,hosts):
    with fetch(url,hosts) as response:
        body=response.read(5_000_001)
        if len(body)>5_000_000:raise ValueError("HTML too large")
        text=body.decode(response.headers.get_content_charset() or "utf-8")
        return text

class CMFParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True);self.stack=[];self.rows={}
    def handle_starttag(self,tag,attrs):
        if tag=="li": self.stack.append([])
    def handle_data(self,data):
        if self.stack:self.stack[-1].append(data)
    def handle_endtag(self,tag):
        if tag!="li" or not self.stack:return
        s=" ".join(" ".join(self.stack.pop()).split())
        m=re.search(r"^(.{2,200}?)\s*\(\s*C[oó]digo\s+SBIF\s*:\s*(\d{2,3})\s*[-–]",s,re.I)
        if m:
            name,code=m.groups();code=code.zfill(3)
            if code in self.rows and self.rows[code]!=name:raise ValueError("Conflicting bank identifier")
            self.rows[code]=name.strip()
    def validated(self):
        if len(self.rows)<10:raise ValueError("Incomplete CMF bank directory")
        return self.rows

class CompanySource:
    subject_types={"company"}
    category="corporate"
    def error(self,exc):
        self.coverage_detail={"status":"source_unavailable","source_url":self.url,"error_type":type(exc).__name__}
        if isinstance(exc,HTTPError): self.coverage_detail["http_status"]=exc.code

class ChileCMFBanksConnector(CompanySource):
    country="CL";name="CMF Chile – directorio de bancos";url=CMF_URL
    def search(self,entity):
        try:
            parser=CMFParser();parser.feed(html_page(self.url,{"www.cmfchile.cl","cmfchile.cl"}));parser.close();rows=parser.validated()
        except Exception as exc:self.error(exc);raise
        matches=[(code,name,k) for code,name in rows.items() if (k:=match(entity,name))]
        self.coverage_detail={"source_url":self.url,"status":"matches" if matches else "no_match_in_bounded_list","scope":"CMF bank directory only","rows":len(rows)}
        for code,name,kind in matches:
            yield Evidence("CL","corporate",name,self.url,"CMF-SBIF-"+code,{"listed_name":name,"sbif_code":code,"query_match":kind,"identity_verified":False,"scope":"bank roster only; not sanctions or solvency evidence"},now())

def download_zip(url,hosts,max_bytes,output):
    with fetch(url,hosts) as response:
        total=0; deadline=time.monotonic()+120
        while True:
            if time.monotonic()>deadline:raise TimeoutError("Time budget for registry download exceeded")
            block=response.read(1024*1024)
            if not block:break
            total+=len(block)
            if total>max_bytes:raise ValueError("ZIP exceeds download limit")
            output.write(block)
    output.seek(0)

class TaxArchiveConnector(CompanySource):
    """Only legal entity records; source content is never uploaded or kept after query."""
    identifier_pattern=r"\d{9,11}"
    archive_limit=150_000_000
    expanded_limit=1_500_000_000
    def __init__(self,path=None):
        self.path=path
    def read_rows(self,archive,query):
        members=[x for x in archive.infolist() if not x.is_dir() and Path(x.filename).name.casefold()==self.member]
        if len(members)!=1 or members[0].file_size>self.expanded_limit:raise ValueError("Expected bounded official text member")
        count=0;rejected=0;total=0;matches={};deadline=time.monotonic()+180
        with archive.open(members[0]) as data:
            for raw in data:
                total+=1
                if total%10000==0 and time.monotonic()>deadline:raise TimeoutError("Registry scan time budget exceeded")
                if len(raw)>20000:raise ValueError("Invalid archive record length")
                if not raw.strip():continue
                if count==0:raw=raw.removeprefix(b"\xef\xbb\xbf")
                row=raw.decode(self.encoding).rstrip("\r\n").split("|")
                if row[0].strip().casefold() in {"ruc","rnc","rnc/cedula","rnc/cédula"}:continue
                if len(row)<self.min_fields or not re.fullmatch(self.identifier_pattern,row[0].strip(),re.ASCII):
                    # Log structure only, never taxpayer names or identifiers.
                    if self.schema_diagnostic is None:
                        self.schema_diagnostic={"rows_valid_before_error":count,"field_count":len(row),"identifier_length":len(row[0].strip()),"identifier_ascii_digits":bool(re.fullmatch(r"[0-9]+",row[0].strip()))}
                    rejected+=1
                    # Never repair/guess identifiers. Isolated anomalous rows are
                    # excluded; reject a broadly incompatible archive.
                    if rejected>1000:raise ValueError("Unexpected tax directory schema")
                    continue
                count+=1
                ident,name=row[0].strip(),row[1].strip()
                if not self.is_company(ident) or not name:continue
                # Only match name or explicitly provided corporate identifier. Never retain personal records.
                kind="identifier_candidate" if query.strip()==ident else match(query,name)
                if kind:
                    if len(matches)>=100 and ident not in matches:raise ValueError("Too many matching entities; refine query")
                    payload={"registered_name":name,"corporate_tax_id":ident,"query_match":kind,"identity_verified":False,
                             "scope":"taxpayer registry archive; not incorporation, ownership, clearance or solvency"}
                    if self.country=="PE":payload.update({"taxpayer_status":row[2].strip(),"domicile_condition":row[3].strip()})
                    if ident in matches and matches[ident]!=(name,payload):raise ValueError("Conflicting matching tax records")
                    matches[ident]=(name,payload)
        if not count:
            raise ValueError("Unexpected tax directory schema" if rejected else "Empty tax registry")
        if rejected and rejected/(count+rejected)>0.0001 and count+rejected>=10000:
            raise ValueError("Unexpected tax directory schema")
        return matches,count,rejected
    def search(self,entity):
        self.schema_diagnostic=None
        stage="open_archive" if self.path else "download"
        try:
            if self.path:
                with zipfile.ZipFile(self.path) as archive:
                    stage="scan_archive";matches,count,rejected=self.read_rows(archive,entity)
            else:
                with tempfile.TemporaryFile() as out:
                    download_zip(self.url,self.hosts,self.archive_limit,out)
                    stage="open_archive"
                    with zipfile.ZipFile(out) as archive:
                        stage="scan_archive";matches,count,rejected=self.read_rows(archive,entity)
        except Exception as exc:
            self.error(exc)
            self.coverage_detail["failure_stage"]=stage
            if self.schema_diagnostic:self.coverage_detail["schema_diagnostic"]=self.schema_diagnostic
            safe_reasons={"Unexpected official publisher URL","ZIP exceeds download limit","Expected bounded official text member","Unexpected tax directory schema","Invalid archive record length","Empty tax registry","Too many matching entities; refine query","Conflicting matching tax records","Registry scan time budget exceeded","Time budget for registry download exceeded"}
            if str(exc) in safe_reasons:self.coverage_detail["reason"]=str(exc)
            raise
        self.coverage_detail={"source_url":self.url,"status":"partial_malformed_rows" if rejected else ("matches" if matches else "no_match_in_registry_archive"),"scope":"legal entity tax identifiers only","rows_scanned":count,"rows_rejected":rejected,"archive_traversed":True,"mode":"supplied_snapshot" if self.path else "public_download"}
        if rejected:
            self.coverage_detail["schema_diagnostic"]=self.schema_diagnostic
            self.coverage_detail["interpretation"]="Valid corporate matches retained; malformed rows excluded; search is incomplete."
        for ident,(name,payload) in matches.items():
            yield Evidence(self.country,self.category,name,self.url,self.prefix+ident,payload,now())
        if rejected:
            # Engine preserves emitted records and marks the source partial/error,
            # even if the requested entity did not appear among valid rows.
            raise ValueError("Registry contains excluded malformed rows")

class PeruSUNATConnector(TaxArchiveConnector):
    country="PE";name="SUNAT Perú – padrón reducido del RUC";url=SUNAT_URL
    hosts={"www2.sunat.gob.pe","www.sunat.gob.pe"};member="padron_reducido_ruc.txt";encoding="latin-1";min_fields=4;prefix="SUNAT-RUC-"
    identifier_pattern=r"\d{11}"
    archive_limit=700_000_000;expanded_limit=5_000_000_000
    def is_company(self,ident): return bool(re.fullmatch(r"20\d{9}",ident))
