"""Operator-run judicial refresh; watchlist and checkpoint remain local.
Example: python -m betriax_judicial_monitor /secure/watchlist.json /secure/checkpoint.json
Schedule daily through the existing host scheduler; a default weekly cadence
with daily retry of incomplete/error/obsolete outcomes. No GitHub data writes.
"""
import argparse
import json
import os
from datetime import datetime, timezone, timedelta
from hashlib import sha256
from pathlib import Path
from betriax_core import Engine, COUNTRIES, normalize
from betriax_judicial_sources import configured_connectors
from betriax_judicial_merge import consolidate, retain_history

def due(previous, days, now, force=False):
    if force or not previous or previous.get("state") != "checked":
        return True
    try:
        last = datetime.fromisoformat(previous["checked_at"])
        return last.tzinfo is None or now - last >= timedelta(days=days)
    except (ValueError, TypeError, KeyError):
        return True

def refresh(watchlist, previous, force=False, clock=None, factory=configured_connectors):
    clock = clock or datetime.now(timezone.utc)
    results = {}
    for item in watchlist:
        country, entity = item["country"], item["company"]
        days = item.get("interval_days", 7)
        if country not in COUNTRIES or not isinstance(entity, str) or not entity.strip() or not isinstance(days, int) or not 1 <= days <= 7:
            raise ValueError("Invalid company watchlist or interval (1–7 days)")
        key = sha256((country+"|"+normalize(entity)).encode()).hexdigest()
        old = previous.get(key)
        if not due(old, days, clock, force):
            results[key] = old
            continue
        try:
            report = Engine(factory(country)).investigate(entity, country)
            summary = consolidate(report)
            states = [r.get("outcome") for r in summary["coverage"]]
            # A fresh corroboration does not refresh other providers' records.
            # Retry every stale/unknown source reference, even on a fresh case.
            outdated = [c for c in summary["cases"] if any(
                r["freshness"]["state"] != "fresh" for r in c["references"])]
            outdated_refs = sum(r["freshness"]["state"] != "fresh"
                for c in summary["cases"] for r in c["references"])
            checked = bool(states) and all(s in ("matches", "no_matches") for s in states) and not outdated
            history = retain_history(summary, entity, country)
            results[key] = {"checked_at": clock.isoformat(), "country": country,
                "state": "checked" if checked else "needs_retry",
                "source_outcomes": states, "case_count": summary["case_count"],
                "unknown_or_stale_cases": len(outdated),
                "unknown_or_stale_references": outdated_refs,
                "new_versions": history.get("new_versions"),
                "last_success": clock.isoformat() if checked else (old or {}).get("last_success")}
        except Exception as exc:
            results[key] = {"checked_at": clock.isoformat(), "country": country,
                "state": "needs_retry", "error_type": type(exc).__name__,
                "last_success": (old or {}).get("last_success")}
    return results

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("watchlist", type=Path)
    p.add_argument("checkpoint", type=Path)
    p.add_argument("--force", action="store_true")
    args = p.parse_args()
    watch = json.loads(args.watchlist.read_text(encoding="utf-8"))
    previous = json.loads(args.checkpoint.read_text(encoding="utf-8")) if args.checkpoint.exists() else {}
    result = refresh(watch, previous, args.force)
    args.checkpoint.parent.mkdir(parents=True, exist_ok=True)
    import tempfile
    fd, temp = tempfile.mkstemp(dir=args.checkpoint.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        os.replace(temp, args.checkpoint)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)
    print(json.dumps({"checked": len(result), "needs_retry": sum(v["state"] != "checked" for v in result.values())}))

if __name__ == "__main__":
    main()
