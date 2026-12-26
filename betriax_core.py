"""Core for public corporate compliance evidence; no external OSINT dependency."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from hashlib import sha256
import json
import unicodedata
from urllib.parse import urlparse

COUNTRIES = {"CL", "PE", "CN"}
CATEGORIES = {"corporate", "judicial", "beneficial_ownership", "procurement", "public_web", "public_documents", "news", "entity_relationships", "financial_analysis", "document_forensics", "image_forensics", "geospatial", "evidence_graph", "sanctions", "regulatory", "pep"}

def normalize(value):
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())

@dataclass(frozen=True)
class Evidence:
    country: str
    category: str
    entity: str
    source_url: str
    record_id: str
    payload: dict
    retrieved_at: str

    def __post_init__(self):
        if self.country not in COUNTRIES or self.category not in CATEGORIES:
            raise ValueError("Unsupported scope")
        url = urlparse(self.source_url)
        if url.scheme != "https" or not url.hostname:
            raise ValueError("HTTPS source required")
        if not all(x.strip() for x in (self.entity, self.record_id)):
            raise ValueError("Entity and record ID required")
        if datetime.fromisoformat(self.retrieved_at).tzinfo is None:
            raise ValueError("Timezone required")

    def fingerprint(self):
        data = asdict(self)
        data.pop("retrieved_at")
        return sha256(json.dumps(data, sort_keys=True, ensure_ascii=False).encode()).hexdigest()

class Engine:
    def __init__(self, connectors=()):
        self.connectors = tuple(connectors)

    def investigate(self, entity, country, *, subject_type="company", subject_id=None):
        if country not in COUNTRIES or not entity.strip() or subject_type not in {"company", "person"}:
            raise ValueError("Invalid query")
        if subject_id is not None and (subject_type != "person" or not isinstance(subject_id, str) or not subject_id.strip()):
            raise ValueError("Person identifier required")
        active = [c for c in self.connectors
                  if c.country == country and subject_type in getattr(c, "subject_types", {"company"})]
        evidence, coverage = {}, []
        # Sources are independent; reading them together keeps a slow one from delaying the rest.
        with ThreadPoolExecutor(max(1, len(active))) as pool:
            for records, item in pool.map(lambda c: self.consult(c, entity, country, subject_type), active):
                evidence.update(records)
                coverage.append(item)
        for category in sorted(CATEGORIES):
            if not any(c["category"] == category for c in coverage):
                coverage.append({"category": category, "status": "not_connected", "outcome": "not_connected"})
        result = {"entity": entity, "country": country, "subject_type": subject_type, "generated_at": datetime.now(timezone.utc).isoformat(), "evidence": list(evidence.values()), "coverage": coverage, "interpretation": "Un resultado vacío no acredita ausencia de riesgo; las coincidencias de nombre requieren verificar la identidad."}
        if subject_type == "person":
            classify_person(result, subject_id)
        return result

    @staticmethod
    def consult(connector, entity, country, subject_type):
        """Read one source. The outcome separates no match, connection error and incomplete reading."""
        records, count, error = {}, 0, None
        try:
            for record in connector.search(entity):
                if not isinstance(record, Evidence) or record.country != country or record.category != connector.category:
                    raise ValueError("Invalid connector evidence")
                if subject_type == "person" and normalize(record.entity) != normalize(entity):
                    raise ValueError("Unexpected person name")
                records[record.fingerprint()] = asdict(record)
                count += 1
        except Exception as exc:
            error = exc
        item = {"source": connector.name, "category": connector.category, "status": "error" if error else "queried",
                "records": count, "unique_records": len(records)}
        detail = getattr(connector, "coverage_detail", None)
        detail = detail if isinstance(detail, dict) else {}
        if error:
            code = detail.get("http_status") or getattr(error, "code", None)
            item.update(error_type=type(error).__name__, partial_evidence_retained=bool(records))
            if code:
                item["http_status"] = code
            item["outcome"] = "partial" if records or str(detail.get("status", "")).startswith("partial") else \
                "rate_limited" if code == 429 else "source_error"
        else:
            item["outcome"] = "matches" if records else "no_matches"
        if detail:
            # A source can distinguish an ambiguous identifier or an unavailable endpoint beyond the broad outcome.
            item["detail"] = detail
        return records, item

def classify_person(result, subject_id=None):
    """Keep name-only results separate from evidence with a source-scoped candidate key.
    A key match is not independent verification of identity or of an allegation.
    """
    groups, unassigned = {}, []
    for record in result["evidence"]:
        payload = record["payload"]
        key = payload.get("subject_id") if payload.get("entity_type") == "person" else None
        if isinstance(key, str) and key.strip():
            groups.setdefault(key, []).append(record)
        else:
            unassigned.append(record)
    if subject_id is not None:
        status = "identifier_matched" if subject_id in groups else "identifier_not_found"
        result["evidence"] = groups.get(subject_id, [])
    elif len(groups) > 1:
        status = "ambiguous"
    elif groups:
        status = "candidate_unverified"
    elif unassigned:
        status = "unresolved"
    else:
        status = "no_evidence"
    result["identity"] = {
        "status": status,
        "requested_identifier": subject_id,
        "candidate_count": len(groups),
        "candidates": [{"subject_id": key, "record_ids": [r["record_id"] for r in records],
                        "record_count": len(records)} for key, records in sorted(groups.items())],
        "identity_verified": False,
        "unassigned_count": len(unassigned),
    }
    # A news article or other name-only reference never attaches to a selected candidate.
    result["unassigned_evidence"] = unassigned
