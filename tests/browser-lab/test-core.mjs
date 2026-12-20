import {test} from 'node:test';import assert from 'node:assert/strict';import {readFileSync} from 'node:fs';import {execFileSync} from 'node:child_process';import {mkdtempSync,rmSync} from 'node:fs';import {tmpdir} from 'node:os';import {join} from 'node:path';import {catalogueStream} from '../../browser-lab/zip.mjs';import {querySpec} from '../../browser-lab/search.mjs';
const dir=mkdtempSync(join(tmpdir(),'rac-lab-'));
execFileSync('python3',['-c',`import zipfile,sys,pathlib
p=pathlib.Path(sys.argv[1]); data=bytes(range(256))*10000
(p/'raw').write_bytes(data)
for name,typ,entry in [('deflate',8,'catalogue.sqlite'),('stored',0,'catalogue.sqlite'),('bad',8,'../catalogue.sqlite')]:
 with zipfile.ZipFile(p/name,'w',compression=typ) as z:z.writestr(entry,data)
with zipfile.ZipFile(p/'multi','w') as z:z.writestr('catalogue.sqlite',data);z.writestr('other',b'no')`,dir]);
const b=n=>new Blob([readFileSync(join(dir,n))]);const expected=readFileSync(join(dir,'raw'));
for(const name of ['deflate','stored'])test('stream '+name,async()=>assert.deepEqual(Buffer.from(await new Response(await catalogueStream(b(name),expected.length)).arrayBuffer()),expected));
for(const name of ['bad','multi','raw'])test('reject '+name,async()=>assert.rejects(catalogueStream(b(name),expected.length)));
test('reject incorrect length',async()=>assert.rejects(catalogueStream(b('deflate'),1)));
test('literal query with Unicode, range and ranking',()=>{const r=querySpec({query:'Nelson OR Müller',year_from:1947,year_to:1948,limit:30});assert.deepEqual(r.bind,['"Nelson" AND "OR" AND "Müller"',1947,1948,30]);assert.match(r.sql,/bm25\(catalogue_fts,5,1,1,2,2,1\)/);});
test('signature uses parameters',()=>{let r=querySpec({aid:'FA057',box:'13',folder:"197' OR 1=1",limit:10});assert.deepEqual(r.bind,['FA057.xml','box','13','folder',"197' OR 1=1",10]);assert.ok(!r.sql.includes('OR 1=1'));});
test('invalid dates, limits and empty search rejected',()=>{for(const q of [{},{query:'!!!'},{query:'x',limit:1001},{year_from:1948,year_to:1947}])assert.throws(()=>querySpec(q));});
process.on('exit',()=>rmSync(dir,{recursive:true,force:true}));

 test('historical date query validates schema and calendar and preserves binds',()=>{
  const r=querySpec({date:'1963-11-22',date_match:'exact',limit:1},'2');
  assert.deepEqual(r.bind,['1963-11-22','1963-11-22',1]);assert.deepEqual(r.countBind,['1963-11-22','1963-11-22']);assert.match(r.sql,/d.lower_bound=d.upper_bound/);
  assert.throws(()=>querySpec({date:'1963-11-22'}),/schema 2/);
  for(const q of [{date:'1963-02-29'},{date:'0000-01-01'},{date:'1963-1-01'},{date:'1963-11-22',year_from:1963},{date_from:'1964-01-01',date_to:'1963-01-01'},{date:'1963-11-22',date_from:'1963-11-21'},{date_match:'exact',query:'x'}])assert.throws(()=>querySpec(q,'2'));
  assert.doesNotThrow(()=>querySpec({date:'2000-02-29'},'2'));
 });

test('expanded scopes preserve literal binds and reject schema 1',()=>{
 const s=querySpec({query:'Nelson digital',search_scope:'global',limit:1},2);
 assert.deepEqual(s.countBind,['"Nelson"','"Nelson"','"Nelson"','"digital"','"digital"','"digital"']);assert.match(s.sql,/INTERSECT/);
 const d=querySpec({query:'Nelson',search_scope:'direct'},2);assert.match(d.countBind[0],/title description terms signature date_text/);assert.ok(!d.sql.includes('catalogue_mets_fts'));
 assert.throws(()=>querySpec({query:'Nelson',search_scope:'global'},1),/schema 2/);
 assert.throws(()=>querySpec({query:'x '.repeat(33),search_scope:'global'},2),/32/);
});

import {parseResearchLink,makeResearchLink,decodeTimelinePath} from '../../browser-lab/research-link.mjs';
test('research link Unicode and special characters round trip',()=>{const p={view:'search',q:'Müller & Kennedy + #',scope:'global',from:'1963-11-22',to:'1963-11-22',digital:'only',autorun:'true',catalogue:'catalogue-2026-12-19-v2'};const url=makeResearchLink('https://example.test/toolkit/?old=1#x',p);assert.deepEqual(parseResearchLink(new URL(url).search),{v:'1',...p});assert.equal(new URL(url).hash,'');});
test('research link validates pinned identities, dates, duplicates and versions',()=>{for(const q of ['view=visual&node=123','view=search&from=1963-02-29','view=search&q=x&q=y','view=search&scope=unknown','view=timeline&before=99999','view=search&from=1963-01-01&yearTo=1963','view=visual&v=9','view=visual&catalogue=https://evil.test'])assert.throws(()=>parseResearchLink(q));assert.equal(parseResearchLink('foo=bar'),null);assert.equal(parseResearchLink('view=visual&aid=FA084.xml&component=abc').component,'abc');});
test('research links preserve calendar drill path and reject unrelated ranges',()=>{const path='1960-01-01/1969-12-31,1963-01-01/1963-12-31,1963-11-01/1963-11-30';const p={view:'timeline',zoom:'day',path,anchor:'1963-11-22',selected:'1963-11-22'};assert.equal(decodeTimelinePath(path,'day').length,3);assert.equal(parseResearchLink(new URL(makeResearchLink('https://example.test/',p)).search).path,path);assert.throws(()=>decodeTimelinePath('1960-01-01/1969-12-31,1980-01-01/1980-12-31','month'));});

import {mediaLink,metsRawUrl,verifyMetsBlob,discoveryActions} from '../../browser-lab/media-links.mjs';
import {createHash} from 'node:crypto';
test('only explicit HTTPS media URLs on RAC hosts are recognized',()=>{assert.equal(mediaLink('https://iiif.rockarch.org/pdfs/kpHUChYHXsfoZJdomvyajf').label,'PDF öffnen');assert.equal(mediaLink('https://storage.rockarch.org/test.mp3').label,'Audio anhören');assert.equal(mediaLink('https://storage.rockarch.org/image.jpg').label,'Bild ansehen');for(const url of ['http://fedora.rockarch.org:8080/fedora/rest/a','https://evil.test/image.jpg','https://storage.rockarch.org.evil.test/image.jpg','https://storage.rockarch.org/test.pdf?secret=x','javascript:alert(1)'])assert.equal(mediaLink(url),null);assert.equal(metsRawUrl('https://github.com/RockefellerArchiveCenter/data/blob/'+'a'.repeat(40)+'/mets/a.xml'),'https://raw.githubusercontent.com/RockefellerArchiveCenter/data/'+'a'.repeat(40)+'/mets/a.xml');});
test('METS raw bytes must match the pinned Git blob',async()=>{const bytes=new TextEncoder().encode('<mets/>'),sha=createHash('sha1').update('blob '+bytes.length+'\0').update(bytes).digest('hex');await verifyMetsBlob(bytes,sha);await assert.rejects(verifyMetsBlob(bytes,'f'.repeat(40)),/Prüfsumme/);});

test('timeline links can also start from a free year or month view',()=>{assert.equal(decodeTimelinePath('1963-11-01/1963-11-30','day')[0].parentScale,'month');assert.equal(decodeTimelinePath('1963-01-01/1963-12-31','month')[0].parentScale,'year');});

const observedObject=(id='Example123',media=[])=>({observed:true,dimesUrl:'https://dimes.rockarch.org/objects/'+id,media,snapshot:'2026-12-18T00:00:00Z'});
test('online object uses viewer first, with optional explicitly unconfirmed PDF pattern',()=>{
 const a=discoveryActions(observedObject());assert.deepEqual(a.map(x=>x.kind),['viewer','candidate','description']);assert.equal(a[0].url,'https://dimes.rockarch.org/objects/Example123/view');assert.equal(a[1].url,'https://iiif.rockarch.org/pdfs/Example123');assert.match(a[1].label,/unbestätigt/);assert.match(a[1].note,/Nicht jedes/);
});
test('explicit metadata PDF keeps its literal URL and manual provenance',()=>{
 const a=discoveryActions(observedObject('Example123',[{kind:'pdf',url:'https://iiif.rockarch.org/pdfs/DifferentFile',manual_access_observation:{date:'2026-12-20'}},{kind:'iiif_manifest',url:'https://iiif.rockarch.org/manifests/Example123'}]));assert.deepEqual(a.map(x=>x.kind),['viewer','pdf','iiif_manifest','description']);assert.equal(a[1].url,'https://iiif.rockarch.org/pdfs/DifferentFile');assert.match(a[1].note,/2026-12-20/);
});
test('maintainer-confirmed object PDF is a separate manual observation',()=>{
 const a=discoveryActions(observedObject('PCPDtFVVkCFKq2zze7F6mr'));assert.equal(a[1].kind,'pdf');assert.equal(a[1].url,'https://iiif.rockarch.org/pdfs/PCPDtFVVkCFKq2zze7F6mr');assert.match(a[1].note,/separate Beobachtung/);assert.ok(!a.some(x=>x.kind==='candidate'));
});
test('collections, unobserved objects and malformed DIMES paths cannot generate viewer or PDF routes',()=>{
 assert.deepEqual(discoveryActions({...observedObject(),dimesUrl:'https://dimes.rockarch.org/collections/Example123'}).map(x=>x.kind),['description']);
 for(const url of ['https://dimes.rockarch.org/objects/Example123?x=1','https://dimes.rockarch.org/objects/Example123/view','https://dimes.rockarch.org.evil.test/objects/Example123','javascript:alert(1)','https://dimes.rockarch.org/objects/../Example123',null])assert.deepEqual(discoveryActions({...observedObject(),dimesUrl:url}),[]);
 assert.deepEqual(discoveryActions({...observedObject(),observed:false}),[]);assert.ok(!discoveryActions(observedObject('Example123',[{kind:'pdf',url:'https://evil.test/pdfs/Example123'}])).some(x=>x.kind==='pdf'));
});
