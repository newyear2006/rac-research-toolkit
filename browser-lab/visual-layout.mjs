// A view of loaded catalogue rows, not an EAD ancestor tree or live DIMES inventory.
export function visualModel(rows){
 const groups=new Map(),seen=new Set();
 for(const row of rows){
  if(seen.has(row.id))continue;
  seen.add(row.id);
  const aid=row.aid;
  if(!groups.has(aid))groups.set(aid,{key:'aid:'+aid,name:aid,aid,value:0,children:[]});
  const group=groups.get(aid);
  if(row.kind==='resource'&&row.title)group.name=`${row.title} (${aid})`;
  group.children.push({key:'node:'+row.id,name:row.title||'(Ohne Titel)',aid,level:row.level,id:row.id,value:1});
  group.value++;
 }
 const sorted=[...groups.values()].sort((a,b)=>b.value-a.value||(a.aid<b.aid?-1:a.aid>b.aid?1:0));
 for(const group of sorted)group.children.sort((a,b)=>a.id-b.id);
 return {value:seen.size,children:sorted};
}
// Keep original subtree counts separate from the layout measure. Zero weights
// have no area/angle, but remain navigable through the unweighted picker.
export function archiveWeights(nodes,measure='descriptions'){
 if(!['descriptions','mets','ratio'].includes(measure))throw Error('Invalid archive weight');
 const weighted=nodes.map(n=>({...n,value:measure==='mets'?n.digital_evidence.mets_objects:measure==='ratio'?(n.value?n.digital_evidence.linked_descriptions/n.value:0):n.value}));
 return weighted.filter(n=>n.value>0).sort((a,b)=>b.value-a.value||a.id-b.id);
}
// Adapted from the monitor's longest-side binary partition; no monitor data is reused.
export function partition(nodes,x,y,w,h){
 if(!nodes.length)return [];
 if(nodes.length===1)return [{node:nodes[0],x,y,w,h}];
 const total=nodes.reduce((s,n)=>s+n.value,0);let running=0,best=Infinity,split=1,left=0;
 for(let i=1;i<nodes.length;i++){running+=nodes[i-1].value;const d=Math.abs(total/2-running);if(d<best){best=d;split=i;left=running;}}
 const f=left/total;
 return w>=h?[...partition(nodes.slice(0,split),x,y,w*f,h),...partition(nodes.slice(split),x+w*f,y,w*(1-f),h)]:[...partition(nodes.slice(0,split),x,y,w,h*f),...partition(nodes.slice(split),x,y+h*f,w,h*(1-f))];
}
export function treemap(model,w=800,h=420){
 return partition(model.children,0,0,w,h).map(g=>({...g,children:partition(g.node.children,g.x,g.y,g.w,g.h)}));
}
export function sunburst(model){
 let start=-Math.PI/2;
 return model.children.map((node,i)=>{
  const end=i===model.children.length-1?3*Math.PI/2:start+2*Math.PI*node.value/model.value;
  const children=node.children.map((n,j)=>({node:n,start:start+(end-start)*j/node.value,end:start+(end-start)*(j+1)/node.value}));
  const group={node,start,end,children};start=end;return group;
 });
}
// Split full circles into two arcs; a single arc with coincident endpoints is empty in SVG.
export function annulus(start,end,inner,outer,cx=400,cy=210){
 const p=(a,r)=>`${cx+r*Math.cos(a)},${cy+r*Math.sin(a)}`;
 const mid=(start+end)/2;
 return `M ${p(start,outer)} A ${outer} ${outer} 0 0 1 ${p(mid,outer)} A ${outer} ${outer} 0 0 1 ${p(end,outer)} L ${p(end,inner)} A ${inner} ${inner} 0 0 0 ${p(mid,inner)} A ${inner} ${inner} 0 0 0 ${p(start,inner)} Z`;
}
// A one-unit outline on both radial edges can erase a narrow filled sector.
// Bound separators by the shortest arc (inner radius), and omit sub-unit ones.
export function sectorStroke(start,end,inner){
 const arc=Math.max(0,end-start)*inner;
 return arc<3?0:Math.min(1,arc/8);
}
// For subpixel sectors, rasterize without antialias gaps between adjacent fills.
// This does not enlarge sectors or guarantee each has its own screen pixel.
export function sectorStyle(start,end,inner){
 const stroke=sectorStroke(start,end,inner);
 return `--sector-stroke:${stroke}px;shape-rendering:${stroke===0?'crispEdges':'auto'}`;
}
// Do not invent initials for small rectangles: full titles remain available via
// the native tooltip and selector. Allow a short readable prefix where it fits.
export function treemapLabel(title,w,h){
 if(w<70||h<32)return '';
 const capacity=Math.floor((w-10)/9);
 const chars=Array.from(title);
 return chars.length<=capacity?title:chars.slice(0,capacity-1).join('')+'…';
}
