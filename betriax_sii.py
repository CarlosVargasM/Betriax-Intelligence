import csv,io,tempfile,zipfile
from urllib.request import urlopen
from datetime import datetime,timezone
from betriax_core import Evidence,normalize

class SIIRegistryConnector:
    country="CL"
    category="corporate"
    name="SII nómina personas jurídicas"
    subject_types={"company"}
    url="https://www.sii.cl/estadisticas/nominas/PUB_NOMBRES_PJ.zip"
    def __init__(self,rut=None):
        self.rut=rut.replace(".","").replace("-","").upper() if rut else None
        self.coverage_detail={}
    def search(self,entity):
        scanned=matches=total=0
        with tempfile.TemporaryFile() as f:
            with urlopen(self.url,timeout=90) as response:
                while chunk:=response.read(1048576):
                    total+=len(chunk)
                    if total>300*1024**2:raise ValueError("Download limit")
                    f.write(chunk)
            with zipfile.ZipFile(f) as z:
                member=z.getinfo("PUB_NOMBRES_PJ.txt")
                if member.file_size>2*1024**3:raise ValueError("Expanded limit")
                with z.open(member) as raw:
                    rows=csv.DictReader(io.TextIOWrapper(raw,encoding="latin1"),delimiter="\t")
                    if not {"RUT","DV","RAZON_SOCIAL","COD_SUBTIPO","FECHA_INICIO_VIG","FECHA_TG_VIG"}.issubset(rows.fieldnames or []):raise ValueError("Unexpected SII schema")
                    for row in rows:
                        scanned+=1
                        name=row["RAZON_SOCIAL"].strip()
                        rut=row["RUT"].strip()+"-"+row["DV"].strip()
                        if normalize(name)!=normalize(entity) or (self.rut and rut.replace("-","").upper()!=self.rut):continue
                        matches+=1
                        if matches<=100:
                            yield Evidence("CL",self.category,name,self.url,rut,{"legal_name":name,"registry_id":rut,"entity_subtype":row["COD_SUBTIPO"],"activity_start":row["FECHA_INICIO_VIG"],"activity_end":row["FECHA_TG_VIG"],"identity_verified":False},datetime.now(timezone.utc).isoformat())
        self.coverage_detail={"rows_scanned":scanned,"matching_rows":matches,"returned":min(matches,100)}
        if not scanned:raise ValueError("Empty SII archive")
