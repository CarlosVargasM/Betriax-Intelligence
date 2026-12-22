import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';
import {test} from 'node:test';

const src=readFileSync(new URL('./betriax_file_integrity.js',import.meta.url),'utf8');
const {inspectPdfStructure,inspectJpegStructure}=vm.runInNewContext(src+'\n({inspectPdfStructure,inspectJpegStructure})',{Uint8Array});
const enc=new TextEncoder();
function pdf(target='xref\n0 1\n0000000000 65535 f \n',trailing=''){
  const header='%PDF-1.7\n1 0 obj\n<<>>\nendobj\n';
  return enc.encode(header+target+'trailer\n<< /Size 1 >>\nstartxref\n'+header.length+'\n%%EOF\n'+trailing);
}
test('PDF recognizes a traditional xref candidate without extracting text',()=>{
  const r=inspectPdfStructure(pdf());
  assert.equal(r.format,'PDF');assert.equal(r.version,'1.7');assert.equal(r.header_offset,0);
  assert.equal(r.eof_found,true);assert.equal(r.startxref_found,true);
  assert.equal(r.xref_target,'traditional_table_candidate');assert.equal(r.non_whitespace_bytes_after_eof,0);
  assert.equal(r.findings.length,0);
});
test('PDF recognizes but does not validate indirect xref candidate',()=>{
  const r=inspectPdfStructure(pdf('2 0 obj\n<< /Type /XRef >>\nstream\nsecret\nendstream\nendobj\n'));
  assert.equal(r.xref_target,'indirect_object_candidate');
  assert.equal(JSON.stringify(r).includes('secret'),false);assert.equal(r.findings.length,1);
});
test('PDF notes trailing bytes and missing final markers',()=>{
  const r=inspectPdfStructure(pdf(undefined,'abc'));
  assert.equal(r.non_whitespace_bytes_after_eof,3);assert.equal(r.findings.length,1);
  const incomplete=inspectPdfStructure(enc.encode('%PDF-1.4\nmissing\n'));
  assert.equal(incomplete.eof_found,false);assert.equal(incomplete.startxref_found,false);
  assert.equal(incomplete.xref_target,'missing');
});
test('PDF rejects bad header and marks impossible offset',()=>{
  assert.throws(()=>inspectPdfStructure(enc.encode('not a valid PDF file')));
  const r=inspectPdfStructure(enc.encode('%PDF-1.4\nstartxref\n999999\n%%EOF\n'));
  assert.equal(r.xref_target,'out_of_range');
  const r2=inspectPdfStructure(pdf('notxref\n'));
  assert.equal(r2.xref_target,'unrecognized');
});
test('PDF notices a noninitial header and enforces max buffer size',()=>{
  const r=inspectPdfStructure(enc.encode('lead\n%PDF-1.7\nstartxref\n9000\n%%EOF\n'));
  assert.equal(r.header_offset,5);
  assert.throws(()=>inspectPdfStructure(new Uint8Array(10*1024*1024+1)));
});
function jpeg(frame=0xc0,trailing=[],extraScan=false){
  // Synthetic framing fixture: intentionally no valid image coefficients, DQT or DHT.
  // This demonstrates why the checker cannot assert that a file decodes.
  const app=[0xff,0xe1,0,5,65,66,67];  // APP payload must not be exported.
  const sof=[0xff,frame,0,11,8,0,2,0,3,1,1,0x11,0];
  const sos=[0xff,0xda,0,8,1,1,0,0,63,0],data=[1,0xff,0,2,0xff,0xd0,3];
  return Uint8Array.from([0xff,0xd8,...app,...sof,...sos,...data,...(extraScan?[...sos,4]:[]),0xff,0xd9,...trailing]);
}
test('JPEG recognizes framing, byte stuffing and restart markers (not decode validity)',()=>{
  const r=inspectJpegStructure(jpeg());
  assert.equal(r.format,'JPEG');assert.equal(r.width,3);assert.equal(r.height,2);
  assert.equal(r.components,1);assert.equal(r.scans,1);assert.equal(r.restart_markers,1);
  assert.equal(r.bytes_after_eoi,0);assert.equal(r.findings.length,0);
  assert.equal(JSON.stringify(r).includes('ABC'),false);
});
test('JPEG handles progressive multiple scans and trailing bytes',()=>{
  const r=inspectJpegStructure(jpeg(0xc2,[1,2,3],true));
  assert.equal(r.progressive,true);assert.equal(r.scans,2);assert.equal(r.bytes_after_eoi,3);
  assert.equal(r.findings.length,1);
});
test('JPEG rejects missing EOI, malformed headers and over-limit buffers',()=>{
  const img=jpeg();
  assert.throws(()=>inspectJpegStructure(img.slice(0,-2)),/EOI/);
  assert.throws(()=>inspectJpegStructure(Uint8Array.of(0xff,0xd8,0xff,0xd9)),/cuadro/);
  assert.throws(()=>inspectJpegStructure(Uint8Array.of(0xff,0xd8,0xff,0xe1,0,1,0xff,0xd9)),/inválido/);
  assert.throws(()=>inspectJpegStructure(Uint8Array.of(1,2,3,4)),/SOI/);
  assert.throws(()=>inspectJpegStructure(new Uint8Array(10*1024*1024+1)));
});
test('JPEG rejects oversized marker sequences',()=>{
  const bytes=Uint8Array.from([0xff,0xd8,...Array.from({length:20001},()=>[0xff,0x01]).flat(),0xff,0xd9]);
  assert.throws(()=>inspectJpegStructure(bytes),/20.000/);
});
test('JPEG scans a real, locally generated progressive 3×2 image',()=>{
  // Generated from six uniform RGB pixels with Pillow; no external source or personal metadata.
  const b64='/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAgGBgcGBQgHBwcJCQgKDBQNDAsLDBkSEw8UHRofHh0aHBwgJC4nICIsIxwcKDcpLDAxNDQ0Hyc5PTgyPC4zNDL/2wBDAQkJCQwLDBgNDRgyIRwhMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjL/wgARCAACAAMDASIAAhEBAxEB/8QAFQABAQAAAAAAAAAAAAAAAAAAAAT/xAAVAQEBAAAAAAAAAAAAAAAAAAADBP/aAAwDAQACEAMQAAABlCy//8QAFBABAAAAAAAAAAAAAAAAAAAAAP/aAAgBAQABBQJ//8QAFBEBAAAAAAAAAAAAAAAAAAAAAP/aAAgBAwEBPwF//8QAFBEBAAAAAAAAAAAAAAAAAAAAAP/aAAgBAgEBPwF//8QAFBABAAAAAAAAAAAAAAAAAAAAAP/aAAgBAQAGPwJ//8QAFBABAAAAAAAAAAAAAAAAAAAAAP/aAAgBAQABPyF//9oADAMBAAIAAwAAABD/AP/EABQRAQAAAAAAAAAAAAAAAAAAAAD/2gAIAQMBAT8Qf//EABQRAQAAAAAAAAAAAAAAAAAAAAD/2gAIAQIBAT8Qf//EABQQAQAAAAAAAAAAAAAAAAAAAAD/2gAIAQEAAT8Qf//Z';
  const r=inspectJpegStructure(Uint8Array.from(Buffer.from(b64,'base64')));
  assert.equal(r.width,3);assert.equal(r.height,2);assert.equal(r.progressive,true);
  assert.ok(r.scans>1);assert.equal(r.bytes_after_eoi,0);
});
test('PDF checks an actual one-page empty document with computed xref offsets',()=>{
  let text='%PDF-1.4\n',offsets=[];
  const objects=['<< /Type /Catalog /Pages 2 0 R >>','<< /Type /Pages /Kids [3 0 R] /Count 1 >>','<< /Type /Page /Parent 2 0 R /MediaBox [0 0 72 72] /Resources << >> >>'];
  for(let i=0;i<objects.length;i++){
    offsets.push(text.length);text+=(i+1)+' 0 obj\n'+objects[i]+'\nendobj\n';
  }
  const xref=text.length;
  text+='xref\n0 4\n0000000000 65535 f \n'+offsets.map(n=>String(n).padStart(10,'0')+' 00000 n \n').join('')+'trailer\n<< /Size 4 /Root 1 0 R >>\nstartxref\n'+xref+'\n%%EOF\n';
  const r=inspectPdfStructure(enc.encode(text));
  assert.equal(r.xref_target,'traditional_table_candidate');assert.equal(r.startxref_offset,xref);assert.equal(r.findings.length,0);
});
