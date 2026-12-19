"""Official national registry entry points; not automated search connectors."""
REGISTRIES = {
    "CL": [
        {"name": "Registro de Empresas y Sociedades", "url": "https://www.registrodeempresasysociedades.cl/", "access": "interactive"},
        {"name": "Servicio de Impuestos Internos", "url": "https://www.sii.cl/", "access": "interactive"},
    ],
    "PE": [
        {"name": "SUNAT", "url": "https://www.sunat.gob.pe/", "access": "interactive"},
        {"name": "SUNARP", "url": "https://www.gob.pe/sunarp", "access": "interactive"},
    ],
    "CN": [
        {"name": "National Enterprise Credit Information Publicity System", "url": "https://www.gsxt.gov.cn/", "access": "interactive"},
    ],
}

def registry_lookup_plan(country, entity):
    if country not in REGISTRIES or not entity.strip():
        raise ValueError("Invalid query")
    return [{"entity": entity, "country": country, **source, "status": "manual_lookup_required"} for source in REGISTRIES[country]]
