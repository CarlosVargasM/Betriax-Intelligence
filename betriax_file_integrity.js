/* Browser-local, bounded structural checks. No decoding, network, or extraction. */
function inspectPdfStructure(bytes){
  if(!(bytes instanceof Uint8Array)||bytes.length>10*1024*1024||bytes.length<9)throw Error('Seleccione un PDF de hasta 10 MiB.');
  // Only inspect narrowly bounded header, tail and referenced xref location.
  // Avoid exporting any source bytes, text, object metadata or identifiers.
  const ascii=(a,b)=>{let s='';for(let i=a;i<Math.min(bytes.length,b);i++)s+=String.fromCharCode(bytes[i]);return s};
  const header=ascii(0,Math.min(bytes.length,1032)).match(/%PDF-([12]\.\d)(?=\r|\n)/);
  if(!header||header.index>=1024)throw Error('No se reconoce una cabecera PDF.');
  const tailStart=Math.max(0,bytes.length-4096),tail=ascii(tailStart,bytes.length);
  const eofPattern=/(?:^|[\r\n])%%EOF(?=$|[\r\n\t\f\x00 ])/g;
  let eofMatch,lastEof=-1;
  while((eofMatch=eofPattern.exec(tail))!==null)lastEof=eofMatch.index+eofMatch[0].length-5;
  const hasEof=lastEof>=0,after=hasEof?tail.slice(lastEof+5):'';
  const trailingNonWhitespace=hasEof?after.replace(/[\x00\t\n\f\r ]/g,'').length:null;
  const beforeEof=hasEof?tail.slice(0,lastEof):'';
  const xrefMatch=beforeEof.match(/(?:^|[\r\n])startxref[\x00\t\n\f\r ]+(\d{1,16})[\x00\t\n\f\r ]*$/);
  let offset=null,target='missing';
  if(xrefMatch){
    offset=Number(xrefMatch[1]);
    if(!Number.isSafeInteger(offset)||offset<header.index+9||offset>=tailStart+lastEof){
      target='out_of_range';
    }else{
      const probe=ascii(offset,offset+96);
      if(/^xref(?=[\r\n\t ])/.test(probe))target='traditional_table_candidate';
      else if(/^\d+\s+\d+\s+obj(?:\s|<)/.test(probe))target='indirect_object_candidate';
      else target='unrecognized';
    }
  }
  const findings=[];
  if(header.index!==0)findings.push('Cabecera no situada en el byte inicial.');
  if(!hasEof)findings.push('No se localizó un marcador final %%EOF en los últimos 4 KiB.');
  if(hasEof&&trailingNonWhitespace)findings.push('Hay bytes no blancos después del último marcador final localizado.');
  if(!xrefMatch)findings.push('No se localizó startxref inmediatamente antes del marcador final.');
  if(['out_of_range','unrecognized'].includes(target))findings.push('La posición startxref no parece apuntar a una tabla u objeto reconocible.');
  if(target==='indirect_object_candidate')findings.push('startxref apunta a un objeto indirecto: no se comprobó que contenga un flujo xref válido.');
  return {
    format:'PDF',bytes:bytes.length,version:header[1],header_offset:header.index,
    eof_found:hasEof,bytes_after_eof:hasEof?after.length:null,
    non_whitespace_bytes_after_eof:trailingNonWhitespace,
    startxref_found:!!xrefMatch,startxref_offset:offset,xref_target:target,findings,
    notes:[
      'Comprobación heurística y acotada de cabecera, últimas líneas y destino startxref; no valida las tablas xref ni los objetos PDF.',
      'No extrae contenido, metadatos personales ni firmas digitales; no demuestra autenticidad, modificación deliberada ni validez jurídica.'
    ]
  };
}

function inspectJpegStructure(bytes){
  if(!(bytes instanceof Uint8Array)||bytes.length>10*1024*1024||bytes.length<4)throw Error('Seleccione un JPEG de hasta 10 MiB.');
  if(bytes[0]!==0xff||bytes[1]!==0xd8)throw Error('Firma SOI JPEG no reconocida.');
  const sof=new Set([0xc0,0xc1,0xc2,0xc3,0xc5,0xc6,0xc7,0xc9,0xca,0xcb,0xcd,0xce,0xcf]);
  let p=2,segments=1,scans=0,restarts=0,frames=0,entropy=false,width=null,height=null,components=null,progressive=false,ended=false;
  const read16=i=>(bytes[i]<<8)|bytes[i+1];
  while(p<bytes.length){
    if(segments>20000)throw Error('JPEG excede el límite de 20.000 segmentos.');
    if(entropy){
      // Scan entropy-coded data only for framing: never decode coefficients.
      while(p<bytes.length&&bytes[p]!==0xff)p++;
      if(p===bytes.length)break;
      const markerStart=p;
      while(p<bytes.length&&bytes[p]===0xff)p++;
      if(p===bytes.length)break;
      const marker=bytes[p];
      if(marker===0x00){p++;continue;} // byte stuffing: FF00 is literal FF
      if(marker>=0xd0&&marker<=0xd7){restarts++;p++;continue;}
      // TEM may occur in arithmetic-coded scans; treat as a standalone marker.
      if(marker===0x01){segments++;p++;continue;}
      entropy=false;p=markerStart;
    }
    if(bytes[p]!==0xff)throw Error('Se esperaba un marcador JPEG fuera de un barrido.');
    while(p<bytes.length&&bytes[p]===0xff)p++;
    if(p===bytes.length)break;
    const marker=bytes[p++];segments++;
    if(segments>20000)throw Error('JPEG excede el límite de 20.000 segmentos.');
    if(marker===0xd9){ended=true;break;}
    if(marker===0x00||marker===0xd8||(marker>=0xd0&&marker<=0xd7))throw Error('Marcador JPEG inesperado.');
    if(marker===0x01)continue;
    if(p+2>bytes.length)throw Error('Longitud de segmento JPEG truncada.');
    const length=read16(p);
    if(length<2||p+length>bytes.length)throw Error('Segmento JPEG inválido o truncado.');
    if(sof.has(marker)){
      if(length<11)throw Error('Segmento de cuadro JPEG inválido.');
      const nextH=read16(p+3),nextW=read16(p+5),nextComponents=bytes[p+7];
      if(!nextW||!nextComponents||length!==8+3*nextComponents)throw Error('Dimensiones o estructura de cuadro JPEG inválidas.');
      if(!frames){width=nextW;height=nextH;components=nextComponents;progressive=[0xc2,0xc6,0xca,0xce].includes(marker);}
      frames++;
    }
    if(marker===0xda){
      if(!frames||length<8||!bytes[p+2]||length!==6+2*bytes[p+2])throw Error('Segmento SOS inválido o anterior al cuadro JPEG.');
      scans++;entropy=true;
    }
    // DNL declares a height deferred in the SOF. Only apply to a single frame.
    if(marker===0xdc&&height===0&&frames===1){
      if(length!==4||!read16(p+2))throw Error('Segmento DNL inválido.');
      height=read16(p+2);
      // DNL can occur during an entropy-coded scan. Resume that scan.
      entropy=scans>0;
    }
    p+=length;
  }
  if(!ended||!frames||!scans)throw Error('JPEG sin cuadro, barrido o marcador EOI reconocible.');
  const findings=[];
  if(height===0)findings.push('Altura declarada como pendiente (DNL no localizado).');
  if(frames>1)findings.push('Se detectó más de un cuadro: dimensiones corresponden al primero.');
  if(bytes.length>p)findings.push('Hay bytes posteriores al primer EOI.');
  return {
    format:'JPEG',width,height:height||null,components,progressive,bytes:bytes.length,
    segments,scans,restart_markers:restarts,frames,bytes_after_eoi:bytes.length-p,findings,
    notes:[
      'Recorrido estructural acotado de marcadores y barridos; no descodifica píxeles ni valida tablas de compresión.',
      'No extrae EXIF o XMP ni datos personales. Anomalías y bytes posteriores a EOI requieren revisión; no demuestran manipulación deliberada.'
    ]
  };
}
