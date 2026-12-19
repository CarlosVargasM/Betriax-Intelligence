"""Unified company investigation using available live sources."""
import argparse
import json
import os
from betriax_core import Engine, COUNTRIES
from betriax_corporate import GleifConnector
from betriax_ownership import OwnershipConnector
from betriax_procurement import ChileCompraConnector

def investigate(entity, country, supplier_rut=None):
    if country not in COUNTRIES:
        raise ValueError("Unsupported country")
    connectors = [GleifConnector(country), OwnershipConnector(country)]
    if country == "CL" and supplier_rut and os.environ.get("CHILECOMPRA_TICKET"):
        connectors.append(ChileCompraConnector({entity: supplier_rut}))
    return Engine(connectors).investigate(entity, country)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("country", choices=sorted(COUNTRIES))
    parser.add_argument("entity")
    parser.add_argument("--supplier-rut")
    args = parser.parse_args()
    print(json.dumps(investigate(args.entity,args.country,args.supplier_rut),ensure_ascii=False,indent=2))
