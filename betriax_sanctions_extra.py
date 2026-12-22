"""Global Affairs Canada consolidated autonomous sanctions list, organizations only.

Official open-data source:
https://open.canada.ca/data/en/dataset/ab076f2e-94b1-4039-bb3d-58002deb826d
The reference XML contains organizations and ships in a shared field. Exclude
vessel indicators and personal-name records; never use name matches to verify
identity or decide the legal effect of sanctions. Query is matched locally.
"""
import hashlib
import json
import re
from datetime import datetime, timezone
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler
from xml.etree import ElementTree as ET
from betriax_core import COUNTRIES, Evidence, normalize

CA_SOURCE = "https://www.international.gc.ca/world-monde/assets/office_docs/international_relations-relations_internationales/sanctions/sema-lmes.xml"
CA_PAGE = "https://www.international.gc.ca/world-monde/international_relations-relations_internationales/sanctions/consolidated-consolide.aspx?lang=eng"
CA_CATALOGUE = "https://open.canada.ca/data/en/dataset/ab076f2e-94b1-4039-bb3d-58002deb826d"
CA_HOSTS = {"www.international.gc.ca", "international.gc.ca"}
MAX_BYTES = 8 * 1024 * 1024
MIN_ROWS = 1000
MAX_ROWS = 100000
MATCH_LIMIT = 100
FIELDS = {
    "name": "EntityOrShip-EntiteOuNavire",
    "last": "LastName-NomDeFamille",
    "given": "GivenName-Prenom",
    "imo": "ShipIMONumber-NumeroOMIDuNavire",
    "title": "TitleOrShipType-TitreOuTypeDeNavire",
    "person_or_ship_date": "DateOfBirthOrShipBuildDate-DateDeNaissanceOuDateDeConstructionDuNavire",
    "programme": "Country-Pays",
    "schedule": "Schedule-Annexe",
    "item": "Item-NumeroDarticle",
    "listed": "DateOfListing-DateDinscription",
    "alias": "Aliases-Alias",
}

def validate_url(url):
    p = urlsplit(url)
    if (p.scheme != "https" or p.hostname not in CA_HOSTS or p.username or p.password
            or p.port not in (None, 443) or p.path != urlsplit(CA_SOURCE).path
            or p.query or p.fragment):
        raise ValueError("Unexpected Canadian sanctions XML URL")
    return url

class OfficialRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        validate_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)

def fetch_canada(url):
    request = Request(validate_url(url), headers={
        "User-Agent": "Betriax public-list integrity checker/1.0",
        "Accept": "application/xml,text/xml,application/octet-stream",
    })
    with build_opener(OfficialRedirect()).open(request, timeout=40) as response:
        validate_url(response.geturl())
        raw = response.read(MAX_BYTES + 1)
    if not raw or len(raw) > MAX_BYTES:
        raise ValueError("Empty/oversized Canadian sanctions XML")
    return raw

def _record_id(fields):
    # The publisher does not supply a permanent ID. Label this reference as
    # synthetic; schedule/item can be amended by later regulations.
    key = [fields[k] for k in ("programme", "schedule", "item", "name")]
    digest = hashlib.sha256(json.dumps(key, ensure_ascii=False).encode("utf-8")).hexdigest()
    return "CA-GAC-" + digest

def parse_canada(raw, *, min_rows=MIN_ROWS):
    if not isinstance(raw, bytes) or not raw or len(raw) > MAX_BYTES:
        raise ValueError("Invalid Canadian sanctions XML size")
    # The current official XML is UTF-8. Reject declarations before parsing.
    content = raw.decode("utf-8-sig")
    if re.search(r"<!\s*(?:DOCTYPE|ENTITY)\b", content, flags=re.I):
        raise ValueError("Unsupported XML declaration")
    root = ET.fromstring(content)
    if root.tag != "data-set":
        raise ValueError("Unexpected Canadian sanctions XML root")
    if not min_rows <= len(root) <= MAX_ROWS:
        raise ValueError("Unexpected Canadian sanctions XML record count")
    counts = {"source_rows": len(root), "organization_rows": 0,
              "person_rows_excluded": 0, "vessel_rows_excluded": 0,
              "ambiguous_rows_excluded": 0, "missing_schedule_rows": 0}
    seen_ids = {}
    for node in root:
        if node.tag != "record":
            raise ValueError("Unexpected Canadian sanctions XML record")
        tags = [child.tag for child in node]
        if (len(tags) != len(set(tags)) or any(tag not in FIELDS.values() for tag in tags)
                or any(len(child) for child in node)):
            raise ValueError("Unexpected Canadian sanctions XML fields")
        row = {key: (node.findtext(tag) or "").strip() for key, tag in FIELDS.items()}
        if not row["programme"] or not row["item"]:
            raise ValueError("Missing Canadian sanctions regulation or item")
        if row["name"] and not (row["last"] or row["given"]):
            if row["imo"] or row["title"] or row["person_or_ship_date"]:
                # The source shares title/date with vessels. Exclude if any
                # potential vessel indicator is present, even without IMO.
                counts["vessel_rows_excluded"] += 1
                continue
            counts["organization_rows"] += 1
            if not row["schedule"]:
                counts["missing_schedule_rows"] += 1
            identifier = _record_id(row)
            # Discard all personal/vessel fields, preserve only organization
            # attributes. Aliases are undelimited text: don't split commas.
            selected = {k: row[k] for k in ("name", "programme", "schedule", "item", "listed", "alias")}
            if identifier in seen_ids and seen_ids[identifier] != selected:
                raise ValueError("Conflicting Canadian designation locator")
            seen_ids[identifier] = selected
        elif not row["name"] and (row["last"] or row["given"]):
            counts["person_rows_excluded"] += 1
        else:
            counts["ambiguous_rows_excluded"] += 1
    if not counts["organization_rows"] or not counts["person_rows_excluded"]:
        raise ValueError("Mixed-source organization/person sections missing")
    return seen_ids, counts

class CanadaSanctionsConnector:
    category = "sanctions"
    name = "Canadá GAC — lista consolidada (organizaciones)"
    subject_types = {"company"}

    def __init__(self, country, *, loader=fetch_canada, min_rows=MIN_ROWS):
        if country not in COUNTRIES:
            raise ValueError("Unsupported country")
        self.country = country
        self.loader = loader
        self.min_rows = min_rows
        self.coverage_detail = {}

    def search(self, entity):
        query = normalize(entity)
        self.coverage_detail = {
            "source_url": CA_SOURCE, "source_page": CA_PAGE,
            "catalogue": CA_CATALOGUE, "scope": "Global reference list; organizations only; vessels, persons and ambiguous rows excluded",
            "status": "source_unavailable", "identity_verified": False,
            "limitation": "Exact normalized name or entire alias field only. No stable publisher ID, legal determination, or coverage of ownership/control. Consolidated list may lag regulations.",
        }
        if not query:
            raise ValueError("Empty organization name")
        try:
            raw = self.loader(CA_SOURCE)
            retrieved = datetime.now(timezone.utc).isoformat()
            candidates, counts = parse_canada(raw, min_rows=self.min_rows)
        except HTTPError as exc:
            self.coverage_detail["http_status"] = exc.code
            raise
        matches = []
        for identifier, row in candidates.items():
            matched = [{"name": value, "name_type": kind}
                for value, kind in ((row["name"], "primary"), (row["alias"], "alias_full_field"))
                if value and normalize(value) == query]
            if matched:
                matches.append((identifier, row, matched))
        self.coverage_detail.update({
            **counts, "source_designations_scanned": len(candidates),
            "source_sha256": hashlib.sha256(raw).hexdigest(),
            "source_publication_date": None, "retrieved_at": retrieved,
            "matching_designations": len(matches),
            "status": ("result_truncated" if len(matches) > MATCH_LIMIT else
                       "partial_ambiguous_records" if counts["ambiguous_rows_excluded"] else "completed"),
            "max_returned_designations": MATCH_LIMIT, "country_filter": False,
        })
        for identifier, row, matched in sorted(matches)[:MATCH_LIMIT]:
            yield Evidence(self.country, self.category, entity, CA_SOURCE, identifier, {
                "source_name": self.name, "source_page": CA_PAGE,
                "source_record_id": identifier, "source_record_id_is_derived": True,
                "source_record_locator": {"regulation": row["programme"], "schedule": row["schedule"], "item": row["item"]},
                "entity_type": "company", "matched_names": matched,
                "programs_or_regimes": [row["programme"]],
                "listed_dates": [row["listed"]] if row["listed"] else [],
                "match_status": "candidate_unverified", "identity_verified": False,
                "sanction_status_verified": False,
                "scope": "Reference-list name candidate; verify official regulations and independent legal identity.",
            }, retrieved)
