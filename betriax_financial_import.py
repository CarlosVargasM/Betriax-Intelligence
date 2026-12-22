"""Local-only confidential intake. OS account permissions are the access boundary."""
import csv,json,os,stat,io
from pathlib import Path
from hashlib import sha256
from betriax_financial_intelligence import financial_inputs

def private_directory(path):
    p=Path(path).resolve()
    s=p.stat()
    if not stat.S_ISDIR(s.st_mode) or s.st_uid!=os.getuid() or s.st_mode & 0o077:
        raise PermissionError("Use an owner-only directory (0700)")
    return p

def import_document(directory,filename,origin,source,authorization_reference=None):
    root=private_directory(directory)
    if Path(filename).name!=filename:raise ValueError("Filename only")
    if origin not in {"company_due_diligence","commercial_provider","bank","public_disclosure"}:raise ValueError("Origin")
    if origin!="public_disclosure" and not authorization_reference:raise PermissionError("Authorization required")
    fd=os.open(root/filename,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as f:
        s=os.fstat(f.fileno())
        if not stat.S_ISREG(s.st_mode) or s.st_uid!=os.getuid() or s.st_mode & 0o077:raise PermissionError("Owner-only regular file required")
        data=f.read(10_000_001)
    if len(data)>10_000_000:raise ValueError("Document too large")
    suffix=Path(filename).suffix.lower()
    if suffix==".json": rows=json.loads(data)
    elif suffix==".csv":rows=list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))
    elif suffix==".xlsx":
        import zipfile
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            if sum(i.file_size for i in z.infolist())>50_000_000:raise ValueError("Expanded workbook too large")
        from openpyxl import load_workbook
        wb=load_workbook(io.BytesIO(data),read_only=True,data_only=False,keep_links=False)
        try:
            sheet=wb.active
            if sheet.max_row>10001 or sheet.max_column>30:raise ValueError("Workbook limits")
            it=sheet.iter_rows(values_only=True)
            headers=next(it)
            if len(set(headers))!=len(headers) or not {"metric","period","currency","value"}.issubset(headers):raise ValueError("Invalid headers")
            rows=[]
            for values in it:
                if any(isinstance(v,str) and v.startswith("=") for v in values):raise ValueError("Formula cells not accepted")
                if any(v is not None for v in values):rows.append(dict(zip(headers,values)))
        finally:wb.close()
    else:raise ValueError("Supported structured formats: CSV, JSON, XLSX")
    if not isinstance(rows,list) or len(rows)>10000:raise ValueError("Invalid rows")
    digest=sha256(data).hexdigest()
    records=[]
    for row in rows:
        records.append({"origin":origin,"source":source,"authorization_reference":authorization_reference,
          "document_reference":"sha256:"+digest,"metric":row["metric"],"period":row["period"],
          "currency":row["currency"],"value":float(row["value"]),"verification":"declared"})
    financial_inputs(records)
    return records

def public_summary(review):
    return {"status":"financial_review_available","restricted_observations":sum(r["confidential"] for r in review["financial_observations"]),"scope":"Values and comparisons withheld; authorized local report only"}

def save_private_report(directory,filename,report):
    root=private_directory(directory)
    if Path(filename).name!=filename or not filename.endswith(".json"):raise ValueError("JSON filename required")
    payload=json.dumps(report,ensure_ascii=False,allow_nan=False).encode()
    fd=os.open(root/filename,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,"wb") as f:f.write(payload)
