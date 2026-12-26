"""Unified, evidence-based investigation of companies and persons."""
import argparse
import json
import os
import sqlite3
from betriax_core import Engine, COUNTRIES
from betriax_geography import enrich_geography
from betriax_review import build_review
from betriax_pep import PublicOfficeReviewConnector,pep_source_plan
from betriax_insolvency import InsolvencyExportConnector,insolvency_route
from betriax_sii import SIIRegistryConnector
from betriax_org_presence import organization_connectors
from betriax_national_sources import registry_lookup_plan
from betriax_judicial import judicial_search_route
from betriax_opensanctions_lists import OpenSanctionsListConnector
from betriax_sanctions import sanctions_connectors
from betriax_corporate import GleifConnector
from betriax_peru_sbs import PeruSBSConnector
from betriax_ownership import OwnershipConnector
from betriax_procurement import ChileCompraConnector
from betriax_judicial import JudicialExportConnector
from betriax_judicial_sources import configured_connectors, routes
from betriax_judicial_merge import consolidate, retain_history
from betriax_registry_import import RegistryExportConnector
from betriax_public_web import PublicNews, CorporateAdverseMedia
from betriax_national_public import ChileCMFBanksConnector, PeruSUNATConnector
from betriax_people import person_connectors
from betriax_official_roles import OfficialRoleConnector, role_source_plan
from betriax_procurement_international import PeruOCDSConnector, ChinaCCGPConnector
from betriax_procurement_search import PeruOCDSAnnualConnector

def investigate(entity, country, supplier_rut=None, *, subject_type="company",
                subject_id=None, registry_export=None, judicial_export=None,
                person_export=None, official_role_export=None, procurement_export=None,
                procurement_ocids=(), procurement_notices=(), procurement_supplier_id=None, include_news=None,
                include_regulator=False, include_sanctions=False, include_registry=False, include_presence=False, include_lists=False, corporate_domain=None, public_office_export=None, insolvency_export=None, procurement_year=None, procurement_month=None, sherlock_export=None, institutional_urls=(), financial_scenario=None, financial_records=(), financial_private_output=None, source_filter="ALL"):
    if country not in COUNTRIES or subject_type not in {"company", "person"}:
        raise ValueError("Unsupported country or subject type")
    if corporate_domain and subject_type != "company":raise ValueError("Corporate domain requires company mode")
    if procurement_month is not None and (country!="CL" or subject_type!="company"):raise ValueError("Monthly archive requires Chile company mode")
    if procurement_year is not None and (country!="PE" or subject_type!="company"):raise ValueError("Annual procurement search requires Peru company mode")
    if procurement_year is not None and (procurement_export or procurement_ocids or procurement_notices):raise ValueError("Choose annual procurement or a supplied package, not both")
    connectors = []
    if institutional_urls and sherlock_export is None:
        if subject_type != 'company':raise ValueError('Institutional accounts require company mode')
        from betriax_sherlock import SherlockInstitutionalLiveConnector
        connectors.append(SherlockInstitutionalLiveConnector(country,institutional_urls))
    if sherlock_export is not None:
        if subject_type != 'company':raise ValueError('Institutional accounts require company mode')
        from betriax_sherlock import SherlockInstitutionalConnector
        connectors.append(SherlockInstitutionalConnector(country,sherlock_export,institutional_urls))
    if subject_type == "company":
        if person_export is not None or official_role_export is not None or subject_id is not None or public_office_export is not None:
            raise ValueError("Person inputs require subject_type=person")
        connectors.extend([GleifConnector(country), OwnershipConnector(country)])
        if country == "PE" and include_regulator:
            connectors.append(PeruSBSConnector())
        if country == "CL" and include_regulator:
            connectors.append(ChileCMFBanksConnector())
        if country == "PE" and include_registry:
            connectors.append(PeruSUNATConnector())
        if registry_export is not None:
            connectors.append(RegistryExportConnector(country, **registry_export))
        if judicial_export is not None:
            connectors.append(JudicialExportConnector(country, judicial_export))
        if source_filter in ("ALL", "judicial", "insolvency"):
            connectors.extend(configured_connectors(country))
        if insolvency_export is not None:
            connectors.append(InsolvencyExportConnector(country,insolvency_export))
        if country == "CL" and supplier_rut and os.environ.get("CHILECOMPRA_TICKET"):
            connectors.append(ChileCompraConnector({entity: supplier_rut}))
        if procurement_year is not None:
            connectors.append(PeruOCDSAnnualConnector(procurement_year,procurement_supplier_id))
        if procurement_export is not None or procurement_ocids or procurement_notices:
            if country == "PE" and not procurement_notices:
                connectors.append(PeruOCDSConnector(procurement_export,procurement_ocids,procurement_supplier_id))
            elif country == "CN" and not procurement_ocids:
                if procurement_supplier_id:
                    raise ValueError("CCGP notices do not establish supplier identifiers")
                paths = {}
                if procurement_export is not None:
                    from pathlib import Path
                    manifest=Path(procurement_export)
                    paths={url:str(manifest.parent / path) for url,path in json.loads(manifest.read_text(encoding="utf-8")).items()}
                connectors.append(ChinaCCGPConnector(paths,procurement_notices))
            else:
                raise ValueError("Procurement source does not match country")
    else:
        if supplier_rut or registry_export is not None or judicial_export is not None or procurement_export is not None or procurement_ocids or procurement_notices or procurement_supplier_id or insolvency_export is not None:
            raise ValueError("Company inputs require subject_type=company")
        if person_export is not None:
            connectors.extend(person_connectors(country, person_export))
        if official_role_export is not None:
            connectors.append(OfficialRoleConnector(country,official_role_export))
        if public_office_export is not None:
            connectors.append(PublicOfficeReviewConnector(country,public_office_export))
    if subject_type == "person" and os.environ.get("BETRIAX_OPENSANCTIONS_PEP_EXPORT"):
        from betriax_opensanctions_pep import OpenSanctionsPublicOfficeConnector
        connectors.append(OpenSanctionsPublicOfficeConnector(country, os.environ["BETRIAX_OPENSANCTIONS_PEP_EXPORT"]))
    if subject_type == "company" and corporate_domain:
        from betriax_domain import CorporateDNSConnector
        connectors.append(CorporateDNSConnector(country,corporate_domain))
        from betriax_rdap import CorporateRDAPConnector
        connectors.append(CorporateRDAPConnector(country,corporate_domain))
    if subject_type == "company" and include_presence:
        connectors.extend(organization_connectors(country))
    if include_sanctions:
        connectors.extend(sanctions_connectors(country, subject_type))
        if include_lists:
            connectors.append(OpenSanctionsListConnector(country, subject_type))
            if subject_type == "person":
                connectors.append(OpenSanctionsListConnector(country, "person", "peps"))
        if subject_type == "company" and os.environ.get("BETRIAX_OPENSANCTIONS_EXPORT"):
            from betriax_opensanctions import OpenSanctionsConnector
            connectors.append(OpenSanctionsConnector(country, os.environ["BETRIAX_OPENSANCTIONS_EXPORT"]))
    # Company news is part of the integrated flow; person name-only news requires opt-in.
    news_enabled = include_news if include_news is not None else subject_type == "company"
    if news_enabled:
        connectors.append(CorporateAdverseMedia(country) if subject_type == "company" else PublicNews(country))
    if procurement_month is not None:
        from betriax_procurement_chile_archive import ChileProcurementArchive
        connectors.append(ChileProcurementArchive(*procurement_month))
    if country == 'CL' and subject_type == 'company' and include_registry:
        connectors.append(SIIRegistryConnector(subject_id))
    if source_filter != "ALL":
        aliases = {"gleif":"gleif","sii":"sii","sunat":"sunat","cmf":"cmf","sbs":"sbs","opensanctions":"opensanctions","chilecompra":"chilecompra","ocds":"ocds","ccgp":"ccgp","news":"news","judicial":"judicial","pep":"pep","registry":"registry","insolvency":"insolvency","sherlock":"sherlock","dns":"dns","rdap":"rdap"}
        if source_filter not in aliases:
            raise ValueError("Invalid source filter")
        term = aliases[source_filter]
        connectors = [c for c in connectors if term in (type(c).__name__ + " " + str(c.name) + " " + str(c.category) + " " + getattr(c, "family", "")).lower()]
    result=Engine(connectors).investigate(entity, country, subject_type=subject_type, subject_id=subject_id)
    if subject_type == "company":
        enrich_geography(result)
        for item in result["coverage"]:
            if item["status"] == "not_connected" and item["category"] == "judicial":
                item["detail"] = judicial_search_route(country, entity)
        result["national_registry_routes"] = registry_lookup_plan(country, entity)
        result["insolvency_source"]=insolvency_route(country)
        if source_filter in ("ALL", "judicial", "insolvency"):
            result["judicial_sources"] = routes(country)
            summary = consolidate(result)
            try:
                summary["history"] = retain_history(summary, entity, country)
            except (OSError, ValueError, RuntimeError, sqlite3.Error) as exc:
                summary["history"] = {"status": "source_error", "error_type": type(exc).__name__}
            result["judicial_consolidation"] = summary
    if subject_type=="company" and country in {"PE","CN"}:
        result["procurement_scope"]={
            "status":"bounded_annual_source" if procurement_year is not None else ("bounded_source" if procurement_export is not None or procurement_ocids or procurement_notices else "source_required"),
            "coverage":"selected annual snapshot; not exhaustive" if procurement_year is not None else "only supplied processes/notices; not exhaustive",
            "selected_year":procurement_year,
            "automatic_supplier_search":procurement_year is not None,
        }
    if subject_type=="person":
        result["official_role_sources"]=role_source_plan(country)
        result["pep_source_routes"]=pep_source_plan(country)
    if financial_records and financial_scenario is None:raise ValueError('Financial records require scenario')
    if any(r.get('confidential') is True for r in financial_records) and financial_private_output is None:raise ValueError('Explicitly confidential records require restricted output')
    if financial_scenario is not None:
        if subject_type != 'company':raise ValueError('Financial scenario requires company mode')
        from betriax_financial_intelligence import financial_review
        from betriax_financial_import import public_summary,save_private_report
        review=financial_review(country,records=financial_records,**financial_scenario)
        if financial_private_output is not None:
            save_private_report(*financial_private_output,review)
            result['financial_intelligence']=public_summary(review)
        else:
            result['financial_intelligence']=review
    return build_review(result)

def investigate_filtered(entity, country="ALL", subject_type="ALL", source="ALL", **options):
    """Expand requested country and subject filters without inferring company ownership."""
    countries = ("CL", "PE", "CN") if country == "ALL" else (country,)
    subjects = ("person", "company") if subject_type == "ALL" else (subject_type,)
    if any(c not in COUNTRIES for c in countries) or any(t not in {"person", "company"} for t in subjects):
        raise ValueError("Invalid country or subject filter")
    from concurrent.futures import ThreadPoolExecutor
    def run(job):
        c, t = job
        opts = dict(options)
        if t == "person":
            for key in ("corporate_domain", "procurement_year", "include_registry", "include_regulator", "include_presence"):
                opts.pop(key, None)
        if c != "PE":
            opts.pop("procurement_year", None)
        return investigate(entity, c, subject_type=t, source_filter=source, **opts)
    jobs = [(c, t) for c in countries for t in subjects]
    with ThreadPoolExecutor(max_workers=len(jobs)) as executor:
        results = list(executor.map(run, jobs))
    return {"filters": {"country": country, "subject_type": subject_type, "source": source}, "results": results}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("country", choices=sorted(COUNTRIES))
    parser.add_argument("entity")
    parser.add_argument("--type", choices=["company", "person"], default="company", dest="subject_type")
    parser.add_argument("--subject-id")
    parser.add_argument("--include-registry", action="store_true", help="Consultar padrón tributario público cuando esté disponible")
    parser.add_argument("--include-sanctions", action="store_true", help="Consultar listas oficiales internacionales de sanciones")
    parser.add_argument("--include-regulator", action="store_true", help="Consultar listado público SBS Perú para compañías")
    parser.add_argument("--supplier-rut")
    parser.add_argument("--corporate-domain",help="Dominio empresarial público declarado; no demuestra titularidad")
    parser.add_argument("--person-export")
    parser.add_argument("--official-role-export", help="CSV extract of authorized official professional-role documents")
    parser.add_argument("--procurement-year",type=int,help="Peru: año de archivo anual OCDS; búsqueda acotada")
    parser.add_argument("--procurement-export", help="PE: OCDS JSON; CN: JSON mapping official notice URLs to HTML files")
    parser.add_argument("--procurement-ocid", action="append", default=[])
    parser.add_argument("--procurement-notice", action="append", default=[])
    parser.add_argument("--procurement-supplier-id")
    parser.add_argument("--judicial-export")
    parser.add_argument("--insolvency-export",help="Authorized corporate insolvency extract")
    parser.add_argument("--public-office-export",help="Authorized public-office extract; local person review only")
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
          official_role_export=args.official_role_export,procurement_export=args.procurement_export,
          procurement_ocids=args.procurement_ocid,procurement_notices=args.procurement_notice,
          procurement_supplier_id=args.procurement_supplier_id,include_news=args.include_news,
          include_regulator=args.include_regulator, include_sanctions=args.include_sanctions, include_registry=args.include_registry,corporate_domain=args.corporate_domain,public_office_export=args.public_office_export,insolvency_export=args.insolvency_export,procurement_year=args.procurement_year), ensure_ascii=False, indent=2))

