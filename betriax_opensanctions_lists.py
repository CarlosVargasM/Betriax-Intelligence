"""Published OpenSanctions lists (CC BY-NC 4.0): sanctions, and public office for persons.

Exact normalized names only. A match is a candidate to verify, never an identity or a PEP decision.
"""
import csv
import json
import mmap
import shutil
from datetime import datetime, timezone
from urllib.request import Request, urlopen

from betriax_cache import cached, downloaded_at
from betriax_core import Evidence, normalize

BASE = "https://data.opensanctions.org/datasets/latest/"
COLUMNS = {"id", "schema", "name", "aliases", "countries", "sanctions", "dataset"}
COMPANY = {"Company", "Organization", "LegalEntity", "PublicBody"}
csv.field_size_limit(2**31 - 1)


def download(url):
    def write(stream):
        with urlopen(Request(url, headers={"User-Agent": "Betriax public list reader/1.0"}), timeout=60) as response:
            shutil.copyfileobj(response, stream, 1 << 20)
    return cached(url, write)


def clean(name):
    return normalize(name).replace("|", " ").replace("\t", " ")


def build_index(url, stream):
    """One line per listed subject: its normalized names, then the source fields. The last line is the row count."""
    rows = 0
    with open(download(url), encoding="utf-8", newline="") as source:
        reader = csv.reader(source)
        header = next(reader, [])
        if not COLUMNS.issubset(header):
            raise ValueError("Unexpected OpenSanctions schema")
        at = {name: header.index(name) for name in sorted(COLUMNS)}
        for row in reader:
            rows += 1
            item = {name: row[i] for name, i in at.items()}
            if item["schema"] == "Person" or item["schema"] in COMPANY:
                names = {clean(n) for n in (item["name"], *item["name"].split(";"), *item["aliases"].split(";")) if n.strip()}
                stream.write(("|" + "|".join(sorted(names)) + "|\t" + json.dumps(item, ensure_ascii=False) + "\n").encode())
    if not rows:
        raise ValueError("Empty OpenSanctions list")
    stream.write(b"\n%d" % rows)


def index(url):
    return cached(url + "#names", lambda stream: build_index(url, stream))


class OpenSanctionsListConnector:
    def __init__(self, country, subject_type, dataset="sanctions", index=index):
        self.country = country
        self.subject_types = {subject_type}
        self.schemas = {"Person"} if subject_type == "person" else COMPANY
        self.dataset = dataset
        self.category = "pep" if dataset == "peps" else "sanctions"
        self.name = "OpenSanctions · " + ("cargos públicos (PEP)" if dataset == "peps" else "sanciones consolidadas")
        self.url = BASE + dataset + "/targets.simple.csv"
        self.index = index
        self.coverage_detail = {}

    def search(self, entity):
        self.coverage_detail = {
            "status": "source_unavailable", "source_url": self.url, "license": "CC BY-NC 4.0",
            "match_mode": "exact_normalized_primary_or_alias", "identity_verified": False,
            "scope": "public office in the queried country; not exhaustive" if self.dataset == "peps"
                     else "global; repeats designations of the official lists"}
        wanted, found = ("|" + clean(entity) + "|").encode(), []
        with open(self.index(self.url), "rb") as stream, mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as data:
            rows = int(data[data.rfind(b"\n") + 1:])
            at = data.find(wanted)
            while at >= 0:
                end = data.find(b"\n", at)
                item = json.loads(data[data.find(b"\t", at) + 1:end])
                if item["schema"] in self.schemas and (self.dataset != "peps" or self.country.casefold() in item["countries"].split(";")):
                    found.append(item)
                at = data.find(wanted, end)
        self.coverage_detail.update(status="completed", rows_scanned=rows, matches=len(found), downloaded_at=downloaded_at(self.url))
        retrieved = datetime.now(timezone.utc).isoformat()
        for item in found:
            payload = {"source_name": "OpenSanctions", "source_record_id": item["id"], "listed_name": item["name"],
                       "countries": item["countries"].split(";"), "datasets": item["dataset"].split(";"),
                       "identity_verified": False, "match_status": "candidate_unverified"}
            if self.dataset == "peps":
                payload.update(entity_type="person", subject_id=item["id"], pep_status_verified=False)
            else:
                payload["source_measures"] = item["sanctions"]
            yield Evidence(self.country, self.category, entity, "https://www.opensanctions.org/entities/" + item["id"] + "/",
                           item["id"], payload, retrieved)
