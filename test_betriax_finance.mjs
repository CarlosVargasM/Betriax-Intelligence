import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import {webcrypto} from 'node:crypto';
const html=fs.readFileSync('finance.html','utf8');
const code=html.match(/<script id="analysis-core">([\s\S]*?)<\/script>/)[1];
const api=vm.runInNewContext(code+'\nBetriaxLocal',{TextEncoder,TextDecoder,Uint8Array,crypto:webcrypto});
const input='date,reference,from_org,to_org,amount,currency\n2026-01-01,A,ORG-A,ORG-B,10,CLP\n2026-01-01,A,ORG-A,ORG-B,10,CLP\n2026-01-02,B,ORG-B,ORG-C,20,CLP\n2026-01-03,C,ORG-C,ORG-A,30,CLP\n2026-01-04,D,ORG-B,ORG-A,5,USD';
const r=api.analyzeTransactions(input);
assert.equal(r.counts.records,5);assert.equal(r.counts.duplicate_groups,1);assert.equal(r.counts.three_node_cycles,1);assert.equal(r.counts.reciprocal_pairs,0);assert.equal(r.counts.currencies,2);
assert.throws(()=>api.analyzeTransactions(input.replace('2026-01-01','2026-02-30')));
{const named=api.analyzeTransactions(input.replaceAll('ORG-A','Empresa Ficticia S.A.'));assert.equal(named.counts.records,5);assert.ok(named.currencies[0].organizations.some(o=>o.organization==='Empresa Ficticia S.A.'))}
assert.throws(()=>api.analyzeTransactions(input.replace('ORG-A','ORG\u0007A')));
{const many='date,reference,from_org,to_org,amount,currency\n'+Array.from({length:10001},(_,i)=>'2026-01-01,R'+i+',A'+i+',B'+i+',1,CLP').join('\n');assert.equal(api.analyzeTransactions(many).counts.records,10001)}
assert.doesNotMatch(html,/10\.000 registros|2 MiB|10 MiB/);
const enc=new TextEncoder(), a=enc.encode('a\nb'), b=enc.encode('a\nc');
const diff=await api.compareDocuments(a,b);assert.equal(diff.same_hash,false);assert.equal(diff.text_comparison.position_differences,1);
assert.equal((await api.compareDocuments(a,a)).same_hash,true);
const pdf=enc.encode('%PDF-1.7');assert.equal((await api.compareDocuments(pdf,pdf)).text_comparison.available,false);
console.log('Análisis local: 10 verificaciones correctas.');
const png=Uint8Array.from(Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/1uoAAAAASUVORK5CYII=','base64'));
const image=await api.inspectPng(png);assert.equal(image.width,1);assert.equal(image.height,1);assert.equal(image.bytes_after_iend,0);
const appended=Uint8Array.from([...png,1,2]);assert.equal((await api.inspectPng(appended)).bytes_after_iend,2);
await assert.rejects(()=>api.inspectPng(png.slice(0,30)));
const ach=api.contrastHypotheses(['A','B'],[{ref:'EV-1',assessments:['supports','contradicts']},{ref:'EV-2',assessments:['unknown','neutral']}]);assert.equal(ach.hypotheses[0].supports,1);assert.equal(ach.hypotheses[1].contradicts,1);assert.equal(ach.hypotheses[0].unknown,1);
assert.throws(()=>api.contrastHypotheses(['A','B'],[{ref:'EV-1',assessments:['supports','contradicts']},{ref:'EV-1',assessments:['unknown','neutral']}]));
console.log('Imagen PNG y contraste de hipótesis: 9 verificaciones correctas.');

const embedded=html.match(/\/\* BEGIN GENERATED INTEGRITY MODULE \*\/\n([\s\S]*?)\n\/\* END GENERATED INTEGRITY MODULE \*\//)[1];
assert.equal(embedded,fs.readFileSync('betriax_file_integrity.js','utf8').trimEnd());
const jpeg=Uint8Array.from([0xff,0xd8,0xff,0xc0,0,11,8,0,2,0,3,1,1,0x11,0,0xff,0xda,0,8,1,1,0,0,63,0,1,0xff,0xd9]);
const jpegResult=await api.inspectImage(jpeg);assert.equal(jpegResult.format,'JPEG');assert.equal(jpegResult.width,3);assert.equal(jpegResult.height,2);assert.equal(jpegResult.sha256.length,64);
assert.equal((await api.inspectImage(png)).format,'PNG');
const realPdf=enc.encode('%PDF-1.4\nxref\n0 1\n0000000000 65535 f \ntrailer\n<< /Size 1 >>\nstartxref\n9\n%%EOF\n');
const pdfResult=await api.compareDocuments(realPdf,realPdf);assert.equal(pdfResult.a.pdf_structure.eof_found,true);
console.log('Integración PDF/JPEG y consistencia del módulo: 7 verificaciones correctas.');
