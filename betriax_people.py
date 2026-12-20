"""Import public, lawfully obtained person-related evidence without automatic identity claims.

subject_id is a stable, source-scoped candidate key assigned in the supplied export,
not an inferred civil identity, personal contact record, or government identifier.
"""
import csv
import json
from datetime import datetime, timezone
from betriax_core import COUNTRIES, Evidence, normalize

PERSON_CATEGORIES = ("public_documents", "entity_relationships", "judicial", "beneficial_ownership")
REQUIRED = {"country", "name", "subject_id", "category", "record_id", "source_url", "payload"}

class PersonExportConnector:
    subject_types = {"person"}

    def __init__(self, country, category, path):
        if country not in COUNTRIES or category not in PERSON_CATEGORIES:
            raise ValueError("Invalid person export scope")
        self.country = country
        self.category = category
        self.path = path
        self.name = "Public person evidence export " + category

    def search(self, entity):
        with open(self.path, encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            if not REQUIRED.issubset(reader.fieldnames or ()):
                raise ValueError("Missing person evidence fields")
            for row in reader:
                if row["country"] != self.country or row["category"] != self.category:
                    continue
                if normalize(row["name"]) != normalize(entity):
                    continue
                if not row["subject_id"].strip() or not row["record_id"].strip():
                    raise ValueError("Person record requires source identifier")
                payload = json.loads(row["payload"])
                if not isinstance(payload, dict):
                    raise ValueError("Invalid evidence payload")
                # Source fields override any identity assertion in the supplied data.
                payload.update({
                    "subject_id": row["subject_id"],
                    "entity_type": "person",
                    "identity_verified": False,
                    "acquisition": "public_evidence_export",
                })
                yield Evidence(self.country, self.category, row["name"], row["source_url"],
                               row["record_id"], payload, datetime.now(timezone.utc).isoformat())

def person_connectors(country, path):
    return [PersonExportConnector(country, category, path) for category in PERSON_CATEGORIES]
