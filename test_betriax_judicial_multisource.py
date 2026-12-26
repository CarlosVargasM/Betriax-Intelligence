import json
import os
import tempfile
import unittest
from datetime import datetime, timezone, timedelta
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from betriax_core import Engine, Evidence
from betriax_judicial_sources import (CausalertConnector, ChinaCasesConnector,
    PeruJurisprudenceMCPConnector, JudicialFeedConnector, configured_connectors, paged)
from betriax_judicial_merge import consolidate, freshness, retain_history
from betriax_judicial_monitor import refresh, due

ENTITY = "Empresa Ejemplo SpA"
STAMP = "2026-12-25T00:00:00+00:00"
def row(provider, *, case="C-1-2026", court="Juzgado A", status="open", date=STAMP,
        country="CL", record_id=None):
    return Evidence(country, "judicial", ENTITY, "https://example.org/"+provider,
        record_id or case, {"provider_id":provider, "origin":"https://origin.example/",
        "case_id":case,"court":court,"case_status":status,"source_updated_at":date}, STAMP)
class Stub:
    country = "CL"
    category = "judicial"
    def __init__(self, name, records=(), error=None):
        self.name, self.records, self.error = name, records, error
        self.coverage_detail = {"provider_id": name}
    def search(self, entity):
        yield from self.records
        if self.error:
            raise self.error

def report(*sources):
    return Engine(sources).investigate(ENTITY,"CL")

class JudicialTests(unittest.TestCase):
    def test_integrated_company_query_uses_configured_sources(self):
        from betriax_integrated import investigate
        with patch('betriax_integrated.configured_connectors', return_value=[Stub('a',[row('a')]), Stub('b',[row('b',case='C-2-2026')])]):
            result=investigate(ENTITY,'CL',source_filter='judicial',include_news=False)
        self.assertEqual(result['judicial_consolidation']['case_count'],2)
        self.assertIn('judicial_sources',result)

    def test_sources_complement_and_preserve_partial(self):
        a = Stub("a", [row("a")], HTTPError("https://example.org",503,"down",None,None))
        b = Stub("b", [row("b", status="closed"), row("b",case="C-2-2026")])
        r = report(a,b)
        self.assertEqual(len(r["evidence"]),3)
        self.assertEqual(r["coverage"][0]["outcome"],"partial")
        merged=consolidate(r)
        self.assertEqual(merged["case_count"],2)
        self.assertTrue(merged["cases"][0]["status_conflict"])
        self.assertEqual(len(merged["cases"][0]["origins"]),1)
        self.assertEqual(len(merged["cases"][0]["provider_ids"]),2)
    def test_no_match_does_not_stop_other_provider(self):
        r=report(Stub("empty"),Stub("b",[row("b")]))
        self.assertEqual(consolidate(r)["case_count"],1)
        self.assertEqual(r["coverage"][0]["outcome"],"no_matches")
    def test_rate_limit_is_not_no_matches(self):
        r=report(Stub("a",error=HTTPError("https://example.org",429,"wait",None,None)), Stub("b",[row("b")]))
        self.assertEqual(r["coverage"][0]["outcome"],"rate_limited")
        self.assertEqual(consolidate(r)["case_count"],1)
    def test_same_number_different_court(self):
        self.assertEqual(consolidate(report(Stub("a",[row("a"),row("b",court="Juzgado B")])) )["case_count"],2)
    def test_missing_versus_stale(self):
        clock=datetime(2026,12,26,tzinfo=timezone.utc)
        self.assertEqual(freshness("2026-11-01",clock)["state"],"stale")
        self.assertEqual(freshness(None,clock)["state"],"unknown")
        self.assertEqual(freshness(STAMP,clock)["state"],"fresh")
    def test_history_preserved_in_partial_and_failure(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"history.sqlite"
            first=consolidate(report(Stub("a",[row("a")]), Stub("b",[row("b")])))
            self.assertEqual(retain_history(first,ENTITY,"CL",p)["new_versions"],1)
            self.assertEqual(retain_history(first,ENTITY,"CL",p)["new_versions"],0)
            only=consolidate(report(Stub("b",[row("b")])))
            self.assertEqual(len(retain_history(only,ENTITY,"CL",p)["historical_unrevalidated"]),1)
            empty=consolidate(report(Stub("a",error=RuntimeError())))
            self.assertEqual(len(retain_history(empty,ENTITY,"CL",p)["historical_unrevalidated"]),1)
    def test_history_retains_missing_provider_across_repeated_observations(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"history.sqlite"
            all_refs=consolidate(report(Stub("a",[row("a")]),Stub("b",[row("b")])))
            only_b=consolidate(report(Stub("b",[row("b")])))
            retain_history(all_refs,ENTITY,"CL",p)
            retain_history(only_b,ENTITY,"CL",p)
            pending=retain_history(only_b,ENTITY,"CL",p)["historical_unrevalidated"]
            self.assertEqual([r["provider"] for r in pending[0]["missing_references"]],["a"])
            self.assertEqual(retain_history(all_refs,ENTITY,"CL",p)["historical_unrevalidated"],[])

    def test_monitor_retries_stale_provider_even_with_fresh_corroboration(self):
        now=datetime.now(timezone.utc)
        current=row("a",date=now.isoformat())
        stale=row("b",date=(now-timedelta(days=31)).isoformat())
        with patch.dict(os.environ,{},clear=True):
            result=refresh([{"country":"CL","company":ENTITY}],{},clock=now,
                           factory=lambda _: [Stub("a",[current]),Stub("b",[stale])])
        item=next(iter(result.values()))
        self.assertEqual(item["state"],"needs_retry")
        self.assertEqual(item["unknown_or_stale_cases"],1)
        self.assertEqual(item["unknown_or_stale_references"],1)

    def test_causalert_api_pagination_folio_and_actual_read(self):
        c={"id":"abc","rit":"C-1-2026","tribunal":"Juzgado A","caratulado":ENTITY+" / Otro",
           "situacion":"encontrada","reservada":False}
        def fetch(path,p):
            if path=="/causas":
                if p["archivada"]=="true":return {"data":[],"has_more":False}
                return {"data":[c],"has_more":False} if "cursor" in p else {"data":[],"has_more":True,"next_cursor":"next"}
            if path=="/causas/abc":return {**c,"estado":"open","revisada_en":STAMP,"actualizada_en":"2026-12-26"}
            return {"data":[{"id":"m1","folio":1,"cuaderno":"Principal","fecha":"2026-12-24","tramite":"Resolución"}],"has_more":False}
        r=Engine([CausalertConnector("cal_live_fixture",fetch)]).investigate(ENTITY,"CL")
        self.assertEqual(len(r["evidence"]),2)
        self.assertEqual(r["evidence"][0]["payload"]["source_updated_at"],STAMP)
        self.assertEqual(len(consolidate(r)["cases"][0]["movements"]),1)
        self.assertNotIn("Otro",json.dumps(r))
    def test_sandbox_not_evidence(self):
        with self.assertRaises(ValueError):CausalertConnector("cal_test_fixture")
    def test_mcp_text_only_not_identity(self):
        pages=[{"ok":True,"total":1,"filas":[{"expediente":"E-1","sala_suprema":"Sala A","sumilla":"Menciona "+ENTITY,
                "fecha_resolucion":"2026-10-01"}]}]
        c=PeruJurisprudenceMCPConnector({"id":"juris_pj"},lambda _:pages)
        r=Engine([c]).investigate(ENTITY,"PE")
        self.assertEqual(len(r["evidence"]),1)
        self.assertFalse(r["evidence"][0]["payload"]["identity_verified"])
    def test_cncases_historical_api(self):
        def fetch(url):
            return {"search_meta":{"offset":0,"total":1},"cases":[{"id":"id1","case_id":"CN-1","court":"Court A","parties":ENTITY,
                "judgment_date":"2020-01-01","full_text":"private unrelated full text"}]}
        c=ChinaCasesConnector({"id":"cncases","base_url":"https://example.org","source_updated_at":"2020-01-01"},fetch)
        r=Engine([c]).investigate(ENTITY,"CN")
        self.assertEqual(len(r["evidence"]),1)
        self.assertNotIn("private unrelated",json.dumps(r))
        self.assertEqual(consolidate(r)["cases"][0]["freshness"],"stale")
    def test_feed_and_invalid_configuration_isolated(self):
        spec={"id":"public_feed","kind":"json_api","origin":"https://example.org","source_url":"https://example.org/feed"}
        def fetch(*_): return {"data":[{"company":ENTITY,"case_id":"C-1","court":"Court","source_url":"https://example.org/document"}],"has_more":False}
        c=JudicialFeedConnector("PE",spec,fetch)
        result=Engine([c]).investigate(ENTITY,"PE")
        self.assertEqual(len(result["evidence"]),1)
        with patch.dict(os.environ,{},clear=True):
            cs=configured_connectors("PE",{"PE":[{"id":"broken"},spec]})
        self.assertEqual(len(cs),2)
        self.assertEqual(cs[0].coverage_detail["status"],"invalid_configuration")
    def test_cursor_loop_is_partial(self):
        def fetch(path,p):return {"data":[1],"has_more":True,"next_cursor":"dup"}
        it=paged(fetch,"/",{})
        self.assertEqual(next(it),1)
        self.assertEqual(next(it),1)
        with self.assertRaises(RuntimeError):next(it)
    def test_monitor_retries_failures_and_weekly_success(self):
        t=datetime.now(timezone.utc)
        self.assertTrue(due({"state":"needs_retry"},7,t))
        self.assertFalse(due({"state":"checked","checked_at":t.isoformat()},7,t))
        self.assertTrue(due({"state":"checked","checked_at":(t-timedelta(days=7)).isoformat()},7,t))
        with patch.dict(os.environ,{},clear=True):
            r=refresh([{"country":"CL","company":ENTITY}],{},factory=lambda _: [])
        self.assertEqual(next(iter(r.values()))["state"],"needs_retry")

if __name__=="__main__": unittest.main()
