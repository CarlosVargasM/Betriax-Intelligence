"""Live public sources smoke test: report actual access, never equate errors with no records."""
import argparse, json
from betriax_core import Engine
from betriax_geography import enrich_geography
from betriax_domain import CorporateDNSConnector
from betriax_rdap import CorporateRDAPConnector
from betriax_org_presence import organization_connectors
from betriax_corporate import GleifConnector
from betriax_peru_sbs import PeruSBSConnector
from betriax_national_public import ChileCMFBanksConnector, PeruSUNATConnector
from betriax_sanctions import sanctions_connectors
from betriax_sanctions_extra import CanadaSanctionsConnector
from betriax_procurement_search import PeruOCDSAnnualConnector
from betriax_public_web import CorporateAdverseMedia

def run(source):
    cases = {
        "canada": ("CL","BETRIAX-SYNTHETIC-NONEXISTENT-8315",[CanadaSanctionsConnector("CL")]),
        "procurement_pe": ("PE","EMPRESA FICTICIA S.A.",[PeruOCDSAnnualConnector(2003)]),
        "dns": ("CL","IANA documentation example",[CorporateDNSConnector("CL","example.org"),CorporateRDAPConnector("CL","example.org")]),
        "cl": ("CL", "Banco de Chile", [GleifConnector("CL"), ChileCMFBanksConnector()]),
        "pe": ("PE", "Scotiabank Peru", [GleifConnector("PE"), PeruSBSConnector()]),
        "cn": ("CN", "Bank of China Limited", [GleifConnector("CN")]),
        "sanctions": ("CL", "BETRIAX-SYNTHETIC-NONEXISTENT-8315", sanctions_connectors("CL", "company")),
        "sunat": ("PE", "Scotiabank Peru", [PeruSUNATConnector()]),
        "presence": ("CL", "GitLab", organization_connectors("CL")),
        "news": ("PE", "Scotiabank Peru", [CorporateAdverseMedia("PE")]),
    }
    country, name, connectors=cases[source]
    res=Engine(connectors).investigate(name,country)
    if source in {"cl","pe","cn"}:enrich_geography(res)
    # Do not publish raw corporate evidence or news from smoke probes.
    return {"probe":source,"country":country,"sources":[c for c in res["coverage"] if c.get("source")]}
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("source",choices=["cl","pe","cn","sanctions","sunat","news","presence","dns","canada","procurement_pe"])
    print(json.dumps(run(p.parse_args().source),ensure_ascii=False,indent=2))
