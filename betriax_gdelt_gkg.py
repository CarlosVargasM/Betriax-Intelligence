"""Official GDELT GKG fallback; metadata candidates, not article findings."""
import io, zipfile, re, unicodedata
from urllib.request import urlopen
from datetime import datetime, timezone, timedelta
from urllib.error import HTTPError
from betriax_core import Evidence
from betriax_public_web import article_url
ROOT="https://data.gdeltproject.org/gdeltv2/"
THEMES=("CORRUPTION","FRAUD","MONEY_LAUNDERING","BRIBERY","SANCTIONS")
def norm(s):
    return " ".join(unicodedata.normalize("NFKC",s).casefold().split())
def latest():
    with urlopen(ROOT+"lastupdate.txt",timeout=30) as r:
        manifest=r.read(65536).decode()
    names=re.findall(r"\b(\d{14}\.gkg\.csv\.zip)\b",manifest)
    if not names: raise ValueError("Missing GKG archive")
    stamp=datetime.strptime(names[0][:14],"%Y%m%d%H%M%S")
    for offset in range(5):
        name=(stamp-timedelta(minutes=15*offset)).strftime("%Y%m%d%H%M%S")+".gkg.csv.zip"
        try:
            with urlopen(ROOT+name,timeout=60) as r:
                data=r.read(50_000_001)
            if len(data)>50_000_000: raise ValueError("Archive limit")
            return name,data
        except HTTPError as exc:
            if exc.code!=404: raise
    raise ValueError("No available GKG archive in latest five intervals")
def scan(data, names):
    wanted={norm(n):n for n in names}
    matches={n:[] for n in names}
    seen=set()
    rows=0
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        info=z.infolist()[0]
        if info.file_size>300_000_000: raise ValueError("Expanded archive limit")
        with z.open(info) as f:
            for line in f:
                cols=line.decode("utf-8").rstrip("\r\n").split("\t")
                if len(cols)<27: raise ValueError("Invalid GKG row")
                rows+=1
                url=article_url(cols[4])
                if not url: continue
                orgs={norm(x) for x in cols[13].split(";")}
                themes=[x for x in cols[7].split(";") if any(t in x for t in THEMES)]
                for key in orgs & wanted.keys():
                    name=wanted[key]
                    if (name,url) in seen: continue
                    seen.add((name,url))
                    matches[name].append({"url":url,"themes":themes,"indexed_at":cols[1],"publisher":cols[3]})
    return rows,matches
class GKGAdverseMedia:
    category="news"
    subject_types={"company"}
    name="GDELT GKG official archive"
    def __init__(self,country):
        self.country=country
        self.coverage_detail={}
    def search(self,entity):
        archive,data=latest()
        rows,matches=scan(data,[entity])
        self.coverage_detail={"archive":archive,"rows_scanned":rows,"exhaustive":False,"window":"latest GKG archive only","access":"response_validated"}
        for m in matches[entity]:
            if m["themes"]:
                yield Evidence(self.country,self.category,entity,m["url"],m["url"],{**m,"identity_verified":False,"allegation_verified":False,"article_reviewed":False},datetime.now(timezone.utc).isoformat())
