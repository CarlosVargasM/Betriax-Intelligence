import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const source=fs.readFileSync('index.html','utf8').match(/<script>([\s\S]*?)<\/script>/)[1];
class Element {
  constructor(tag='div'){this.tag=tag;this.children=[];this.textContent='';this.value='';this.checked=false;this.hidden=false;this.disabled=false}
  append(...nodes){for(const n of nodes){n.parent=this;this.children.push(n)}}
  replaceChildren(){this.children=[]}
  remove(){this.parent.children=this.parent.children.filter(n=>n!==this)}
  get text(){return this.textContent+' '+this.children.map(n=>n.text).join(' ')}
}
async function session(online){
  const ids=Object.fromEntries(['out','connection','search','country','kind','entity','identifier','identifierLabel','identifierTitle','news','newsLabel','submit','reportFile'].map(k=>[k,new Element()]));
  ids.country.value='CL';ids.kind.value='company';ids.news.checked=true;
  const calls=[];
  const evidence={category:'corporate',entity:'Ficticia',source_url:'https://example.invalid/test',record_id:'SIM-1',payload:{synthetic:true},retrieved_at:'2026-12-21T00:00:00Z'};
  const fetch=async(url,opts={})=>{
    calls.push({url:String(url),opts});
    if(url==='api/health')return {ok:online,json:async()=>online?{service:'betriax-integrated',status:'ready'}:{}};
    if(url==='api/investigate'){
      const d=JSON.parse(opts.body);
      return {ok:true,json:async()=>({evidence:d.subject_type==='company'?[evidence]:[],coverage:[{category:'corporate',source:'Simulada',status:'queried',unique_records:1}],interpretation:'Resultado ficticio',...(d.subject_type==='person'?{identity:{status:d.subject_id?'identifier_matched':'ambiguous',candidate_count:5,unassigned_count:0}}:{})})};
    }
    return {ok:true,json:async()=>({data:[]})};
  };
  vm.runInNewContext(source,{document:{getElementById:id=>ids[id],createElement:t=>new Element(t)},fetch,URL,URLSearchParams,AbortSignal,JSON,Set});
  await new Promise(r=>setImmediate(r));
  return {ids,calls};
}
const preventDefault=()=>{};
const {ids,calls}=await session(true);
assert.match(ids.connection.textContent,/Motor integrado conectado/);
ids.entity.value='Ficticia';
await ids.search.onsubmit({preventDefault});
assert.match(ids.out.text,/Cobertura de fuentes/);
assert.match(ids.out.text,/Ver fuente/);
assert.equal(JSON.parse(calls[1].opts.body).subject_type,'company');
ids.kind.value='person';ids.kind.onchange();
assert.equal(ids.news.checked,false);
ids.entity.value='Homónimo ficticio';
await ids.search.onsubmit({preventDefault});
assert.match(ids.out.text,/identificación ambigua/);
ids.identifier.value='SIM-CL-P046';
await ids.search.onsubmit({preventDefault});
assert.equal(JSON.parse(calls.at(-1).opts.body).subject_id,'SIM-CL-P046');
assert.match(ids.out.text,/identidad no verificada/);
const staticMode=await session(false);
assert.match(staticMode.ids.connection.textContent,/GitHub Pages/);
assert.equal(staticMode.ids.kind.disabled,true);
staticMode.ids.entity.value='Ficticia';
await staticMode.ids.search.onsubmit({preventDefault});
assert.match(staticMode.ids.out.text,/No conectadas en el modo público estático/);
assert.match(staticMode.calls[1].url,/api\.gleif\.org/);
console.log('UI: integrated company, person ambiguity, identifier selection and static fallback passed');

const report={format:'betriax-actions-report-v1',mode:'synthetic',synthetic:true,run_id:'123',validation:{matched:300,subjects:300,mismatches:0},result:{country:'CL',subject_type:'company',entity:'Ficticia',interpretation:'Simulado',coverage:[],evidence:[]}};
staticMode.ids.reportFile.files=[{size:200,text:async()=>JSON.stringify(report)}];
await staticMode.ids.reportFile.onchange();
assert.match(staticMode.ids.out.text,/INFORME SIMULADO/);
assert.match(staticMode.ids.out.text,/300\/300/);
staticMode.ids.reportFile.files=[{size:20,text:async()=>JSON.stringify({bad:true})}];
await staticMode.ids.reportFile.onchange();
assert.match(staticMode.ids.out.text,/Formato de informe Betriax inválido/);
console.log('UI: GitHub Actions report import and invalid report handling passed');
