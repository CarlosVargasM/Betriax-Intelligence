"""Read explicit public procurement records from Peru (OCDS) and China (CCGP).

Search scope is the supplied package, OCIDs or notices, not the full national database.
No bulk download or bypass of authentication is attempted.
"""
import json
import re
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler

from betriax_core import Evidence, normalize

PE_API = "https://contratacionesabiertas.oece.gob.pe/api/v1/records"
PE_HOSTS = {"contratacionesabiertas.oece.gob.pe", "contratacionesabiertas.osce.gob.pe"}
CN_HOSTS = {"www.ccgp.gov.cn", "ccgp.gov.cn"}
MAX_BYTES = 20 * 1024 * 1024

def validate_url(url, hosts, prefix=None):
    p = urlsplit(url)
    if p.scheme != "https" or p.hostname not in hosts or p.username or p.password or p.port not in (None, 443):
        raise ValueError("Expected HTTPS official publisher URL")
    if prefix and not p.path.startswith(prefix):
        raise ValueError("Unexpected source path")
    return url

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # Do not follow redirects away from official source, or into sign-in gateways.
        return None

def download(url, hosts, prefix=None):
    validate_url(url, hosts, prefix)
    with build_opener(NoRedirect()).open(Request(url, headers={"User-Agent":"Betriax compliance public-record reader/1.0"}), timeout=25) as r:
        data = r.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise ValueError("Source exceeds permitted size")
        return data, r.headers.get_content_charset() or "utf-8"

def read_file(path):
    with open(path, "rb") as stream:
        data = stream.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("File exceeds permitted size")
    return data

def now():
    return datetime.now(timezone.utc).isoformat()

def ocds_releases(data):
    if not isinstance(data, dict): raise ValueError("Expected OCDS package")
    if "records" in data:
        if not isinstance(data["records"], list): raise ValueError("Invalid OCDS records")
        for record in data["records"]:
            # Use compiled release only; avoid guessing whether historical amendments supersede each other.
            if not isinstance(record.get("compiledRelease"), dict):
                raise ValueError("Record needs compiledRelease")
            yield record["compiledRelease"]
    elif isinstance(data.get("releases"), list):
        yield from data["releases"]
    elif "ocid" in data:
        yield data
    else:
        raise ValueError("Unrecognized OCDS package")

def monetary(obj):
    if not isinstance(obj, dict): return None
    value, currency = obj.get("amount"), obj.get("currency")
    if isinstance(value, bool) or not isinstance(value, (int, float, str)) or not currency:
        return None
    try:
        n = Decimal(str(value))
        if not n.is_finite(): return None
        return {"amount": str(n), "currency": str(currency)}
    except InvalidOperation:
        return None

class PeruOCDSConnector:
    country = "PE"
    category = "procurement"
    name = "OECE SEACE - bounded OCDS records"
    subject_types = {"company"}
    def __init__(self, path=None, ocids=(), supplier_id=None):
        if not path and not ocids: raise ValueError("Supply OCDS package or explicit OCIDs")
        self.path, self.ocids, self.supplier_id = path, tuple(dict.fromkeys(ocids)), supplier_id
        if len(self.ocids) > 25: raise ValueError("At most 25 OCIDs per query")
        if any(not re.fullmatch(r"ocds-dgv273-[A-Za-z0-9_-]+", x) for x in self.ocids):
            raise ValueError("Expected official SEACE OCID")

    def packages(self):
        if self.path:
            yield json.loads(read_file(self.path).decode("utf-8-sig")), "https://contratacionesabiertas.oece.gob.pe/descargas"
        for ocid in self.ocids:
            url = PE_API + "?" + urlencode({"ocid":ocid})
            data, encoding = download(url, PE_HOSTS, "/api/")
            obj = json.loads(data.decode(encoding))
            # Restrict to requested OCID and fail if API ignored the filter or data spans pages.
            if (obj.get("links") or {}).get("next"):
                raise ValueError("OCID query was paginated; supply explicit compiled package")
            if any(r.get("ocid") != ocid for r in ocds_releases(obj)):
                raise ValueError("OCDS API returned a different OCID")
            yield obj, url

    def search(self, entity):
        for package, source in self.packages():
            for release in ocds_releases(package):
                ocid = release.get("ocid")
                if not isinstance(ocid, str) or not ocid.startswith("ocds-dgv273-"):
                    raise ValueError("Unexpected OCDS publisher or missing OCID")
                parties = {p.get("id"):p for p in release.get("parties", []) if p.get("id")}
                buyer = release.get("buyer") or {}
                for award in release.get("awards", []):
                    award_id = award.get("id")
                    if award_id is None or award.get("status") != "active": continue
                    for supplier in award.get("suppliers", []):
                        party = parties.get(supplier.get("id"),{})
                        name = supplier.get("name") or party.get("name")
                        if not name or normalize(name) != normalize(entity): continue
                        ident = party.get("identifier") or {}
                        official_id = ident.get("id")
                        supplier_key = supplier.get("id") or official_id
                        if not supplier_key: continue
                        if self.supplier_id is not None and self.supplier_id not in (supplier_key, official_id): continue
                        common = {"ocid":ocid,"award_id":str(award_id),"supplier_name":name,
                                  "supplier_id":supplier_key,"buyer":buyer.get("name"),
                                  "coverage":"supplied_processes_only","identity_verified":False}
                        yield Evidence("PE","procurement",name,source,
                              f"{ocid}:award:{award_id}:{supplier_key}",
                              {**common,"record_type":"award","status":"active","value":monetary(award.get("value")),
                               "date":award.get("date")},now())
                        for contract in release.get("contracts", []):
                            if str(contract.get("awardID")) != str(award_id) or contract.get("id") is None: continue
                            yield Evidence("PE","procurement",name,source,
                                f"{ocid}:contract:{contract['id']}:{supplier_key}",
                                {**common,"record_type":"contract","status":contract.get("status"),
                                 "value":monetary(contract.get("value")),"date":contract.get("dateSigned")},now())

class NoticeParser(HTMLParser):
    """Extract text blocks and table cells without collecting unrelated contact fields."""
    def __init__(self):
        super().__init__(convert_charrefs=True); self.parts=[]; self.block=[]; self.rows=[]; self.row=None; self.cell=None; self.hidden=0
    def flush(self):
        t=" ".join("".join(self.block).split())
        if t:self.parts.append(t)
        self.block=[]
    def handle_starttag(self, tag, attrs):
        if tag in ("script","style"): self.hidden+=1;return
        if self.hidden:return
        if tag in ("p","div","br","h1","h2","h3","h4","li","tr","table"): self.flush()
        if tag=="tr":self.row=[]
        if tag in ("td","th") and self.row is not None:self.cell=[]
    def handle_endtag(self,tag):
        if tag in ("script","style"):self.hidden=max(0,self.hidden-1);return
        if self.hidden:return
        if tag in ("td","th") and self.cell is not None:
            self.row.append(" ".join("".join(self.cell).split()));self.cell=None
        if tag=="tr" and self.row is not None:self.rows.append(self.row);self.row=None
        if tag in ("p","div","br","h1","h2","h3","h4","li","tr","table"):self.flush()
    def handle_data(self,data):
        if self.hidden:return
        self.block.append(data)
        if self.cell is not None:self.cell.append(data)

def cn_amount(text):
    v=text.replace(",","").strip()
    match=re.search(r"(\d+(?:\.\d+)?)\s*[（(]?\s*(万元|元)",v)
    if not match:return None
    amount=Decimal(match.group(1))*(10000 if match.group(2)=="万元" else 1)
    return {"amount":str(amount),"currency":"CNY","reported_unit":match.group(2)}

def parse_ccgp(html):
    p=NoticeParser();p.feed(html);p.flush()
    text="\n".join(p.parts)
    code=re.search(r"项目编号\s*[：:]\s*([^\n]+)",text)
    title=re.search(r"项目名称\s*[：:]\s*([^\n]+)",text)
    if not code or not title:raise ValueError("Unrecognized CCGP award notice")
    project=code.group(1).split("（")[0].strip();name=title.group(1).strip()
    # Restrict parsing to award result section; do not extract address/contact/person fields.
    start=re.search(r"(?:三|3)[、.．]\s*(?:中标[（(]成交[）)]信息|采购结果|中标信息|成交信息)",text)
    if not start:raise ValueError("CCGP result section not found")
    end=re.search(r"(?:四|4)[、.．]", text[start.end():])
    section=text[start.end():start.end()+end.start()] if end else text[start.end():]
    results=[]
    # Paragraph format: supplier name then amount, bounded by next supplier.
    blocks=re.split(r"供应商名称\s*[：:]\s*",section)[1:]
    for block in blocks:
        lines=block.splitlines()
        if not lines:continue
        supplier=lines[0].strip()
        amount=re.search(r"(?:中标[（(]成交[）)]金额|中标金额|成交金额)\s*[：:]\s*([^\n]+)",block)
        if supplier and amount:results.append((supplier,cn_amount(amount[1]),None))
    # Table format: only tables with supplier and explicit award amount headers.
    indices=None
    for row in p.rows:
        heads=[re.sub(r"\s","",x) for x in row]
        if "供应商名称" in heads and any("金额" in x and ("中标" in x or "成交" in x) for x in heads):
            indices=(heads.index("供应商名称"),next(i for i,x in enumerate(heads) if "金额" in x and ("中标" in x or "成交" in x)))
            continue
        if indices is not None and len(row)>max(indices):
            supplier,amount=row[indices[0]].strip(),cn_amount(row[indices[1]])
            if supplier and amount and supplier in section:results.append((supplier,amount,None))
    if not results:raise ValueError("No supported award lines in CCGP notice")
    # Keep separate award lines, not aggregate across lots or suppliers.
    return project,name,results

class ChinaCCGPConnector:
    country="CN";category="procurement";name="CCGP - supplied public award notices";subject_types={"company"}
    def __init__(self, paths=None, notices=()):
        self.paths=dict(paths or {});self.notices=tuple(dict.fromkeys(notices))
        if not self.paths and not self.notices:raise ValueError("Supply CCGP award notices")
        if len(set(self.paths)|set(self.notices))>25:raise ValueError("At most 25 notices per query")
        for url in set(self.paths)|set(self.notices):validate_url(url,CN_HOSTS,"/cggg/")
    def search(self,entity):
        for url in dict.fromkeys([*self.paths,*self.notices]):
            if url in self.paths:data,encoding=read_file(self.paths[url]),"utf-8-sig"
            else:data,encoding=download(url,CN_HOSTS,"/cggg/")
            project,title,rows=parse_ccgp(data.decode(encoding))
            for index,(name,value,_) in enumerate(rows,1):
                if normalize(name)!=normalize(entity):continue
                yield Evidence("CN","procurement",name,url,
                    f"{url}:award-line:{index}",
                    {"project_id":project,"project_name":title,"supplier_name":name,"value":value,
                     "record_type":"published_award_notice","coverage":"supplied_notices_only",
                     "identity_verified":False},now())
