"""Stage 11: bounded public NS/MX metadata for an operator-provided domain.

Provider reference: https://developers.google.com/speed/public-dns/docs/doh/json
No domain discovery, IP lookup, port scanning, alias following or ownership
inference. The supplied company label is only the context of the request.
"""
import ipaddress
import json
import re
from datetime import datetime, timezone
from urllib.parse import urlencode
from urllib.request import build_opener, HTTPRedirectHandler, Request
from urllib.error import HTTPError

from betriax_core import COUNTRIES, Evidence

ENDPOINT = "https://dns.google/resolve"
DOCUMENTATION = "https://developers.google.com/speed/public-dns/docs/doh/json"
QUERY_TYPES = (("NS", 2), ("MX", 15))
MAX_BYTES = 65536
MAX_ANSWERS = 100
LABEL = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\Z")
NONPUBLIC_TLDS = {"alt", "arpa", "corp", "example", "home", "internal", "invalid",
                  "lan", "local", "localhost", "onion", "private", "test"}


def validate_domain(value):
    """Only explicit ASCII DNS hostnames (IDNs must already be punycode)."""
    if not isinstance(value, str) or not value.isascii():
        raise ValueError("Provide an explicit public domain in ASCII/punycode")
    name = value.removesuffix(".").lower()
    if not 3 <= len(name) <= 253:
        raise ValueError("Invalid public domain")
    labels = name.split(".")
    if (len(labels) < 2 or not all(LABEL.fullmatch(x) for x in labels)
            or labels[-1] in NONPUBLIC_TLDS or not any(c.isalpha() for c in labels[-1])):
        raise ValueError("Invalid or nonpublic domain")
    try:
        ipaddress.ip_address(name)
    except ValueError:
        return name
    raise ValueError("IP addresses are outside the authorized DNS scope")


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def _query_url(domain, kind):
    if kind not in dict(QUERY_TYPES):
        raise ValueError("Only NS and MX DNS records may be requested")
    return ENDPOINT + "?" + urlencode({"name": domain, "type": kind, "cd": "false",
                                       "do": "false", "edns_client_subnet": "0.0.0.0/0"})


def _fetch_json(url):
    # Only the fixed Google endpoint is passed here. Never visit a hostname
    # returned in a DNS reply, and refuse redirects.
    req = Request(url, headers={"Accept": "application/dns-json",
                                "User-Agent": "Betriax-public-corporate-dns/1.0"})
    with build_opener(_NoRedirect()).open(req, timeout=12) as response:
        raw = response.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("DNS JSON exceeds configured limit")
    return json.loads(raw)


def _parse_reply(reply, domain, kind, rrtype):
    """Return validated exact-owner records and a bounded coverage status."""
    if not isinstance(reply, dict):
        raise ValueError("Invalid DNS response")
    rcode = reply.get("Status")
    tc = reply.get("TC")
    if type(rcode) is not int or not 0 <= rcode <= 65535 or type(tc) is not bool:
        raise ValueError("Invalid DNS response header")
    question = reply.get("Question")
    if (not isinstance(question, list) or len(question) != 1
            or not isinstance(question[0], dict)
            or validate_domain(question[0].get("name")) != domain
            or type(question[0].get("type")) is not int or question[0]["type"] != rrtype):
        raise ValueError("Unexpected DNS question")
    if tc:
        return [], {"status": "truncated", "dns_rcode": rcode}
    if rcode not in (0, 3):
        return [], {"status": "dns_error", "dns_rcode": rcode}
    answer = reply.get("Answer", [])
    if not isinstance(answer, list) or len(answer) > MAX_ANSWERS:
        return [], {"status": "answer_limit_or_invalid", "dns_rcode": rcode}
    dnssec = reply.get("AD")
    if dnssec is not None and type(dnssec) is not bool:
        raise ValueError("Invalid DNSSEC flag")
    records = {}
    alias = False
    for rr in answer:
        if not isinstance(rr, dict) or type(rr.get("type")) is not int:
            raise ValueError("Malformed DNS answer")
        # Ignore data outside the requested type; never read/store A/AAAA/TXT.
        if rr["type"] not in (rrtype, 5):
            continue
        if validate_domain(rr.get("name")) != domain:
            continue
        if rr["type"] == 5:
            alias = True
            continue
        if rcode != 0:
            raise ValueError("Contradictory DNS response")
        data = rr.get("data")
        ttl = rr.get("TTL")
        if not isinstance(data, str) or len(data) > 260 or type(ttl) is not int or not 0 <= ttl <= 0x7FFFFFFF:
            raise ValueError("Malformed DNS record")
        preference = None
        if kind == "MX":
            parts = data.split()
            if len(parts) != 2 or not re.fullmatch(r"[0-9]{1,5}", parts[0]):
                raise ValueError("Malformed MX data")
            preference = int(parts[0])
            if preference > 65535:
                raise ValueError("Invalid MX preference")
            if parts[1] == ".":
                if preference != 0:
                    raise ValueError("Invalid null MX")
                hostname = None  # explicit no-mail declaration, RFC 7505
            else:
                hostname = validate_domain(parts[1])
        else:
            hostname = validate_domain(data)
        records[(hostname, preference)] = {
            "hostname": hostname, "preference": preference, "ttl_seconds": ttl,
            "null_mx": kind == "MX" and hostname is None,
        }
    if alias and records:
        raise ValueError("Contradictory alias and exact-owner records")
    if kind == "MX" and any(v["null_mx"] for v in records.values()) and len(records) != 1:
        raise ValueError("Contradictory null MX and mail routes")
    status = ("alias_not_followed" if alias else "nxdomain" if rcode == 3
              else "records" if records else "no_data")
    detail = {"status": status, "dns_rcode": rcode, "records": len(records)}
    if dnssec is not None:
        detail["resolver_authenticated_data"] = dnssec
    return list(records.values()), detail


class CorporateDNSConnector:
    category = "public_web"
    subject_types = {"company"}
    name = "Google Public DNS · metadatos NS/MX"

    def __init__(self, country, domain):
        if country not in COUNTRIES:
            raise ValueError("Unsupported country")
        self.country = country
        self.domain = validate_domain(domain)
        self.coverage_detail = {}

    def search(self, entity):
        self.coverage_detail = {
            "status": "pending", "domain": self.domain, "queries": {},
            "documentation": DOCUMENTATION, "ownership_verified": False,
            "operator_provided_domain": True,
            "scope": "Only exact-owner NS/MX metadata; no IP lookup, alias traversal, active scanning or ownership verification.",
        }
        failed = False
        incomplete = False
        query_details = self.coverage_detail["queries"]
        for kind, rrtype in QUERY_TYPES:
            url = _query_url(self.domain, kind)
            try:
                records, detail = _parse_reply(_fetch_json(url), self.domain, kind, rrtype)
            except HTTPError as err:
                query_details[kind] = {"status": "http_error", "http_status": err.code}
                failed = True
                continue
            except Exception:
                query_details[kind] = {"status": "error"}
                failed = True
                continue
            query_details[kind] = detail
            if detail["status"] not in {"records", "no_data", "nxdomain"}:
                incomplete = True
            retrieved = datetime.now(timezone.utc).isoformat()
            for rr in records:
                record_id = self.domain + ":" + kind + ":" + (rr["hostname"] or "null-mx")
                if rr["preference"] is not None:
                    record_id += ":" + str(rr["preference"])
                yield Evidence(self.country, self.category, entity, url, record_id,
                               {"domain": self.domain, "record_type": kind, **rr,
                                "operator_provided_domain": True, "ownership_verified": False,
                                "identity_verified": False,
                                "scope": "DNS metadata at retrieval, not proof of corporate ownership or email validity."},
                               retrieved)
        if failed or incomplete:
            self.coverage_detail["status"] = "partial" if any(
                q.get("status") in {"records", "no_data", "nxdomain"}
                for q in query_details.values()) else "error"
            raise ValueError("Incomplete DNS coverage")
        self.coverage_detail["status"] = "completed"
