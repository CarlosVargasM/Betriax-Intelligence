"""Official sanctions-list connectors. Full source files fetched, names matched locally.
No API token, no query terms sent to source hosts, no sanctions conclusions from names.
"""
import csv
import hashlib
import threading
import io
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from urllib.parse import urlparse
from xml.etree import ElementTree as ET

from betriax_cache import cached, downloaded_at
from betriax_core import Evidence, normalize

OFAC = "https://sanctionslistservice.ofac.treas.gov/api/PublicationPreview/exports/"
UN = "https://scsanctions.un.org/resources/xml/en/name/consolidated.xml"
UK = "https://sanctionslist.fcdo.gov.uk/docs/UK-Sanctions-List.csv"
SOURCES = (
    ("OFAC SDN", OFAC + "SDN.XML", "ofac", "https://ofac.treasury.gov/sanctions-list-service"),
    ("OFAC Consolidated Non-SDN", OFAC + "CONSOLIDATED.XML", "ofac", "https://ofac.treasury.gov/sanctions-list-service"),
    ("ONU Consejo de Seguridad", UN, "un", "https://main.un.org/securitycouncil/en/content/un-sc-consolidated-list"),
    ("Reino Unido FCDO", UK, "uk", "https://www.gov.uk/government/publications/the-uk-sanctions-list"),
)


@dataclass
class Row:
    record_id: str
    entity_type: str
    names: tuple  # (name, local source alias classification)
    programs: tuple
    date: str = ""
    measures: str = ""


def fetch(source_url):
    request = Request(source_url, headers={
        "User-Agent": "Betriax-Compliance/1.0 (public sanctions screening; GitHub Actions)",
        "Accept": "application/xml,text/csv,text/xml,application/octet-stream",
    })
    with urlopen(request, timeout=45) as response:
        if urlparse(response.geturl()).scheme != "https":
            raise ValueError("Non-HTTPS final source response")
        raw = response.read()
    if not raw:
        raise ValueError("Empty/oversized sanctions file")
    return raw


def fetch_cached(source_url):
    return cached(source_url, lambda stream: stream.write(fetch(source_url))).read_bytes()


def xml_root(raw):
    # XML has element data only: reject DTD/entity declarations before parsing.
    if re.search(rb"<!\s*(DOCTYPE|ENTITY)\b", raw, re.IGNORECASE):
        raise ValueError("Unsupported XML declaration")
    root = ET.fromstring(raw)
    for element in root.iter():
        element.tag = element.tag.rsplit("}", 1)[-1]
    return root


def val(node, tag):
    text = (node.findtext(tag) or "").strip()
    return "" if text.casefold() in {"na", "n/a", "-0-", "null", "none"} else text


def names_join(node, tags):
    return " ".join(filter(None, (val(node, tag) for tag in tags)))


def parse_ofac(raw):
    root = xml_root(raw)
    if root.tag != "sdnList":
        raise ValueError("Unexpected OFAC XML root")
    rows = []
    nodes = root.findall("sdnEntry")
    if not nodes:
        raise ValueError("Missing OFAC entries")
    announced = val(root, "publshInformation/Record_Count")
    if announced and (not announced.isdigit() or int(announced) != len(nodes)):
        raise ValueError("OFAC record count mismatch")
    for node in nodes:
        identifier, typ = val(node, "uid"), val(node, "sdnType").casefold()
        name = names_join(node, ("firstName", "lastName"))
        if not identifier or not typ or not name:
            raise ValueError("Incomplete OFAC designation")
        entity_type = {"individual": "person", "entity": "company"}.get(typ, "other")
        names = [(name, "primary")]
        for alias in node.findall("./akaList/aka"):
            alias_name = names_join(alias, ("firstName", "lastName"))
            if alias_name:
                names.append((alias_name, "alias:" + (val(alias, "category") or "unspecified")))
        programs = tuple(p.text.strip() for p in node.findall("./programList/program") if p.text and p.text.strip())
        rows.append(Row(identifier, entity_type, tuple(names), programs))
    return rows, val(root, "publshInformation/Publish_Date")


def parse_un(raw):
    root = xml_root(raw)
    if root.tag != "CONSOLIDATED_LIST":
        raise ValueError("Unexpected UN XML root")
    rows = []
    for path, typ, alias_tag in (("./INDIVIDUALS/INDIVIDUAL", "person", "INDIVIDUAL_ALIAS"), ("./ENTITIES/ENTITY", "company", "ENTITY_ALIAS")):
        nodes = root.findall(path)
        if not nodes:
            raise ValueError("Missing UN individual/entity section")
        for node in nodes:
            identifier = val(node, "REFERENCE_NUMBER") or val(node, "DATAID")
            name = names_join(node, ("FIRST_NAME", "SECOND_NAME", "THIRD_NAME", "FOURTH_NAME")) if typ == "person" else val(node, "FIRST_NAME")
            if not identifier or not name:
                raise ValueError("Incomplete UN designation")
            names = [(name, "primary")]
            original = val(node, "NAME_ORIGINAL_SCRIPT")
            if original:
                names.append((original, "original_script"))
            for alias in node.findall(alias_tag):
                alias_name = val(alias, "ALIAS_NAME")
                if alias_name:
                    names.append((alias_name, "alias:" + (val(alias, "QUALITY") or "unspecified")))
            program = val(node, "UN_LIST_TYPE")
            rows.append(Row(identifier, typ, tuple(names), (program,) if program else (), val(node, "LISTED_ON")))
    return rows, root.get("dateGenerated", "")


def parse_uk(raw):
    # Official CSV may contain a report date row before the header.
    # newline="" preserves quoted CSV line breaks.
    reader = csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""))
    header = None
    publication = ""
    for _ in range(10):
        row = next(reader, [])
        if not row:
            continue
        if row[0].strip().startswith("Report Date:"):
            publication = row[0].strip().split(":", 1)[1].strip()
        fields = [x.strip() for x in row]
        if {"Unique ID", "Name 6", "Name 1", "Name type", "Regime Name"}.issubset(fields):
            header = fields
            break
    if not header:
        raise ValueError("UK source CSV header not found")
    type_column = next((x for x in ("Individual, Entity, Ship", "Designation Type") if x in header), None)
    if not type_column:
        raise ValueError("UK entity-type field not found")
    rows = []
    for cells in reader:
        if not cells or not any(cells):
            continue
        if len(cells) != len(header):
            raise ValueError("Malformed UK source CSV row")
        row = dict(zip(header, cells))
        def get(key):
            return row.get(key, "").strip()
        identifier = get("Unique ID")
        type_value = get(type_column).casefold()
        typ = {"individual": "person", "entity": "company", "ship": "other"}.get(type_value)
        if not identifier or not typ:
            raise ValueError("Incomplete UK designation row")
        name = " ".join(filter(None, (get(f"Name {i}") for i in range(1, 7))))
        original = get("Name non-latin script")
        # Repeated alias/address rows needn't have names, but never emit a name
        # inferred from an unrelated field.
        if not name and not original:
            continue
        names = []
        if name:
            kind = get("Name type") or "unspecified"
            if get("Alias strength"):
                kind += ":" + get("Alias strength")
            names.append((name, kind))
        if original:
            names.append((original, "original_script"))
        regime = get("Regime Name")
        rows.append(Row(identifier, typ, tuple(names), (regime,) if regime else (), get("Date Designated"), get("Sanctions Imposed")))
    if not rows:
        raise ValueError("No UK names parsed")
    return rows, publication


PARSERS = {"ofac": parse_ofac, "un": parse_un, "uk": parse_uk}


_parsed = {}
_parse_lock = threading.Lock()


def parsed(url, parser, raw):
    """Interpret each version of a list once; every country and subject type reads the same rows."""
    digest = hashlib.sha256(raw).digest()
    with _parse_lock:
        if _parsed.get(url, (None,))[0] != digest:
            _parsed[url] = digest, PARSERS[parser](raw)
        return _parsed[url][1]


class SanctionsConnector:
    category = "sanctions"
    subject_types = {"company", "person"}

    def __init__(self, country, name, url, parser, source_page, *, subject_type, loader=fetch_cached):
        self.country = country
        self.name = name
        self.url = url
        self.parser = parser
        self.source_page = source_page
        self.subject_type = subject_type
        self.loader = loader
        self.coverage_detail = {}

    def search(self, entity):
        # Matches are exact Unicode-NFKC/casefold/whitespace normalization only;
        # names are not truncated, token-subsets or fuzzy similarity.
        query = normalize(entity)
        self.coverage_detail = {
            "source_url": self.url,
            "source_page": self.source_page,
            "scope": "official downloadable designation list; global, not filtered to query country",
            "match_mode": "exact_normalized_primary_or_alias",
            "identity_verified": False,
            "limitation": "Name match only; no fuzzy match, beneficial ownership/control screening, license/exemption or identity determination.",
            "status": "source_unavailable",
        }
        try:
            raw = self.loader(self.url)
            retrieved = (self.loader is fetch_cached and downloaded_at(self.url)) or datetime.now(timezone.utc).isoformat()
            rows, publication_date = parsed(self.url, self.parser, raw)
        except HTTPError as exc:
            self.coverage_detail["http_status"] = exc.code
            raise
        except Exception:
            raise
        matches = {}
        scanned = set()
        for row in rows:
            if row.entity_type != self.subject_type:
                continue
            scanned.add(row.record_id)
            matched_names = {(name, kind) for name, kind in row.names if normalize(name) == query}
            if not matched_names:
                continue
            candidate = matches.setdefault(row.record_id, {"names": set(), "programs": set(), "dates": set(), "measures": set()})
            candidate["names"].update(matched_names)
            candidate["programs"].update(row.programs)
            if row.date:
                candidate["dates"].add(row.date)
            if row.measures:
                candidate["measures"].add(row.measures)
        self.coverage_detail.update({
            "status": "completed",
            "source_sha256": hashlib.sha256(raw).hexdigest(),
            "source_publication_date": publication_date or None,
            "retrieved_at": retrieved,
            "source_rows": len(rows),
            "source_designations_scanned": len(scanned),
            "matching_designations": len(matches),
            "country_filter": False,
            "max_returned_designations": None,
        })
        for identifier, candidate in sorted(matches.items()):
            yield Evidence(self.country, self.category, entity, self.url, identifier, {
                "source_name": self.name,
                "source_page": self.source_page,
                "source_record_id": identifier,
                "entity_type": self.subject_type,
                "matched_names": [{"name": name, "name_type": kind} for name, kind in sorted(candidate["names"])],
                "programs_or_regimes": sorted(candidate["programs"]),
                "listed_dates": sorted(candidate["dates"]),
                "source_measures": sorted(candidate["measures"]),
                "match_status": "candidate_unverified",
                "identity_verified": False,
                "interpretation": "Exact name appears in official list; verify identity and applicable measures independently.",
            }, retrieved)


def sanctions_connectors(country, subject_type):
    base=tuple(SanctionsConnector(country, *source, subject_type=subject_type) for source in SOURCES)
    if subject_type=="company":
        from betriax_sanctions_extra import CanadaSanctionsConnector
        return base+(CanadaSanctionsConnector(country),)
    return base


if __name__ == "__main__":
    # Public source health only; no real names printed or sent.
    import json
    from betriax_core import Engine
    from betriax_core import COUNTRIES
    country = sorted(COUNTRIES)[0]
    report = Engine(sanctions_connectors(country, "company")).investigate(
        "BETRIAX-SYNTHETIC-NONEXISTENT-SANCTIONS-PROBE-3935", country)
    print(json.dumps([c for c in report["coverage"] if c["category"] == "sanctions"], ensure_ascii=False, indent=2))
