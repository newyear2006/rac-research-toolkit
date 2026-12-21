import {test} from 'node:test';
import assert from 'node:assert/strict';
import {PILOT_ROWS,PILOT_TAG,PILOT_SHA,PILOT_AID,pilotAvailable,verifyPilotPath,pickPilotPhoto,localThumbnail} from '../../browser-lab/photo-pilot.mjs';
const c=PILOT_ROWS[0],root={aid:PILOT_AID,id:1,parent_id:null},branch={aid:PILOT_AID,id:2,parent_id:1};
const detail=()=>({ancestors:[root,branch],node:{aid:PILOT_AID,id:c.id,parent_id:2,discovery:{observed:true,version:'rac-online-discovery-2026-12-18-v1',dimesUrl:c.url}}});
test('pilot permits only active immutable V2 pin',()=>{
 const v={tag:PILOT_TAG,sha256:PILOT_SHA,active:true};assert.equal(pilotAvailable(v),true);
 for(const x of [null,{...v,active:false},{...v,sha256:'bad'},{...v,tag:'fixture'}])assert.equal(pilotAvailable(x),false);
});
test('five unique catalogue and DIMES identities; exact path verified',()=>{
 assert.equal(new Set(PILOT_ROWS.map(x=>x.id)).size,5);assert.equal(new Set(PILOT_ROWS.map(x=>x.dimes)).size,5);assert.deepEqual(verifyPilotPath(c,detail()),[1,2,c.id]);
 for(const changes of [{id:1},{aid:'FA057.xml'},{discovery:null},{discovery:{...detail().node.discovery,observed:false}},{discovery:{...detail().node.discovery,dimesUrl:PILOT_ROWS[1].url}},{discovery:{...detail().node.discovery,version:'bad'}},{parent_id:4}])assert.throws(()=>verifyPilotPath(c,{...detail(),node:{...detail().node,...changes}}));
 assert.throws(()=>verifyPilotPath(c,{...detail(),ancestors:[branch]}));
});
test('only actual ancestors or own node receive deterministic photo; no arbitrary tile',()=>{
 const a={candidate:c,path:[1,2,c.id]},b={candidate:PILOT_ROWS[1],path:[1,3,PILOT_ROWS[1].id]},photos=new Map([[b.candidate.id,b],[a.candidate.id,a]]);
 for(const id of [1,2,c.id])assert.equal(pickPilotPhoto(photos,{aid:PILOT_AID,id}),a);
 assert.equal(pickPilotPhoto(photos,{aid:PILOT_AID,id:3}),b);assert.equal(pickPilotPhoto(photos,{aid:'FA057.xml',id:1}),null);assert.equal(pickPilotPhoto(photos,{aid:PILOT_AID,id:4}),null);
});
test('local raster rejects SVG, oversized file, spoofed signature before decoding',async()=>{
 const f=(body,type)=>new Blob([body],{type});
 for(const blob of [null,f('<svg/>','image/svg+xml'),f('not PNG','image/png'),f('not JPEG','image/jpeg'),f('not WEBP','image/webp'),f(new Uint8Array(10*1024*1024+1),'image/png')])await assert.rejects(localThumbnail(blob));
});
