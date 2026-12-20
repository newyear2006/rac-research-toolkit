import {test} from 'node:test';
import assert from 'node:assert/strict';
import {visualModel,partition,treemap,sunburst,annulus,sectorStroke,sectorStyle,treemapLabel} from '../../browser-lab/visual-layout.mjs';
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

test('dense sunburst sectors retain their fill at 1250 and 2937 equal weights',()=>{
 for(const n of [1250,2937])for(const inner of [45,52,106])assert.equal(sectorStroke(0,2*Math.PI/n,inner),0);
 assert.equal(sectorStroke(0,Math.PI,52),1);
 assert.equal(sectorStyle(0,2*Math.PI/2937,52),'--sector-stroke:0px;shape-rendering:crispEdges');
 assert.equal(sectorStyle(0,Math.PI,52),'--sector-stroke:1px;shape-rendering:auto');
 assert.ok(sectorStroke(0,4/52,52)<=0.5);
 const m=visualModel(Array.from({length:2937},(_,i)=>({id:i,aid:'FA084',title:`Entry ${i}`})));
 const leaves=sunburst(m).flatMap(g=>g.children);assert.equal(leaves.length,2937);
 close(leaves.reduce((s,c)=>s+c.end-c.start,0),2*Math.PI);
 assert.ok(leaves.every(c=>sectorStroke(c.start,c.end,106)===0&&!/NaN|Infinity/.test(annulus(c.start,c.end,106,196))));
});
test('treemap labels keep short readable prefixes, not forced initials',()=>{
 assert.equal(treemapLabel('Count Sola',69,40),'');assert.equal(treemapLabel('Count Sola',90,31),'');
 assert.equal(treemapLabel('Boli',70,32),'Boli');assert.equal(treemapLabel('Count Sola',70,40),'Count…');
 assert.equal(treemapLabel('Count Sola',120,40),'Count Sola');
});

import {archiveWeights} from '../../browser-lab/visual-layout.mjs';
test('archive weights preserve source counts, zero-weight navigation and non-additive ratios',()=>{
 const n=[{id:1,value:100,digital_evidence:{linked_descriptions:10,mets_objects:20}},{id:2,value:2,digital_evidence:{linked_descriptions:1,mets_objects:0}},{id:3,value:10,digital_evidence:{linked_descriptions:0,mets_objects:0}}];
 assert.deepEqual(archiveWeights(n,'descriptions').map(x=>x.id),[1,3,2]);assert.deepEqual(archiveWeights(n,'mets').map(x=>[x.id,x.value]),[[1,20]]);assert.deepEqual(archiveWeights(n,'ratio').map(x=>[x.id,x.value]),[[2,.5],[1,.1]]);assert.equal(n[0].value,100);assert.deepEqual(archiveWeights([n[2]],'mets'),[]);assert.throws(()=>archiveWeights(n,'invalid'));
});
