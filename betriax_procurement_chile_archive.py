import csv,io,tempfile,zipfile,unicodedata
from datetime import datetime,timezone
from urllib.request import urlopen
from betriax_core import Evidence

def norm(s):
    return "".join(c for c in unicodedata.normalize("NFKD",s.casefold()) if c.isalnum())

class ChileProcurementArchive:
    country="CL"
    category="procurement"
    name="ChileCompra datos abiertos"
    subject_types={"company"}
    def __init__(self,year,month):
        if not 2015<=year<=2100 or not 1<=month<=12:raise ValueError("Invalid archive period")
        self.url=f"https://transparenciachc.blob.core.windows.net/oc-da/{year}-{month}.zip"
        self.coverage_detail={}
    def search(self,entity):
        scanned=matches=total=0
        with tempfile.TemporaryFile() as f:
            with urlopen(self.url,timeout=90) as r:
                while chunk:=r.read(1024*1024):
                    total+=len(chunk)
                    if total>250*1024**2:raise ValueError("Download limit")
                    f.write(chunk)
            with zipfile.ZipFile(f) as z:
                if sum(m.file_size for m in z.infolist())>2*1024**3:raise ValueError("Expanded limit")
                for m in z.infolist():
                    if not m.filename.lower().endswith(".csv"):continue
                    with z.open(m) as raw:
                        stream=io.TextIOWrapper(raw,encoding="latin-1")
                        header=stream.readline()
                        delimiter=";" if header.count(";")>header.count(",") else ","
                        reader=csv.DictReader(stream,fieldnames=next(csv.reader([header],delimiter=delimiter)),delimiter=delimiter)
                        cols=[h for h in reader.fieldnames if norm(h)=="nombreproveedor"]
                        if not cols:continue
                        for row in reader:
                            scanned+=1
                            if any(norm(row.get(h) or "")==norm(entity) for h in cols):
                                matches+=1
                                if matches<=100:
                                    yield Evidence("CL",self.category,entity,self.url,self.url,{"archive_member":m.filename,"row_number":scanned,"supplier":row[cols[0]],"identity_verified":False,"match_type":"exact_normalized_name"},datetime.now(timezone.utc).isoformat())
        self.coverage_detail={"rows_scanned":scanned,"matching_rows":matches,"returned":min(matches,100),"exhaustive":False}
        if not scanned:raise ValueError("Supplier column or rows missing")
