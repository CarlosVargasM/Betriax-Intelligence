"""Transparent sectoral scenarios, never verified company revenue."""
from math import isfinite,prod

MODELS={
 "agriculture_export":("hectares","yield_t_ha","export_fraction","usd_per_kg"),
 "mining":("ore_tonnes","grade_fraction","recovery_fraction","usd_per_tonne_metal"),
 "transport":("vehicles","annual_capacity_per_vehicle","utilization","usd_per_unit"),
 "hotel":("rooms","days","occupancy","usd_per_night"),
 "retail":("floor_m2","annual_usd_per_m2"),
 "construction":("annual_delivered_m2","usd_per_m2"),
 "industry":("annual_capacity","utilization","usd_per_unit"),
 "services":("workers","annual_usd_per_worker"),
}
COUNTRIES={"CL","PE","CN"}
def estimate(country,sector,parameters,reported_usd=None):
    if country not in COUNTRIES or sector not in MODELS:raise ValueError("Unsupported scope")
    required=MODELS[sector]
    missing=[k for k in required if k not in parameters]
    result={"country":country,"sector":sector,"currency":"USD","verified_revenue":False,"risk_classification":None,"required_parameters":list(required),"missing":missing}
    if missing:
        return dict(result,status="insufficient_data",range_usd=None)
    bounds=[];sources=[]
    for key in required:
        p=parameters[key]
        lo,hi=p["low"],p["high"]
        if any(isinstance(v,bool) or not isinstance(v,(int,float)) or not isfinite(v) for v in (lo,hi)) or not 0<=lo<=hi:raise ValueError("Invalid range: "+key)
        if key.endswith("fraction") or key in {"occupancy","utilization"}:
            if hi>1:raise ValueError("Fraction exceeds one")
        if key=="days" and hi>366:raise ValueError("Invalid annual days")
        if not all(isinstance(p.get(k),str) and p[k].strip() for k in ("source","period","basis")):raise ValueError("Missing provenance: "+key)
        bounds.append((lo,hi));sources.append({"parameter":key,**{k:p[k] for k in ("source","period","basis","low","high")}})
    factor=1000 if sector=="agriculture_export" else 1
    low,high=(prod(b[i] for b in bounds)*factor for i in (0,1))
    if not isfinite(low) or not isfinite(high):raise ValueError("Overflow")
    result.update(status="scenario_estimated",range_usd=[low,high],parameters=sources,confidence="not_calibrated",measure="gross_FOB_scenario" if sector=="agriculture_export" else "gross_activity_value_scenario",limitations=["Not accounting revenue or profit","Endpoint scenarios, not statistical confidence intervals","Inputs require country, activity and period comparability"])
    if reported_usd is not None:
        if isinstance(reported_usd,bool) or not isinstance(reported_usd,(int,float)) or not isfinite(reported_usd) or reported_usd<0:raise ValueError("Invalid comparison")
        result["coherence"]={"comparison_usd":reported_usd,"position":"below" if reported_usd<low else "above" if reported_usd>high else "within","interpretation":"Manual review only; compare like-for-like measures and periods; no automatic risk inference"}
    return result


FINANCIAL_ORIGINS={"company_due_diligence","commercial_provider","bank","public_disclosure"}
def financial_inputs(records):
    """Normalize authorized inputs; preserve conflicting observations and provenance."""
    output=[]
    for r in records:
        if r.get("origin") not in FINANCIAL_ORIGINS:raise ValueError("Unsupported origin")
        for key in ("source","period","metric","currency","document_reference","verification"):
            if not isinstance(r.get(key),str) or not r[key].strip():raise ValueError("Missing "+key)
        if r["verification"] not in {"declared","document_reviewed","independently_verified"}:raise ValueError("Invalid verification")
        if r["origin"]!="public_disclosure" and not r.get("authorization_reference"):raise ValueError("Authorization reference required")
        value=r.get("value")
        if isinstance(value,bool) or not isinstance(value,(int,float)) or not isfinite(value):raise ValueError("Invalid financial value")
        output.append({k:r[k] for k in ("origin","source","period","metric","currency","document_reference","verification","value")}|{"confidential":r["origin"]!="public_disclosure"})
    return output

def financial_review(country,sector,parameters,records=(),reported_usd=None):
    scenario=estimate(country,sector,parameters,reported_usd)
    observations=financial_inputs(records)
    groups={}
    for i,r in enumerate(observations):
        key=(r["metric"],r["period"],r["currency"])
        groups.setdefault(key,[]).append(i)
    conflicts=[{"metric":k[0],"period":k[1],"currency":k[2],"observation_indices":idx} for k,idx in groups.items() if len({observations[i]["value"] for i in idx})>1]
    return {"scenario":scenario,"financial_observations":observations,"differences_for_review":conflicts,"scope":"Authorized financial inputs; verification labels supplied by reviewer; no automatic reconciliation or credit decision"}
