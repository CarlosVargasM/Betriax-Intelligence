import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
// Interface contract: the page talks only to the same-origin engine (/api/investigate),
// GLEIF and, for saved reports, Google Drive. It never asks the user for a GitHub token.
const page=fs.readFileSync('index.html','utf8');
const source=[...page.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(m=>m[1]).join('\n');
const pageIds=[...page.replace(/<script>[\s\S]*?<\/script>/g,'').matchAll(/\bid="([^"]+)"/g)].map(m=>m[1]);
const ID='11111111-1111-4111-8111-111111111111';
const escapeHtml=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
class Element{
  constructor(tag='div'){this.nodeType=1;this.tag=tag;this.tagName=tag.toUpperCase();this.children=[];this.attributes={};this.style={};this.ownText='';this.className='';this.value='';this.checked=false;this.hidden=false;this.disabled=false}
  get textContent(){return this.ownText+this.children.map(n=>n.textContent).join('')}
  set textContent(v){this.ownText=String(v);this.children=[]}
  get classList(){const n=this,all=()=>n.className.split(/\s+/).filter(Boolean),set=v=>{n.className=[...new Set(v)].join(' ')};return{contains:c=>all().includes(c),add:(...c)=>set([...all(),...c]),remove:(...c)=>set(all().filter(x=>!c.includes(x))),toggle(c,on=!all().includes(c)){on?this.add(c):this.remove(c);return on}}}
  get value(){return this.ownValue||(this.tag==='select'&&this.children[0]?this.children[0].value:'')}
  set value(v){this.ownValue=String(v)}
  setAttribute(k,v){this.attributes[k]=String(v)}
  getAttribute(k){return this.attributes[k]??null}
  addEventListener(){} setPointerCapture(){} getBoundingClientRect(){return{width:800,height:480}}
  append(...nodes){for(const raw of nodes){const n=raw instanceof Element?raw:Object.assign(new Element('#text'),{ownText:String(raw)});n.remove();n.parent=this;this.children.push(n)}}
  insertBefore(n,ref){n.remove();n.parent=this;this.children.splice(this.children.indexOf(ref),0,n)}
  replaceChildren(...nodes){this.ownText='';this.children=[];this.append(...nodes)}
  remove(){if(this.parent)this.parent.children=this.parent.children.filter(n=>n!==this);this.parent=null}
  matches(q){return q[0]==='.'?this.classList.contains(q.slice(1)):this.tag===q}
  querySelectorAll(q){return this.children.flatMap(n=>[...(n.matches(q)?[n]:[]),...n.querySelectorAll(q)])}
  querySelector(q){return this.querySelectorAll(q)[0]??null}
  cloneNode(deep){const c=new Element(this.tag);for(const k of ['ownText','className','href','target','rel','open','colSpan','hidden'])c[k]=this[k];c.attributes={...this.attributes};if(deep)c.append(...this.children.map(n=>n.cloneNode(true)));return c}
  get text(){return this.ownText+' '+this.children.map(n=>n.text).join(' ')}
  get outerHTML(){const attrs=['className','href','target','rel','colSpan'].filter(k=>this[k]).map(k=>' '+(k==='className'?'class':k.toLowerCase())+'="'+escapeHtml(this[k])+'"').join('')+Object.entries(this.attributes).map(([k,v])=>' '+k+'="'+escapeHtml(v)+'"').join('')+(this.open?' open':'')+(this.hidden?' hidden':'');return '<'+this.tag+attrs+'>'+escapeHtml(this.ownText)+this.children.map(n=>n.outerHTML).join('')+'</'+this.tag+'>'}
}
const evidence={country:'CL',category:'corporate',entity:'Empresa ficticia',source_url:'https://example.invalid/test',record_id:'SIM-1',payload:{lei:'SIMLEI',legal_name:'Empresa ficticia',nested:{active:true},status:'ACTIVE'},retrieved_at:'2026-12-21T00:00:00Z'};
const result={country:'CL',subject_type:'company',entity:'Empresa ficticia',interpretation:'Resultado ficticio',coverage:[{category:'corporate',source:'Simulada',status:'queried',unique_records:1},{category:'beneficial_ownership',source:'Registros simulados',status:'queried',unique_records:0,detail:{resolution:'ambiguous_registry_candidates',parent_checks:{direct:'source_unavailable'}}},{category:'judicial',status:'not_connected'},{category:'procurement',source:'Sin acceso',status:'error',error_type:'Timeout'}],evidence:[evidence]};
const synthetic={format:'betriax-actions-report-v1',mode:'synthetic',synthetic:true,report_id:ID,run_id:'123',validation:{matched:300,subjects:300,mismatches:0},result};
const filtered={format:'betriax-actions-report-v1',mode:'filtered',synthetic:false,report_id:ID,result:{results:[result,{...result,country:'PE',subject_type:'person',entity:'Persona ficticia'}]}};
const reply=(status,data)=>({ok:status>=200&&status<300,status,json:async()=>data});
function session({engine=()=>reply(200,filtered),query=''}={}){
  const ids=Object.fromEntries(pageIds.map(k=>[k,new Element()]));
  Object.assign(ids.country,{value:'ALL'});Object.assign(ids.mode,{value:'public_company'});ids.subjectType.value='ALL';ids.sourceFilter.value='ALL';ids.news.checked=true;
  ids.appStyle.textContent='body{font-family:sans-serif}';ids.reportStyle.textContent='.report-paper{color:#333}';
  const calls=[],downloads=[],printed=[],objects=new Map(),body=new Element('body');let seq=0;
  class LocalURL extends URL{}
  LocalURL.createObjectURL=blob=>{const key='blob:test/'+(++seq);objects.set(key,blob);return key};LocalURL.revokeObjectURL=key=>objects.delete(key);
  const createElement=t=>{const n=new Element(t);n.click=()=>downloads.push({name:n.download,blob:objects.get(n.href)});return n};
  const fetch=async(url,opts={})=>{calls.push({url:String(url),opts});
    if(String(url).endsWith('/api/investigate'))return engine(opts);
    if(String(url).startsWith('https://api.gleif.org/')){const second=String(url).includes('page%5Bnumber%5D=2');return reply(200,{data:[{id:second?'LEI2':'LEI1',attributes:{entity:{status:'ACTIVE',legalName:{name:'Empresa ficticia'}}}}],links:second?{}:{next:'https://api.gleif.org/api/v1/lei-records?page%5Bnumber%5D=2'}})}
    throw Error('Unexpected request '+url)};
  const context={document:{getElementById:id=>ids[id],createElement,createElementNS:(ns,t)=>new Element(t),createTextNode:t=>Object.assign(new Element('#text'),{ownText:String(t)}),body},history:{replaceState(){}},fetch,URL:LocalURL,Blob,URLSearchParams,location:{search:query,href:'https://betriax.test/'+query},AbortController,setTimeout:fn=>{fn()},TextDecoder,TextEncoder,DataView,Uint8Array};
  context.window={print:()=>printed.push(ids.out.querySelectorAll('details').every(d=>d.open))};
  vm.runInNewContext(source,context);
  return {ids,calls,downloads,printed,objects,context};
}
const event={preventDefault(){}};
const settle=()=>new Promise(r=>setImmediate(r));
let scenarios=0;
{ // no user credentials or GitHub Actions as an engine
  assert.doesNotMatch(page,/github_pat|api\.github\.com|workflow_dispatch|id="token"/);scenarios++;
}
{ // the web engine runs with publish_report=False, so the page must not claim that it saves reports
  assert.match(fs.readFileSync('betriax_cloud.py','utf8'),/publish_report=False/);
  assert.doesNotMatch(page,/informes nuevos se guardan/i);assert.match(page,/no se guardan: descargue el informe/);scenarios++;
}
{ // integral investigation through the same-origin engine
  const {ids,calls}=session();ids.entity.value='  Empresa ficticia ';ids.procurementYear.value='2003';
  await ids.search.onsubmit(event);
  assert.equal(calls.length,1);assert.equal(calls[0].url,'/api/investigate');assert.equal(calls[0].opts.method,'POST');assert.equal(calls[0].opts.headers.Authorization,undefined);
  assert.deepEqual(JSON.parse(calls[0].opts.body),{entity:'Empresa ficticia',country:'ALL',subject_type:'ALL',source_filter:'ALL',include_news:true,corporate_domain:'',procurement_year:'2003'});
  assert.match(ids.out.text,/2 combinaciones de país/);assert.match(ids.out.text,/Persona ficticia/);assert.match(ids.connection.textContent,/finalizada/);
  assert.equal(ids.submit.disabled,false);assert.equal(ids.stop.hidden,true);scenarios++;
}
{ // empty query is not sent; engine failures and cancellation are reported and release the form
  const a=session();await a.ids.search.onsubmit(event);assert.equal(a.calls.length,0);assert.match(a.ids.out.text,/Consulta inválida/);
  const b=session({engine:()=>reply(500,{})});b.ids.entity.value='X';await b.ids.search.onsubmit(event);assert.match(b.ids.out.text,/Motor HTTP 500/);assert.equal(b.ids.submit.disabled,false);
  const c=session({engine:o=>new Promise((_,no)=>o.signal.addEventListener('abort',()=>no(Object.assign(Error('x'),{name:'AbortError'}))))});c.ids.entity.value='X';const run=c.ids.search.onsubmit(event);c.ids.stop.onclick();await run;assert.match(c.ids.out.text,/Espera detenida/);
  const d=session({engine:()=>reply(200,{bad:true})});d.ids.entity.value='X';await d.ids.search.onsubmit(event);assert.match(d.ids.out.text,/Formato de informe Betriax inválido/);scenarios+=4;
}
{ // saved reports: canonical reference, opened from Drive only after the user's own authorization
  const a=session({query:'?report='+ID});await settle();assert.match(a.ids.out.text,/Betriax-Data/);assert.equal(a.calls.length,0);
  const b=session({query:'?report=invalid'});await settle();assert.match(b.ids.out.text,/Referencia inválida/);assert.equal(b.calls.length,0);scenarios+=2;
}
{ // static hosting without an engine: only GLEIF is read, every page, and the rest is declared as not consulted
  const {ids,calls}=session({engine:()=>reply(405,{})});ids.entity.value='Empresa ficticia S.A.';ids.country.value='CL';await ids.search.onsubmit(event);
  assert.equal(calls.length,3);assert.match(calls[1].url,/legalName%5D=empresa\+ficticia&/);
  for(const text of [/2 combinaciones de país/,/Consultada · con coincidencias/,/Fuente no consultada/,/Consulta limitada desde el navegador/,/LEI2/])assert.match(ids.out.text,text);
  assert.match(ids.connection.textContent,/solo se consultó GLEIF/);assert.equal(ids.submit.disabled,false);scenarios++;
}
{ // an engine in another address is used as configured, and its failure is never hidden by the limited query
  const {ids,calls}=session({engine:()=>reply(405,{})});ids.engineUrl.value='https://motor.example.run.app/';ids.entity.value='X';await ids.search.onsubmit(event);
  assert.deepEqual(calls.map(c=>c.url),['https://motor.example.run.app/api/investigate']);assert.match(ids.out.text,/Motor HTTP 405/);scenarios++;
}
{ // no matches, connection error, usage limit and source not consulted read differently
  const {ids,context}=session();const cover=(outcome,status)=>({category:'sanctions',source:outcome,status,outcome,unique_records:0});
  context.loadActionsReport({...synthetic,result:{...result,coverage:[cover('no_matches','queried'),{...cover('source_error','error'),http_status:503},cover('rate_limited','error'),cover('partial','error'),cover('not_connected','not_connected')]}});
  for(const text of [/Consultada · sin coincidencias/,/Error de conexión con la fuente \(HTTP 503\)/,/Límite de uso de la fuente/,/Lectura incompleta/,/Fuente no consultada/,/no es indicio de conducta ilícita/])assert.match(ids.out.text,text);scenarios++;
}
{ // a downloaded report opens again, and one country and subject uses the module workspace
  const {ids}=session();const one={...filtered,result:{results:[result]}};
  await ids.reportFile.onchange({target:{files:[{text:async()=>JSON.stringify(one)}],value:'x'}});
  assert.match(ids.connection.textContent,/archivo local/);assert.ok(ids.out.querySelector('.module-nav'));assert.match(ids.out.text,/Grafo de evidencias/);
  await ids.reportFile.onchange({target:{files:[{text:async()=>'no'}],value:'x'}});assert.match(ids.out.text,/no es un informe JSON/);scenarios++;
}
{ // report content, graph, timeline and checklist
  const {ids,calls,context}=session();
  context.loadActionsReport({...synthetic,result:{...result,review_checklist:{items:[{review:'Sanciones internacionales',coverage:'incomplete',sources:2,evidence_references:['abc']}]}}});
  for(const text of [/INFORME SIMULADO/,/300\/300/,/Código LEI/,/Consultada · sin coincidencias/,/Candidatos registrales ambiguos/,/Fuente no consultada/,/Grafo de evidencias/,/Cronología de evidencias/,/Recuperación de evidencia/,/Revisión de cumplimiento por categoría/,/Verificar candidatos/])assert.match(ids.out.text,text);
  assert.doesNotMatch(ids.out.text,/\{"lei"/);assert.equal(calls.length,0);scenarios++;
}
{ // graph, timeline and network keep every record: no 24/60/100 ceilings
  const {ids,context}=session();
  const many=Array.from({length:150},(_,i)=>({...evidence,category:'procurement',record_id:'P-'+i,payload:{record_type:'award',supplier_name:'Proveedor '+i,buyer:'Comprador '+i,date:'2026-01-01'}}));
  context.loadActionsReport({...synthetic,result:{...result,evidence:many}});
  assert.equal(ids.out.querySelectorAll('.graph-record').length,150);
  assert.match(ids.out.text,/150 de 150 relaciones · 300 nodos/);
  assert.equal(ids.out.querySelector('.graph-timeline').children.length,301);
  assert.doesNotMatch(ids.out.text,/Vista limitada|Red inicial de/);scenarios++;
}
{ // safe local exports
  const {ids,calls,downloads,printed,objects,context}=session();
  context.loadActionsReport({...synthetic,result:{...result,entity:'<img src=x onerror=alert(1)>',evidence:[{...evidence,payload:{title:'</style><script>alert(1)</script>'}}]}});
  const buttons=Object.fromEntries(ids.out.children[0].querySelectorAll('button').map(b=>[b.textContent,b])),paper=ids.out.children[1];
  assert.deepEqual(Object.keys(buttons),['Imprimir / guardar PDF','Descargar HTML','Descargar CSV','Descargar JSON','Descargar Excel']);
  const details=paper.querySelectorAll('details');assert.ok(details.length&&details.every(d=>!d.open));
  buttons['Imprimir / guardar PDF'].onclick();assert.deepEqual(printed,[true]);assert.ok(details.every(d=>!d.open));
  buttons['Descargar HTML'].onclick();assert.equal(downloads[0].name,'Betriax-simulado-'+ID+'.html');
  const html=await downloads[0].blob.text();assert.match(html,/Content-Security-Policy/);assert.match(html,/&lt;img src=x onerror=alert\(1\)&gt;/);assert.match(html,/&lt;script&gt;alert\(1\)&lt;\/script&gt;/);assert.doesNotMatch(html,/<script>|<img |Descargar HTML/);assert.match(html,/https:\/\/example.invalid\/test/);
  buttons['Descargar CSV'].onclick();assert.equal(downloads[1].name,'Betriax-simulado-'+ID+'.csv');assert.match(await downloads[1].blob.text(),/tipo_fila.*consulta.*pais[\s\S]*"cobertura"/);
  buttons['Descargar JSON'].onclick();assert.equal(JSON.parse(await downloads[2].blob.text()).result.evidence[0].record_id,'SIM-1');
  assert.equal(calls.length,0);assert.equal(objects.size,0);scenarios++;
}
{ // spreadsheet formulas are neutralized and Excel keeps unassigned evidence
  const {ids,downloads,context}=session();
  context.loadActionsReport({...synthetic,result:{...result,entity:'=1+1',evidence:[{...evidence,entity:'  @SUM(1;2) <test> & ñ 🚀'}],unassigned_evidence:[{...evidence,record_id:'UNASSIGNED'}]}});
  const buttons=ids.out.children[0].querySelectorAll('button');
  buttons.find(b=>b.textContent==='Descargar CSV').onclick();const csv=await downloads[0].blob.text();assert.match(csv,/"'=1\+1"/);assert.match(csv,/"'  @SUM\(1;2\)/);
  buttons.find(b=>b.textContent==='Descargar Excel').onclick();assert.equal(downloads[1].name,'Betriax-simulado-'+ID+'.xlsx');
  const buffer=Buffer.from(await downloads[1].blob.arrayBuffer());assert.equal(buffer.readUInt32LE(0),0x04034b50);
  for(const text of ['t="inlineStr"','&lt;test&gt; &amp; ñ 🚀','UNASSIGNED'])assert.ok(buffer.includes(Buffer.from(text)),text);
  assert.ok(!buffer.includes(Buffer.from('<f>')));
  if(process.env.BETRIAX_XLSX_TEST_OUTPUT)fs.writeFileSync(process.env.BETRIAX_XLSX_TEST_OUTPUT,buffer);scenarios++;
}
console.log('UI: '+scenarios+' escenarios aprobados.');
