import {test} from 'node:test';import assert from 'node:assert/strict';import {viewRows,csv} from '../../browser-lab/explorer-table.mjs';
const data=[{id:1,title:'Zürich',score:-1},{id:2,title:'Ägypten',score:-2},{id:3,title:'Box 10'},{id:4,title:'Box 2'}];
test('filter loaded data, case insensitive',()=>assert.deepEqual(viewRows(data,'ZÜRICH',null,false).map(r=>r.id),[1]));
test('numeric and natural sort without changing input',()=>{assert.deepEqual(viewRows(data,'Box','title',false).map(r=>r.id),[4,3]);assert.deepEqual(viewRows(data,'','score',false).slice(0,2).map(r=>r.id),[2,1]);assert.equal(data[0].id,1);});
test('CSV escaping and formula protection',()=>{const text=csv([{title:'=SUM(1,2)',note:'a,"b"\nline'},{title:'\t=1',note:'safe'}],['title','note']);assert.ok(text.includes('"\'=SUM(1,2)"'));assert.ok(text.includes('"a,""b""\nline"'));assert.ok(text.includes('"\'\t=1"'));});

test('filter can be restricted to a selected column',()=>{assert.equal(viewRows(data,'Zürich',null,false,'aid').length,0);assert.equal(viewRows(data,'Zürich',null,false,'title').length,1);});
