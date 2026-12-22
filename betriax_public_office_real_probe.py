import json,tempfile
from pathlib import Path
from urllib.request import urlretrieve
from betriax_opensanctions_pep import OpenSanctionsPublicOfficeConnector
NAMES={"CL":["Gabriel Boric","Michelle Bachelet","Sebastián Piñera","Ricardo Lagos","Eduardo Frei Ruiz-Tagle","Patricio Aylwin","Augusto Pinochet","Salvador Allende","Eduardo Frei Montalva","Jorge Alessandri"],"PE":["Pedro Castillo","Francisco Sagasti","Manuel Merino","Martín Vizcarra","Pedro Pablo Kuczynski","Ollanta Humala","Alan García","Alejandro Toledo","Valentín Paniagua","Alberto Fujimori"],"CN":["Hu Jintao","Jiang Zemin","Yang Shangkun","Li Xiannian","Li Keqiang","Wen Jiabao","Zhu Rongji","Li Peng","Zhao Ziyang","Hua Guofeng"]}
def main():
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/"entities.jsonl"
        urlretrieve("https://data.opensanctions.org/datasets/latest/peps/entities.ftm.json",p)
        for country,names in NAMES.items():
            found=0
            for name in names:
                connector=OpenSanctionsPublicOfficeConnector(country,p)
                matched=bool(list(connector.search(name)))
                found+=matched
                print(json.dumps({"country":country,"name":name,"office_evidence_found":matched},ensure_ascii=False),flush=True)
            print(json.dumps({"country":country,"tested":len(names),"office_evidence_found":found}),flush=True)
if __name__=="__main__":main()
