"""Unified, evidence-based investigation of companies and persons."""
import argparse
import json
import os
from betriax_core import Engine, COUNTRIES
from betriax_corporate import GleifConnector
from betriax_ownership import OwnershipConnector
from betriax_procurement import ChileCompraConnector
from betriax_judicial import JudicialExportConnector
from betriax_registry_import import RegistryExportConnector
from betriax_public_web import PublicNews
from betriax_people import person_connectors

def investigate(entity, country, supplier_rut=None, *, subject_type="company",
                subject_id=None, registry_export=None, judicial_export=None,
                person_export=None, include_news=None):
    if country not in COUNTRIES or subject_type not in {"company", "person"}:
        raise ValueError("Unsupported country or subject type")
    connectors = []
    if subject_type == "company":
        if person_export is not None or subject_id is not None:
            raise ValueError("Person inputs require subject_type=person")
        connectors.extend([GleifConnector(country), OwnershipConnector(country)])
        if registry_export is not None:
            connectors.append(RegistryExportConnector(country, **registry_export))
        if judicial_export is not None:
            connectors.append(JudicialExportConnector(country, judicial_export))
        if country == "CL" and supplier_rut and os.environ.get("CHILECOMPRA_TICKET"):
            connectors.append(ChileCompraConnector({entity: supplier_rut}))
    else:
        if supplier_rut or registry_export is not None or judicial_export is not None:
            raise ValueError("Company inputs require subject_type=company")
        if person_export is not None:
            connectors.extend(person_connectors(country, person_export))
    # Company news is part of the integrated flow; person name-only news requires opt-in.
    news_enabled = include_news if include_news is not None else subject_type == "company"
    if news_enabled:
        connectors.append(PublicNews(country))
    return Engine(connectors).investigate(entity, country, subject_type=subject_type, subject_id=subject_id)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("country", choices=sorted(COUNTRIES))
    parser.add_argument("entity")
    parser.add_argument("--type", choices=["company", "person"], default="company", dest="subject_type")
    parser.add_argument("--subject-id")
    parser.add_argument("--supplier-rut")
    parser.add_argument("--person-export")
    parser.add_argument("--judicial-export")
    parser.add_argument("--registry-export", help="Path to public company registry CSV")
    parser.add_argument("--registry-source", help="Official registry name")
    parser.add_argument("--registry-name-column", default="name")
    parser.add_argument("--registry-id-column", default="id")
    news = parser.add_mutually_exclusive_group()
    news.add_argument("--include-news", dest="include_news", action="store_true")
    news.add_argument("--no-news", dest="include_news", action="store_false")
    parser.set_defaults(include_news=None)
    args = parser.parse_args()
    registry = None
    if args.registry_export:
        if not args.registry_source:
            parser.error("--registry-export requires --registry-source")
        registry = dict(source_name=args.registry_source, path=args.registry_export,
                        name_column=args.registry_name_column, id_column=args.registry_id_column)
    print(json.dumps(investigate(args.entity, args.country, args.supplier_rut,
          subject_type=args.subject_type, subject_id=args.subject_id, registry_export=registry,
          judicial_export=args.judicial_export, person_export=args.person_export,
          include_news=args.include_news), ensure_ascii=False, indent=2))
