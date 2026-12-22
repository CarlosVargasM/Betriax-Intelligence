"""Validate a real public dataset without publishing entity records."""
import json
import tempfile
from pathlib import Path
from urllib.request import urlopen
from betriax_opensanctions import OpenSanctionsConnector

URL="https://data.opensanctions.org/datasets/latest/us_ofac_sdn/entities.ftm.json"
def main():
    with tempfile.TemporaryDirectory() as directory:
        path=Path(directory)/"sample.jsonl"
        count=0
        with urlopen(URL,timeout=60) as response, path.open("wb") as output:
            for line in response:
                row=json.loads(line)
                output.write(line)
                count+=1
                if count>=2000:
                    break
        connector=OpenSanctionsConnector("CL",path)
        assert not list(connector.search("BETRIAX-NONEXISTENT-PROBE-2026"))
        assert connector.coverage_detail["rows_scanned"]==count and count>0
        print(json.dumps({"sample_rows":count,"negative_probe":"passed","scope":"bounded sample; not full coverage"}))
if __name__=="__main__":
    main()
