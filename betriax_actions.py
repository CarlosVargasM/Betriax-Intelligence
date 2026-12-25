"""Github Actions runner and report publication for the integrated Betriax engine."""
import argparse
import base64
import json
import os
import time
import uuid
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, build_opener, HTTPRedirectHandler

from betriax_core import COUNTRIES
from betriax_integrated import investigate, investigate_filtered

REPORT_FORMAT = "betriax-actions-report-v1"
REPORT_BRANCH = "betriax-reports"
REPORT_REPOSITORY = "CarlosVargasM/Betriax-Intelligence"
API_ROOT = "https://api.github.com/repos/" + REPORT_REPOSITORY
MAX_REPORT_SIZE = 900_000


def validate_report_id(report_id):
    if report_id is None or report_id == "":
        return None
    if not isinstance(report_id, str):
        raise ValueError("report_id debe ser un UUID canónico")
    try:
        parsed = uuid.UUID(report_id)
    except ValueError:
        raise ValueError("report_id debe ser un UUID canónico") from None
    if str(parsed) != report_id or parsed.int == 0:
        raise ValueError("report_id debe ser un UUID canónico no nulo")
    return report_id


def report_id_from_environment():
    report_id = validate_report_id(os.getenv("BETRIAX_REPORT_ID", ""))
    # The push-triggered proof uses only synthetic data. Unique deterministic
    # run+attempt identifiers avoid collisions, overwriting, or pending dispatches.
    if report_id is None and os.getenv("GITHUB_EVENT_NAME") == "push":
        if os.getenv("GITHUB_REF") != "refs/heads/main":
            raise ValueError("Publicación automática permitida solo desde main")
        run_id = os.getenv("GITHUB_RUN_ID", "")
        attempt = os.getenv("GITHUB_RUN_ATTEMPT", "")
        if not run_id.isdigit() or not attempt.isdigit():
            raise ValueError("Identificador de ejecución GitHub inválido")
        report_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"https://github.com/{REPORT_REPOSITORY}/actions/runs/{run_id}/attempts/{attempt}"))
    return report_id


def check_publication(mode, report_id, publish_report, confirm_public):
    report_id = validate_report_id(report_id)
    if publish_report is not True:
        return report_id
    if report_id is None:
        raise ValueError("Publicar requiere report_id")
    if mode not in {"public_company", "synthetic"}:
        raise ValueError("Modo no publicable")
    if mode == "public_company" and confirm_public is not True:
        raise ValueError("Publicar una investigación de empresa requiere consentimiento expreso")
    return report_id


def build_report(mode="synthetic", synthetic_id="SIM-CL-E001", country="CL",
                 entity="", confirm_public=False, include_news=False,
                 report_id=None, publish_report=False, corporate_domain="", procurement_year="", subject_type="ALL", source_filter="ALL"):
    report_id = check_publication(mode, report_id, publish_report, confirm_public)
    summary = None
    if mode == "synthetic":
        if corporate_domain or procurement_year:raise ValueError("Las consultas de dominio o compras requieren modo empresa pública")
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
    elif mode == "filtered":
        if publish_report:
            raise ValueError("Publicación no permitida")
        opts = {"corporate_domain": corporate_domain.strip()} if corporate_domain and corporate_domain.strip() else {}
        if procurement_year:
            if not str(procurement_year).isascii() or not str(procurement_year).isdigit():raise ValueError("Año de contratación inválido")
            opts["procurement_year"] = int(procurement_year)
        result = investigate_filtered(entity.strip(), country, subject_type=subject_type, source=source_filter, include_news=include_news or source_filter=="news", include_regulator=True, include_sanctions=True, include_registry=True, include_presence=True, **opts)
        result["coverage"] = [c for item in result["results"] for c in item["coverage"]]
    elif mode == "private_person":
        if publish_report:
            raise ValueError("La publicación pública de informes personales no está permitida")
        if country not in COUNTRIES or not isinstance(entity, str) or not entity.strip():
            raise ValueError("País o nombre inválidos")
        if corporate_domain or procurement_year:
            raise ValueError("Filtros corporativos no aplicables")
        result = investigate(entity.strip(), country, subject_type="person", include_news=include_news, include_sanctions=True)
    elif mode in {"public_company", "private_company"}:
        if publish_report and mode == "public_company" and confirm_public is not True:
            raise ValueError("La publicación pública requiere confirmación expresa")
        if country not in COUNTRIES or not isinstance(entity, str) or not entity.strip():
            raise ValueError("País o razón social inválidos")
        # Public repo: no real-person query, private files, arbitrary source URLs,
        # personal identifiers, or data imported from local documents.
        opts={"corporate_domain":corporate_domain.strip()} if corporate_domain and corporate_domain.strip() else {}
        if procurement_year:
            if country!="PE" or not str(procurement_year).isascii() or not str(procurement_year).isdigit():raise ValueError("Año de contratación inválido o no aplica a Perú")
            opts["procurement_year"]=int(procurement_year)
        result = investigate(entity.strip(), country, subject_type="company", include_news=include_news, include_regulator=True, include_sanctions=True, include_registry=True, include_presence=True, **opts)
        result.setdefault("coverage_notes", [
            "GLEIF cubre titulares de LEI; no todos los registros mercantiles.",
            "GLEIF Level 2 identifica controladores contables corporativos, no verifica beneficiarios finales naturales.",
            "Los registros nacionales, expedientes judiciales y compras públicas requieren un conector operativo o exportaciones autorizadas.",
            "Las listas de sanciones son globales: una coincidencia de nombre debe verificarse con identificadores y no equivale a una atribución.",
            "Una fuente no conectada, con error o sin registros no demuestra ausencia de riesgo.",
        ])
    else:
        raise ValueError("Modo inválido")
    return {"format": REPORT_FORMAT, "mode": mode, "synthetic": mode == "synthetic",
            "report_id": report_id, "run_id": os.environ.get("GITHUB_RUN_ID"),
            "commit": os.environ.get("GITHUB_SHA"), "validation": summary, "result": result}


class NoRedirect(HTTPRedirectHandler):
    """Never forward the publication credential to a redirect target."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def api_request(method, url, token, data=None):
    headers = {
        "Accept": "application/vnd.github+json",
        "Authorization": "Bearer " + token,
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "Betriax report publisher",
    }
    if data is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(data).encode("utf-8")
    request = Request(url, data=data, headers=headers, method=method)
    try:
        with build_opener(NoRedirect()).open(request, timeout=30) as response:
            return response.status, json.load(response)
    except HTTPError as exc:
        # Avoid outputting response bodies, authorization headers or user input.
        return exc.code, None
    except (URLError, TimeoutError, OSError, ValueError):
        raise RuntimeError("No se pudo comunicar con GitHub para publicar el informe") from None


def publish_report_file(report_file, *, report_id, mode, confirm_public, token, repository, request=api_request, retry_wait=time.sleep):
    report_id = check_publication(mode, report_id, True, confirm_public)
    if repository.casefold() != REPORT_REPOSITORY.casefold():
        raise ValueError("Repositorio de publicación no autorizado")
    if not token:
        raise ValueError("GitHub Actions no proporcionó credenciales de publicación")
    report_file = Path(report_file)
    if report_file.stat().st_size > MAX_REPORT_SIZE:
        raise ValueError("El informe excede el límite de publicación de 900 KB; consulte el artefacto")
    report_bytes = report_file.read_bytes()
    try:
        report = json.loads(report_bytes)
    except (UnicodeDecodeError, ValueError):
        raise ValueError("El informe no es JSON válido") from None
    if (report.get("format") != REPORT_FORMAT or report.get("report_id") != report_id
            or report.get("mode") != mode or report.get("synthetic") is not (mode == "synthetic")
            or not isinstance(report.get("result"), dict)):
        raise ValueError("El informe no coincide con la solicitud")
    if mode == "public_company" and report["result"].get("subject_type") != "company":
        raise ValueError("No se publican investigaciones sobre personas reales")
    encoded = base64.b64encode(report_bytes).decode("ascii")
    path = f"reports/{report_id}.json"
    url = API_ROOT + "/contents/" + path
    data = {"message": f"Betriax report {report_id}", "content": encoded, "branch": REPORT_BRANCH}
    existing_url = url + "?" + urlencode({"ref": REPORT_BRANCH})

    # Never pass sha: publication creates only unique paths. On conflict allow
    # exact replay (not overwrite) and retry branch-head races on new paths.
    for attempt in range(5):
        status, _ = request("PUT", url, token, data)
        if status == 201:
            return path
        if status not in {409, 422}:
            raise RuntimeError(f"GitHub rechazó la publicación del informe (HTTP {status})")
        get_status, existing = request("GET", existing_url, token)
        if get_status == 200:
            if isinstance(existing, dict) and existing.get("encoding") == "base64":
                try:
                    existing_bytes = base64.b64decode(existing.get("content", ""), validate=False)
                except (ValueError, TypeError):
                    existing_bytes = None
                if existing_bytes == report_bytes:
                    return path
            raise RuntimeError("report_id ya existe con otro contenido; no se sobrescribió")
        if get_status != 404:
            raise RuntimeError(f"No se pudo resolver el conflicto de publicación (HTTP {get_status})")
        if attempt < 4:
            retry_wait(attempt + 1)
    raise RuntimeError("GitHub no pudo publicar el informe tras resolver conflictos; el artefacto sigue disponible")


def env_true(name):
    return os.getenv(name, "false").lower() == "true"


def main():
    parser = argparse.ArgumentParser()
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--output", type=Path)
    action.add_argument("--publish", type=Path)
    args = parser.parse_args()
    mode = os.getenv("BETRIAX_MODE", "synthetic")
    report_id = report_id_from_environment()
    publish = env_true("BETRIAX_PUBLISH_REPORT")
    confirm_public = env_true("BETRIAX_CONFIRM_PUBLIC")
    if publish and os.getenv("GITHUB_REF") != "refs/heads/main":
        raise ValueError("Publicación de informes permitida solo desde main")
    if args.publish:
        if not publish:
            raise ValueError("Publicación no solicitada")
        path = publish_report_file(args.publish, report_id=report_id, mode=mode,
            confirm_public=confirm_public, token=os.getenv("GITHUB_TOKEN", ""),
            repository=os.getenv("GITHUB_REPOSITORY", ""))
        print("Informe publicado en branch", REPORT_BRANCH, "ruta", path)
        return
    report = build_report(
        mode=mode, report_id=report_id, publish_report=publish,
        synthetic_id=os.getenv("BETRIAX_SYNTHETIC_ID", "SIM-CL-E001"),
        country=os.getenv("BETRIAX_COUNTRY", "CL"),
        entity=os.getenv("BETRIAX_ENTITY", ""),
        confirm_public=confirm_public, include_news=env_true("BETRIAX_NEWS"), corporate_domain=os.getenv("BETRIAX_DOMAIN",""), procurement_year=os.getenv("BETRIAX_PROCUREMENT_YEAR",""), subject_type=os.getenv("BETRIAX_SUBJECT_TYPE","ALL"), source_filter=os.getenv("BETRIAX_SOURCE_FILTER","ALL"))
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Informe generado. Modo:", report["mode"])
    print("Fuentes consultadas:", sum(c["status"] == "queried" for c in report["result"]["coverage"]))
    if report_id:
        print("report_id:", report_id)


if __name__ == "__main__":
    main()
