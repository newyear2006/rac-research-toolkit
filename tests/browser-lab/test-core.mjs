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
