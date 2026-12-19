"""Public procurement ingestion; no credentials stored."""
import json, os
from urllib.parse import urlencode
from urllib.request import urlopen
from decimal import Decimal

def chile_lookup(resource, params, opener=urlopen):
    if resource not in {"licitaciones","ordenesdecompra"}:
        raise ValueError("Unsupported resource")
    ticket=os.environ.get("CHILECOMPRA_TICKET")
    if not ticket:
        return {"status":"credential_required","records":[]}
    query=urlencode({**params,"ticket":ticket})
    with opener("https://api.mercadopublico.cl/servicios/v1/publico/"+resource+".json?"+query,timeout=30) as response:
        data=json.load(response)
    return {"status":"retrieved","records":data["Listado"]}

def supplier_awards(package, supplier_id):
    """Exact identifier matching in OCDS; retain original award and provenance."""
    if not supplier_id.strip():
        raise ValueError("Supplier identifier required")
    result={}
    for release in package.get("releases",[]):
        for award in release.get("awards",[]):
            if any(s.get("id")==supplier_id or s.get("identifier",{}).get("id")==supplier_id for s in award.get("suppliers",[])):
                key=(release["ocid"],award["id"])
                result[key]={"ocid":key[0],"release_id":release["id"],"award":award,"source":package.get("uri"),"date":release.get("date")}
    return list(result.values())
