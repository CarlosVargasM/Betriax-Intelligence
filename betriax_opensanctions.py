"""Local OpenSanctions FtM JSONL import; corporate candidates only."""
import json
from datetime import datetime, timezone
from betriax_core import Evidence, normalize

class OpenSanctionsConnector:
    category = "sanctions"
    subject_types = {"company"}
    name = "OpenSanctions"
    url = "https://www.opensanctions.org/"
    def __init__(self, country, path):
        self.country, self.path = country, path
        self.coverage_detail = {}
    def search(self, entity):
        self.coverage_detail = {"status":"source_unavailable","identity_verified":False}
        matches = {}
        overlapping = 0
        existing = {'us_ofac_sdn','us_ofac_cons','un_sc_sanctions','gb_hmt_sanctions','gb_fcdo_sanctions','ca_dfatd_sema_sanctions'}
        scanned = 0
        with open(self.path, encoding="utf-8") as stream:
            for line in stream:
                if not line.strip():
                    continue
                row = json.loads(line)
                scanned += 1
                if row.get("schema") not in {"Company","Organization","LegalEntity"}:
                    continue
                props = row.get("properties", {})
                names = props.get("name", []) + props.get("alias", [])
                topics = props.get("topics", [])
                if "sanction" not in topics:
                    continue
                if not any(normalize(n) == normalize(entity) for n in names):
                    continue
                datasets = set(row.get("datasets", []))
                if datasets and datasets <= existing:
                    overlapping += 1
                    continue
                identifier = row["id"]
                matches[identifier] = {"source_name":self.name,"source_record_id":identifier,
                    "datasets":row.get("datasets", []),"identity_verified":False,
                    "match_status":"candidate_unverified"}
        if not scanned:
            raise ValueError("Empty OpenSanctions export")
        self.coverage_detail.update(status="completed" if len(matches)<=100 else "result_truncated",
            rows_scanned=scanned, matching_designations=len(matches), overlapping_records_skipped=overlapping,
            scope="local supplied export; overlaps with official lists possible")
        retrieved = datetime.now(timezone.utc).isoformat()
        for identifier, detail in sorted(matches.items())[:100]:
            yield Evidence(self.country,self.category,entity,self.url,identifier,detail,retrieved)
