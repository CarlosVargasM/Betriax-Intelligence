"""Read static upstream Git tree metadata only; never execute or copy upstream code."""
import argparse
import base64
import json
import os
import re
from pathlib import Path
from urllib.request import Request,build_opener,HTTPRedirectHandler
from betriax_actions import api_request

REPO="letox4/OsintHunter";REVISION="9b66033d14da803be0d3260ad1b60e9e22b73679"
TARGET="INVENTARIO_ARBOL_OSINTHUNTER.json"
MAX_BYTES=8*1024*1024
SHA=re.compile(r"^[a-f0-9]{40}$")
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None
def get_json(path):
    if not re.fullmatch(r"/git/(?:commits/[a-f0-9]{40}|trees/[a-f0-9]{40}\?recursive=1)",path):raise ValueError("Unexpected Git metadata URL")
    url="https://api.github.com/repos/"+REPO+path
    with build_opener(NoRedirect()).open(Request(url,headers={"Accept":"application/vnd.github+json","User-Agent":"Betriax static inventory"}),timeout=35) as res:
        raw=res.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:raise ValueError("Tree exceeds limit")
    data=json.loads(raw)
    if not isinstance(data,dict):raise ValueError("Invalid metadata")
    return data
def inventory(fetch=get_json):
    commit=fetch("/git/commits/"+REVISION)
    if commit.get("sha")!=REVISION:raise ValueError("Unexpected upstream revision")
    tree_sha=commit.get("tree",{}).get("sha","")
    if not SHA.fullmatch(tree_sha):raise ValueError("Missing tree SHA")
    tree=fetch("/git/trees/"+tree_sha+"?recursive=1")
    if tree.get("sha")!=tree_sha or tree.get("truncated") is not False or not isinstance(tree.get("tree"),list):raise ValueError("Tree is incomplete")
    paths=[];seen=set()
    for row in tree["tree"]:
        if row.get("type")!="blob":continue
        path=row.get("path","")
        if not isinstance(path,str) or len(path)>500 or any(ord(c)<32 for c in path) or path in seen or not SHA.fullmatch(row.get("sha","")):raise ValueError("Invalid file metadata")
        seen.add(path)
        low=path.lower()
        if low.startswith(("plugins/","app/modules/")) or any(x in low for x in ("sherlock","maigret","whatsmyname","sites.json","sites.yaml","sites.yml","catalog")):
            paths.append({"path":path,"sha":row["sha"],"bytes":row.get("size",0)})
    plugins=[r for r in paths if r["path"].lower().startswith("plugins/") and r["path"].lower().endswith((".yaml",".yml",".json"))]
    return {"format":"betriax-upstream-tree-v1","repo":REPO,"revision":REVISION,"tree_sha":tree_sha,"tree_complete":True,"blob_count":len(seen),
            "plugin_spec_files":plugins,"relevant_files":sorted(paths,key=lambda r:r["path"]),
            "scope":"Metadata inventory only; does not execute plugins, inspect personal accounts or validate platform connectivity."}
def publish(file,request=api_request):
    if os.environ.get("GITHUB_REPOSITORY")!="CarlosVargasM/Betriax-Intelligence":raise ValueError("Wrong destination")
    raw=file.read_bytes()
    if len(raw)>1_000_000 or json.loads(raw).get("format")!="betriax-upstream-tree-v1":raise ValueError("Invalid inventory")
    token=os.environ["GITHUB_TOKEN"];url="https://api.github.com/repos/CarlosVargasM/Betriax-Intelligence/contents/"+TARGET
    code,old=request("GET",url+"?ref=main",token)
    if code not in (200,404):raise RuntimeError("Could not inspect destination")
    body={"message":"Store pinned upstream static tree inventory","branch":"main","content":base64.b64encode(raw).decode("ascii")}
    if code==200:body["sha"]=old["sha"]
    code,_=request("PUT",url,token,body)
    if code not in (200,201):raise RuntimeError("Could not save inventory")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--publish",action="store_true");p.add_argument("--output",default="upstream-tree.json");a=p.parse_args();path=Path(a.output)
    if a.publish:publish(path)
    else:
        data=inventory();path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        print("Complete metadata tree:",data["blob_count"],"blobs;",len(data["plugin_spec_files"]),"plugin specs;",len(data["relevant_files"]),"relevant files")
