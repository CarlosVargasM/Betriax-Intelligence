"""Core for public corporate compliance evidence; no external OSINT dependency."""
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from hashlib import sha256
import json
import unicodedata
from urllib.parse import urlparse

COUNTRIES = {"CL", "PE", "CN"}
CATEGORIES = {"corporate", "judicial", "beneficial_ownership", "procurement", "public_web", "public_documents", "news", "entity_relationships", "financial_analysis", "document_forensics", "image_forensics", "geospatial", "evidence_graph"}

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

    def investigate(self, entity, country):
        if country not in COUNTRIES or not entity.strip():
            raise ValueError("Invalid query")
        evidence, coverage = {}, []
        for connector in self.connectors:
            if connector.country != country:
                continue
            try:
                count = 0
                for record in connector.search(entity):
                    if not isinstance(record, Evidence) or record.country != country or record.category != connector.category:
                        raise ValueError("Invalid connector evidence")
                    evidence[record.fingerprint()] = asdict(record)
                    count += 1
                coverage.append({"source": connector.name, "category": connector.category, "status": "queried", "records": count})
            except Exception as exc:
                coverage.append({"source": connector.name, "category": connector.category, "status": "error", "error_type": type(exc).__name__})
        for category in sorted(CATEGORIES):
            if not any(c["category"] == category for c in coverage):
                coverage.append({"category": category, "status": "not_connected"})
        return {"entity": entity, "country": country, "generated_at": datetime.now(timezone.utc).isoformat(), "evidence": list(evidence.values()), "coverage": coverage, "interpretation": "No results do not establish absence of risk; identity matches require verification."}
