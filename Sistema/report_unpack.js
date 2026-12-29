/* Offline payload reader. Native gzip first, RFC 1951 fallback for older viewers. */
function inflateReportGzip(input) {
  if (input.length < 18 || input[0] !== 31 || input[1] !== 139 || input[2] !== 8 || input[3] !== 0)
    throw Error('Formato de compresion no reconocido');
  const trailer = input.length - 8, dv = new DataView(input.buffer,input.byteOffset,input.byteLength);
  const size = dv.getUint32(trailer+4,true);
  if (size > 536870912) throw Error('El reporte descomprimido es demasiado grande');
  const out = new Uint8Array(size);
  let pos = 10, bits = 0, count = 0, written = 0;
  const take = n => {
    while(count < n) {
      if(pos >= trailer) throw Error('Reporte comprimido incompleto');
      bits |= input[pos++] << count; count += 8;
    }
    const v = bits & ((1 << n)-1); bits >>>= n; count -= n; return v;
  };
  function tree(lengths) {
    const counts = Array(16).fill(0), next = Array(16).fill(0), maps = Array.from({length:16},()=>new Map());
    let max = 0, code = 0;
    for(const len of lengths) {if(len) {counts[len]++;max=Math.max(max,len);}}
    for(let len=1;len<=15;len++){code=(code+counts[len-1])<<1;next[len]=code;}
    lengths.forEach((len,symbol)=>{
      if(!len)return;
      let v=next[len]++, rev=0;
      for(let i=0;i<len;i++){rev=(rev<<1)|(v&1);v>>>=1;}
      maps[len].set(rev,symbol);
    });
    return {max,maps};
  }
  const symbol = t => {
    let v = 0;
    for(let n=1;n<=t.max;n++){v|=take(1)<<(n-1);if(t.maps[n].has(v))return t.maps[n].get(v);}
    throw Error('Codigo de compresion invalido');
  };
  const lbase=[3,4,5,6,7,8,9,10,11,13,15,17,19,23,27,31,35,43,51,59,67,83,99,115,131,163,195,227,258],
        lextra=[0,0,0,0,0,0,0,0,1,1,1,1,2,2,2,2,3,3,3,3,4,4,4,4,5,5,5,5,0],
        dbase=[1,2,3,4,5,7,9,13,17,25,33,49,65,97,129,193,257,385,513,769,1025,1537,2049,3073,4097,6145,8193,12289,16385,24577],
        dextra=[0,0,0,0,1,1,2,2,3,3,4,4,5,5,6,6,7,7,8,8,9,9,10,10,11,11,12,12,13,13],
        order=[16,17,18,0,8,7,9,6,10,5,11,4,12,3,13,2,14,1,15];
  let final=false;
  while(!final){
    final=!!take(1);const type=take(2);
    if(type===0){
      const discard=count%8;take(discard);
      const len=take(16), inverse=take(16);
      if((len^65535)!==inverse || written+len>size) throw Error('Bloque invalido');
      for(let i=0;i<len;i++)out[written++]=take(8);
      continue;
    }
    let lit,dist;
    if(type===1){
      lit=tree(Array.from({length:288},(_,i)=>i<144?8:i<256?9:i<280?7:8));
      dist=tree(Array(32).fill(5));
    }else if(type===2){
      const nl=take(5)+257,nd=take(5)+1,nc=take(4)+4,cl=Array(19).fill(0);
      for(let i=0;i<nc;i++)cl[order[i]]=take(3);
      const ct=tree(cl),lengths=[];
      while(lengths.length<nl+nd){
        const k=symbol(ct);
        if(k<16) lengths.push(k);
        else{
          if(k===16&&!lengths.length)throw Error('Repeticion invalida');
          const repeat=k===16?take(2)+3:k===17?take(3)+3:take(7)+11;
          const val=k===16?lengths[lengths.length-1]:0;
          for(let i=0;i<repeat;i++)lengths.push(val);
        }
      }
      if(lengths.length!==nl+nd)throw Error('Longitudes invalidas');
      lit=tree(lengths.slice(0,nl));dist=tree(lengths.slice(nl));
    }else throw Error('Bloque de compresion invalido');
    while(true){
      const k=symbol(lit);
      if(k===256)break;
      if(k<256){if(written>=size)throw Error('Longitud invalida');out[written++]=k;continue;}
      const l=k-257;if(l>=lbase.length)throw Error('Longitud invalida');
      const len=lbase[l]+take(lextra[l]), ds=symbol(dist);
      if(ds>=dbase.length)throw Error('Distancia invalida');
      const distance=dbase[ds]+take(dextra[ds]);
      if(distance>written || written+len>size)throw Error('Referencia invalida');
      for(let i=0;i<len;i++){out[written]=out[written-distance];written++;}
    }
  }
  if(written!==size)throw Error('Reporte comprimido incompleto');
  let crc=0xffffffff;
  for(const v of out){crc^=v;for(let j=0;j<8;j++)crc=(crc>>>1)^((crc&1)?0xedb88320:0);}
  if(((crc^0xffffffff)>>>0)!==dv.getUint32(trailer,true))throw Error('El reporte esta danado');
  return out;
}
async function decodeReport(element){
  const raw=element.textContent.trim();
  if(element.dataset.encoding!=='gzip-base64')return JSON.parse(raw);
  const binary=atob(raw), bytes=Uint8Array.from(binary,c=>c.charCodeAt(0));
  let decoded;
  if(typeof DecompressionStream==='function'){
    try{decoded=new Uint8Array(await new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer());}
    catch(e){decoded=inflateReportGzip(bytes);}
  }else decoded=inflateReportGzip(bytes);
  return JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(decoded));
}
