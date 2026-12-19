// The deployment is the trust root: append reviewed manifests, never replace a tag.
export function validateManifest(m){
 const entry=x=>x&&Number.isSafeInteger(x.bytes)&&x.bytes>0&&/^[a-f0-9]{64}$/.test(x.sha256);
 if(!m||!/^catalogue-[a-zA-Z0-9-]+$/.test(m.tag)||!['1','2'].includes(m.schema_version)||!entry(m.database)||!entry(m.assets?.['catalogue.sqlite.zip'])||!/^[a-f0-9]{40}$/.test(m.source_commit)||!Number.isSafeInteger(m.node_rows)||m.node_rows<1||typeof m.status!=='string')throw Error('Invalid pinned manifest');
 return m;
}
export const pathFor=m=>`/catalogue-${m.tag}-${m.database.sha256}.sqlite`;
export const markerFor=m=>`verified-${m.tag}-${m.database.sha256}.json`;
export function registry(defaultManifest,history=[]){
 const map=new Map();for(const m of [defaultManifest,...history]){validateManifest(m);if(map.has(m.tag))throw Error('Duplicate catalogue tag');map.set(m.tag,m);}return map;
}
export function matchingRecord(m,r,files){return !!r&&!r.invalid&&r.path===pathFor(m)&&r.tag===m.tag&&r.sha256===m.database.sha256&&r.bytes===m.database.bytes&&r.sourceCommit===m.source_commit&&files.includes(r.path);}
export const mirrorPath=m=>`catalogues/${m.tag}/catalogue.sqlite.zip`;
export function downloadRoutes(m,base,assetURL,mirror){
 const routes=[{kind:'release',url:`https://github.com/newyear2006/rac-research-data/releases/download/${m.tag}/catalogue.sqlite.zip`}];
 if(/^https:\/\/api\.github\.com\/repos\/newyear2006\/rac-research-data\/releases\/assets\/\d+$/.test(assetURL||''))routes.push({kind:'api',url:assetURL});
 if(mirror?.tag===m.tag&&mirror.sha256===m.assets['catalogue.sqlite.zip'].sha256&&mirror.bytes===m.assets['catalogue.sqlite.zip'].bytes)routes.push({kind:'pages',url:new URL(mirrorPath(m),base).href});
 return routes;
}
