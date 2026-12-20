"""Public news discovery for organizations using GDELT."""
import json
from urllib.request import urlopen, Request
from urllib.parse import urlencode
from datetime import datetime, timezone
from betriax_core import Evidence

class PublicNews:
    category = "news"
    subject_types = {"company", "person"}
    name = "GDELT public news"
    def __init__(self, country):
        self.country = country
    def search(self, entity):
        query = '"' + entity.replace('"', '') + '"'
        url = "https://api.gdeltproject.org/api/v2/doc/doc?" + urlencode({"query":query,"mode":"artlist","format":"json","maxrecords":100})
        with urlopen(Request(url,headers={"User-Agent":"Betriax/1.0"}),timeout=40) as response:
            data = json.load(response)
        for article in data.get("articles", []):
            link = article.get("url","")
            if not link.startswith("https://"):
                continue
            yield Evidence(self.country,self.category,entity,link,link,{"title":article.get("title"),"published":article.get("seendate"),"publisher":article.get("domain"),"identity_verified":False},datetime.now(timezone.utc).isoformat())
