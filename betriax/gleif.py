"""Public corporate LEI lookup; accounting parents are not beneficial owners."""
import json
import re
from urllib.request import urlopen, Request
from urllib.error import HTTPError

BASE="https://api.gleif.org/api/v1/lei-records/"
def fetch(lei, opener=urlopen):
    if not re.fullmatch(r"[A-Z0-9]{20}",lei):
        raise ValueError("Invalid LEI format")
    result={}
    for key,suffix in (("entity",""),("direct_parent","/direct-parent-relationship"),("ultimate_parent","/ultimate-parent-relationship")):
        url=BASE+lei+suffix
        try:
            with opener(Request(url,headers={"Accept":"application/vnd.api+json"}),timeout=30) as response:
                result[key]={"source":url,"data":json.load(response),"status":"retrieved"}
        except HTTPError as exc:
            if exc.code!=404:
                raise
            result[key]={"source":url,"status":"not_available"}
    result["beneficial_owner_status"]="unknown"
    return result
