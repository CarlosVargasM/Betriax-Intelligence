"""Public news discovery for organizations using GDELT."""
import json
import time
import threading
from email.utils import parsedate_to_datetime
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

# The legacy name-only PublicNews connector above remains available for an
# explicitly opted-in neutral lookup. Corporate adverse-media review is bounded
# separately and never attaches an allegation or identity to the named entity.
import ipaddress
import unicodedata
from urllib.parse import urlsplit
from urllib.error import HTTPError

GDELT_DOC_URL = "https://api.gdeltproject.org/api/v2/doc/doc"
GDELT_DOCUMENTATION = "https://blog.gdeltproject.org/gdelt-doc-2-0-api-debuts/"
ADVERSE_TERMS = ('fraud', 'corruption', '"money laundering"', 'bribery', 'sanctions')
MAX_NEWS_ROWS = 100
MAX_NEWS_BYTES = 2_000_000


def adverse_query(entity):
    """Construct a quoted exact-name query, rejecting operator injection."""
    if not isinstance(entity, str):
        raise ValueError("Corporate name required")
    phrase = " ".join(unicodedata.normalize("NFKC", entity).split())
    if not 3 <= len(phrase) <= 180 or not any(c.isalpha() for c in phrase):
        raise ValueError("Corporate name must be 3–180 characters")
    if any(c in phrase for c in ('"', '\\')) or any(unicodedata.category(c).startswith("C") for c in phrase):
        raise ValueError("Unsupported quotation or control character in corporate name")
    return '"' + phrase + '" (' + " OR ".join(ADVERSE_TERMS) + ")"


def article_url(value):
    if not isinstance(value, str) or len(value) > 2048 or any(c.isspace() or ord(c) < 32 for c in value):
        return None
    try:
        parsed = urlsplit(value)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.port not in (None, 443):
            return None
        host = parsed.hostname.rstrip(".").lower()
        if "." not in host or host.endswith((".local", ".localhost", ".internal")):
            return None
        try:
            if not ipaddress.ip_address(host).is_global:
                return None
        except ValueError:
            pass
    except ValueError:
        return None
    return parsed._replace(fragment="").geturl()


def bounded_text(value, limit):
    return value.strip()[:limit] if isinstance(value, str) and value.strip() else None


def observed_date(value):
    if not isinstance(value, str):
        return None
    try:
        return datetime.strptime(value, "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc).isoformat()
    except ValueError:
        return None


_gdelt_lock = threading.Lock()
_gdelt_next = 0.0

def gdelt_read(request, detail):
    global _gdelt_next
    with _gdelt_lock:
        for attempt in range(3):
            time.sleep(max(0, _gdelt_next-time.monotonic()))
            try:
                with urlopen(request, timeout=30) as response:
                    return response.read(MAX_NEWS_BYTES + 1)
            except HTTPError as exc:
                if exc.code != 429 or attempt == 2:
                    raise
                delay = (60, 300)[attempt]
                header = exc.headers.get("Retry-After") if exc.headers else None
                if header:
                    try:
                        delay = max(delay, float(header))
                    except ValueError:
                        try:
                            delay = max(delay, (parsedate_to_datetime(header)-datetime.now(timezone.utc)).total_seconds())
                        except (ValueError, TypeError, OverflowError):
                            pass
                detail["rate_limit_retries"] = attempt + 1
                if delay > 300:
                    detail["retry_deferred_seconds"] = delay
                    raise
                _gdelt_next = time.monotonic() + delay
            finally:
                _gdelt_next = max(_gdelt_next, time.monotonic()+10)

class CorporateAdverseMedia:
    category = "news"
    subject_types = {"company"}
    name = "GDELT DOC 2.0 · revisión de prensa corporativa"
    def __init__(self, country):
        self.country = country
        self.coverage_detail = {}

    def search(self, entity):
        detail = self.coverage_detail = {
            "provider": "GDELT DOC 2.0",
            "documentation": GDELT_DOCUMENTATION,
            "window": "últimos 3 meses",
            "geography": "índice internacional; país declarado no verificado",
            "method": "frase exacta de razón social y coexistencia de términos de revisión",
            "keywords": [t.strip('"') for t in ADVERSE_TERMS],
            "maximum_records": MAX_NEWS_ROWS,
            "exhaustive": False,
            "interpretation": "Pistas no verificadas; no acreditan identidad, infracción, sanción ni ausencia de riesgo.",
            "access": "not_confirmed",
        }
        query = adverse_query(entity)
        url = GDELT_DOC_URL + "?" + urlencode({
            "query": query, "mode": "artlist", "format": "json",
            "maxrecords": MAX_NEWS_ROWS,
        })
        try:
            data = gdelt_read(Request(url, headers={"User-Agent": "Betriax public corporate news review/1.0",
                                              "Accept": "application/json"}), detail)
            if len(data) > MAX_NEWS_BYTES:
                detail["response_kind"] = "oversize"
                raise ValueError("GDELT response exceeds byte limit")
            try:
                decoded = json.loads(data)
            except (json.JSONDecodeError, UnicodeDecodeError):
                prefix = data.lstrip()[:100].lower()
                detail["response_kind"] = "html" if prefix.startswith(b"<") else "non_json"
                raise
            if not isinstance(decoded, dict) or not isinstance(decoded.get("articles"), list):
                detail["response_kind"] = "unexpected_json_schema"
                raise ValueError("GDELT response has no valid articles list")
        except HTTPError as exc:
            detail.update(access="http_error", http_status=exc.code)
            raise
        except Exception as exc:
            detail.update(access="invalid_or_unavailable_response", error_type=type(exc).__name__)
            raise
        articles = decoded["articles"]
        detail.update(access="response_validated", returned_records=len(articles),
                      possibly_truncated=len(articles) >= MAX_NEWS_ROWS,
                      skipped_unsafe_or_incomplete=0, duplicate_links=0)
        seen = set()
        retrieved = datetime.now(timezone.utc).isoformat()
        for article in articles[:MAX_NEWS_ROWS]:
            if not isinstance(article, dict):
                detail["skipped_unsafe_or_incomplete"] += 1
                continue
            link = article_url(article.get("url"))
            title = bounded_text(article.get("title"), 1000)
            date = observed_date(article.get("seendate"))
            if not link or not title or not date:
                detail["skipped_unsafe_or_incomplete"] += 1
                continue
            if link in seen:
                detail["duplicate_links"] += 1
                continue
            seen.add(link)
            yield Evidence(self.country, self.category, entity, link, link, {
                "title": title,
                "publisher": bounded_text(article.get("domain"), 255),
                "publisher_country": bounded_text(article.get("sourcecountry"), 100),
                "language": bounded_text(article.get("language"), 100),
                "indexed_at": date,
                "source_index": "GDELT DOC 2.0",
                "review_status": "coincidencia textual para revisión manual",
                "identity_verified": False,
                "allegation_verified": False,
                "article_reviewed": False,
                "scope": "Coincidencia de consulta; los términos pueden corresponder a terceros o a información favorable/exculpatoria.",
            }, retrieved)
        detail["accepted_records"] = len(seen)
        if detail["skipped_unsafe_or_incomplete"] or len(articles) > MAX_NEWS_ROWS:
            detail["access"] = "partial_response"
            raise ValueError("GDELT returned incomplete or unexpected article rows")
        detail["result"] = "candidate_links" if seen else "no_candidates_in_bounded_search"


def probe_adverse_media():
    """Connectivity-only query on a fictional organization; no article storage."""
    connector = CorporateAdverseMedia("CL")
    try:
        count = len(list(connector.search("BetriaxSyntheticOrganizationNonexistent")))
        return {"source": connector.name, "access": "response_validated", "record_count": count}
    except Exception:
        return {"source": connector.name, **connector.coverage_detail}


if __name__ == "__main__":
    print(json.dumps(probe_adverse_media(), ensure_ascii=False, indent=2))
