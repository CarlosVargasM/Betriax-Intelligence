"""Public office evidence from supplied FtM records; manual review only."""
import json
from datetime import datetime, timezone
from betriax_core import Evidence, normalize

class OpenSanctionsPublicOfficeConnector:
    category="pep"
    subject_types={"person"}
    name="OpenSanctions public office documentation"
    def __init__(self,country,path):
        self.country,self.path=country,path
        self.coverage_detail={}
    def search(self,entity):
        self.coverage_detail={"status":"source_unavailable","identity_verified":False,"pep_status_verified":False,"exhaustive":False}
        people,positions,occupancies={}, {}, {}
        count=0
        with open(self.path,encoding="utf-8") as stream:
            for line in stream:
                if not line.strip():continue
                row=json.loads(line)
                count+=1
                schema=row.get("schema")
                props=row.get("properties",{})
                identifier=row.get("id")
                if not identifier:continue
                if schema=="Person" and any(normalize(n)==normalize(entity) for n in props.get("name",[])+props.get("alias",[])):
                    people[identifier]=row
                elif schema=="Position":
                    positions[identifier]=row
                elif schema=="Occupancy":
                    occupancies[identifier]=row
        if not count:raise ValueError("Empty public office export")
        accepted=0
        for key,row in occupancies.items():
            props=row.get("properties",{})
            for person in set(props.get("holder",[])) & people.keys():
                for position in set(props.get("post",[])) & positions.keys():
                    post=positions[position].get("properties",{})
                    roles=post.get("name",[])
                    if not roles:continue
                    accepted+=1
                    yield Evidence(self.country,self.category,entity,"https://www.opensanctions.org/entities/"+key,key+":"+person+":"+position,
                        {"entity_type":"person","role":roles[0],"start_dates":props.get("startDate",[]),"end_dates":props.get("endDate",[]),"datasets":row.get("datasets",[]),"identity_verified":False,"pep_status_verified":False,"review_status":"manual_review_required"},datetime.now(timezone.utc).isoformat())
        self.coverage_detail.update(status="local_extract_reviewed",rows_scanned=count,accepted=accepted)
