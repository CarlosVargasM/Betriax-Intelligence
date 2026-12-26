"""GLEIF Level 2 corporate-parent lookup; never identifies a natural-person UBO.

Official source scope:
https://www.gleif.org/en/lei-data/access-and-use-lei-data/level-2-data-who-owns-whom
A returned parent is an accounting consolidating parent. A missing parent response
does not establish absence of ownership or beneficial owners.
"""
import json
from datetime import datetime, timezone
from urllib.parse import quote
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
        self.coverage_detail = {}

    def search(self, entity):
        # An abbreviated name can return one legal entity from GLEIF (for example,
        # a bank's brand name). Query that LEI as an unverified candidate, rather
        # than silently discarding it or claiming it is the requested company.
        self.coverage_detail = {
            "scope": "accounting_consolidation_parents_only",
            "natural_person_ubo_verified": False,
            "identity_verified": False,
            "resolution": "registry_lookup_pending",
            "candidate_count": 0,
            "parent_checks": [],
        }
        candidates = {}
        for record in self.registry.search(entity):
            # LEI is the stable source identifier. A repeated row is not another
            # candidate; contradictory names under the same LEI are not merged.
            previous = candidates.get(record.record_id)
            if previous is not None and normalize(previous.entity) != normalize(record.entity):
                self.coverage_detail["resolution"] = "inconsistent_registry_records"
                raise ValueError("Conflicting legal names for one LEI")
            candidates.setdefault(record.record_id, record)
        exact = [r for r in candidates.values() if normalize(r.entity) == normalize(entity)
                 or r.payload.get("betriax_name_match", {}).get("match") == "normalized_label_exact"]
        pool = exact if exact else list(candidates.values())
        self.coverage_detail["candidate_count"] = len(candidates)
        self.coverage_detail["matching_candidate_count"] = len(pool)
        if not pool:
            self.coverage_detail["resolution"] = "no_registry_candidate"
            return
        if len(pool) != 1:
            self.coverage_detail["resolution"] = "ambiguous_registry_candidates"
            return

        record = pool[0]
        match_type = "exact_legal_name_candidate" if exact else "unique_registry_candidate_unverified"
        self.coverage_detail.update({
            "resolution": match_type,
            "candidate_lei": record.record_id,
            "candidate_legal_name": record.entity,
        })
        failed = False
        for kind in ("direct", "ultimate"):
            # Derive the URL only from the official API and a source LEI,
            # rather than trust externally supplied source links.
            url = "https://api.gleif.org/api/v1/lei-records/" + quote(record.record_id, safe="") + "/" + kind + "-parent"
            check = {"relationship": kind + "_accounting_parent", "source_url": url}
            self.coverage_detail["parent_checks"].append(check)
            try:
                with urlopen(Request(url, headers={"Accept": "application/vnd.api+json"}), timeout=30) as response:
                    obj = json.load(response)
                if not isinstance(obj, dict) or "data" not in obj:
                    raise ValueError("Malformed GLEIF response")
                parent = obj["data"]
                if parent is None:
                    check["status"] = "no_parent_record_returned"
                    continue
                if not isinstance(parent, dict) or not isinstance(parent.get("id"), str) or not parent["id"].strip() or not isinstance(parent.get("attributes"), dict):
                    raise ValueError("Malformed parent record")
            except HTTPError as exc:
                check["http_status"] = exc.code
                if exc.code == 404:
                    check["status"] = "no_parent_resource_returned"
                    continue
                check.update(status="source_unavailable", error_type=type(exc).__name__)
                failed = True
                continue
            except Exception as exc:
                check.update(status="source_unavailable", error_type=type(exc).__name__)
                failed = True
                continue
            check["status"] = "parent_record_returned"
            yield Evidence(
                self.country, self.category, record.entity, url,
                record.record_id + ":" + kind + ":" + parent["id"],
                {
                    "relationship": kind + "_accounting_parent",
                    "child_lei": record.record_id,
                    "child_legal_name": record.entity,
                    "requested_company": entity,
                    "entity_match": match_type,
                    "identity_verified": False,
                    "parent_lei": parent["id"],
                    "parent": parent["attributes"],
                    "beneficial_owner_verified": False,
                    "natural_person_status": "not_established",
                },
                datetime.now(timezone.utc).isoformat(),
            )
        if failed:
            # Preserve any records that succeeded but report incomplete coverage.
            # Do not turn a transport or format error into a clean zero result.
            raise RuntimeError("One or more GLEIF parent endpoints unavailable")


def ownership_connectors():
    return [OwnershipConnector(c) for c in sorted(COUNTRIES)]
