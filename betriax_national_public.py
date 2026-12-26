"""Official public company datasets. Downloads stay in the local copy of betriax_cache."""
import csv
import io
import json
import re
import unicodedata
import zipfile
from datetime import datetime, timezone
from hashlib import sha256
from html.parser import HTMLParser
from urllib.parse import urlparse, urljoin
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError
from pathlib import Path
from betriax_cache import cached, downloaded_at
from betriax_core import Evidence

CMF_URL = "https://www.cmfchile.cl/cmf/principal/Entidades-Fiscalizadas/Bancos-e-Instituciones-Financieras/Bancos/"
SUNAT_URL = "https://www2.sunat.gob.pe/padron_reducido_ruc.zip"
def now(): return datetime.now(timezone.utc).isoformat()

def tokens(s):
    bare="".join(c for c in unicodedata.normalize("NFKD",s.casefold()) if not unicodedata.combining(c))
    return re.findall(r"\w+",bare)

def words(s):
    """Words without accents; initials written with or without periods are the same word (S.A.A. = SAA)."""
    return tuple(w.replace(" ","") for w in re.findall(r"\b\w(?: \w\b)+|\w+"," ".join(tokens(s))))

# One byte per character, so the archives can be filtered before decoding each row.
_FOLD=bytes((lambda c:ord(c) if len(c)==1 and ord(c)<256 else i)("".join(x for x in unicodedata.normalize("NFKD",chr(i).casefold()) if not unicodedata.combining(x))) for i in range(256))
def fold(raw): return raw.translate(_FOLD)
def hint(query):
    """Longest word of the query: a row without it cannot match."""
    return max(tokens(query),key=len,default="").encode("latin-1","ignore")

def match(query, name):
    if " ".join(tokens(query)) in {"banco","bank","sociedad","empresa","chile","peru"}:
        return None
    # As written, and with the initials joined.
    kinds={compare(tuple(tokens(query)),tuple(tokens(name))),compare(words(query),words(name))}
    return next((k for k in ("normalized_label_exact","normalized_label_candidate") if k in kinds),None)

def compare(q,n):
    if not q:return None
    if q==n:return "normalized_label_exact"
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
        body=response.read()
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
        m=re.search(r"^(.+?)\s*\(\s*C[oó]digo\s+SBIF\s*:\s*(\d{2,3})\s*[-–]",s,re.I)
        if m:
            name,code=m.groups();code=code.zfill(3)
            if code in self.rows and self.rows[code]!=name:raise ValueError("Conflicting bank identifier")
            self.rows[code]=name.strip()
    def validated(self):
        if not self.rows:raise ValueError("Empty or unrecognized CMF bank directory")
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

def download_zip(url,hosts,output):
    with fetch(url,hosts) as response:
        while True:
            block=response.read(1024*1024)
            if not block:break
            output.write(block)
    output.seek(0)

class TaxArchiveConnector(CompanySource):
    """Only legal entity records of the public archive; it is never uploaded."""
    identifier_pattern=r"\d{9,11}"
    company_prefix=b""
    def __init__(self,path=None):
        self.path=path
    def companies(self,archive):
        """Every valid legal entity of the archive; self.count and self.rejected describe the whole reading."""
        members=[x for x in archive.infolist() if not x.is_dir() and Path(x.filename).name.casefold()==self.member]
        if len(members)!=1:raise ValueError("Expected official text member")
        self.count=self.rejected=0
        valid=re.compile(self.identifier_pattern.encode()+rb"(?:\|[^|]*){%d,}\Z"%(self.min_fields-1),re.ASCII|re.DOTALL).match
        with archive.open(members[0]) as data:
            for raw in data:
                if self.count and valid(raw) and not raw.startswith(self.company_prefix):
                    self.count+=1;continue
                if not raw.strip():continue
                if self.count==0:raw=raw.removeprefix(b"\xef\xbb\xbf")
                row=raw.decode(self.encoding).rstrip("\r\n").split("|")
                if row[0].strip().casefold() in {"ruc","rnc","rnc/cedula","rnc/cédula"}:continue
                if len(row)<self.min_fields or not re.fullmatch(self.identifier_pattern,row[0].strip(),re.ASCII):
                    # Log structure only, never taxpayer names or identifiers.
                    if self.schema_diagnostic is None:
                        self.schema_diagnostic={"rows_valid_before_error":self.count,"field_count":len(row),"identifier_length":len(row[0].strip()),"identifier_ascii_digits":bool(re.fullmatch(r"[0-9]+",row[0].strip()))}
                    # Never repair or guess identifiers; excluded rows are reported as partial coverage.
                    self.rejected+=1
                    continue
                self.count+=1
                fields=[x.strip() for x in row[:4]]
                # Personal records are never retained.
                if self.is_company(fields[0]) and fields[1]:yield fields
        if not self.count:
            raise ValueError("Unexpected tax directory schema" if self.rejected else "Empty tax registry")
    def write_index(self,out):
        """Legal entities of the public archive, checked once per download; the last line keeps the totals."""
        with zipfile.ZipFile(cached(self.url,lambda raw:download_zip(self.url,self.hosts,raw))) as archive:
            for fields in self.companies(archive):out.write("|".join(fields).encode(self.encoding)+b"\n")
        out.write(b"#"+json.dumps([self.count,self.rejected,self.schema_diagnostic]).encode())
    def read_index(self,query):
        path=cached(self.url+"#companies",self.write_index)
        key=hint(query)
        with open(path,"rb") as data:
            for raw in data:
                if raw.startswith(b"#"):self.count,self.rejected,self.schema_diagnostic=json.loads(raw[1:])
                elif key in fold(raw):yield raw.decode(self.encoding).rstrip("\n").split("|")
    def read_rows(self,rows,query):
        matches={}
        for ident,name,*state in rows:
            # Only match name or explicitly provided corporate identifier.
            kind="identifier_candidate" if query.strip()==ident else match(query,name)
            if kind:
                payload={"registered_name":name,"corporate_tax_id":ident,"query_match":kind,"identity_verified":False,
                         "scope":"taxpayer registry archive; not incorporation, ownership, clearance or solvency"}
                if self.country=="PE":payload.update({"taxpayer_status":state[0],"domicile_condition":state[1]})
                if ident in matches and matches[ident]!=(name,payload):raise ValueError("Conflicting matching tax records")
                matches[ident]=(name,payload)
        return matches
    def search(self,entity):
        self.schema_diagnostic=None
        stage="open_archive" if self.path else "download"
        try:
            if self.path:
                with zipfile.ZipFile(self.path) as archive:
                    stage="scan_archive";matches=self.read_rows(self.companies(archive),entity)
            else:
                matches=self.read_rows(self.read_index(entity),entity)
            count,rejected=self.count,self.rejected
        except Exception as exc:
            self.error(exc)
            self.coverage_detail["failure_stage"]=stage
            if self.schema_diagnostic:self.coverage_detail["schema_diagnostic"]=self.schema_diagnostic
            safe_reasons={"Unexpected official publisher URL","Expected official text member","Unexpected tax directory schema","Empty tax registry","Conflicting matching tax records"}
            if str(exc) in safe_reasons:self.coverage_detail["reason"]=str(exc)
            raise
        self.coverage_detail={"source_url":self.url,"status":"partial_malformed_rows" if rejected else ("matches" if matches else "no_match_in_registry_archive"),"scope":"legal entity tax identifiers only","rows_scanned":count,"rows_rejected":rejected,"archive_traversed":True,"mode":"supplied_snapshot" if self.path else "public_download","downloaded_at":None if self.path else downloaded_at(self.url)}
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
    identifier_pattern=r"\d{11}";company_prefix=b"20"
    def is_company(self,ident): return bool(re.fullmatch(r"20\d{9}",ident))
