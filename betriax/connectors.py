"""Explicit manual corporate registry lookup and evidence ingestion."""
from urllib.parse import urlencode
from dataclasses import dataclass

@dataclass(frozen=True)
class Lookup:
    jurisdiction: str
    registry_id: str
    source: str
    url: str
    mode: str = "manual"

def lookup(jurisdiction, registry_id):
    country=jurisdiction.strip().upper()
    identifier=registry_id.strip()
    if not identifier:
        raise ValueError("Registry identifier required")
    sources={"PE":("SUNAT","https://www.sunat.gob.pe/"),"CN":("GSXT","https://www.gsxt.gov.cn/")}
    if country not in sources:
        raise ValueError("Jurisdiction not supported")
    name,url=sources[country]
    return Lookup(country,identifier,name,url)

def ingest(engine,entity,claim,source):
    return engine.evidence(entity,claim,source,status="unverified")
