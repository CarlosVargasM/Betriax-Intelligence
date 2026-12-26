import csv, io, json, os, tempfile, unittest
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from unittest.mock import patch
from betriax_core import Engine,Evidence,normalize
from betriax_integrated import investigate
from betriax_corporate import GleifConnector
from betriax_ownership import OwnershipConnector
from betriax_registry_import import RegistryExportConnector
from betriax_judicial import JudicialExportConnector
from betriax_procurement import ChileCompraConnector
from betriax_public_web import PublicNews, CorporateAdverseMedia
from betriax_national_sources import REGISTRIES
from betriax_people import person_connectors
from betriax_national_public import tokens

# 300 explicitly invented subjects, no real names, IDs or external requests.
countries=("CL","PE","CN")
prefixes=["Brumaclara","Nubefaro","Lunacerro","Ventanorte","Riolumbre","Bosqueazul","Solnacar","Marvidrio","Cielocobre","Piedraviva"]
given=["Alba","Iria","Nela","Mara","Elia","Lian","Arel","Tilo","Daro","Ivo"]
families=["Brumavela","Nacarfaro","Riceluna","Solbruma","Altorío"]
subjects=[]
for c in countries:
    for i in range(1,51):
        subjects.append(dict(country=c,kind="empresa",id=f"SIM-{c}-E{i:03}",i=i,name=f"{prefixes[(i-1)%10]} {((i-1)//10)+1} {c} [FICTICIA]"))
        name=f"{given[(i-1)%10]} {families[(i-1)//10]} {c} [FICTICIA]" if i<=45 else f"Alex Nebulafaro {c} [HOMÓNIMO FICTICIO]"
        subjects.append(dict(country=c,kind="persona",id=f"SIM-{c}-P{i:03}",i=i,name=name))

def res(data): return io.BytesIO(json.dumps(data,ensure_ascii=False).encode())
def matches(c,name,kind=None):
    return [s for s in subjects if s["country"]==c and normalize(s["name"])==normalize(name) and (kind is None or s["kind"]==kind)]
def request_gleif(req,**kw):
    q=parse_qs(urlsplit(req.full_url).query)
    c=q["filter[entity.legalAddress.country]"][0]
    if "filter[entity.legalName]" not in q:return res({"data":[],"links":{"next":None}})
    n=q["filter[entity.legalName]"][0]
    rows=[]
    # The real registry compares words, not the literal name.
    for s in [s for s in subjects if s["country"]==c and s["kind"]=="empresa" and set(n.split())<=set(tokens(s["name"]))]:
        if s["i"]<=45:
            row={"id":s["id"]+"-LEI","attributes":{"entity":{"legalName":{"name":s["name"]},"legalAddress":{"country":c},"status":"INACTIVE" if s["i"]%7==0 else "ACTIVE"}}}
            rows.append(row)
            if s["i"]%10==0: rows.append(row) # duplicated source rows
    return res({"data":rows,"links":{"next":None}})
def request_parent(req,**kw):
    parts=urlsplit(req.full_url).path.split("/")
    key=parts[-2].removesuffix("-LEI")
    s=next(s for s in subjects if s["id"]==key)
    data=None
    if s["i"]%3==0 and parts[-1]=="direct-parent":
        data={"id":key+"-PARENT","attributes":{"entity":{"legalName":{"name":"Controladora simulada "+key}}}}
    return res({"data":data})
def request_purchase(url,**kw):
    p=urlsplit(url);q=parse_qs(p.query)
    if "BuscarProveedor" in p.path:
        key=q["rutempresaproveedor"][0]
        s=next(s for s in subjects if s["id"]==key)
        return res({"ListaEmpresas":[{"CodigoEmpresa":key}] if s["i"]<=45 and s["i"]%5==1 else []})
    key=q["CodigoProveedor"][0]
    s=next(s for s in subjects if s["id"]==key)
    return res({"Listado":[{"Codigo":key+("-LIC" if "licitaciones" in p.path else "-OC"),"Monto":s["i"]*10000,"Moneda":"CLP","Nombre":"Contrato sintético"}]})
def request_news(req,**kw):
    name=parse_qs(urlsplit(req.full_url).query)["query"][0].split('"')[1]
    data=[]
    for s in subjects:
        if s["name"]==name and s["i"]<=40 and s["i"]%5==0:
            data.append({"url":"https://example.invalid/news/"+s["id"],"title":"Noticia sintética "+s["id"],"domain":"example.invalid","seendate":"20261219T000000Z"})
    return res({"articles":data})

# Person export fixtures are generated offline using the same 150 synthetic persons.
def write_person_fixture(path, c):
    fields=["country","name","subject_id","category","record_id","source_url","payload"]
    with path.open("w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
        for s in subjects:
            if s["country"]!=c or s["kind"]!="persona": continue
            i=s["i"]
            for category,present in (("public_documents",i<=40 or i>=46),
                                     ("entity_relationships",i<=35 or i>=46),
                                     ("judicial",i<=40 and i%4==0)):
                if not present: continue
                payload={"synthetic":True}
                if category=="entity_relationships":
                    payload.update({"relation":"representante ficticio","related_entity_id":f"SIM-{c}-E{i:03}"})
                if category=="judicial": payload.update({"case_status":"simulado; no implica condena"})
                row=dict(country=c,name=s["name"],subject_id=s["id"],category=category,
                         record_id=s["id"]+"-"+category,source_url="https://example.invalid/person/"+s["id"],
                         payload=json.dumps(payload))
                w.writerow(row)
                if i%10==0:w.writerow(row)

def run_suite(output=None):
    summaries=[]; records=[]; mismatches=[]
    with tempfile.TemporaryDirectory() as t:
        for c in countries:
            reg=Path(t)/f"{c}-reg.csv"; court=Path(t)/f"{c}-court.csv"; people=Path(t)/f"{c}-persons.csv"
            write_person_fixture(people,c)
            with reg.open("w",encoding="utf-8",newline="") as f:
                w=csv.writer(f);w.writerow(["name","id"])
                for s in subjects:
                    if s["country"]==c and s["kind"]=="empresa" and s["i"]<=45:w.writerow([s["name"],s["id"]+"-REG"])
            with court.open("w",encoding="utf-8",newline="") as f:
                w=csv.writer(f);w.writerow(["company","case_id","court","status"])
                for s in subjects:
                    if s["country"]==c and s["kind"]=="empresa" and s["i"]<=45 and s["i"]%4==0:w.writerow([s["name"],s["id"]+"-CASE","Tribunal simulado","En trámite"])
            with patch("betriax_corporate.urlopen",side_effect=request_gleif),patch("betriax_ownership.urlopen",side_effect=request_parent),patch("betriax_procurement.urlopen",side_effect=request_purchase),patch("betriax_public_web.urlopen",side_effect=request_news),patch("betriax_public_web.time.sleep"),patch.dict(os.environ,{"CHILECOMPRA_TICKET":"SIMULATED"}):
                for s in [x for x in subjects if x["country"]==c]:
                    name=s["name"];i=s["i"];company=s["kind"]=="empresa"
                    integrated=investigate(name,c,s["id"] if c=="CL" and company else None,
                        subject_type="company" if company else "person",
                        registry_export={"source_name":REGISTRIES[c][0]["name"],"path":reg,"name_column":"name","id_column":"id"} if company else None,
                        judicial_export=court if company else None,person_export=people if not company else None,
                        include_news=True)
                    adapters=[GleifConnector(c),OwnershipConnector(c),RegistryExportConnector(c,REGISTRIES[c][0]["name"],reg,"name","id"),JudicialExportConnector(c,court),CorporateAdverseMedia(c) if company else PublicNews(c)]
                    if company and c=="CL":adapters.append(ChileCompraConnector({name:s["id"]},ticket="SIMULATED"))
                    if not company:adapters.extend(person_connectors(c,people))
                    direct=Engine(adapters).investigate(name,c,subject_type="company" if company else "person")
                    ei=Counter(); ed=Counter()
                    if company and i<=45:
                        ei["corporate"]=1
                        if i%3==0:ei["beneficial_ownership"]=1
                        if c=="CL" and i%5==1:ei["procurement"]=2
                        ed.update(ei);ed["corporate"]+=1
                        if i%4==0:ed["judicial"]=1
                    if not company:
                        for p in matches(c,name,"persona"):
                            j=p["i"]
                            if j<=40 or j>=46:ed["public_documents"]+=1
                            if j<=35 or j>=46:ed["entity_relationships"]+=1
                            if j<=40 and j%4==0:ed["judicial"]+=1
                    if i<=40 and i%5==0:ed["news"]=1
                    ai=Counter(e["category"] for e in integrated["evidence"])
                    ad=Counter(e["category"] for e in direct["evidence"])
                    errors=sum(v["status"]=="error" for r in (integrated,direct) for v in r["coverage"])
                    ok=ai==ed and ad==ed and errors==0
                    if not company:
                        expected_status="ambiguous" if i>=46 else ("no_evidence" if i>=41 else "candidate_unverified")
                        assert integrated["identity"]["status"]==expected_status, (s,integrated["identity"])
                        assert direct["identity"]["status"]==expected_status
                        if i>=46:
                            assert integrated["identity"]["candidate_count"]==5
                            selected=investigate(name,c,subject_type="person",subject_id=s["id"],person_export=people,include_news=True)
                            assert selected["identity"]["status"]=="identifier_matched"
                            assert len(selected["evidence"])==2
                            assert {r["payload"]["subject_id"] for r in selected["evidence"]}=={s["id"]}
                    if not ok:mismatches.append({"id":s["id"],"expected_integrated":ed,"actual_integrated":ai,"expected_direct":ed,"actual_direct":ad,"errors":errors})
                    summaries.append({**s,"integrated":sum(ai.values()),"direct":sum(ad.values()),"integrated_categories":dict(ai),"direct_categories":dict(ad),"expected_match":ok,"homonym":not company and i>=46})
                    records.append({"synthetic":True,"subject":s,"integrated":integrated,"direct":direct})

    result={"synthetic":True,"subjects":len(subjects),"queries_per_path":len(subjects),"additional_identifier_queries":15,"cases":summaries,"mismatches":mismatches,"records":records}
    if output:
        Path(output).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    print("SUBJECTS",len(subjects),"TOTAL_ENGINE_CALLS",len(summaries)*2,"MATCH",sum(s["expected_match"] for s in summaries),"MISMATCH",len(mismatches))
    for c in countries:
        for kind in ("empresa","persona"):
            group=[s for s in summaries if s["country"]==c and s["kind"]==kind]
            print(c,kind,"subjects",len(group),"integrated_hits",sum(s["integrated"]>0 for s in group),"integrated_records",sum(s["integrated"] for s in group),"direct_hits",sum(s["direct"]>0 for s in group),"direct_records",sum(s["direct"] for s in group),"homonyms",sum(s["homonym"] for s in group),"matched",sum(s["expected_match"] for s in group))
    print("TOTAL_CATEGORIES_INTEGRATED",dict(sum((Counter(s["integrated_categories"]) for s in summaries),Counter())))
    print("TOTAL_CATEGORIES_DIRECT",dict(sum((Counter(s["direct_categories"]) for s in summaries),Counter())))
    print("MISMATCH_EXAMPLES",mismatches[:3])
    assert len(subjects)==300 and not mismatches
    print("15 additional identifier searches for homonyms passed")
    return result

class Synthetic300Tests(unittest.TestCase):
    def test_300_subjects(self):
        r=run_suite()
        self.assertEqual(r["subjects"],300)
        self.assertEqual(r["mismatches"],[])

if __name__=="__main__":
    run_suite("synthetic_300_corrected_results.json")
