#!/usr/bin/env python3
"""Read-only, pinned METS/EAD crosswalk preview. No RAC service requests."""
import argparse
import base64
import collections
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

API = 'https://api.github.com/repos/RockefellerArchiveCenter/data'
REFERENCE = Path('data/reference/mets-crosswalk-sample.json')
REFERENCE_SHA = '8ee0fe75c9e6b1ec04c9470fe682fba80964f50e5d3ee3dec7fdd05019a377ea'
INDEX = Path('data/snapshots/2026-12-18_090215328_UTC/global/online-inventory.json')
MAX_XML = 16 * 1024 * 1024
MAX_RESPONSE = 24 * 1024 * 1024
EXPECTED_AIDS = {'FA426.xml', 'FA058.xml', 'FA057.xml', 'FA386a.xml'}
METS_NS = {'http://www.loc.gov/METS/', 'https://www.loc.gov/METS/'}
MODS_NS = {'http://www.loc.gov/mods/v3', 'https://www.loc.gov/mods/v3'}
EAD_NS = 'urn:isbn:1-931666-22-9'
ASPACE = re.compile(r'/repositories/\d+/(?:archival_objects|resources)/\d+\Z')
URI = re.compile(r'/(?:objects|collections)/[A-Za-z0-9]+\Z')

def sha(b): return hashlib.sha256(b).hexdigest()
def git_sha(b): return hashlib.sha1(f'blob {len(b)}\0'.encode() + b).hexdigest()
def utc(): return dt.datetime.now(dt.timezone.utc).isoformat()
def dump(p, o): p.write_text(json.dumps(o, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
def oid(s):
    if not isinstance(s, str) or not re.fullmatch('[0-9a-f]{40}', s): raise ValueError('Invalid Git SHA')
    return s

def parse_xml(b):
    if len(b)>MAX_XML: raise ValueError('XML too large')
    flat=b.replace(b'\0',b'').upper()
    if b'<!DOCTYPE' in flat or b'<!ENTITY' in flat: raise ValueError('DTD/entities disallowed')
    return ET.fromstring(b)

def text(n): return ' '.join(''.join(n.itertext()).split()) if n is not None else ''
def unique(xs): return list(dict.fromkeys(x for x in xs if x))
def ns(tag): return tag[1:].split('}',1)[0] if tag.startswith('{') else ''
def local(tag): return tag.rsplit('}',1)[-1]

def normalize_aid(value):
    # Only spelling variants, no fuzzy or cross-collection matching.
    match=re.fullmatch(r'(FA[0-9]+[A-Za-z]*)(?:[.,]xml)?',value)
    if not match: raise ValueError('Unexpected finding aid identifier')
    return match.group(1)+'.xml'

def mets_metadata(raw):
    root=parse_xml(raw)
    if ns(root.tag) not in METS_NS or local(root.tag)!='mets': raise ValueError('Unexpected METS root')
    mods=[n for n in root.iter() if ns(n.tag) in MODS_NS and local(n.tag)=='mods']
    if len(mods)!=1: raise ValueError('Expected exactly one MODS description')
    m=mods[0]; q='{'+ns(m.tag)+'}'
    def one(values,label):
        vals=unique(values)
        if len(vals)!=1: raise ValueError('Ambiguous/missing '+label)
        return vals[0]
    def related(label):
        nodes=[n for n in m.findall(q+'relatedItem') if n.get('displayLabel')==label]
        if len(nodes)!=1: raise ValueError('Ambiguous/missing MODS '+label)
        return one([text(x) for x in nodes[0].findall(q+'identifier')],label+' identifier'),text(nodes[0].find(q+'name'))
    aid,resource=related('resource'); comp,ctitle=related('component')
    aid_raw=aid; aid=normalize_aid(aid_raw)
    return {'digital_id':one([text(x) for x in m.findall(q+'identifier') if x.get('type')=='local'],'local ID'),
            'finding_aid':aid,'finding_aid_raw':aid_raw,'resource_title':resource,'component_id':comp,'component_title':ctitle,
            'digital_title':text(m.find(q+'titleInfo/'+q+'title'))}

def load_reference(p):
    b=p.read_bytes()
    if sha(b)!=REFERENCE_SHA: raise ValueError('Reference SHA-256 mismatch')
    ref=json.loads(b); oid(ref['commit']); oid(ref['root_tree']); oid(ref['ead_tree'])
    rows=[]
    for r in ref['samples']:
        raw=base64.b64decode(r['xml_base64'],validate=True)
        if sha(raw)!=r['xml_sha256'] or git_sha(raw)!=oid(r['git_blob_sha']): raise ValueError('METS sample integrity mismatch')
        row=mets_metadata(raw); row.update({k:r[k] for k in ('path','xml_sha256','git_blob_sha')}); rows.append(row)
    if len(rows)!=16 or len({r['path'] for r in rows})!=16 or {r['finding_aid'] for r in rows}!=EXPECTED_AIDS: raise ValueError('Unexpected sample scope')
    return ref,rows

def dimes_uri(value):
    # Only explicit DIMES links, not historical Fedora or other service URLs.
    p=urllib.parse.urlsplit(value)
    if p.scheme in ('http','https') and p.netloc.lower()=='dimes.rockarch.org' and URI.fullmatch(p.path) and not p.query and not p.fragment:
        return p.path
    return None

# Reviewed exceptions for exact original blobs, never fuzzy matching.
EAD_HEADER_EXCEPTIONS = {'FA1274.xml': ('fbf31e3868809d28681f6d9f6ded975c6ea40351', 'FA1274.xmkl', None, '/repositories/2/resources/11983'),
 'FA1288.xml': ('8909f1bb747dcb88ff68be647a3e39901e1f6154', 'FA1288.xm', None, '/repositories/2/resources/12111'),
 'FA1379.xml': ('a5f3a114697ac29b8b8aa90db2a9ef4aefa29e7c', 'FA1379.xm', None, '/repositories/2/resources/13467'),
 'FA1501.xml': ('00f98f6c864d3d4ef111550097b4fd6cce0e0ef8', '1501.xml', None, '/repositories/2/resources/12867'),
 'FA1524.xml': ('b7db8b6a6acb628c6da3ff73475d4f8a38ff4647', '', None, '/repositories/2/resources/12903'),
 'FA1547.xml': ('c648b5019cb3fff748aad01a736a53e0ea6e9eff', '1547.xml', None, '/repositories/2/resources/12968'),
 'FA1685.xml': ('f168bb24918ef8f374d1dac4e48fa374286c137b', 'FA1685.xxml', None, '/repositories/2/resources/13139'),
 'FA1792.xml': ('9e95918f7ecc2ef33e1d874ad1857d2645ba377e', '', 'FA1792.xml', '/repositories/2/resources/13298'),
 'FA1958.xml': ('9f9a0167c8c93954f49aa95b2f35a65917db025b', 'FA1958,com', None, '/repositories/2/resources/13554'),
 'FA1959.xml': ('e85bebc70d6d12b9033d0a1a39e7d9db14fad837', 'FA1959.xm,', None, '/repositories/2/resources/13555'),
 'FA268.xml': ('8a7878305c560990eed272ec5f480fa0859b7427', '', None, '/repositories/2/resources/469'),
 'FA296.xml': ('b27c4c8f8f8dc643efd534b45159491e287f2e85', 'FA0296.xml', None, '/repositories/2/resources/497'),
 'FA358.xml': ('aa5caace395464e98aa6e387c906bd518bd3d51b', 'FA2358.xml', None, '/repositories/2/resources/557'),
 'FA557.xml': ('3b5a97d3432e2f625d7fb47265c16ed6bdada78a', 'FA557xml', None, '/repositories/2/resources/743')}

def ead_components(raw, aid, targets):
    root=parse_xml(raw)
    if root.tag!='{'+EAD_NS+'}ead': raise ValueError('Unexpected EAD2002 namespace')
    q='{'+EAD_NS+'}'
    header_node=root.find(q+'eadheader/'+q+'eadid')
    header=text(header_node)
    header_url=header_node.get('url') if header_node is not None else None
    arch=root.find(q+'archdesc')
    if arch is None: raise ValueError('Missing archdesc')
    unitids=unique(text(n) for n in arch.findall(q+'did/'+q+'unitid'))
    header_status='exact'
    if header!=aid:
        try: normalized=normalize_aid(header)
        except ValueError: normalized=None
        if normalized==aid and Path(aid).stem in unitids:
            header_status='normalized_with_root_unitid'
        else:
            resource_uris=unique(text(n) for n in arch.findall(q+'did/'+q+'unitid') if n.get('type')=='aspace_uri' and re.fullmatch(r'/repositories/\d+/resources/\d+',text(n)))
            expected=EAD_HEADER_EXCEPTIONS.get(aid)
            if (not expected or Path(aid).stem not in unitids or len(resource_uris)!=1 or
                    expected!=(git_sha(raw),header,header_url,resource_uris[0])):
                raise ValueError(f'EAD finding aid identity mismatch: expected {aid!r}, header {header!r}, root unitids {unitids!r}')
            header_status='reviewed_blob_exception'

    def comp(n): return ns(n.tag)==EAD_NS and re.fullmatch(r'c(?:\d{2})?',local(n.tag)) is not None
    def attrs(n): return dict(n.attrib)
    def own(n):
        did=n.find(q+'did')
        if did is None: return {'component_id':n.get('id'),'level':n.get('level'),'title':'','unitids':[],'dates':[],'containers':[],'dao_hrefs':[]}
        return {'component_id':n.get('id'),'level':n.get('level'),'title':text(did.find(q+'unittitle')),
                'unitids':[{'value':text(x),'attributes':attrs(x)} for x in did.findall(q+'unitid')],
                'dates':[{'value':text(x),'attributes':attrs(x)} for x in did.findall(q+'unitdate')],
                'containers':[{'value':text(x),'attributes':attrs(x)} for x in did.findall(q+'container')],
                'dao_hrefs':unique(v for x in did.iter() if local(x.tag) in ('dao','daoloc') and ns(x.tag)==EAD_NS for k,v in x.attrib.items() if k in ('{http://www.w3.org/1999/xlink}href','{https://www.w3.org/1999/xlink}href','href'))}
    matches=collections.defaultdict(list); count=0
    def walk(n,anc):
        nonlocal count
        if comp(n):
            count+=1; row=own(n)
            if row['component_id'] in targets:
                aspace=unique(u['value'] for u in row['unitids'] if u['attributes'].get('type')=='aspace_uri' and ASPACE.fullmatch(u['value']))
                row.update(ancestors=anc,aspace_uris=aspace,explicit_dimes_links=unique(dimes_uri(h) for h in row['dao_hrefs']))
                matches[row['component_id']].append(row)
            anc=anc+[{'component_id':row['component_id'],'level':row['level'],'title':row['title'],'unitids':row['unitids'],'containers':row['containers']}]
        for child in n:
            if child.tag!=q+'did': walk(child,anc)
    walk(arch,[own(arch)])
    return {'finding_aid':aid,'eadid_raw':header,'eadid_url':header_url,'eadid_status':header_status,'root_unitids':unitids,'component_count':count,'matches':dict(matches)}

def load_index(path):
    b=path.read_bytes(); o=json.loads(b)
    if o.get('kind')!='observed-online-inventory' or o.get('complete') is not True or o.get('assessment')!='numerically_reconciled': raise ValueError('DIMES index not reconciled')
    records=o['records']; by_uri={r['uri']:r for r in records}
    if len(by_uri)!=len(records) or len(records)!=o['reconciliation']['unique_records']: raise ValueError('DIMES inventory count mismatch')
    if any(not URI.fullmatch(u) or r.get('online') is not True for u,r in by_uri.items()): raise ValueError('Invalid DIMES inventory row')
    by_title=collections.defaultdict(list)
    for r in records: by_title[r['title']].append(r['uri'])
    return by_uri,by_title,{'path':str(path),'sha256':sha(b),'records':len(records),'started_utc':o.get('started_utc'),'finished_utc':o.get('finished_utc')}

def reconcile(rows,ead,by_uri,by_title):
    result=[]
    for r in rows:
        matches=ead[r['finding_aid']]['matches'].get(r['component_id'],[])
        status='exact' if len(matches)==1 else 'ambiguous' if matches else 'missing'
        e=matches[0] if status=='exact' else None
        titles=unique([r['digital_title'],r['component_title'],e['title'] if e else ''])
        candidates=sorted({u for t in titles for u in by_title.get(t,[])})
        explicit=sorted(set(e['explicit_dimes_links']) & by_uri.keys()) if e else []
        result.append(dict(r,ead_status=status,ead_matches=matches,explicit_dimes_inventory_links=explicit,
                           dimes_title_candidates=[{'uri':u,'title':by_uri[u]['title'],'collection_uris':by_uri[u].get('collection_uris',[])} for u in candidates],
                           dimes_status='explicit_link_evidence' if len(explicit)==1 else 'multiple_explicit_links' if explicit else 'unique_title_candidate' if len(candidates)==1 else 'ambiguous_title_candidates' if candidates else 'unresolved'))
    return result

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*a,**k): return None
class GitHub:
    def __init__(self,out,token): self.out=out; self.token=token; self.opener=urllib.request.build_opener(NoRedirect()); self.count=0; self.last=None
    def get(self,suffix,name):
        if self.count>=5: raise ValueError('Request budget exhausted')
        if self.last is not None: time.sleep(max(0,1-(time.monotonic()-self.last)))
        self.count+=1; row={'url':API+suffix,'started_utc':utc(),'status':None}
        h={'Accept':'application/vnd.github+json','X-GitHub-Api-Version':'2022-11-28','User-Agent':'rac-research-toolkit-ead-crosswalk'}
        if self.token: h['Authorization']='Bearer '+self.token
        try:
            with self.opener.open(urllib.request.Request(row['url'],headers=h),timeout=90) as r:
                row['status']=r.status; b=r.read(MAX_RESPONSE+1)
            if len(b)>MAX_RESPONSE: raise ValueError('Response too large')
            (self.out/name).write_bytes(b); row.update(file=name,bytes=len(b),sha256=sha(b)); return json.loads(b)
        except urllib.error.HTTPError as e:
            row.update(status=e.code,retry_after=e.headers.get('Retry-After')); e.close(); raise RuntimeError(f'GitHub HTTP {e.code}; stopped without retry') from None
        except Exception as e: row['error']=type(e).__name__; raise
        finally:
            self.last=time.monotonic(); row['finished_utc']=utc()
            with (self.out/'requests.jsonl').open('a',encoding='utf-8') as f: f.write(json.dumps(row)+'\n')

def get_ead(api,ref,rows,out):
    tree=api.get('/git/trees/'+ref['ead_tree'],'ead-tree.json')
    if tree.get('sha')!=ref['ead_tree'] or tree.get('truncated') is not False: raise ValueError('EAD tree identity/truncation failure')
    entries={}
    for e in tree['tree']:
        if e['path'] in EXPECTED_AIDS:
            if e['path'] in entries or e['type']!='blob' or e.get('mode') not in ('100644','100755') or type(e['size']) is not int or not 0<e['size']<=MAX_XML: raise ValueError('Invalid EAD entry')
            entries[e['path']]=e
    if set(entries)!=EXPECTED_AIDS: raise ValueError('Missing expected EAD')
    result={}
    for aid,e in sorted(entries.items()):
        obj=api.get('/git/blobs/'+oid(e['sha']),aid+'.blob.json')
        if obj.get('sha')!=e['sha'] or obj.get('encoding')!='base64': raise ValueError('Blob identity/encoding mismatch')
        raw=base64.b64decode(''.join(obj['content'].split()),validate=True)
        if len(raw)!=e['size'] or len(raw)!=obj.get('size') or git_sha(raw)!=e['sha']: raise ValueError('Blob integrity mismatch')
        (out/aid).write_bytes(raw)
        r=ead_components(raw,aid,{x['component_id'] for x in rows if x['finding_aid']==aid})
        r.update(git_blob_sha=e['sha'],xml_sha256=sha(raw),bytes=len(raw)); result[aid]=r
        dump(out/'ead-observations.json',result)
    return result

def render(out,s,rows):
    def esc(x): return str(x).replace('|','\\|').replace('\n',' ')
    lines=['# RAC EAD/METS Crosswalk Preview','',f"Status: **{s['status']}**",f"Source commit: `{s.get('commit','unknown')}`",f"Started UTC: {s['started_utc']}",f"GitHub requests: {s.get('requests',0)}; direct RAC requests: 0.",'',
           'METS/EAD identity is based on exact component ID within the referenced finding aid. Title-only DIMES candidates are NOT identity matches. Stored historical links were not accessed.','']
    if s.get('error'): lines += ['Error: '+esc(s['error']),'']
    if rows:
        lines += ['| Finding aid | METS title | EAD ID match | ArchivesSpace URI | Containers (own component) | DIMES status |','|---|---|---|---|---|---|']
        for r in rows:
            e=r['ead_matches'][0] if r['ead_status']=='exact' else {}
            lines.append('| '+' | '.join(map(esc,[r['finding_aid'],r['digital_title'],r['ead_status'],', '.join(e.get('aspace_uris',[])),', '.join(x['attributes'].get('type','')+' '+x['value'] for x in e.get('containers',[])),r['dimes_status']]))+' |')
        lines += ['', '## Counts', '', '![Crosswalk evidence levels](crosswalk-evidence.svg)','', 'Counts are sample observations, not archive-wide coverage. See crosswalk.json for candidates and full hierarchy.']
        root=ET.Element('svg',{'xmlns':'http://www.w3.org/2000/svg','viewBox':'0 0 760 278','role':'img','aria-label':'Crosswalk evidence levels'})
        def el(t,a,txt=None): n=ET.SubElement(root,t,a); n.text=txt; return n
        el('rect',{'width':'760','height':'278','fill':'#ffffff'}); el('text',{'x':'24','y':'29','font-size':'20','font-family':'sans-serif','fill':'#172b42'},'Crosswalk evidence levels (METS sample)')
        vals=[('Exact EAD component ID',sum(r['ead_status']=='exact' for r in rows)),('Exact EAD + unique ArchivesSpace URI',sum(r['ead_status']=='exact' and len(r['ead_matches'][0]['aspace_uris'])==1 for r in rows)),('Explicit DIMES link in observed index',sum(r['dimes_status']=='explicit_link_evidence' for r in rows)),('Title-only unique DIMES candidate',sum(r['dimes_status']=='unique_title_candidate' for r in rows))]
        for i,(label,v) in enumerate(vals):
            y=58+i*43; el('text',{'x':'24','y':str(y),'font-size':'13','font-family':'sans-serif','fill':'#172b42'},label);el('rect',{'x':'24','y':str(y+7),'width':'580','height':'13','fill':'#e4e9ef','rx':'3'});el('rect',{'x':'24','y':str(y+7),'width':str(580*v/len(rows)),'height':'13','fill':'#207c68' if i<2 else '#356aa0' if i==2 else '#aa6718','rx':'3'});el('text',{'x':'620','y':str(y+18),'font-size':'13','font-family':'sans-serif','fill':'#172b42'},f'{v}/{len(rows)}')
        el('text',{'x':'24','y':'245','font-size':'11','font-family':'sans-serif','fill':'#43556a'},'Source: RAC public EAD/METS export | '+s['started_utc'][:10]+' | commit '+s['commit'][:12]);el('text',{'x':'24','y':'262','font-size':'11','font-family':'sans-serif','fill':'#43556a'},'Title-only matches are unverified candidates; sample only.')
        ET.ElementTree(root).write(out/'crosswalk-evidence.svg',encoding='utf-8',xml_declaration=True)
        s['svg_sha256']=sha((out/'crosswalk-evidence.svg').read_bytes())
    (out/'report.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')

def main():
    p=argparse.ArgumentParser();p.add_argument('--reference',type=Path,default=REFERENCE);p.add_argument('--index',type=Path,default=INDEX);p.add_argument('--out',type=Path,default=Path('ead-crosswalk'));a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=False);s={'status':'partial','started_utc':utc()};rows=[];api=GitHub(a.out,os.getenv('GH_TOKEN',''))
    try:
        ref,samples=load_reference(a.reference);s.update(commit=ref['commit'],ead_tree=ref['ead_tree'],reference_sha256=REFERENCE_SHA,source_artifact=ref['source_artifact']);by_uri,by_title,idx=load_index(a.index);s['dimes_index']=idx
        ead=get_ead(api,ref,samples,a.out);rows=reconcile(samples,ead,by_uri,by_title);dump(a.out/'crosswalk.json',rows)
        s.update(status='complete',sample_count=len(rows),ead_status=dict(collections.Counter(r['ead_status'] for r in rows)),dimes_status=dict(collections.Counter(r['dimes_status'] for r in rows)),ead_files=len(ead))
    except Exception as e:
        s['error']=str(e); print('Crosswalk stopped: '+str(e),file=sys.stderr)
    finally:
        s.update(requests=api.count,finished_utc=utc());render(a.out,s,rows);dump(a.out/'summary.json',s)
    return 0 if s['status']=='complete' else 1
if __name__=='__main__': sys.exit(main())
