"""Live corporate parent lookup; never equates a legal entity with a natural-person UBO."""
import json
from datetime import datetime, timezone
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from betriax_core import Evidence, COUNTRIES, normalize
from betriax_corporate import GleifConnector

class OwnershipConnector:
    category = "beneficial_ownership"
    name = "GLEIF Level 2 (corporate control only)"
    def __init__(self, country):
        self.country = country
        self.registry = GleifConnector(country)

    def search(self, entity):
        for record in self.registry.search(entity):
            if normalize(record.entity) != normalize(entity):
                continue
            for kind in ("direct", "ultimate"):
                url = record.source_url + "/" + kind + "-parent"
                try:
                    with urlopen(Request(url, headers={"Accept":"application/vnd.api+json"}), timeout=30) as response:
                        parent = json.load(response).get("data")
                except HTTPError as exc:
                    if exc.code == 404:
                        continue
                    raise
                if not parent:
                    continue
                yield Evidence(self.country, self.category, record.entity, url,
                    record.record_id + ":" + kind + ":" + parent["id"],
                    {"relationship":kind + "_accounting_parent",
                     "parent_lei":parent["id"], "parent":parent["attributes"],
                     "beneficial_owner_verified":False,
                     "natural_person_status":"not_established"},
                    datetime.now(timezone.utc).isoformat())

def ownership_connectors():
    return [OwnershipConnector(c) for c in sorted(COUNTRIES)]
