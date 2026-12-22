"""End-to-end live corporate smoke checks without publishing raw evidence."""
import argparse,json
from betriax_integrated import investigate
CORPORATIONS={"CL":"Banco de Chile","PE":"Scotiabank Peru","CN":"Bank of China Limited"}
def summarize(report):
    coverage=[]
    for item in report["coverage"]:
        detail=item.get("detail",{})
        row={"category":item["category"],"status":item["status"],"records":item.get("unique_records",0)}
        if item.get("source"):row["source"]=item["source"]
        if item.get("error_type"):row["error_type"]=item["error_type"]
        for k in ("status","access","http_status","rows_scanned","rows_rejected","incomplete","archive_traversed"):
            if isinstance(detail.get(k),(str,int,bool)):row["detail_"+k]=detail[k]
        coverage.append(row)
    return {"country":report["country"],"subject_type":report["subject_type"],
            "evidence_count":len(report["evidence"]),"coverage":coverage,
            "full_coverage":False,
            "interpretation":"End-to-end run only; incomplete or unavailable sources cannot establish absence of risk. Raw records are not published."}
def run(country):
    r=investigate(CORPORATIONS[country],country,subject_type="company",include_news=True,
                  include_regulator=True,include_sanctions=True,include_registry=True,include_presence=True)
    return summarize(r)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("country",choices=sorted(CORPORATIONS))
    print(json.dumps(run(p.parse_args().country),ensure_ascii=False,indent=2))
