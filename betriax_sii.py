"""Chilean tax authority list of legal entities; public archive, names matched locally."""
import shutil
import zipfile
from datetime import datetime, timezone
from urllib.request import urlopen

from betriax_cache import cached, downloaded_at
from betriax_core import Evidence
from betriax_national_public import fold, hint, match

FIELDS = ("RUT", "DV", "RAZON_SOCIAL", "COD_SUBTIPO", "FECHA_INICIO_VIG", "FECHA_TG_VIG")


class SIIRegistryConnector:
    country = "CL"
    category = "corporate"
    name = "SII nómina personas jurídicas"
    subject_types = {"company"}
    url = "https://www.sii.cl/estadisticas/nominas/PUB_NOMBRES_PJ.zip"

    def __init__(self, rut=None):
        self.rut = rut.replace(".", "").replace("-", "").upper() if rut else None
        self.coverage_detail = {}

    def archive(self):
        def write(stream):
            with urlopen(self.url, timeout=90) as response:
                shutil.copyfileobj(response, stream, 1 << 20)
        return cached(self.url, write)

    def search(self, entity):
        scanned = matches = 0
        key = hint(entity)
        with zipfile.ZipFile(self.archive()) as archive, archive.open("PUB_NOMBRES_PJ.txt") as lines:
            header = next(lines, b"").decode("latin1").strip("\r\n").split("\t")
            if not set(FIELDS).issubset(header):
                raise ValueError("Unexpected SII schema")
            at = [header.index(name) for name in FIELDS]
            for line in lines:
                scanned += 1
                if key not in fold(line):
                    continue
                row = line.decode("latin1").rstrip("\r\n").split("\t")
                rut, digit, name, subtype, start, end = (row[i].strip() for i in at)
                rut += "-" + digit
                kind = match(entity, name)
                if not kind or (self.rut and rut.replace("-", "").upper() != self.rut):
                    continue
                matches += 1
                yield Evidence("CL", self.category, name, self.url, rut, {
                    "legal_name": name, "registry_id": rut, "entity_subtype": subtype, "activity_start": start,
                    "activity_end": end, "query_match": kind, "identity_verified": False,
                }, datetime.now(timezone.utc).isoformat())
        self.coverage_detail = {"rows_scanned": scanned, "matching_rows": matches, "downloaded_at": downloaded_at(self.url)}
        if not scanned:
            raise ValueError("Empty SII archive")
