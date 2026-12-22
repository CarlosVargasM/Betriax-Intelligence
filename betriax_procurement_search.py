"""Bounded supplier review of OECE/SEACE OCDS annual files.

The Open Contracting Partnership registry redistributes the public OECE
compiled releases under CC BY 4.0. Each JSONL line represents one process.
Catalog and direct annual download are documented at
https://data.open-contracting.org/en/publication/135 .
Do not assume the portal supports server-side supplier filters. This connector
downloads at most one explicit year (or reads one supplied gzip archive) and
locally filters explicit award supplier references. No unrelated data persists.
"""
from __future__ import annotations

import gzip
import json
import re
import tempfile
import time
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler

from betriax_core import Evidence, normalize

CATALOG = "https://data.open-contracting.org/en/publication/135"
DOWNLOAD = CATALOG + "/download"
LICENSE = "https://creativecommons.org/licenses/by/4.0/"
HOST = "data.open-contracting.org"
CDN = "fastly.data.open-contracting.org"
MAX_COMPRESSED = 192 * 1024 * 1024
MAX_EXPANDED = 2 * 1024 * 1024 * 1024
MAX_LINE = 12 * 1024 * 1024
MAX_ROWS = 500_000
MAX_EVIDENCE = 500
TIME_LIMIT = 180
OCID = re.compile(r"ocds-dgv273-[A-Za-z0-9_-]{1,160}\Z")
SAFE_ID = re.compile(r"[A-Za-z0-9_.:/-]{1,160}\Z")


def download_url(year):
    if isinstance(year, bool) or not isinstance(year, int) or not 2003 <= year <= datetime.now(timezone.utc).year:
        raise ValueError("Explicit published year from 2003 required")
    return DOWNLOAD + "?" + urlencode({"name": f"{year}.jsonl.gz"})


def permitted_archive_url(url,year):
    """Only the canonical catalog URL or its observed publisher CDN artifact."""
    try:
        p=urlsplit(url)
        if p.scheme!="https" or p.username or p.password or p.port not in (None,443) or p.fragment:return False
        if url==download_url(year):return True
        return p.hostname==CDN and not p.query and bool(re.fullmatch(r"/downloads/peru_oece_bulk/[0-9]+/"+str(year)+r"\.jsonl\.gz",p.path))
    except ValueError:return False

class RegistryRedirect(HTTPRedirectHandler):
    """Allow only the verified Open Contracting Partnership CDN and exact year."""
    def __init__(self,year):super().__init__();self.year=year
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not permitted_archive_url(newurl,self.year):return None
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def fetch_archive(year, target, deadline):
    url = download_url(year)
    with build_opener(RegistryRedirect(year)).open(
        Request(url, headers={"User-Agent": "Betriax/1.0 public procurement archive reviewer"}),
        timeout=30,
    ) as response:
        if not permitted_archive_url(response.geturl(),year):raise ValueError("Unexpected final archive URL")
        length = response.headers.get("Content-Length")
        if length and int(length) > MAX_COMPRESSED:
            raise ValueError("Registry archive exceeds compressed byte limit")
        size = 0
        while True:
            if time.monotonic() > deadline:
                raise TimeoutError("Registry download exceeded time budget")
            block = response.read(256 * 1024)
            if not block:
                break
            size += len(block)
            if size > MAX_COMPRESSED:
                raise ValueError("Registry archive exceeds compressed byte limit")
            target.write(block)
        if not size or (length and size != int(length)):
            raise ValueError("Incomplete registry archive")
    target.seek(0)


def corporate_ruc(value):
    """Accept only structurally valid Peruvian legal-entity (20...) RUCs."""
    if not isinstance(value, str):
        return None
    value = value.removeprefix("PE-RUC-")
    if not re.fullmatch(r"20[0-9]{9}", value):
        return None
    total = sum(int(x) * w for x, w in zip(value[:10], (5, 4, 3, 2, 7, 6, 5, 4, 3, 2)))
    return value if int(value[-1]) == (11 - total % 11) % 10 else None


def _text(value, limit=240):
    if not isinstance(value, str) or len(value) > limit or any(ord(c) < 32 for c in value):
        return None
    return value.strip() or None


def _id(value):
    return value if isinstance(value, str) and SAFE_ID.fullmatch(value) else None


def _date(value):
    if not isinstance(value, str) or len(value) > 40:
        return None
    try:
        if "T" in value:
            datetime.fromisoformat(value.replace("Z", "+00:00"))
        else:
            date.fromisoformat(value)
        return value
    except ValueError:
        return None


def _money(value):
    if not isinstance(value, dict):
        return None
    currency = value.get("currency")
    amount = value.get("amount")
    if (not isinstance(currency, str) or not re.fullmatch(r"[A-Z]{3}", currency)
            or isinstance(amount, bool) or not isinstance(amount, (str, int, float))
            or len(str(amount)) > 80):
        return None
    try:
        amount = Decimal(str(amount))
        if not amount.is_finite() or amount < 0 or amount.adjusted() > 30 or amount.adjusted() < -20:
            return None
        return {"amount": str(amount), "currency": currency}
    except InvalidOperation:
        return None


def _array(obj, key):
    value = obj.get(key)
    if value is None:
        return []
    if not isinstance(value, list) or not all(isinstance(item, dict) for item in value):
        raise ValueError("Invalid compiled release list")
    return value


def _supplier(supplier, parties, entity, requested_ruc):
    supplier_key = supplier.get("id")
    if not isinstance(supplier_key, str):
        return None
    party = parties.get(supplier_key) or {}
    names = [_text(supplier.get("name")), _text(party.get("name"))]
    names = [name for name in names if name]
    if not names or any(normalize(name) != normalize(entity) for name in names):
        return None
    # Exclude natural-person RUCs, ambiguous parties and non-RUC consortium IDs.
    observed = []
    if supplier_key.startswith("PE-RUC-"):
        observed.append(supplier_key)
    ident = party.get("identifier")
    if isinstance(ident, dict) and ident.get("scheme") == "PE-RUC":
        observed.append(ident.get("id"))
    if not observed:
        return None
    ids = [corporate_ruc(value) for value in observed]
    if None in ids or len(set(ids)) != 1 or (requested_ruc and ids[0] != requested_ruc):
        return None
    return names[0], ids[0]


class PeruOCDSAnnualConnector:
    """Opt-in one-year search. Results are references, not liability or payments."""

    country = "PE"
    category = "procurement"
    name = "OECE SEACE – annual OCP compiled releases"
    subject_types = {"company"}

    def __init__(self, year, supplier_ruc=None, archive_path=None):
        self.year = year
        self.url = download_url(year)
        self.supplier_ruc = corporate_ruc(supplier_ruc) if supplier_ruc is not None else None
        if supplier_ruc is not None and self.supplier_ruc is None:
            raise ValueError("A structurally valid legal-entity RUC beginning with 20 is required")
        self.archive_path = Path(archive_path) if archive_path is not None else None
        self.coverage_detail = {}

    def _release_evidence(self, release, entity):
        if not isinstance(release, dict):
            raise ValueError("Invalid OCP compiled release")
        ocid = release.get("ocid")
        if not isinstance(ocid, str) or not OCID.fullmatch(ocid):
            raise ValueError("Unexpected OECE OCID")
        # Do not retain other parties or personal/contact fields.
        parties = {}
        conflicting = set()
        for party in _array(release, "parties"):
            key = party.get("id")
            if isinstance(key, str):
                if key in parties and (party.get("name"), party.get("identifier")) != (
                    parties[key].get("name"), parties[key].get("identifier")
                ):
                    conflicting.add(key)
                parties[key] = party
        for key in conflicting:
            parties.pop(key, None)
        contracts = _array(release, "contracts")
        for award in _array(release, "awards"):
            award_id = _id(award.get("id"))
            if award_id is None:
                continue
            for supplier in _array(award, "suppliers"):
                if supplier.get("id") in conflicting:
                    continue
                match = _supplier(supplier, parties, entity, self.supplier_ruc)
                if not match:
                    continue
                name, ruc = match
                common = {
                    "ocid": ocid, "award_id": award_id, "supplier_name": name, "supplier_id": ruc,
                    "identity_verified": False, "match": "exact_name_and_legal_entity_RUC"
                    if self.supplier_ruc else "exact_name_with_published_legal_entity_RUC",
                    "snapshot_year": self.year,
                    "snapshot_mode": "supplied_archive_not_verified" if self.archive_path else "registry_download",
                    "scope": "selected OECE OCP annual compiled releases; not all procurement",
                    "amount_scope": "whole published award or contract; not individual supplier share or payment",
                    "attribution": "OECE/SEACE, redistributed by Open Contracting Partnership; filtered by Betriax",
                    "source_catalog": CATALOG, "license": LICENSE,
                }
                yield Evidence("PE", self.category, name, self.url, f"{ocid}:award:{award_id}:{ruc}",
                               {**common, "record_type": "published_award_reference",
                                "reported_status": _text(award.get("status"), 40),
                                "value": _money(award.get("value")), "date": _date(award.get("date"))},
                               datetime.now(timezone.utc).isoformat())
                for contract in contracts:
                    ident = _id(contract.get("id"))
                    if not ident or contract.get("awardID") != award_id:
                        continue
                    yield Evidence("PE", self.category, name, self.url, f"{ocid}:contract:{ident}:{ruc}",
                                   {**common, "record_type": "published_contract_reference",
                                    "reported_status": _text(contract.get("status"), 40),
                                    "value": _money(contract.get("value")), "date": _date(contract.get("dateSigned"))},
                                   datetime.now(timezone.utc).isoformat())

    def _read(self, stream, entity, deadline):
        count = 0
        expanded = 0
        evidence = 0
        fingerprints = set()
        with gzip.GzipFile(fileobj=stream, mode="rb") as zipped:
            while True:
                if time.monotonic() > deadline:
                    raise TimeoutError("Annual archive review exceeded time budget")
                line = zipped.readline(MAX_LINE + 1)
                if not line:
                    break
                expanded += len(line)
                if len(line) > MAX_LINE or expanded > MAX_EXPANDED or count >= MAX_ROWS:
                    raise ValueError("Annual archive review exceeded row/expanded limit")
                if not line.strip():
                    continue
                count += 1
                self.coverage_detail.update(records_scanned=count, expanded_bytes=expanded)
                release = json.loads(line)
                for record in self._release_evidence(release, entity):
                    fingerprint = record.fingerprint()
                    if fingerprint in fingerprints:
                        continue
                    if evidence >= MAX_EVIDENCE:
                        raise ValueError("Annual archive review exceeded result limit")
                    fingerprints.add(fingerprint)
                    evidence += 1
                    self.coverage_detail["matches"] = evidence
                    yield record
        if not count:
            raise ValueError("Empty annual archive")
        self.coverage_detail.update(status="completed_bounded", archive_traversed=True, incomplete=False)

    def search(self, entity):
        if not isinstance(entity, str) or not _text(entity, 240):
            raise ValueError("Company name required")
        self.coverage_detail = {
            "status": "started", "year": self.year, "records_scanned": 0, "matches": 0,
            "expanded_bytes": 0, "archive_traversed": False, "incomplete": True, "exhaustive": False,
            "scope": "one selected year; exclusions include non-selection threshold contracts",
            "snapshot_mode": "supplied_archive_not_verified" if self.archive_path else "registry_download",
        }
        deadline = time.monotonic() + TIME_LIMIT
        try:
            if self.archive_path:
                if self.archive_path.stat().st_size > MAX_COMPRESSED:
                    raise ValueError("Supplied archive exceeds compressed byte limit")
                with self.archive_path.open("rb") as stream:
                    yield from self._read(stream, entity, deadline)
            else:
                with tempfile.TemporaryFile() as stream:
                    fetch_archive(self.year, stream, deadline)
                    yield from self._read(stream, entity, deadline)
        except Exception as exc:
            self.coverage_detail.update(status="partial" if self.coverage_detail["matches"] else "unavailable",
                                        incomplete=True, error_type=type(exc).__name__)
            if isinstance(exc, HTTPError):
                self.coverage_detail["http_status"] = exc.code
            raise
