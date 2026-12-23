"""Conditional refresh on a persistent filesystem; never publish raw datasets."""
import hashlib,json,os,tempfile
from pathlib import Path
from datetime import datetime,timezone
from urllib.request import Request,urlopen
from urllib.error import HTTPError
import zipfile

def refresh(root, key, url, limit=4*1024**3):
    if not key.isidentifier():raise ValueError("Invalid source key")
    directory=Path(root)/key
    directory.mkdir(parents=True,exist_ok=True,mode=0o700)
    state=directory/"state.json"
    old=json.loads(state.read_text()) if state.exists() else {}
    now=datetime.now(timezone.utc).isoformat()
    headers={}
    if old.get("sha256") and (directory/old["sha256"]).is_file() and old.get("url")==url:
        if old.get("etag"):headers["If-None-Match"]=old["etag"]
        if old.get("modified"):headers["If-Modified-Since"]=old["modified"]
    def save(value):
        with tempfile.NamedTemporaryFile(dir=directory,mode="w",delete=False) as f:
            json.dump(value,f);name=f.name
        os.replace(name,state)
        return value
    tmp=None
    try:
        try:r=urlopen(Request(url,headers=headers),timeout=120)
        except HTTPError as e:
            if e.code==304 and headers:return save({**old,"checked":now,"status":"unchanged"})
            raise
        with r,tempfile.NamedTemporaryFile(dir=directory,delete=False) as f:
            tmp=Path(f.name);h=hashlib.sha256();n=0
            while chunk:=r.read(1048576):
                n+=len(chunk)
                if n>limit:raise ValueError("Download limit")
                h.update(chunk);f.write(chunk)
            etag=r.headers.get("ETag");modified=r.headers.get("Last-Modified")
        if not n:raise ValueError("Empty file")
        if url.lower().endswith((".zip",".xlsx")):
            with zipfile.ZipFile(tmp) as z:
                if not z.namelist():raise ValueError("Empty archive")
                if sum(m.file_size for m in z.infolist())>20*1024**3:raise ValueError("Expanded limit")
                if z.testzip():raise ValueError("Corrupt archive")
        elif url.lower().endswith(".pdf"):
            with tmp.open("rb") as f:
                if f.read(4)!=b"%PDF":raise ValueError("Invalid PDF")
        digest=h.hexdigest();target=directory/digest
        changed=digest!=old.get("sha256") or not target.exists()
        if not target.exists():os.replace(tmp,target)
        return save({"url":url,"sha256":digest,"bytes":n,"etag":etag,"modified":modified,"checked":now,"downloaded":now if changed else old.get("downloaded",now),"status":"new_version" if changed else "unchanged"})
    except Exception as e:
        return save({**old,"attempted":now,"status":"error","error":type(e).__name__})
    finally:
        if tmp is not None:tmp.unlink(missing_ok=True)
