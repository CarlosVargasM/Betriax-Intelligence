"""Cross-source reconciliation; keeps all original evidence intact."""
import json
import os
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from betriax_core import normalize

def digest(obj):
    return sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False).encode()).hexdigest()

def freshness(value, now=None, max_days=30):
    if not value:
        return {"state": "unknown", "age_days": None}
    try:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            # A date-only publication stamp can establish calendar-day age.
            if len(str(value)) != 10:
                return {"state": "unknown", "age_days": None}
            dt = dt.replace(tzinfo=timezone.utc)
        days = ((now or datetime.now(timezone.utc)) - dt).total_seconds() / 86400
        if days < -1:
            return {"state": "unknown", "age_days": None}
        return {"state": "stale" if days > max_days else "fresh", "age_days": round(max(0,days),2)}
    except (ValueError, TypeError):
        return {"state": "unknown", "age_days": None}

def consolidate(report, max_days=30):
    groups = {}
    for row in report.get("evidence", []):
        if row.get("category") != "judicial":
            continue
        p = row.get("payload") or {}
        cid, court = p.get("case_id") or row["record_id"], p.get("court")
        # No merge using case number alone: IDs can repeat in other courts.
        key = (row["country"], normalize(str(court)), normalize(str(cid))) if court else (
            row["country"], row["source_url"], row["record_id"])
        case = groups.setdefault(key, {"case_key": digest(key), "country": row["country"],
            "case_id": cid, "court": court, "provider_ids": set(), "origins": set(),
            "references": [], "statuses": {}, "movements": {}})
        provider = p.get("provider_id") or row["source_url"]
        origin = p.get("origin") or row["source_url"]
        case["provider_ids"].add(provider)
        case["origins"].add(origin)
        ref = {"provider": provider, "origin": origin, "url": row["source_url"],
            "record_id": row["record_id"], "retrieved_at": row["retrieved_at"],
            "source_updated_at": p.get("source_updated_at"),
            "freshness": freshness(p.get("source_updated_at"), max_days=max_days),
            "official": p.get("official") is True, "record_type": p.get("record_type", "case")}
        case["references"].append(ref)
        status = p.get("case_status") or p.get("status")
        if status:
            case["statuses"].setdefault(str(status), set()).add(provider)
        if p.get("record_type") == "movement":
            # A folio is unique only inside a cuaderno. If absent, do not
            # guess that different providers' events are identical.
            if p.get("folio") is not None and p.get("cuaderno"):
                event_key = digest([normalize(str(p["cuaderno"])), str(p["folio"])])
            else:
                event_key = digest([provider, row["record_id"]])
            event = case["movements"].setdefault(event_key, {"references": [],
                "cuaderno": p.get("cuaderno"), "folio": p.get("folio"), "versions": []})
            event["references"].append(ref)
            v = {"event_type": p.get("event_type"), "document_date": p.get("document_date")}
            if v not in event["versions"]:
                event["versions"].append(v)
    items = []
    for case in groups.values():
        statuses = [{"status": k, "providers": sorted(v)} for k, v in sorted(case["statuses"].items())]
        case["statuses"] = statuses
        case["status_conflict"] = len(statuses) > 1
        case["provider_ids"] = sorted(case["provider_ids"])
        case["origins"] = sorted(case["origins"])
        case["movements"] = list(case["movements"].values())
        case["freshness"] = ("fresh" if any(r["freshness"]["state"] == "fresh" for r in case["references"])
                             else "stale" if any(r["freshness"]["state"] == "stale" for r in case["references"])
                             else "unknown")
        items.append(case)
    coverage = [c for c in report.get("coverage", []) if c.get("category") == "judicial"]
    sources = []
    for item in coverage:
        provider = (item.get("detail") or {}).get("provider_id") or item.get("source")
        refs = [r for i in items for r in i["references"] if r["provider"] == provider]
        states = sorted({r["freshness"]["state"] for r in refs})
        sources.append({"provider": provider, "outcome": item.get("outcome"), 
                        "reference_count": len(refs), "freshness_states": states or ["unknown"],
                        "last_check": report.get("generated_at")})
    return {"cases": items, "case_count": len(items), "raw_reference_count": sum(len(i["references"]) for i in items),
            "coverage": coverage, "source_freshness": sources, "max_age_days": max_days,
            "scope": "Candidate cases; source count is not independent origin count. No negative clearance."}

def retain_history(summary, entity, country, path=None):
    """Optional operator-owned local DB. Append distinct observations, never
    erase old evidence on a failed query; history is explicitly not current.
    No automatic publication or database in the Git repository."""
    path = path or os.environ.get("BETRIAX_JUDICIAL_DB")
    if not path:
        return {"status": "not_configured"}
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    # SQLite creates files with the process umask; explicitly restrict access.
    if not path.exists():
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.close(fd)
    query_key = digest([country, normalize(entity)])
    # The connection alone only ends the transaction; Windows keeps the file in use until it is closed.
    with closing(sqlite3.connect(str(path), timeout=15)) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS judicial_history (query_key TEXT, case_key TEXT, version TEXT, observed_at TEXT, data TEXT, PRIMARY KEY(query_key, case_key, version))")
        prior = db.execute("SELECT observed_at, data FROM judicial_history WHERE query_key=? ORDER BY observed_at DESC", (query_key,)).fetchall()
        changed = 0
        for case in summary["cases"]:
            # Retrieval timestamp isn't a substantive change; preserve the
            # source date so a fresh reread is a separate observation.
            canonical = json.loads(json.dumps(case))
            for ref in canonical["references"]:
                ref.pop("retrieved_at", None)
                ref.pop("freshness", None)
            for event in canonical["movements"]:
                for ref in event["references"]:
                    ref.pop("retrieved_at", None)
                    ref.pop("freshness", None)
            canonical.pop("freshness", None)
            canonical["references"].sort(key=digest)
            for event in canonical["movements"]:
                event["references"].sort(key=digest)
                event["versions"].sort(key=digest)
            canonical["movements"].sort(key=digest)
            version = digest(canonical)
            cur = db.execute("INSERT OR IGNORE INTO judicial_history VALUES (?,?,?,?,?)",
                (query_key, case["case_key"], version, datetime.now(timezone.utc).isoformat(),
                 json.dumps(case, ensure_ascii=False)))
            changed += cur.rowcount
    current = {c["case_key"]: c for c in summary["cases"]}
    latest = {}
    seen_missing = {}
    def refkey(r):
        return (r["provider"], r["url"], r["record_id"])
    # Scan all observations, newest first, so a provider omitted from several
    # consecutive reports remains visible until that provider is revalidated.
    for observed, data in prior:
        old = json.loads(data)
        key = old["case_key"]
        present = current.get(key)
        current_refs = {refkey(r) for r in (present or {}).get("references", [])}
        missing_refs = [r for r in old["references"] if refkey(r) not in current_refs]
        if not present or missing_refs:
            item = latest.setdefault(key, {"case": old, "observed_at": observed,
                                          "missing_references": [],
                                          "status": "historical_not_revalidated"})
            recorded = seen_missing.setdefault(key, set())
            for ref in missing_refs:
                rk = refkey(ref)
                if rk not in recorded:
                    item["missing_references"].append(ref)
                    recorded.add(rk)
    return {"status": "saved_local", "new_versions": changed,
            "historical_unrevalidated": list(latest.values())}
