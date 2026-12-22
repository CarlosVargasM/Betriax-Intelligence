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
