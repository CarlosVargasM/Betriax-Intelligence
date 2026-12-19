"""Corporate case and transaction evidence normalization."""
from dataclasses import dataclass
from datetime import date
from urllib.parse import urlparse

@dataclass(frozen=True)
class JudicialCase:
    country: str
    case_id: str
    corporate_id: str
    stage: str
    source: str
    observed: str
    def __post_init__(self):
        if self.country not in {"CL","PE","CN"} or not self.case_id.strip() or not self.corporate_id.strip():
            raise ValueError("Invalid corporate case identity")
        if self.stage not in {"filed","pending","judgment","appeal","final_judgment","unknown"}:
            raise ValueError("Invalid stage")
        if urlparse(self.source).scheme!="https" or not urlparse(self.source).hostname:
            raise ValueError("Source required")
        date.fromisoformat(self.observed)

def recipient_coverage(documents):
    roles=("payer","payee","exporter","importer","consignee","end_user","economic_beneficiary")
    return {role:{"status":"documented_unverified" if documents.get(role) else "unknown"} for role in roles}
