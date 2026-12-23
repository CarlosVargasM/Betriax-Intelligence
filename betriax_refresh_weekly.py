import os,json
from datetime import datetime,timezone,timedelta
from pathlib import Path
from betriax_refresh import refresh

SII="https://www.sii.cl/"
SUNAT="https://www.sunat.gob.pe/"
SOURCES={**{"sii_companies_"+str(i):SII+"estadisticas/nominas/PUB_EMPRESAS_PJ_"+p+".zip" for i,p in enumerate(["2005_A_2009","2010_A_2014","2015_A_2019","2020_A_2024","2025"])},**{"sii_"+k:SII+"estadisticas/nominas/"+v+".zip" for k,v in {"names":"PUB_NOMBRES_PJ","activities":"PUB_NOM_ACTECOS","addresses":"PUB_NOM_DIRECCIONES"}.items()},"sii_ownership":SII+"sobre_el_sii/composicion_sociedades.zip","sii_statistics":SII+"sobre_el_sii/empresas/EMPRESAS.zip","sii_large":SII+"normativa_legislacion/resoluciones/2025/reso208_anexo1.pdf","sunat_registry":SUNAT+"descargaPRR/padron_reducido_ruc.zip","sunat_annex":SUNAT+"descargaPRR/padron_reducido_local_anexo.zip",**{"sunat_c"+str(i):SUNAT+"estadisticasestudios/nota_tributaria/cdro_C"+str(i)+".xlsx" for i in range(1,11) if i!=9}}
def main():
    root=Path(os.environ["BETRIAX_DATA_ROOT"])
    if not root.is_absolute() or not root.is_dir():raise ValueError("Existing persistent storage directory required")
    now=datetime.now(timezone.utc)
    failed=False
    for key,url in SOURCES.items():
        result=refresh(root,key,url)
        checked=result.get("checked")
        stale=not checked or now-datetime.fromisoformat(checked)>timedelta(days=30)
        print(json.dumps({"source":key,"status":result["status"],"checked":checked,"stale":stale}))
        failed|=result["status"]=="error" or stale
    return int(failed)
if __name__=="__main__":raise SystemExit(main())
