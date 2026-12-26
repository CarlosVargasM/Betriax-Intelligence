"""Corporate evidence-review checklist; no automated risk score or clearance."""
from collections import Counter
from hashlib import sha256
import json
from datetime import datetime

REVIEW_DOMAINS={
 "Identificación societaria":("corporate",),
 "Sanciones internacionales":("sanctions",),
 "Control contable y titularidad":("beneficial_ownership","entity_relationships"),
 "Antecedentes judiciales y concursales":("judicial",),
 "Contratación pública":("procurement",),
 "Noticias públicas":("news",),
 "Presencia digital":("public_web",),
 "Geografía empresarial":("geospatial",),
 "Supervisión regulatoria":("regulatory",),
}
def fingerprint(row):
    # Match the evidence fingerprint's exclusion of retrieval time.
    payload={k:v for k,v in row.items() if k!="retrieved_at"}
    return sha256(json.dumps(payload,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
def source_partial(row):
    d=row.get("detail") or {}
    status=str(d.get("status",d.get("access","")))
    return bool(row.get("partial_evidence_retained") or d.get("partial") or d.get("incomplete")
                or d.get("possibly_truncated") or status.startswith("partial"))
def build_review(report):
    if report.get("subject_type")!="company":return report
    records=report["evidence"]
    evidence=[]
    for row in records:
        if not isinstance(row,dict):continue
        evidence.append({"id":fingerprint(row),"category":row["category"],"source_url":row["source_url"],"record_id":row["record_id"],"retrieved_at":row["retrieved_at"]})
    # A catalog of documentary references, not inferred corporate relationships.
    timeline=sorted(evidence,key=lambda r:datetime.fromisoformat(r["retrieved_at"]))
    report["evidence_index"]={"count":len(evidence),"references":evidence,"scope":"Reference index, not independent facts or inferred relationships"}
    report["retrieval_timeline"]={"events":timeline,"scope":"Retrieval timestamps only; not occurrence dates"}
    checklist=[]
    for label,categories in REVIEW_DOMAINS.items():
        rows=[c for c in report["coverage"] if c["category"] in categories and c.get("source")]
        refs=[e["id"] for e in evidence if e["category"] in categories]
        available=sum(c["status"] in {"queried","derived"} and not source_partial(c) for c in rows)
        partial=sum(source_partial(c) for c in rows)
        errors=sum(c["status"]=="error" for c in rows)
        if not rows:state="not_connected"
        elif errors or partial or available<len(rows):state="incomplete"
        else:state="bounded_sources_checked"
        if refs:
            action="Review documentary candidates; confirm identifiers, dates and scope."
        elif state!="bounded_sources_checked":
            action="Obtain missing or failed source coverage; no negative conclusion."
        else:
            action="No candidate in these bounded checks; not proof of absence."
        checklist.append({"review":label,"categories":list(categories),"coverage":state,"sources":len(rows),"bounded_sources_checked":available,"partial_sources":partial,"errors":errors,"evidence_references":refs,"action":action})
    financial=report.get("financial_intelligence")
    if financial is not None:
        scenario=financial.get("scenario",{})
        restricted=financial.get("status")=="financial_review_available"
        estimated=scenario.get("status")=="scenario_estimated"
        checklist.append({"review":"Coherencia económica y financiera","categories":["financial_intelligence"],
            "coverage":"restricted_review_required" if restricted else ("bounded_scenario" if estimated else "incomplete"),
            "sources":0,"bounded_sources_checked":0,"partial_sources":0,"errors":0,"evidence_references":[],
            "action":"Review authorized financial documents separately; no confidential values in public checklist." if restricted else ("Compare equivalent periods and measures; scenario is not verified revenue or evidence of misconduct." if estimated else "Obtain missing sector parameters; no negative conclusion.")})
    report["review_checklist"]={"items":checklist,"scope":"Prioritized documentary review; no scores, conclusions of guilt, identity or risk clearance. Coverage describes enabled sources only."}
    # The graph is derived in browser; do not count it as another external source.
    old=next((c for c in report["coverage"] if c["category"]=="evidence_graph" and c["status"]=="not_connected"),None)
    if old is not None:
        old.update({"source":"Betriax · índice local de evidencias","status":"derived","outcome":"derived","records":len(evidence),"unique_records":len(evidence),
                    "detail":{"scope":"Index and retrieval timeline derived from existing records; no new source or asserted relationship."}})
    return report
