import csv, io, json, os, tempfile, threading, time, unittest, zipfile
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError, URLError

from betriax_cache import cached
from betriax_core import Engine, Evidence
from betriax_corporate import GleifConnector, key_words, named
from betriax_national_public import PeruSUNATConnector, match
import betriax_opensanctions_lists
from betriax_opensanctions_lists import OpenSanctionsListConnector
from betriax_sii import SIIRegistryConnector

HEADER = ["id","schema","name","aliases","birth_date","countries","addresses","identifiers","sanctions","phones","emails","program_ids","dataset","first_seen","last_seen","last_change"]


class Isolated(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        env = patch.dict(os.environ, {"BETRIAX_CACHE_DIR": self.temp.name + "/cache"})
        env.start()
        self.addCleanup(env.stop)


class CacheTests(Isolated):
    def test_reuse_expiry_and_rejected_downloads(self):
        calls = []
        def write(stream):
            calls.append(1)
            stream.write(b"data")
        for _ in range(3):
            self.assertEqual(cached("https://example.org/a.csv", write).read_bytes(), b"data")
        self.assertEqual(len(calls), 1)
        old = cached("https://example.org/a.csv", write)
        os.utime(old, (time.time() - 90000,) * 2)
        cached("https://example.org/a.csv", write)
        self.assertEqual(len(calls), 2)
        for url, body in (("https://example.org/b.csv", b""), ("https://example.org/b.csv", b"<!DOCTYPE html>x"), ("https://example.org/b.zip", b"no zip")):
            with self.subTest(body=body), self.assertRaises(ValueError):
                cached(url, lambda stream, body=body: stream.write(body))
        self.assertEqual(len(list((Path(self.temp.name) / "cache").iterdir())), 1)


class OutcomeTests(unittest.TestCase):
    def source(self, result):
        class Source:
            country, category, name = "CL", "corporate", "Fictional"
            def search(self, entity):
                if isinstance(result, Exception):
                    raise result
                yield from result
        return Engine([Source()]).investigate("Empresa Ficticia", "CL")["coverage"]
    def test_three_situations_are_separate(self):
        row = Evidence("CL", "corporate", "Empresa Ficticia", "https://example.org/1", "1", {}, "2026-12-26T00:00:00Z")
        cases = [([row], "matches"), ([], "no_matches"), (URLError("down"), "source_error"),
                 (HTTPError("https://example.org", 429, "limit", {}, None), "rate_limited")]
        for result, outcome in cases:
            with self.subTest(outcome=outcome):
                coverage = self.source(result)
                self.assertEqual(coverage[0]["outcome"], outcome)
                self.assertTrue(all(c["outcome"] == "not_connected" for c in coverage[1:]))
    def test_sources_run_together_and_keep_their_order(self):
        gate = threading.Barrier(3, timeout=5)
        class Source:
            country, category = "CL", "corporate"
            def __init__(self, name): self.name = name
            def search(self, entity):
                gate.wait()
                return iter(())
        coverage = Engine([Source(n) for n in "abc"]).investigate("Empresa Ficticia", "CL")["coverage"]
        self.assertEqual([c["source"] for c in coverage[:3]], ["a", "b", "c"])


class ListTests(Isolated):
    def list(self, rows):
        path = Path(self.temp.name) / "list.csv"
        with open(path, "w", encoding="utf-8", newline="") as stream:
            csv.writer(stream).writerows([HEADER, *rows])
        def index(url):
            with patch("betriax_opensanctions_lists.download", return_value=path):
                return betriax_opensanctions_lists.index(url)
        return index
    def row(self, key, schema, name, aliases="", countries="cl"):
        return [key, schema, name, aliases, "", countries, "", "", "", "", "", "", "Fictional list", "", "", ""]
    def test_sanctions_and_public_office(self):
        loader = self.list([self.row("c1", "Company", "Ficticia Uno", "Alias Uno;Otra"), self.row("p1", "Person", "Persona Uno"),
                            self.row("p2", "Person", "Persona Uno", countries="fr")])
        run = lambda *a: Engine([OpenSanctionsListConnector(*a, index=loader)]).investigate
        found = run("CL", "company")("alias uno", "CL")
        self.assertEqual([e["record_id"] for e in found["evidence"]], ["c1"])
        self.assertEqual(run("CL", "company")("Persona Uno", "CL")["evidence"], [])
        pep = run("CL", "person", "peps")("Persona Uno", "CL", subject_type="person")
        records = pep["evidence"] + pep.get("unassigned_evidence", [])
        self.assertEqual([e["record_id"] for e in records], ["p1"])
        self.assertFalse(records[0]["payload"]["pep_status_verified"])
    def test_empty_list_is_an_error(self):
        result = Engine([OpenSanctionsListConnector("CL", "company", index=self.list([]))]).investigate("X", "CL")
        item = next(c for c in result["coverage"] if c["category"] == "sanctions")
        self.assertEqual(item["outcome"], "source_error")
    def test_sii_partial_names_without_limit(self):
        lines = ["RUT\tDV\tRAZON_SOCIAL\tCOD_SUBTIPO\tFECHA_INICIO_VIG\tFECHA_TG_VIG"]
        lines += [f"{i}\t1\tCompañía Ficticia {i} S.A.\t1\t2020\t" for i in range(150)] + ["999\t1\tOtra\t1\t2020\t"]
        body = io.BytesIO()
        with zipfile.ZipFile(body, "w") as archive:
            archive.writestr("PUB_NOMBRES_PJ.txt", "\n".join(lines).encode("latin1"))
        with patch("betriax_sii.urlopen", side_effect=lambda *a, **k: io.BytesIO(body.getvalue())) as get:
            result = Engine([SIIRegistryConnector()]).investigate("compania ficticia", "CL")
            Engine([SIIRegistryConnector()]).investigate("otra", "CL")
        self.assertEqual(len(result["evidence"]), 150)
        self.assertEqual(result["coverage"][0]["detail"]["rows_scanned"], 151)
        self.assertEqual(get.call_count, 1)


class TaxIndexTests(Isolated):
    def test_public_archive_is_checked_once_and_keeps_only_companies(self):
        body = io.BytesIO()
        with zipfile.ZipFile(body, "w") as archive:
            archive.writestr("padron_reducido_ruc.txt", ("RUC|NOMBRE|ESTADO|DOMICILIO|\n20123456789|Compañía Ficticia S.A.C.|ACTIVO|HABIDO|x\n"
                "10123456789|Persona Ficticia|ACTIVO|HABIDO|x\n20X|Malformed|ACTIVO|HABIDO|\n").encode("latin-1"))
        with patch("betriax_national_public.download_zip", side_effect=lambda url, hosts, out: out.write(body.getvalue())) as get:
            results = [Engine([PeruSUNATConnector()]).investigate(q, "PE") for q in ("COMPANIA FICTICIA SAC", "Persona Ficticia", "20123456789")]
        self.assertEqual(get.call_count, 1)
        self.assertEqual([len(r["evidence"]) for r in results], [1, 0, 1])
        for r in results:
            detail = r["coverage"][0]["detail"]
            self.assertEqual((detail["rows_scanned"], detail["rows_rejected"], r["coverage"][0]["outcome"]), (2, 1, "partial"))
            self.assertTrue(detail["downloaded_at"])
        for path in (Path(self.temp.name) / "cache").iterdir():
            if not zipfile.is_zipfile(path):
                self.assertNotIn(b"Persona", path.read_bytes())


class NameTests(unittest.TestCase):
    def test_initials_and_key_words(self):
        self.assertEqual(match("SCOTIABANK PERÚ S.A.A.", "SCOTIABANK PERU SAA"), "normalized_label_exact")
        self.assertEqual(match("Empresa X", "EMPRESA X S.A."), "normalized_label_candidate")
        self.assertEqual(key_words("Huawei Technologies Co., Ltd."), ["huawei", "technologies"])
        self.assertEqual(key_words("SCOTIABANK PERU S.A.A."), ["scotiabank", "peru"])
        self.assertEqual(named("Banco Estado Chile", ["BANCO DEL ESTADO DE CHILE"]), "all_key_words")
        self.assertIsNone(named("Huawei Technologies Co., Ltd.", ["Lufax Holding Ltd"]))
    def test_gleif_discards_unrelated_companies(self):
        def row(key, name, other=()):
            return {"id": key, "attributes": {"entity": {"legalName": {"name": name}, "legalAddress": {"country": "CN"}, "otherNames": [{"name": n} for n in other]}}}
        def reply(request, **kw):
            rows = [row("A", "Lufax Holding Ltd")] if "legalName" in request.full_url else [row("B", "虚构公司", ["Fictional Technologies Co., Ltd."]), row("C", "Other Ltd")]
            return io.BytesIO(json.dumps({"data": rows}).encode())
        with patch("betriax_corporate.urlopen", side_effect=reply):
            result = Engine([GleifConnector("CN")]).investigate("Fictional Technologies Co. Ltd", "CN")
        self.assertEqual([e["record_id"] for e in result["evidence"]], ["B"])
        self.assertEqual(result["coverage"][0]["detail"]["unrelated_discarded"], 2)


if __name__ == "__main__":
    unittest.main()
