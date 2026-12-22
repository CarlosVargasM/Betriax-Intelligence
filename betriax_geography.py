"""Stage 16: city-level legal-entity geography derived from existing GLEIF records.

This module never makes a network call, locates a person, infers coordinates,
or claims that an entity occupies a reported location.  Legal and headquarters
address fields retain their distinct purposes and source record provenance.
"""
from dataclasses import asdict
import re
from betriax_core import Evidence

GLEIF_RECORD_ROOT = "https://api.gleif.org/api/v1/lei-records/"
SOURCE = "GLEIF — derivación geográfica local"
ADDRESS_FIELDS = (("legalAddress", "domicilio_legal"), ("headquartersAddress", "sede_declarada"))
LEI = re.compile(r"^[A-Z0-9]{20}$")
ISO_COUNTRY = re.compile(r"^[A-Z]{2}$")
ISO_REGION = re.compile(r"^[A-Z]{2}-[A-Z0-9]{1,3}$")


def _text(value, limit):
    """Allow only bounded source text with no control characters."""
    if not isinstance(value, str):
        return None
    if any(ord(c) < 32 or ord(c) == 127 for c in value):
        return None
    value = value.strip()
    return value if 0 < len(value) <= limit else None


def _location(address):
    if not isinstance(address, dict):
        return None
    country = _text(address.get("country"), 2)
    city = _text(address.get("city"), 120)
    region = _text(address.get("region"), 6)
    if not country or not ISO_COUNTRY.fullmatch(country):
        return None
    if region and (not ISO_REGION.fullmatch(region) or not region.startswith(country + "-")):
        region = None
    # Country alone is already available in the corporate evidence; it is not
    # additional geographic intelligence or a geocoding result.
    if not city and not region:
        return None
    return {"city": city, "region": region, "location_country": country}


def enrich_geography(result):
    """Add city/region evidence to an integrated company report in-place.

    Existing records, coverage and timestamps are preserved. No geography is
    added to a personal report. Multiple candidate LEIs stay separate; no
    deduced physical presence, identity confirmation, or coordinate is created.
    """
    if result.get("subject_type") != "company":
        return result
    sources = [c for c in result["coverage"] if c.get("source") == "GLEIF" and c.get("category") == "corporate"]
    if not sources:
        return result
    output = {}
    examined = 0
    for item in result["evidence"]:
        if not isinstance(item, dict) or item.get("category") != "corporate":
            continue
        lei = item.get("record_id")
        if not isinstance(lei, str) or not LEI.fullmatch(lei) or item.get("source_url") != GLEIF_RECORD_ROOT + lei:
            continue
        if item.get("country") != result.get("country"):
            continue
        parent_payload = item.get("payload")
        source_entity = parent_payload.get("entity") if isinstance(parent_payload, dict) else None
        if not isinstance(source_entity, dict):
            continue
        # Natural-person/sole trader records are not eligible for geographic
        # enrichment even when encountered in a company-name lookup.
        entity_category = str(source_entity.get("category", "")).upper()
        if entity_category in {"SOLE_PROPRIETOR", "NATURAL_PERSON", "PERSON"}:
            continue
        examined += 1
        for field, kind in ADDRESS_FIELDS:
            location = _location(source_entity.get(field))
            if location is None:
                continue
            payload = {
                "source": "GLEIF",
                "source_record_id": lei,
                "source_address_field": field,
                "location_type": kind,
                **location,
                "scope": "Ciudad/región declarada, no geocodificada; no acredita ubicación física, presencia operativa ni identidad.",
                "derived_from_existing_evidence": True,
                "identity_verified": False,
            }
            derived = Evidence(
                country=item["country"], category="geospatial", entity=item["entity"],
                source_url=item["source_url"], record_id=f"{lei}:{field}",
                payload=payload, retrieved_at=item["retrieved_at"],
            )
            output[derived.fingerprint()] = asdict(derived)

    # Idempotent: re-derivation does not duplicate the same evidence.
    result["evidence"] = [e for e in result["evidence"]
                          if not (e.get("category") == "geospatial"
                                  and e.get("payload", {}).get("derived_from_existing_evidence") is True
                                  and e.get("payload", {}).get("source") == "GLEIF")]
    result["evidence"].extend(output.values())
    result["coverage"] = [c for c in result["coverage"]
                          if not (c.get("category") == "geospatial" and
                                  (c.get("status") == "not_connected" or c.get("source") == SOURCE))]
    upstream_errors = sum(c.get("status") == "error" for c in sources)
    result["coverage"].append({
        "source": SOURCE, "category": "geospatial",
        "status": "derived" if output else ("error" if upstream_errors else "not_available"),
        "records": len(output), "unique_records": len(output),
        "detail": {
            "mode": "derived_no_additional_request",
            "source_category": "corporate",
            "source_records_examined": examined,
            "source_errors": upstream_errors,
            "partial": bool(upstream_errors),
            "scope": "Solo ciudades/regiones informadas en registros LEI; no geocodificación, recorrido, rastreo, dirección de calle ni coordenadas.",
        },
    })
    return result
