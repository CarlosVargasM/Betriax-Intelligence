"""Public GLEIF legal entity registry connector; coverage limited to LEI holders."""
import json
from datetime import datetime, timezone
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from betriax_core import Evidence, COUNTRIES

class GleifConnector:
    category = "corporate"
    name = "GLEIF"
    def __init__(self, country):
        if country not in COUNTRIES:
            raise ValueError("Unsupported country")
        self.country = country

    def search(self, entity):
        query = urlencode({"filter[entity.legalName]": entity, "filter[entity.legalAddress.country]": self.country, "page[size]": 100})
        url = "https://api.gleif.org/api/v1/lei-records?" + query
        while url:
            if not url.startswith("https://api.gleif.org/"):
                raise ValueError("Unexpected pagination host")
            with urlopen(Request(url, headers={"Accept": "application/vnd.api+json"}), timeout=30) as response:
                data = json.load(response)
            for row in data["data"]:
                attrs = row["attributes"]
                info = attrs["entity"]
                if info["legalAddress"]["country"] != self.country:
                    continue
                yield Evidence(self.country, self.category, info["legalName"]["name"], "https://api.gleif.org/api/v1/lei-records/" + row["id"], row["id"], attrs, datetime.now(timezone.utc).isoformat())
            url = data.get("links", {}).get("next")

def corporate_connectors():
    return [GleifConnector(country) for country in sorted(COUNTRIES)]
