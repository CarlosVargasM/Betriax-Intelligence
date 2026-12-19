from dataclasses import dataclass, asdict
from urllib.parse import urlparse
import json

@dataclass(frozen=True)
class Evidence:
    entity: str
    claim: str
    source: str
    observed_at: str
    status: str = "unverified"

    def __post_init__(self):
        if not all(x.strip() for x in (self.entity,self.claim,self.observed_at)):
            raise ValueError("Required evidence fields missing")
        if urlparse(self.source).scheme != "https" or not urlparse(self.source).hostname:
            raise ValueError("HTTPS source required")
        if self.status not in ("unverified","verified","contradicted"):
            raise ValueError("Invalid status")

def report(items):
    return json.dumps({"evidence":[asdict(x) for x in items],"verified":sum(x.status=="verified" for x in items),"decision":"manual_review"},ensure_ascii=False,indent=2)
