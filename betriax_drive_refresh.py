"""Persist verified source versions in shared Drive; state is committed last."""
import os,json,tempfile,hashlib
from pathlib import Path
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload,MediaIoBaseUpload
import io
import google.auth
from betriax_refresh import refresh
from betriax_refresh_weekly import SOURCES

ROOT="0AChwpjd37IVvUk9PVA"
def main():
    credentials,_=google.auth.default(scopes=["https://www.googleapis.com/auth/drive"])
    service=build("drive","v3",credentials=credentials,cache_discovery=False)
    files=service.files()
    def find(parent,name):
        result=files.list(q=f"'{parent}' in parents and name = '{name}' and trashed = false",corpora="drive",driveId=ROOT,includeItemsFromAllDrives=True,supportsAllDrives=True,fields="nextPageToken,files(id,name,size,sha256Checksum)",pageSize=100).execute()
        if result.get("nextPageToken") or len(result["files"])>1:raise RuntimeError("Ambiguous Drive object")
        return next(iter(result["files"]),None)
    def folder(name):
        existing=find(ROOT,name)
        return existing["id"] if existing else files.create(body={"name":name,"mimeType":"application/vnd.google-apps.folder","parents":[ROOT]},supportsAllDrives=True,fields="id").execute()["id"]
    failed=False
    for key,url in SOURCES.items():
        try:
            parent=folder(key)
            with tempfile.TemporaryDirectory() as tmp:
                directory=Path(tmp)/key
                directory.mkdir()
                state=find(parent,"state.json")
                if state:
                    old=json.loads(files.get_media(fileId=state["id"],supportsAllDrives=True).execute())
                    digest=old.get("sha256","")
                    if len(digest)==64 and all(c in "0123456789abcdef" for c in digest):
                        remote=find(parent,digest)
                        if remote and remote.get("sha256Checksum")==digest:
                            # Refresh only uses existence to authorize conditional requests.
                            (directory/digest).touch()
                            (directory/"state.json").write_text(json.dumps(old))
                result=refresh(Path(tmp),key,url)
                if result["status"]=="error":raise RuntimeError(result.get("error","refresh error"))
                digest=result["sha256"]
                remote=find(parent,digest)
                if not remote:
                    media=MediaFileUpload(str(directory/digest),resumable=True,chunksize=8*1024**2)
                    remote=files.create(body={"name":digest,"parents":[parent]},media_body=media,supportsAllDrives=True,fields="id,sha256Checksum").execute()
                if remote.get("sha256Checksum")!=digest:raise RuntimeError("Drive checksum mismatch")
                media=MediaIoBaseUpload(io.BytesIO(json.dumps(result).encode()),mimetype="application/json")
                if state:files.update(fileId=state["id"],media_body=media,supportsAllDrives=True).execute()
                else:files.create(body={"name":"state.json","parents":[parent]},media_body=media,supportsAllDrives=True).execute()
                print(key,result["status"],flush=True)
        except Exception as e:
            print(key,"error",type(e).__name__,flush=True)
            failed=True
    return int(failed)
if __name__=="__main__":raise SystemExit(main())
