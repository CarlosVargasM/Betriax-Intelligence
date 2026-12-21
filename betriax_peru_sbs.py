"""Public SBS deposit-taking authorization list, with bounded corporate scope."""
from datetime import datetime, timezone
from hashlib import sha256
import json
from urllib.error import HTTPError
from html.parser import HTMLParser
import re
import unicodedata
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from betriax_core import Evidence

SBS_URL = "https://www.sbs.gob.pe/app/pp/empresasweb/Paginas/EmpCaptarDep.aspx"
MAX_BYTES = 4_000_000
# The list has a separate COOPAC section with a different, members-only scope.
# Do not treat those entities as authorized to collect deposits from the public.
_GROUPS = {
    "bancos": "Bancos",
    "financieras": "Financieras",
    "cajas municipales de ahorro y credito": "Cajas municipales de ahorro y crédito",
    "cajas rurales de ahorro y credito": "Cajas rurales de ahorro y crédito",
}


def _words(text):
    deaccented = unicodedata.normalize("NFKD", text.casefold())
    bare = "".join(c for c in deaccented if not unicodedata.combining(c))
    return re.sub(r"[^\w]+", " ", bare, flags=re.UNICODE).strip().split()


def _heading(text):
    return " ".join(_words(text))


def _name_tokens(text):
    tokens = _words(text)
    for suffix in (("s", "a", "a"), ("s", "a", "c"), ("saa",), ("sac",),
                   ("s", "a"), ("sa",)):
        if tuple(tokens[-len(suffix):]) == suffix:
            tokens = tokens[:-len(suffix)]
            break
    return tuple(tokens)


def _match(query_tokens, candidate_tokens):
    if len(query_tokens) == 0 or query_tokens in {
        ("banco",), ("bank",), ("financiera",), ("peru",), ("caja",),
    }:
        return None
    if query_tokens == candidate_tokens:
        return "normalized_label_exact"
    n = len(query_tokens)
    # Allow contiguous, whole-token abbreviated company labels, never
    # substring matches within a word; the resulting identity is unverified.
    if n < len(candidate_tokens) and any(
        candidate_tokens[i:i+n] == query_tokens
        for i in range(len(candidate_tokens)-n+1)
    ):
        return "normalized_label_candidate"
    return None


class _SBSList(HTMLParser):
    """Recognize only listed names under the four public-deposit sections."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.heading = None
        self.heading_parts = []
        self.group = None
        self.item_depth = 0
        self.item_parts = []
        self.rows = {k: [] for k in _GROUPS}

    def handle_starttag(self, tag, attrs):
        if tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            self.heading = tag
            self.heading_parts = []
            self.group = None
            self.item_depth = 0
            self.item_parts = []
        elif tag == "li" and self.group is not None:
            if self.item_depth == 0:
                self.item_parts = []
            self.item_depth += 1

    def handle_endtag(self, tag):
        if tag == self.heading:
            normalized = _heading(" ".join(self.heading_parts))
            self.group = normalized if normalized in _GROUPS else None
            self.heading = None
            self.heading_parts = []
        elif tag == "li" and self.item_depth:
            self.item_depth -= 1
            if not self.item_depth and self.group is not None:
                item = " ".join(" ".join(self.item_parts).split())
                if item and len(item) <= 250:
                    self.rows[self.group].append(item)
                self.item_parts = []
        elif tag == "ul" and self.item_depth == 0 and self.group is not None:
            # Only the list immediately after a recognized section belongs to it.
            self.group = None

    def handle_data(self, data):
        if self.heading is not None:
            self.heading_parts.append(data)
        elif self.item_depth:
            self.item_parts.append(data)

    def validated_rows(self):
        # Fail closed if a redesigned, truncated, or error page does not expose
        # the four expected public-deposit groups; an empty scrape is not proof.
        if any(not rows for rows in self.rows.values()):
            raise ValueError("Unrecognized or incomplete SBS listing")
        unique_rows = []
        for key, rows in self.rows.items():
            seen = set()
            for row in rows:
                tokenized = _name_tokens(row)
                if not tokenized or tokenized in seen:
                    continue
                seen.add(tokenized)
                unique_rows.append((_GROUPS[key], row))
        if len(unique_rows) < len(_GROUPS):
            raise ValueError("Incomplete SBS listing")
        return unique_rows


def _fetch_listing():
    """Return the validated source rows, or raise on source/parse failure."""
    request = Request(SBS_URL, headers={"Accept": "text/html, application/xhtml+xml"})
    with urlopen(request, timeout=15) as response:
        if hasattr(response, "geturl"):
            final = urlparse(response.geturl())
            if final.scheme != "https" or final.hostname != "www.sbs.gob.pe":
                raise ValueError("Unexpected SBS response host")
        body = response.read(MAX_BYTES + 1)
        if len(body) > MAX_BYTES:
            raise ValueError("SBS response too large")
        charset = response.headers.get_content_charset() or "utf-8"
    parser = _SBSList()
    parser.feed(body.decode(charset, errors="replace"))
    parser.close()
    records = parser.validated_rows()
    return records


def check_sbs_listing():
    """Single live health probe: counts and status only, no company names."""
    try:
        records = _fetch_listing()
        groups = {group: sum(1 for actual, _ in records if actual == group)
                  for group in _GROUPS.values()}
        return {"source_url": SBS_URL, "status": "queried",
                "rows": len(records), "groups": groups, "scope": "bounded_listing"}
    except Exception as exc:
        result = {"source_url": SBS_URL, "status": "error",
                  "error_type": type(exc).__name__}
        if isinstance(exc, HTTPError):
            result["http_status"] = exc.code
        return result


class PeruSBSConnector:
    """Only verifies candidate appearances on a bounded official public list."""
    country = "PE"
    category = "corporate"
    name = "SBS Perú — entidades autorizadas a captar depósitos"

    def search(self, entity):
        query_tokens = _name_tokens(entity)
        if not query_tokens:
            raise ValueError("Empty corporate query")
        records = _fetch_listing()
        matches = [
            (group, name, kind) for group, name in records
            if (kind := _match(query_tokens, _name_tokens(name)))
        ]
        # Report multiple candidates explicitly, not as authorization of the
        # company the user meant, even when one label exactly matches.
        retrieved = datetime.now(timezone.utc).isoformat()
        for group, name, kind in matches:
            record_id = "SBS-" + sha256((group + "\n" + name).encode()).hexdigest()[:20]
            payload = {
                "source_authority": "Superintendencia de Banca, Seguros y AFP (Perú)",
                "evidence_type": "public_deposit_authorization_list_entry",
                "listed_name": name,
                "listed_category": group,
                "list_scope": "Banco, financiera o caja listada por SBS; no incluye la sección COOPAC",
                "query_match": kind,
                "candidate_count": len(matches),
                "identity_verified": False,
                "interpretation": "Aparición de un candidato en el listado SBS. Verificar identidad; no certifica ausencia de sanciones ni solvencia.",
            }
            yield Evidence(self.country, self.category, name, SBS_URL,
                           record_id, payload, retrieved)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", required=True)
    parser.parse_args()
    print(json.dumps(check_sbs_listing(), ensure_ascii=False))
