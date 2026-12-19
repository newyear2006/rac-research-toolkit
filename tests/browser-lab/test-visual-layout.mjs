import {test} from 'node:test';
import assert from 'node:assert/strict';
import {visualModel,partition,treemap,sunburst,annulus} from '../../browser-lab/visual-layout.mjs';
const rows=[{id:2,aid:'A.xml',title:'Long component title',level:'file'}, {id:1,aid:'A.xml',title:'Finding aid A',kind:'resource'}, {id:3,aid:'B.xml',title:'Other'}];
const close=(a,b)=>assert.ok(Math.abs(a-b)<1e-8,`${a} != ${b}`);
test('unique loaded rows grouped by aid, deterministic independent of table sort',()=>{
 const m=visualModel([...rows,rows[0]]);assert.equal(m.value,3);assert.equal(m.children.length,2);assert.equal(m.children[0].name,'Finding aid A (A.xml)');assert.equal(m.children[1].name,'B.xml');assert.equal(m.children[0].children[1].name,'Long component title');assert.deepEqual(m,visualModel([...rows].reverse()));
 assert.notEqual(m.children[0].key,m.children[0].children[0].key);
});
test('empty and filtered population',()=>{assert.deepEqual(visualModel([]),{value:0,children:[]});assert.deepEqual(treemap(visualModel([])),[]);assert.deepEqual(sunburst(visualModel([])),[]);assert.equal(visualModel(rows.slice(1)).value,2);});
test('treemap exact areas, child containment and positive geometry',()=>{
 const layout=treemap(visualModel(rows),600,300);close(layout.reduce((s,g)=>s+g.w*g.h,0),180000);
 for(const g of layout){close(g.w*g.h,60000*g.node.value);for(const c of g.children){close(c.w*c.h,60000);assert.ok(c.x>=g.x&&c.y>=g.y&&c.x+c.w<=g.x+g.w+1e-8&&c.y+c.h<=g.y+g.h+1e-8);}}
});
test('binary partition handles highly unequal weights',()=>{const r=partition([{value:99},{value:1}],0,0,10,10);close(r[0].w*r[0].h,99);close(r[1].w*r[1].h,1);});
test('sunburst covers complete circle with exact child and parent shares',()=>{const layout=sunburst(visualModel(rows));close(layout[0].start,-Math.PI/2);close(layout[0].end,layout[1].start);close(layout.at(-1).end,3*Math.PI/2);for(const g of layout){close(g.end-g.start,2*Math.PI*g.node.value/3);for(const c of g.children)close(c.end-c.start,2*Math.PI/3);}});
test('single row full-circle SVG uses two arcs per edge and finite coordinates',()=>{const [g]=sunburst(visualModel([rows[0]]));close(g.end-g.start,2*Math.PI);const p=annulus(g.start,g.end,45,104);assert.equal(p.match(/ A /g).length,4);assert.ok(!/NaN|Infinity/.test(p));});
test('1000 loaded rows: no omitted nodes or zero-area rectangles',()=>{const m=visualModel(Array.from({length:1000},(_,i)=>({id:i+1,aid:`FA${i%17}`,title:`Record ${i}`})));const t=treemap(m),s=sunburst(m);assert.equal(t.flatMap(g=>g.children).length,1000);assert.equal(s.flatMap(g=>g.children).length,1000);assert.ok(t.flatMap(g=>g.children).every(c=>c.w>0&&c.h>0));assert.ok(s.flatMap(g=>g.children).every(c=>c.end>c.start));});
