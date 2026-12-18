// Narrow ZIP reader for the pinned, single-entry catalogue release. No general extraction.
const u16=(v,n)=>v.getUint16(n,true), u32=(v,n)=>v.getUint32(n,true);
const view=async(blob,start,end)=>new DataView(await blob.slice(start,end).arrayBuffer());
const require=(ok,msg)=>{if(!ok)throw new Error(msg)};
export async function catalogueStream(blob, expectedSize){
  require(blob.size>=22,'Truncated ZIP');
  const base=Math.max(0,blob.size-65557), tail=await view(blob,base,blob.size);
  let e=tail.byteLength-22;
  for(;e>=0;e--)if(u32(tail,e)===0x06054b50 && e+22+u16(tail,e+20)===tail.byteLength)break;
  require(e>=0,'ZIP end record missing');
  require(u16(tail,e+4)===0&&u16(tail,e+6)===0&&u16(tail,e+8)===1&&u16(tail,e+10)===1,'Only single-entry, single-disk ZIP supported');
  const cdSize=u32(tail,e+12), cd=u32(tail,e+16);
  require(cdSize>=46&&cdSize<=131072&&cd+cdSize===base+e,'Unsupported ZIP directory (ZIP64 not supported in this preview)');
  const c=await view(blob,cd,cd+cdSize);
  require(u32(c,0)===0x02014b50,'Invalid central directory');
  const flags=u16(c,8), method=u16(c,10), compressed=u32(c,20), size=u32(c,24), n=u16(c,28), x=u16(c,30), comment=u16(c,32), offset=u32(c,42);
  require(!(flags&1)&&[0,8].includes(method)&&size===expectedSize&&46+n+x+comment===cdSize&&offset+30<=cd,'Unsupported entry or size');
  const name=new TextDecoder().decode(new Uint8Array(c.buffer,46,n));
  require(name==='catalogue.sqlite','Unexpected ZIP entry name');
  const l=await view(blob,offset,offset+30);
  require(u32(l,0)===0x04034b50&&u16(l,6)===flags&&u16(l,8)===method,'Invalid local header');
  const ln=u16(l,26), lx=u16(l,28), start=offset+30+ln+lx;
  require(start+compressed<=cd&&ln===n,'Invalid ZIP payload range');
  require(new TextDecoder().decode(await blob.slice(offset+30,offset+30+ln).arrayBuffer())===name,'Local entry name mismatch');
  const input=blob.slice(start,start+compressed).stream();
  return method===8?input.pipeThrough(new DecompressionStream('deflate-raw')):input;
}
