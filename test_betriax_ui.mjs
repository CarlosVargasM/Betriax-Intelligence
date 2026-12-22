import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
const source=fs.readFileSync('index.html','utf8').match(/<script>([\s\S]*?)<\/script>/)[1];
const ID='11111111-1111-4111-8111-111111111111';
const API='https://api.github.com/repos/CarlosVargasM/Betriax-Intelligence';
const TOKEN='github_pat_FAKE_TEST_ONLY';
const escapeHtml=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('\"','&quot;');
class Element {
  constructor(tag='div'){this.nodeType=1;this.tag=tag;this.children=[];this.textContent='';this.value='';this.checked=false;this.hidden=false;this.disabled=false}
  append(...nodes){for(const n of nodes){n.parent=this;this.children.push(n)}}
  replaceChildren(){this.children=[]}
  remove(){this.parent.children=this.parent.children.filter(n=>n!==this)}
  get text(){return this.textContent+' '+this.children.map(n=>n.text).join(' ')}
  querySelectorAll(tag){return this.children.flatMap(n=>[...(n.tag===tag?[n]:[]),...n.querySelectorAll(tag)])}
  cloneNode(deep){const c=new Element(this.tag);for(const key of ['textContent','className','href','target','rel','open','colSpan'])c[key]=this[key];if(deep)c.append(...this.children.map(n=>n.cloneNode(true)));return c}
  get outerHTML(){const attrs=['className','href','target','rel','colSpan'].filter(k=>this[k]).map(k=>' '+(k==='className'?'class':k.toLowerCase())+'="'+escapeHtml(this[k])+'"').join('')+(this.open?' open':'');return '<'+this.tag+attrs+'>'+escapeHtml(this.textContent)+this.children.map(n=>n.outerHTML).join('')+'</'+this.tag+'>'}

}
const evidence={country:'CL',category:'corporate',entity:'Empresa ficticia',source_url:'https://example.invalid/test',record_id:'SIM-1',payload:{lei:'SIMLEI',legal_name:'Empresa ficticia',nested:{active:true},status:'ACTIVE'},retrieved_at:'2026-12-21T00:00:00Z'};
const result={country:'CL',subject_type:'company',entity:'Empresa ficticia',interpretation:'Resultado ficticio',coverage:[{category:'corporate',source:'Simulada',status:'queried',unique_records:1},{category:'beneficial_ownership',source:'Registros simulados',status:'queried',unique_records:0,detail:{resolution:'ambiguous_registry_candidates',parent_checks:{direct:'source_unavailable'}}},{category:'judicial',status:'not_connected'},{category:'procurement',source:'Sin acceso',status:'error',error_type:'Timeout'}],evidence:[evidence]};
const syntheticReport={format:'betriax-actions-report-v1',mode:'synthetic',synthetic:true,report_id:ID,run_id:'123',validation:{matched:300,subjects:300,mismatches:0},result};
const makeRes=(status,data)=>({ok:status>=200&&status<300,status,json:async()=>data});
function session({dispatchStatus=204,failRun=false,readyFirst=false,wrongId=false,reportMode='synthetic',startupQuery=''}={}){
 const ids=Object.fromEntries(['out','connection','search','mode','country','syntheticId','syntheticLabel','entity','entityLabel','domain','domainLabel','procurementYear','procurementYearLabel','news','newsLabel','consent','consentLabel','token','submit','stop','reportFile','reportLookup','reportId','lookupSubmit','gleifSearch','gleifCountry','gleifEntity','gleifSubmit','gleifOut','appStyle','reportStyle'].map(k=>[k,new Element()])); ids.country.value='CL';ids.mode.value='synthetic';ids.news.checked=true;ids.gleifCountry.value='CL';
 const downloads=[],printed=[],body=new Element('body'),objects=new Map();let seq=0;
 ids.appStyle.textContent='body{font-family:sans-serif}';ids.reportStyle.textContent='.report-paper{color:#333}';
 class LocalURL extends URL {}
 LocalURL.createObjectURL=blob=>{const key='blob:test/'+(++seq);objects.set(key,blob);return key};
 LocalURL.revokeObjectURL=key=>objects.delete(key);
 const createElement=t=>{const n=new Element(t);n.click=()=>downloads.push({name:n.download,blob:objects.get(n.href)});return n};
 const calls=[];let reads=0,report={...syntheticReport,mode:reportMode,synthetic:reportMode==='synthetic',report_id:wrongId?'22222222-2222-4222-8222-222222222222':ID};
 const fetch=async(url,opts={})=>{
  calls.push({url:String(url),opts});
  if(url===API+'/actions/workflows/betriax-github-investigation.yml/dispatches')return makeRes(dispatchStatus,{});
  if(url===API+'/contents/reports/'+ID+'.json?ref=betriax-reports'){
    reads++;return (readyFirst||reads>1)&&!failRun?makeRes(200,report):makeRes(404,{});
  }
  if(url===API+'/actions/workflows/betriax-github-investigation.yml/runs?event=workflow_dispatch&branch=main&per_page=30')return makeRes(200,{workflow_runs:[{display_title:'Betriax '+ID,status:failRun?'completed':'in_progress',conclusion:failRun?'failure':null,id:123}]});
  if(String(url).startsWith('https://api.gleif.org/'))return makeRes(200,{data:[{id:'LEIX',attributes:{entity:{status:'ACTIVE',legalName:{name:'Empresa ficticia'}}}}]});
  throw Error('Unexpected request '+url);
 };
 vm.runInNewContext(source,{document:{getElementById:id=>ids[id],createElement,body},window:{print:()=>printed.push(ids.out.querySelectorAll('details').every(d=>d.open))},fetch,URL:LocalURL,Blob,URLSearchParams,location:{search:startupQuery},AbortSignal,JSON,Set,Map,crypto:{randomUUID:()=>ID},setTimeout:fn=>fn(),TextDecoder,TextEncoder,DataView,Uint8Array,atob});
 return {ids,calls,downloads,printed,objects};
}
const preventDefault=()=>{};
{
 const {ids,calls}=session();
 assert.equal(ids.syntheticId.children.length,100);
 assert.equal(ids.syntheticId.value,'SIM-CL-E001');
 ids.country.value='PE';ids.country.onchange();
 assert.equal(ids.syntheticId.children.length,100);assert.equal(ids.syntheticId.value,'SIM-PE-E001');
 ids.country.value='CL';ids.country.onchange();ids.token.value=TOKEN;
 await ids.search.onsubmit({preventDefault});
 assert.equal(ids.token.value,'');assert.equal(ids.reportId.value,ID);
 assert.match(ids.out.text,/INFORME SIMULADO/);assert.match(ids.out.text,/300\/300/);
 assert.match(ids.out.text,/Código LEI/);assert.match(ids.out.text,/Consultada · sin registros/);assert.match(ids.out.text,/Candidatos registrales ambiguos/);assert.match(ids.out.text,/Fuente no conectada/);
 assert.doesNotMatch(ids.out.text,/\{"lei"/);
 assert.equal(calls.length,4);assert.ok(calls.every(x=>x.url.startsWith(API)));
 const body=JSON.parse(calls[0].opts.body);
 assert.deepEqual(body,{ref:'main',inputs:{mode:'synthetic',synthetic_id:'SIM-CL-E001',country:'CL',entity:'',confirm_public:'false',include_news:'false',report_id:ID,publish_report:'true'}});
 assert.ok(calls.every(x=>x.opts.headers.Authorization==='Bearer '+TOKEN&&x.opts.redirect==='error'));
 assert.ok(calls.every(x=>!x.url.includes(TOKEN)&&!(x.opts.body||'').includes(TOKEN)));
 assert.ok(!ids.out.text.includes(TOKEN));
}
{
 const {ids,calls}=session({readyFirst:true,reportMode:'public_company'});
 ids.mode.value='public_company';ids.mode.onchange();ids.entity.value='Empresa real pública';ids.token.value=TOKEN;ids.news.checked=true;
 assert.equal(ids.entityLabel.hidden,false);assert.equal(ids.consent.checked,false);assert.equal(ids.procurementYearLabel.hidden,true);ids.country.value='PE';ids.country.onchange();assert.equal(ids.procurementYearLabel.hidden,false);ids.procurementYear.value='2003';
 await ids.search.onsubmit({preventDefault});assert.match(ids.out.text,/Confirmación necesaria/);assert.equal(calls.length,0);
 ids.consent.checked=true;ids.domain.value='example.org';ids.token.value=TOKEN;await ids.search.onsubmit({preventDefault});
 const inputs=JSON.parse(calls[0].opts.body).inputs;
 assert.equal(inputs.confirm_public,'true');assert.equal(inputs.publish_report,'true');assert.equal(inputs.include_news,'true');assert.equal(inputs.entity,'Empresa real pública');assert.equal(inputs.corporate_domain,'example.org');assert.equal(inputs.procurement_year,'2003');assert.match(ids.out.text,/INFORME DE EMPRESA/);
}
{
 const {ids,calls}=session({dispatchStatus:403});
 ids.token.value=TOKEN;await ids.search.onsubmit({preventDefault});assert.match(ids.out.text,/GitHub rechazó la autorización/);assert.equal(calls.length,1);assert.equal(ids.submit.disabled,false);
}
{
 const {ids,calls}=session({failRun:true});ids.token.value=TOKEN;await ids.search.onsubmit({preventDefault});assert.match(ids.out.text,/terminó con estado: failure/);assert.equal(calls.length,3);
}
{
 const {ids,calls}=session({readyFirst:true,wrongId:true});ids.token.value=TOKEN;await ids.search.onsubmit({preventDefault});assert.match(ids.out.text,/identificador del informe no coincide/);
}
{
 const {ids,calls}=session({readyFirst:true});
 ids.reportId.value=ID;await ids.reportLookup.onsubmit({preventDefault});assert.match(ids.out.text,/INFORME SIMULADO/);
 assert.equal(calls.length,1);assert.equal(calls[0].opts.headers.Authorization,undefined);
}
{
 const {ids,calls}=session();ids.reportFile.files=[{size:200,text:async()=>JSON.stringify(syntheticReport)}];
 await ids.reportFile.onchange();assert.match(ids.out.text,/INFORME SIMULADO/);assert.match(ids.out.text,/300\/300/);assert.equal(calls.length,0);
 ids.reportFile.files=[{size:20,text:async()=>JSON.stringify({bad:true})}];await ids.reportFile.onchange();assert.match(ids.out.text,/Formato de informe Betriax inválido/);
}
{
 const {ids,calls}=session();ids.gleifEntity.value='Empresa ficticia';ids.token.value=TOKEN;
 await ids.gleifSearch.onsubmit({preventDefault});assert.match(ids.gleifOut.text,/No consultadas en el modo GLEIF directo/);assert.match(ids.gleifOut.text,/Código LEI/);
 assert.equal(calls.length,1);assert.ok(calls[0].url.startsWith('https://api.gleif.org/'));assert.ok(!JSON.stringify(calls).includes(TOKEN));
}
{
 const {ids,calls}=session({readyFirst:true,startupQuery:'?report='+ID});await new Promise(r=>setImmediate(r));
 assert.match(ids.out.text,/INFORME SIMULADO/);assert.equal(calls.length,1);assert.equal(calls[0].opts.headers.Authorization,undefined);
}
{
 const {ids,calls}=session({readyFirst:true,startupQuery:'?report=invalid'});await new Promise(r=>setImmediate(r));
 assert.match(ids.out.text,/Referencia inválida/);assert.equal(calls.length,0);
}
{
 const {ids,calls,downloads,printed,objects}=session();
 const malicious={...syntheticReport,result:{...result,entity:'<img src=x onerror=alert(1)>',evidence:[{...evidence,payload:{title:'</style><script>alert(1)</script>'}}]}};
 ids.reportFile.files=[{size:200,text:async()=>JSON.stringify(malicious)}];await ids.reportFile.onchange();
 const toolbar=ids.out.children[0],paper=ids.out.children[1],buttons=toolbar.querySelectorAll('button');
 assert.equal(buttons.length,5);assert.match(paper.text,/BETRIAX · INFORME CONSOLIDADO/);
 assert.match(paper.text,new RegExp(ID));assert.match(paper.text,/Interpretación del motor/);
 const details=paper.querySelectorAll('details');assert.ok(details.length);assert.ok(details.every(d=>!d.open));
 buttons[0].onclick();assert.deepEqual(printed,[true]);assert.ok(details.every(d=>!d.open));
 buttons[1].onclick();assert.equal(downloads[0].name,'Betriax-simulado-'+ID+'.html');
 const html=await downloads[0].blob.text();assert.match(html,/Content-Security-Policy/);assert.match(html,/&lt;img src=x onerror=alert\(1\)&gt;/);
 assert.match(html,/&lt;script&gt;alert\(1\)&lt;\/script&gt;/);assert.doesNotMatch(html,/<script>|<img |github_pat_FAKE_TEST_ONLY|Descargar HTML/);
 assert.match(html,/<details open>/);assert.match(html,/https:\/\/example.invalid\/test/);
 buttons[2].onclick();assert.equal(downloads[1].name,'Betriax-simulado-'+ID+'.json');
 assert.deepEqual(JSON.parse(await downloads[1].blob.text()),malicious);buttons[3].onclick();assert.equal(downloads[2].name,'Betriax-simulado-'+ID+'.csv');assert.match(await downloads[2].blob.text(),/tipo_fila.*consulta.*pais/);assert.match(await downloads[2].blob.text(),/"cobertura"/);assert.equal(calls.length,0);assert.equal(objects.size,0);
}
{
 const {ids,downloads}=session();
 const risky={...syntheticReport,result:{...result,entity:'=1+1',evidence:[{...evidence,entity:'  @SUM(1;2)'}]}};
 ids.reportFile.files=[{size:200,text:async()=>JSON.stringify(risky)}];await ids.reportFile.onchange();
 ids.out.children[0].querySelectorAll('button')[3].onclick();
 const csv=await downloads[0].blob.text();assert.match(csv,/"'=1\+1"/);assert.match(csv,/"'  @SUM\(1;2\)"/);
}
console.log('UI: 12 escenarios aprobados (dispatch y polling, empresa con consentimiento, 403, run fallido, identidad de informe, recuperación sin token, importación, GLEIF independiente, exportaciones HTML/JSON seguras y locales, impresión de detalles)');

{
 const {ids,calls}=session();ids.reportFile.files=[{size:1000,text:async()=>JSON.stringify(syntheticReport)}];await ids.reportFile.onchange();
 assert.match(ids.out.text,/Grafo de evidencias/);assert.match(ids.out.text,/Cronología de evidencias/);assert.match(ids.out.text,/Recuperación de evidencia/);assert.match(ids.out.text,/SIM-1/);assert.equal(calls.length,0);
}
{
 const {ids,calls}=session();const review={...syntheticReport,result:{...result,review_checklist:{items:[{review:'Sanciones internacionales',coverage:'incomplete',sources:2,evidence_references:['abc'],errors:1}]}}};
 ids.reportFile.files=[{size:1000,text:async()=>JSON.stringify(review)}];await ids.reportFile.onchange();
 assert.match(ids.out.text,/Revisión de cumplimiento por categoría/);assert.match(ids.out.text,/Incompleta/);assert.match(ids.out.text,/Verificar candidatos/);assert.equal(calls.length,0);
}
console.log("Grafo, cronología y revisión: 9 verificaciones correctas.");

{
 const {ids,calls,downloads}=session();
 const custom={...syntheticReport,result:{...result,entity:'=1+1',evidence:[{...evidence,entity:'<test> & ñ 🚀'}],unassigned_evidence:[{...evidence,record_id:'UNASSIGNED'}]}};
 ids.reportFile.files=[{size:1000,text:async()=>JSON.stringify(custom)}];await ids.reportFile.onchange();
 ids.out.children[0].querySelectorAll('button')[4].onclick();
 assert.equal(downloads[0].name,'Betriax-simulado-'+ID+'.xlsx');
 const buffer=Buffer.from(await downloads[0].blob.arrayBuffer());
 assert.equal(buffer.readUInt32LE(0),0x04034b50);
 assert.ok(buffer.includes(Buffer.from('t="inlineStr"')));
 assert.ok(buffer.includes(Buffer.from('&lt;test&gt; &amp; ñ 🚀')));
 assert.ok(buffer.includes(Buffer.from('UNASSIGNED')));
 assert.ok(!buffer.includes(Buffer.from('<f>')));
 assert.equal(calls.length,0);
 if(process.env.BETRIAX_XLSX_TEST_OUTPUT)fs.writeFileSync(process.env.BETRIAX_XLSX_TEST_OUTPUT,buffer);
}
console.log("Exportación XLSX local aprobada.");
