"""Persistent, bounded monitoring of unresolved public corporate connectors.

No personal records, raw evidence, tokens or query response bodies are saved.
This is an automatic retry queue for sources, not an autonomous developer.
"""
import argparse
import base64
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone, timedelta
import json
import os
from pathlib import Path
from betriax_core import Engine
from betriax_national_public import PeruSUNATConnector
from betriax_peru_sbs import PeruSBSConnector
from betriax_org_presence import GitlabGroupConnector
from betriax_public_web import CorporateAdverseMedia
from betriax_actions import api_request

FILENAME="ESTADO_FUENTES.json"
CASES={
    "sunat": (4,"PE","Scotiabank Peru",PeruSUNATConnector),
    "sbs": (4,"PE","Scotiabank Peru",PeruSBSConnector),
    "gitlab": (10,"CL","GitLab",lambda:GitlabGroupConnector("CL")),
    "gdelt": (12,"PE","Scotiabank Peru",lambda:CorporateAdverseMedia("PE")),
}
FORMAT="betriax-monitor-v1"
def now(): return datetime.now(timezone.utc).isoformat()
def classify(coverage):
    detail=coverage.get("detail",{})
    state=detail.get("status",detail.get("access",""))
    partial=(coverage.get("partial_evidence_retained") or detail.get("incomplete")
             or detail.get("possibly_truncated") or
             (isinstance(state,str) and state.startswith("partial")))
    if partial:status="partial"
    elif coverage.get("status")=="queried":status="validated_bounded"
    else:status="pending"
    safe={"status":status,"records":int(coverage.get("records",0)),
          "source_status":coverage.get("status","unknown")}
    for k in ("http_status","rows_scanned","rows_rejected","archive_traversed"):
        v=detail.get(k)
        if isinstance(v,(int,bool)):safe[k]=v
    for k in ("failure_stage",):
        if detail.get(k) in ("download","open_archive","scan_archive"):safe[k]=detail[k]
    return safe
def probe(key):
    stage,country,query,factory=CASES[key]
    try:
        connector=factory()
        r=Engine([connector]).investigate(query,country)
        coverage=next(c for c in r["coverage"] if c.get("source")==connector.name)
        result=classify(coverage)
    except Exception:
        result={"status":"pending","records":0,"source_status":"probe_exception"}
    return {"stage":stage,"country":country,"checked_at":now(),**result}
def load_previous(path):
    if not path.exists():return {}
    data=json.loads(path.read_text(encoding="utf-8"))
    if data.get("format")!=FORMAT or not isinstance(data.get("sources"),dict):
        raise ValueError("Invalid monitoring checkpoint")
    return data["sources"]
def due(key, previous, force=False):
    if force:return True
    if previous.get("status")=="validated_bounded":return False
    if key=="sunat" and previous.get("status")=="partial" and previous.get("archive_traversed") is True:
        try:
            checked=datetime.fromisoformat(previous["checked_at"])
            if checked.tzinfo and datetime.now(timezone.utc)-checked<timedelta(days=7):return False
        except (ValueError,TypeError,KeyError):
            pass
    return True

def run(previous, force=False):
    results={k:v for k,v in previous.items() if k in CASES and isinstance(v,dict)}
    pending=[k for k in CASES if due(k,results.get(k,{}),force)]
    with ThreadPoolExecutor(max_workers=3) as pool:
        for key,value in zip(pending,pool.map(probe,pending)):results[key]=value
    return {"format":FORMAT,"updated_at":now(),"commit":os.getenv("GITHUB_SHA"),
            "run_id":os.getenv("GITHUB_RUN_ID"),"sources":results,
            "next_automatic":[k for k in CASES if results.get(k,{}).get("status")!="validated_bounded"],
            "retry_policy":"Pending sources daily; traversed SUNAT archive with publisher anomalies weekly; manually force to recheck.",
            "next_development":"PLAN_INTEGRACION.md",
            "scope":"Retries only the four selected unresolved connectors; not full 21-stage validation."}
def publish(path,request=api_request):
    repo=os.environ["GITHUB_REPOSITORY"]
    if repo!="CarlosVargasM/Betriax-Intelligence":raise ValueError("Unexpected repository")
    token=os.environ["GITHUB_TOKEN"]
    data=path.read_bytes()
    if len(data)>100_000 or json.loads(data).get("format")!=FORMAT:raise ValueError("Invalid checkpoint")
    url="https://api.github.com/repos/"+repo+"/contents/"+FILENAME
    code,old=request("GET",url+"?ref=main",token)
    if code not in (200,404):raise RuntimeError("Unable to read checkpoint")
    body={"message":"Update automated source validation checkpoint","branch":"main",
          "content":base64.b64encode(data).decode("ascii")}
    if code==200:body["sha"]=old["sha"]
    code,_=request("PUT",url,token,body)
    if code not in (200,201):raise RuntimeError("Unable to persist checkpoint")
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--output",default="monitor-result.json")
    p.add_argument("--force",action="store_true")
    p.add_argument("--publish",action="store_true")
    a=p.parse_args();path=Path(a.output)
    if a.publish:publish(path)
    else:
        result=run(load_previous(Path(FILENAME)),a.force)
        path.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        print(json.dumps(result,ensure_ascii=False,indent=2))
