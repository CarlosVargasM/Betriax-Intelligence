"""Ingest locally obtained official registry CSV exports without bypassing access controls."""
import csv
from datetime import datetime, timezone
from betriax_core import Evidence, normalize
from betriax_national_sources import REGISTRIES

class RegistryExportConnector:
    category = "corporate"
    def __init__(self, country, source_name, path, name_column, id_column):
        sources = [s for s in REGISTRIES[country] if s["name"] == source_name]
        if len(sources) != 1:
            raise ValueError("Unknown registry")
        self.country = country
        self.name = source_name
        self.url = sources[0]["url"]
        self.path = path
        self.name_column = name_column
        self.id_column = id_column

    def search(self, entity):
        with open(self.path, encoding="utf-8-sig", newline="") as stream:
            rows = csv.DictReader(stream)
            if not {self.name_column, self.id_column}.issubset(rows.fieldnames or []):
                raise ValueError("Missing required columns")
            for row in rows:
                name = row.get(self.name_column) or ""
                identifier = row.get(self.id_column) or ""
                if normalize(name) == normalize(entity) and identifier.strip():
                    yield Evidence(self.country, self.category, name, self.url, identifier, {"legal_name": name, "registry_id": identifier, "acquisition": "local_registry_export"}, datetime.now(timezone.utc).isoformat())
