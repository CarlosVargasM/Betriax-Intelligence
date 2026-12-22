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
