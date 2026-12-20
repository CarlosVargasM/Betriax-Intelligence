"""Offline validation of new official-source data shapes on the original 300 fictitious subjects."""
import csv
import json
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import patch
from betriax_core import Engine
from betriax_integrated import investigate
from betriax_official_roles import OfficialRoleConnector
from betriax_procurement_international import PeruOCDSConnector, ChinaCCGPConnector, parse_ccgp
from test_betriax_300_cases import subjects, countries

class Empty:
    subject_types={"company"}
    def __init__(self,c): self.country=c;self.category="corporate";self.name="offline-empty"
    def search(self,entity):return []

def run_sources():
    counts=Counter()
    with tempfile.TemporaryDirectory() as d:
        d=Path(d); pe=d/"pe.json"; cn=d/"cn.json"; roles=d/"roles.csv"
        releases=[]; notices={}
        # The preceding 300 cases used i<=45 and i%5==1 as procurement-positive companies.
        for s in subjects:
            if s["kind"]!="empresa" or s["i"]>45 or s["i"]%5!=1:continue
            key,name,c=s["id"],s["name"],s["country"]
            if c=="PE":
                rid="ocds-dgv273-sim-"+key
                releases.append({"ocid":rid,"buyer":{"name":"ENTIDAD FICTICIA"},
                    "awards":[{"id":"A","status":"active","suppliers":[{"id":key,"name":name}],"value":{"amount":10000,"currency":"PEN"}},
                              {"id":"B","status":"cancelled","suppliers":[{"id":key,"name":name}]}],
                    "contracts":[{"id":"C","awardID":"A","status":"active","value":{"amount":10000,"currency":"PEN"}},
                                 {"id":"unrelated","awardID":"OTHER","status":"active"}]})
            if c=="CN":
                url="https://www.ccgp.gov.cn/cggg/synthetic/"+key+".htm"
                p=d/(key+".html")
                # Alternate supported paragraph and table formats; all companies explicitly fictitious.
                if s["i"]%2:
                    body=f"<p>供应商名称：{name}</p><p>中标（成交）金额：2.50（万元）</p>"
                else:
                    body=f"<table><tr><th>供应商名称</th><th>供应商地址</th><th>中标（成交）金额</th></tr><tr><td>{name}</td><td>虚构地址（不保留）</td><td>25,000.00元</td></tr></table>"
                p.write_text(f"<p>一、项目编号：{key}</p><p>二、项目名称：模拟采购</p><h4>三、中标（成交）信息</h4>{body}<h4>四、主要标的信息</h4>",encoding="utf-8")
                notices[url]=p.name
        pe.write_text(json.dumps({"records":[{"compiledRelease":r} for r in releases]},ensure_ascii=False),encoding="utf-8")
        cn.write_text(json.dumps(notices,ensure_ascii=False),encoding="utf-8")
        source={"CL":("RES","https://www.registrodeempresasysociedades.cl/Certificados/sim.pdf"),
                "PE":("SUNARP","https://vigenciaexpress.sunarp.gob.pe/sim"),
                "CN":("SSE","https://www.sse.com.cn/sim.pdf")}
        with roles.open("w",encoding="utf-8",newline="") as f:
            columns=sorted(OfficialRoleConnector.fields)+["private_contact"]
            w=csv.DictWriter(f,fieldnames=columns);w.writeheader()
            for s in subjects:
                if s["kind"]!="persona" or 41<=s["i"]<=45:continue
                c=s["country"];authority,url=source[c]
                w.writerow(dict(country=c,authority=authority,name=s["name"],candidate_key=s["id"],
                    organization="EMPRESA FICTICIA",organization_id=f"SIM-{c}-E{s['i']:03}",
                    role="representante ficticio",document_id="DOC-"+s["id"],document_date="2026-12-19",
                    source_url=url,private_contact="SYNTHETIC-IGNORED"))
        with patch("betriax_integrated.GleifConnector",side_effect=Empty),patch("betriax_integrated.OwnershipConnector",side_effect=Empty):
            for s in subjects:
                key,name,c,kind,i=s["id"],s["name"],s["country"],s["kind"],s["i"]
                if kind=="empresa" and c in ("PE","CN"):
                    r=investigate(name,c,procurement_export=pe if c=="PE" else cn,include_news=False)
                    expected=(2 if c=="PE" else 1) if i<=45 and i%5==1 else 0
                    assert len(r["evidence"])==expected,(key,r["coverage"],r["evidence"])
                    for e in r["evidence"]:
                        assert e["category"]=="procurement" and e["entity"]==name
                        if c=="CN":assert e["payload"]["value"]["amount"]=="25000.00",e
                    counts[c+"_company_queries"]+=1;counts[c+"_procurement_records"]+=len(r["evidence"])
                if kind=="persona":
                    r=investigate(name,c,subject_type="person",official_role_export=roles)
                    expected=0 if 41<=i<=45 else 5 if i>=46 else 1
                    assert len(r["evidence"])==expected,(key,r["coverage"])
                    assert r["identity"]["status"]==("ambiguous" if i>=46 else "no_evidence" if 41<=i<=45 else "candidate_unverified")
                    assert all("private_contact" not in e["payload"] for e in r["evidence"])
                    if i>=46:
                        candidate=f"{c}:{source[c][0]}:{key}"
                        match=investigate(name,c,subject_type="person",official_role_export=roles,subject_id=candidate)
                        assert len(match["evidence"])==1
                        assert match["evidence"][0]["payload"]["subject_id"]==candidate
                        counts[c+"_homonym_selections"]+=1
                    counts[c+"_person_queries"]+=1;counts[c+"_role_records"]+=len(r["evidence"])
    return counts

class SourcesTests(unittest.TestCase):
    def test_original_population_new_connectors(self):
        counts=run_sources()
        self.assertEqual(counts["PE_procurement_records"],18)
        self.assertEqual(counts["CN_procurement_records"],9)
        self.assertEqual(sum(counts[c+"_person_queries"] for c in countries),150)
        print("New source results:",dict(counts))

    def test_ocid_is_bounded_and_verified(self):
        ocid="ocds-dgv273-fictitious-001"
        source={"records":[{"compiledRelease":{"ocid":ocid,"awards":[{"id":"1","status":"active","suppliers":[{"id":"SIM","name":"FICTICIA"}]}]}}]}
        with patch("betriax_procurement_international.download",return_value=(json.dumps(source).encode(),"utf-8")) as dl:
            self.assertEqual(len(list(PeruOCDSConnector(ocids=[ocid],supplier_id="SIM").search("FICTICIA"))),1)
            self.assertIn("ocid="+ocid,dl.call_args.args[0])
        with patch("betriax_procurement_international.download",return_value=(json.dumps(source).encode(),"utf-8")):
            with self.assertRaises(ValueError):
                list(PeruOCDSConnector(ocids=["ocds-dgv273-other"]).search("FICTICIA"))
        with self.assertRaises(ValueError): ChinaCCGPConnector(notices=["https://ccgp.gov.cn.example.invalid/cggg/file"])

    def test_china_table_and_malformed(self):
        h="<p>一、项目编号：SIM</p><p>二、项目名称：模拟</p><h4>三、采购结果</h4><table><tr><th>供应商名称</th><th>供应商地址</th><th>中标（成交）金额</th></tr><tr><td>虚构供应商</td><td>虚构地址</td><td>1,234.00元</td></tr></table><h4>四、主要标的信息</h4>"
        _,_,rows=parse_ccgp(h)
        self.assertEqual(rows[0][0],"虚构供应商");self.assertEqual(rows[0][1]["amount"],"1234.00")
        with self.assertRaises(ValueError):parse_ccgp("<h1>验证码</h1>")
    def test_role_wrong_domain(self):
        from betriax_official_roles import authorized_url
        self.assertFalse(authorized_url("PE","SUNARP","https://sunarp.gob.pe.example.invalid/x"))

if __name__=="__main__":unittest.main()
