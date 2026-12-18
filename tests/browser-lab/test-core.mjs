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
