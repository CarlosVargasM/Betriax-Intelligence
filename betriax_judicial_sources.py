"""Independent, read-only judicial and insolvency adapters; no CAPTCHA/access bypass.

The server operator (not the web user) configures authorized sources. A missing
credential or inaccessible portal is a coverage gap, never a negative finding.
"""
import csv
import gzip
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, HTTPRedirectHandler, build_opener

from betriax_core import Evidence, COUNTRIES, normalize

CAUSALERT_API = "https://api.causalert.cl/v1"
OJV = "https://oficinajudicialvirtual.pjud.cl/"
PJ_PE = "https://jurisprudencia.pj.gob.pe/"
CATALOG = {
    "CL": [
        ("ojv", OJV, "official_interactive"),
        ("causalert", "https://www.causalert.cl/docs", "authenticated_portfolio"),
        ("superir", "https://www.boletinconcursal.cl/boletin/procedimientos", "official_publications"),
        ("cmf", "https://www.cmfchile.cl/", "regulatory_not_judicial"),
        ("mcp_pjud", "https://github.com/notluquis/mcp-pjud-cl", "permission_required_for_commercial_use"),
    ],
    "PE": [
        ("cej", "https://cej.pj.gob.pe/cej/", "restricted_case_access"),
        ("juris_pj", PJ_PE, "public_jurisprudence"),
        ("tc", "https://ia.tc.gob.pe/jurisprudencia", "public_jurisprudence"),
        ("redjum", "https://redjum.pj.gob.pe/", "official_register"),
        ("ifco", "https://www.gob.pe/10366-obtener-informacion-de-deudores-acogidos-a-los-procedimientos-concursales-ifco", "official_register"),
        ("oece", "https://www.gob.pe/689", "regulatory_not_judicial"),
    ],
    "CN": [
        ("wenshu", "https://wenshu.court.gov.cn/", "official_judgments_access_control"),
        ("enforcement", "https://zxgk.court.gov.cn/", "official_register"),
        ("bankruptcy", "https://pccz.court.gov.cn/", "official_register"),
        ("cases", "https://rmfyalk.court.gov.cn/", "official_jurisprudence"),
        ("gsxt", "https://www.gsxt.gov.cn/", "regulatory_not_judicial"),
        ("cncases", "https://github.com/cncases/cases", "historical_data_license_review"),
    ],
}

def now():
    return datetime.now(timezone.utc).isoformat()

def https_url(value):
    p = urlsplit(value)
    if p.scheme != "https" or not p.hostname or p.username or p.password or p.port not in (None,443):
        raise ValueError("Source URL must be HTTPS without credentials")
    return value

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

class PartialSource(RuntimeError):
    """Raise after yielding valid records when coverage is incomplete."""

def read_json(url, token=None, timeout=30):
    # Endpoints must come from trusted server configuration; never follow redirects
    # (including to another host carrying a bearer token).
    headers = {"Accept": "application/json", "User-Agent": "Betriax-Judicial/1.0"}
    if token:
        headers["Authorization"] = "Bearer " + token
    with build_opener(NoRedirect()).open(Request(https_url(url), headers=headers), timeout=timeout) as r:
        return json.load(r)

def paged(fetch, path, parameters):
    seen = set()
    params = dict(parameters)
    while True:
        page = fetch(path, params)
        if not isinstance(page, dict) or not isinstance(page.get("data"), list) or not isinstance(page.get("has_more"), bool):
            raise ValueError("Unexpected page schema")
        yield from page["data"]
        if not page["has_more"]:
            break
        cursor = page.get("next_cursor")
        if not isinstance(cursor, str) or not cursor or cursor in seen:
            raise PartialSource("Missing or repeated cursor")
        seen.add(cursor)
        params["cursor"] = cursor

def _exact_caption(entity, caption):
    # A name appearing in the caption is only a candidate. Do not return the
    # other party's identifying information, and never infer the party's role.
    return any(normalize(part) == normalize(entity) for part in re.split(r"\s*(?:/|\bv(?:s)?\.\s)\s*", caption or ""))

class CausalertConnector:
    country = "CL"
    category = "judicial"
    name = "Causalert (authorized portfolio)"
    def __init__(self, token, fetch=None):
        if not isinstance(token, str) or not token.startswith("cal_live_"):
            raise ValueError("Production API key required; sandbox is not real evidence")
        self._token = token
        self._fetch_override = fetch
        self.coverage_detail = {}
    def fetch(self, path, params):
        if self._fetch_override:
            return self._fetch_override(path, params)
        return read_json(CAUSALERT_API + path + ("?" + urlencode(params) if params else ""), self._token)
    def search(self, entity):
        self.coverage_detail = {"provider_id": "causalert", "origin": OJV, "official": False,
            "scope": "authorized portfolio only, not a national search", "exhaustive": False}
        incomplete = False
        for archived in ("false", "true"):
            for row in paged(self.fetch, "/causas", {"limit": 100, "archivada": archived}):
                if not isinstance(row, dict):
                    incomplete = True
                    continue
                if not _exact_caption(entity, row.get("caratulado")):
                    continue
                if row.get("reservada") or row.get("situacion") != "encontrada":
                    incomplete = True
                    continue
                case_id, court, cid = row.get("rit"), row.get("tribunal"), row.get("id")
                if not all(isinstance(x, str) and x.strip() for x in (case_id, court, cid)):
                    incomplete = True
                    continue
                detail = self.fetch("/causas/" + _safe_id(cid), {})
                if detail.get("reservada") or detail.get("situacion") != "encontrada":
                    incomplete = True
                    continue
                # Preserve the date of the actual OJV read, not an account edit.
                payload = {"provider_id": "causalert", "origin": OJV, "official": False,
                    "court": court, "case_id": case_id, "case_status": detail.get("estado"),
                    "source_updated_at": detail.get("revisada_en"), "identity_verified": False,
                    "match_basis": "exact normalized caption segment", "scope": "portfolio candidate"}
                yield Evidence("CL", self.category, entity, "https://www.causalert.cl/causas/" + _safe_id(cid), case_id, payload, now())
                # A failed later page keeps the case and any movements already yielded.
                for m in paged(self.fetch, "/causas/" + _safe_id(cid) + "/movimientos", {"limit": 100}):
                    if not isinstance(m, dict) or not m.get("id"):
                        incomplete = True
                        continue
                    yield Evidence("CL", self.category, entity, "https://www.causalert.cl/causas/" + _safe_id(cid),
                        str(m["id"]), {**payload, "record_type": "movement",
                            "cuaderno": m.get("cuaderno"), "folio": m.get("folio"),
                            "document_date": m.get("fecha"), "event_type": m.get("tramite"),
                            "detected_at": m.get("detectado_en"), "document_id": m.get("documento_id")}, now())
        if incomplete:
            self.coverage_detail["incomplete"] = True
            raise PartialSource("Some matching portfolio records not available")

def _safe_id(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-zA-Z0-9_-]+", value):
        raise ValueError("Invalid provider identifier")
    return value

class JudicialFeedConnector:
    """Read an authorized normalized JSON endpoint or CSV/CSV.GZ snapshot.
    Exact corporate name matching; record- and publisher-level provenance.
    No implicit assumptions about a source's schema, currency or completeness.
    """
    category = "judicial"
    def __init__(self, country, spec, fetch=None):
        self.country = country
        self.spec = spec
        self.provider_id = _safe_id(spec["id"])
        self.name = "Judicial feed " + self.provider_id
        self.family = spec.get("family", "judicial")
        if self.family not in ("judicial", "insolvency"):
            raise ValueError("Unsupported judicial feed family")
        self.origin = https_url(spec["origin"])
        self.source_url = https_url(spec["source_url"])
        self.official = spec.get("official") is True
        self._fetch = fetch
        self.coverage_detail = {}
        if spec["kind"] not in ("json_api", "csv"):
            raise ValueError("Unsupported feed format")
    def _rows(self, entity):
        if self.spec["kind"] == "csv":
            path = Path(self.spec["path"])
            opener = gzip.open if path.suffix == ".gz" else open
            with opener(path, "rt", encoding="utf-8-sig", newline="") as f:
                rows = csv.DictReader(f)
                if not {"company", "case_id", "court", "source_url"}.issubset(rows.fieldnames or []):
                    raise ValueError("CSV source schema not verified")
                yield from rows
        else:
            token_env = self.spec.get("token_env")
            token = os.environ.get(token_env) if token_env else None
            if token_env and not token:
                raise PermissionError("Provider token not configured")
            def fetch(_, params):
                url = self.source_url + ("&" if "?" in self.source_url else "?") + urlencode(params)
                return self._fetch(url, token) if self._fetch else read_json(url, token)
            yield from paged(fetch, "", {"entity": entity, "country": self.country})
    def search(self, entity):
        self.coverage_detail = {"provider_id": self.provider_id, "origin": self.origin,
            "official": self.official, "scope": self.spec.get("scope", "authorized bounded feed"),
            "exhaustive": False}
        invalid = False
        for row in self._rows(entity):
            if not isinstance(row, dict) or not isinstance(row.get("company"), str):
                invalid = True
                continue
            if normalize(row["company"]) != normalize(entity):
                continue
            try:
                case_id, court = row["case_id"], row["court"]
                if not all(isinstance(x, str) and x.strip() for x in (case_id, court)):
                    raise ValueError("Missing court/case")
                link = https_url(row["source_url"])
                if urlsplit(link).hostname not in {urlsplit(self.origin).hostname, urlsplit(self.source_url).hostname}:
                    raise ValueError("Unapproved record source host")
                payload = {"provider_id": self.provider_id, "origin": self.origin,
                    "official": self.official, "case_id": case_id, "court": court,
                    "case_status": row.get("status"), "record_type": row.get("record_type", "case"),
                    "source_updated_at": row.get("source_updated_at") or self.spec.get("source_updated_at"),
                    "document_date": row.get("document_date"), "cuaderno": row.get("cuaderno"),
                    "folio": row.get("folio"), "event_type": row.get("event_type"),
                    "identity_verified": False, "match_basis": "exact company name",
                    "scope": self.coverage_detail["scope"]}
                yield Evidence(self.country, self.category, entity, link,
                    str(row.get("record_id") or case_id), payload, now())
            except (ValueError, KeyError, TypeError):
                invalid = True
        if invalid:
            self.coverage_detail["incomplete"] = True
            raise PartialSource("Malformed matching source records")

class PeruJurisprudenceMCPConnector:
    """Call the documented public jurisprudence tool via operator-installed MCP.
    The upstream searches full text, not a directory of litigants. We only keep
    references with a name substring in the published summary as candidates.
    """
    country = "PE"
    category = "judicial"
    name = "Juris-PJ-MCP (public jurisprudence, not party search)"
    def __init__(self, spec, call=None):
        self.spec = spec
        self.provider_id = _safe_id(spec["id"])
        self._call = call
        self.coverage_detail = {}
    async def _read(self, entity, result):
        import asyncio
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client
        command = self.spec["command"]
        if not isinstance(command, list) or not command or not all(isinstance(x, str) and x for x in command):
            raise ValueError("Operator-configured MCP command must be an argument array")
        params = StdioServerParameters(command=command[0], args=command[1:])
        # Keep context alive across all pagination calls. Never spawn commands
        # supplied by a web request or use shell interpolation.
        async with stdio_client(params) as (reader, writer):
            async with ClientSession(reader, writer) as session:
                await session.initialize()
                page, ses, visited = 1, None, set()
                while True:
                    if page in visited:
                        raise PartialSource("Repeated MCP page")
                    visited.add(page)
                    args = {"texto": entity, "pagina": page, "paginas": 1}
                    if ses:
                        args["ses"] = ses
                    reply = await session.call_tool("buscar_resoluciones", args)
                    if reply.isError:
                        raise PartialSource("Upstream MCP returned error")
                    obj = reply.structuredContent
                    if not isinstance(obj, dict):
                        texts = [c.text for c in reply.content if getattr(c, "type", None) == "text"]
                        if len(texts) != 1:
                            raise ValueError("Unexpected MCP response")
                        obj = json.loads(texts[0])
                    if isinstance(obj.get("result"), dict):
                        obj = obj["result"]
                    result.append(obj)
                    if obj.get("ok") is not True or not obj.get("siguiente_pagina"):
                        break
                    ses = obj.get("ses")
                    page = obj["siguiente_pagina"]
                    if not isinstance(page, int) or not ses:
                        raise PartialSource("Invalid MCP pagination")
                return result
    def search(self, entity):
        import asyncio
        self.coverage_detail = {"provider_id": self.provider_id, "origin": PJ_PE, "official": False,
            "scope": "public published jurisprudence (text references only; not CEJ)", "exhaustive": False}
        pages = []
        async def bounded():
            return await asyncio.wait_for(self._read(entity, pages), timeout=float(self.spec.get("timeout_seconds", 300)))
        if self._call:
            pages = self._call(entity)
        else:
            try:
                asyncio.run(bounded())
            except Exception:
                if not pages:
                    raise
                pages.append({"ok": False})
        seen, incomplete = 0, False
        total = None
        for page in pages:
            if not isinstance(page, dict) or page.get("ok") is not True or not isinstance(page.get("filas"), list):
                incomplete = True
                continue
            total = page.get("total")
            for row in page["filas"]:
                seen += 1
                if not isinstance(row, dict):
                    incomplete = True
                    continue
                if normalize(entity) not in normalize(row.get("sumilla") or ""):
                    continue
                case_id = row.get("expediente") or row.get("recurso")
                court = row.get("organo_jurisdiccional") or row.get("sala_suprema")
                if not case_id or not court:
                    incomplete = True
                    continue
                url = row.get("url_pdf") or PJ_PE
                if urlsplit(https_url(url)).hostname != urlsplit(PJ_PE).hostname:
                    incomplete = True
                    continue
                yield Evidence("PE", self.category, entity, url, str(row.get("uuid") or case_id),
                    {"provider_id": self.provider_id, "origin": PJ_PE, "official": False,
                     "case_id": case_id, "court": court, "record_type": "judgment_reference",
                     "document_date": row.get("fecha_resolucion"), "source_updated_at": None,
                     "identity_verified": False, "match_basis": "name mention in judgment summary; role unknown"}, now())
        if incomplete or not isinstance(total, int) or seen < total:
            self.coverage_detail["incomplete"] = True
            raise PartialSource("Incomplete jurisprudence result")

class ChinaCasesConnector:
    """CNCases documented /api/search, against an authorized HTTPS instance.
    Historic corpus; dataset rights and update date must be verified separately.
    Searches the title/parties only for candidate linkage, not guilt or liability.
    """
    country = "CN"
    category = "judicial"
    name = "CNCases (historical judgment index)"
    def __init__(self, spec, fetch=None):
        self.spec = spec
        self.provider_id = _safe_id(spec["id"])
        self.base = https_url(spec["base_url"]).rstrip("/")
        if urlsplit(self.base).query or urlsplit(self.base).fragment:
            raise ValueError("Expected base URL without query")
        self.fetch = fetch or read_json
        self.coverage_detail = {}
    def search(self, entity):
        self.coverage_detail = {"provider_id": self.provider_id, "origin": "https://wenshu.court.gov.cn/",
            "official": False, "scope": "historical corpus, not current court docket", "exhaustive": False}
        offset, seen = 0, set()
        while True:
            page = self.fetch(self.base + "/api/search?" + urlencode({"q": entity, "offset": offset}))
            meta, rows = page.get("search_meta"), page.get("cases")
            if not isinstance(meta, dict) or not isinstance(meta.get("total"), int) or not isinstance(rows, list):
                raise PartialSource("Unexpected CNCases API response")
            if meta.get("offset") != offset:
                raise PartialSource("CNCases pagination offset changed")
            for row in rows:
                if not isinstance(row, dict):
                    raise PartialSource("Invalid CNCases record")
                rid = _safe_id(row.get("id"))
                if rid in seen:
                    raise PartialSource("Repeated CNCases record")
                seen.add(rid)
                if not any(normalize(entity) in normalize(str(row.get(f) or "")) for f in ("parties","case_name")):
                    continue
                cid, court = row.get("case_id"), row.get("court")
                if not cid or not court:
                    continue
                yield Evidence("CN", self.category, entity, self.base + "/case/" + rid, rid,
                    {"provider_id": self.provider_id, "origin": "https://wenshu.court.gov.cn/", "official": False,
                     "case_id": cid, "court": court, "record_type": "judgment_reference",
                     "document_date": row.get("judgment_date"), "source_updated_at": self.spec.get("source_updated_at"),
                     "identity_verified": False, "match_basis": "name mention in title/parties; role unknown"}, now())
            offset += len(rows)
            if offset >= meta["total"]:
                return
            if not rows:
                raise PartialSource("CNCases returned fewer rows than declared")

class UnavailableConnector:
    category = "judicial"
    def __init__(self, country, provider_id, reason):
        self.country = country
        self.name = "Judicial configuration " + str(provider_id)
        self.coverage_detail = {"provider_id": str(provider_id), "scope": "not consulted", "status": reason}
    def search(self, entity):
        raise ValueError("Judicial source is not configured")

def configured_connectors(country, configuration=None):
    """Server-side config; malformed sources fail individually, not globally."""
    if country not in COUNTRIES:
        raise ValueError("Unsupported country")
    connectors = []
    try:
        if configuration is None:
            config_path = os.environ.get("BETRIAX_JUDICIAL_SOURCES")
            configuration = json.loads(Path(config_path).read_text(encoding="utf-8")) if config_path else {}
        if not isinstance(configuration, dict) or not isinstance(configuration.get(country, []), list):
            raise ValueError("Invalid judicial configuration")
        specs = configuration.get(country, [])
    except (OSError, ValueError, TypeError):
        specs = []
        connectors.append(UnavailableConnector(country, "source_configuration", "invalid_configuration"))
    seen = set()
    for i, spec in enumerate(specs):
        provider_id = "source_" + str(i)
        try:
            if not isinstance(spec, dict):
                raise ValueError("Invalid judicial source")
            if spec.get("enabled", True) is False:
                continue
            provider_id = _safe_id(spec["id"])
            if provider_id in seen or provider_id == "causalert":
                raise ValueError("Duplicate or reserved provider ID")
            seen.add(provider_id)
            if spec.get("kind") == "peru_juris_mcp":
                if country != "PE":
                    raise ValueError("Peru MCP is limited to its publisher jurisdiction")
                connectors.append(PeruJurisprudenceMCPConnector(spec))
            elif spec.get("kind") == "cncases":
                if country != "CN":
                    raise ValueError("CNCases is limited to its corpus jurisdiction")
                connectors.append(ChinaCasesConnector(spec))
            else:
                connectors.append(JudicialFeedConnector(country, spec))
        except (KeyError, ValueError, TypeError):
            connectors.append(UnavailableConnector(country, provider_id, "invalid_configuration"))
    token = os.environ.get("CAUSALERT_KEY")
    if country == "CL" and token:
        if token.startswith("cal_live_"):
            connectors.append(CausalertConnector(token))
        else:
            connectors.append(UnavailableConnector(country, "causalert", "production_key_required"))
    return connectors

def routes(country):
    return [{"provider_id": key, "url": url, "access": access,
             "live_query_validated": False} for key, url, access in CATALOG[country]]
