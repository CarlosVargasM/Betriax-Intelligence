"""GitHub Actions runner for the existing integrated Betriax engine."""
import argparse
import json
import os
from pathlib import Path

from betriax_core import COUNTRIES
from betriax_integrated import investigate


def build_report(mode="synthetic", synthetic_id="SIM-CL-E001", country="CL",
                 entity="", confirm_public=False, include_news=False):
    summary = None
    if mode == "synthetic":
        from test_betriax_300_cases import run_suite
        if not isinstance(synthetic_id, str) or not synthetic_id.startswith("SIM-"):
            raise ValueError("Se requiere un identificador ficticio del conjunto de pruebas")
        suite = run_suite()
        record = next((x for x in suite["records"] if x["subject"]["id"] == synthetic_id), None)
        if record is None:
            raise ValueError("Identificador ficticio no encontrado")
        result = record["integrated"]
        summary = {"subjects": suite["subjects"], "matched": sum(x["expected_match"] for x in suite["cases"]),
                   "mismatches": len(suite["mismatches"]), "selection": synthetic_id}
    elif mode == "public_company":
        if confirm_public is not True:
            raise ValueError("La consulta pública requiere confirmación expresa")
        if country not in COUNTRIES or not isinstance(entity, str) or not 1 <= len(entity.strip()) <= 180:
            raise ValueError("País o razón social inválidos")
        # This public repository does not accept real person queries, private
        # files, arbitrary source URLs or personal identifiers as workflow inputs.
        result = investigate(entity.strip(), country, subject_type="company", include_news=include_news)
    else:
        raise ValueError("Modo inválido")
    return {"format": "betriax-actions-report-v1", "mode": mode, "synthetic": mode == "synthetic",
            "run_id": os.environ.get("GITHUB_RUN_ID"), "commit": os.environ.get("GITHUB_SHA"),
            "validation": summary, "result": result}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = build_report(
        mode=os.getenv("BETRIAX_MODE", "synthetic"),
        synthetic_id=os.getenv("BETRIAX_SYNTHETIC_ID", "SIM-CL-E001"),
        country=os.getenv("BETRIAX_COUNTRY", "CL"),
        entity=os.getenv("BETRIAX_ENTITY", ""),
        confirm_public=os.getenv("BETRIAX_CONFIRM_PUBLIC", "false").lower() == "true",
        include_news=os.getenv("BETRIAX_NEWS", "false").lower() == "true")
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Informe generado. Modo:", report["mode"])
    print("Fuentes consultadas:", sum(c["status"] == "queried" for c in report["result"]["coverage"]))
