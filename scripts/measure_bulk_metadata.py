#!/usr/bin/env python3
"""Pinned public Git metadata only. No RAC service or asset URL access."""
import argparse
import collections
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

import measure_mets_metadata as mets
import measure_ead_crosswalk as cw

REMOTE = 'https://github.com/RockefellerArchiveCenter/data.git'
COMMIT = '70e53b6748e7b206585fa25be6c5be265ff9cb5d'
EXPECTED = {'mets': ('4261f4fb5f83837f059bea4b9b398e00526cbcdc', 23106, 96497178),
            'ead': ('5b90d2d99aa728a1b2356df5a8f223d4d2114d81', 1250, 444055453)}
MAX_XML = 16*1024*1024

def utc(): return dt.datetime.now(dt.timezone.utc).isoformat()
def sha(b): return hashlib.sha256(b).hexdigest()
def dump(p, o): p.write_text(json.dumps(o, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
def fingerprint():
    return sha(b''.join(Path(x).read_bytes() for x in (__file__, mets.__file__, cw.__file__)))

def git(repo, args, log):
    t=time.monotonic(); env=dict(os.environ, GIT_TERMINAL_PROMPT='0', GIT_LFS_SKIP_SMUDGE='1')
    p=subprocess.run(['git','-C',str(repo),'-c','protocol.version=2','-c','core.hooksPath=/dev/null','-c','core.autocrlf=false',*args],capture_output=True,env=env,timeout=900)
    err=p.stderr.decode('utf-8','replace')
    with log.open('a',encoding='utf-8') as f:
        f.write(json.dumps({'args':args,'elapsed_seconds':round(time.monotonic()-t,3),'returncode':p.returncode,'stderr':err[-6000:]})+'\n')
    if p.returncode or 'filtering not recognized' in err.lower() or 'filtering not supported' in err.lower():
        raise RuntimeError('Git operation failed or filter unsupported: '+args[0]+': '+err[-600:])
    return p.stdout

def tree_entries(raw, scope):
    rows={}
    for line in raw.split(b'\0'):
        if not line: continue
        head,path=line.split(b'\t',1); mode,kind,oid=head.decode('ascii').split(); path=path.decode('utf-8')
        if mode!='100644' or kind!='blob' or not re.fullmatch('[0-9a-f]{40}',oid) or not re.fullmatch(re.escape(scope)+r'/[A-Za-z0-9_.-]+\.xml',path):
            raise ValueError('Unexpected tree entry: '+path)
        if path in rows: raise ValueError('Duplicate path: '+path)
        rows[path]=oid
    return rows

def acquire(repo, out, scopes, remote=REMOTE, commit=COMMIT, expected=EXPECTED):
    repo.mkdir(parents=True,exist_ok=False); log=out/'git-operations.jsonl'
    def g(*args): return git(repo,list(args),log)
    g('init','--quiet'); g('remote','add','origin',remote)
    g('config','remote.origin.promisor','true'); g('config','remote.origin.partialclonefilter','blob:none')
    g('fetch','--no-tags','--depth=1','--filter=blob:none','origin',commit)
    if g('rev-parse','FETCH_HEAD').decode().strip()!=commit: raise ValueError('Fetched commit mismatch')
    entries={}
    for scope in scopes:
        if g('rev-parse','FETCH_HEAD:'+scope).decode().strip()!=expected[scope][0]: raise ValueError('Pinned tree mismatch: '+scope)
        rows=tree_entries(g('ls-tree','-r','-z','FETCH_HEAD','--',scope),scope)
        if len(rows)!=expected[scope][1]: raise ValueError('Tree count mismatch: '+scope)
        entries.update(rows)
    g('sparse-checkout','set','--no-cone',*('/'+s+'/' for s in scopes))
    g('checkout','--detach','--no-recurse-submodules',commit)
    if g('rev-parse','HEAD').decode().strip()!=commit: raise ValueError('Checkout identity mismatch')
    dump(out/'git-inventory.json',{'commit':commit,'trees':{s:expected[s][0] for s in scopes},'entries':entries})
    return entries

def verified(repo,path,oid):
    p=repo/path
    if p.is_symlink() or p.parent.is_symlink() or not p.is_file(): raise ValueError('Missing or unsafe file: '+path)
    if p.stat().st_size>MAX_XML: raise ValueError('XML size limit exceeded: '+path)
    raw=p.read_bytes()
    if cw.git_sha(raw)!=oid: raise ValueError('Git blob mismatch: '+path)
    return raw

def observe(raw):
    result={'observation':mets.xml_observation(raw,set()),'identity':None,'identity_error':None}
    try: result['identity']=cw.mets_metadata(raw)
    except ValueError as e: result['identity_error']=str(e)
    return result

def cache_open(path, fp):
    db=sqlite3.connect(path)
    db.execute('CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL)')
    db.execute('CREATE TABLE IF NOT EXISTS observations (blob TEXT PRIMARY KEY, payload TEXT NOT NULL)')
    old=db.execute("SELECT value FROM metadata WHERE key='parser_sha256'").fetchone()
    if old and old[0]!=fp: db.close(); raise ValueError('Cache parser fingerprint mismatch')
    db.execute("INSERT OR IGNORE INTO metadata VALUES ('parser_sha256',?)",(fp,)); db.commit()
    return db

def summarize_obs(obs, counts):
    counts['parsed_mets']+=1
    for k in ('SIZE','MIMETYPE','CHECKSUM','CHECKSUMTYPE','CREATED'):
        if any(f['attributes'].get(k) for f in obs['files']): counts['mets_'+k]+=1
    for k in ('size','formatName','messageDigest'):
        if any(p['values'].get(k) for p in obs['premis_characteristics']): counts['premis_'+k]+=1
    counts['file_elements']+=len(obs['files'])
    counts['location_references']+=len(obs['locations'])
    if obs['locations']: counts['with_location']+=1
    if obs['struct_maps']: counts['with_structmap']+=1

# Reviewed byte edits limited to the exact original Git blobs from run 50294387164.
# These are local derived copies; the original checkout and source bytes stay unchanged.
EAD_XML_REPAIRS = {
    'FA1394.xml': ('76447d145f073929768b2c6c0da4752ea67ed685', [
        (b'2017:067</extref>', b'2017:067', 'Remove unmatched closing extref tag; no link invented.'),
    ]),
    'FA657.xml': ('06538cc5555e2ef53a5abe492136e557d72cc764', [
        (b'\nSegment 4. Period Sketch', b'\n<p>Segment 4. Period Sketch', 'Insert missing opening paragraph tag.'),
        (b'\n  </bioghist>\n  <bioghist id="eb8757e4c403a635a546ccf9bb644659">', b'</p>\n  </bioghist>\n  <bioghist id="eb8757e4c403a635a546ccf9bb644659">', 'Insert missing closing paragraph tag.'),
        (b'\nSegment 2.  Period Sketch', b'\n<p>Segment 2.  Period Sketch', 'Insert missing opening paragraph tag.'),
        (b'\n  </bioghist>\n  <bioghist id="2d21bdd7fe1a180727016d1f2d323851">', b'</p>\n  </bioghist>\n  <bioghist id="2d21bdd7fe1a180727016d1f2d323851">', 'Insert missing closing paragraph tag.'),
    ]),
}

def prepare_ead(raw, aid):
    if aid not in EAD_XML_REPAIRS:
        return raw, None  # strict parse in ead_components below
    try:
        cw.parse_xml(raw)
        return raw, None
    except ET.ParseError as exc:
        rule=EAD_XML_REPAIRS.get(aid)
        if not rule or cw.git_sha(raw)!=rule[0]: raise
        original_error=str(exc)
    derived=raw; edits=[]
    for old,new,reason in rule[1]:
        if derived.count(old)!=1: raise ValueError('Repair anchor not unique: '+aid)
        offset=derived.index(old)
        derived=derived.replace(old,new,1)
        edits.append({'offset_before_edit':offset,'old':old.decode('utf-8'),'new':new.decode('utf-8'),'reason':reason})
    cw.parse_xml(derived)  # strict reparse, no generic recovery
    return derived, {'finding_aid':aid,'source_git_blob_sha':cw.git_sha(raw),'source_sha256':sha(raw),
                     'derived_sha256':sha(derived),'original_parse_error':original_error,'edits':edits,
                     'original_file':'repaired-ead/original/'+aid,'derived_file':'repaired-ead/derived/'+aid}

def analyze(repo,out,entries,expected,cache_input=None):
    fp=fingerprint(); db=cache_open(out/'mets-parse-cache.sqlite',fp); prior=None
    if cache_input:
        # Explicit trusted local cache only. Never fetch cache or accept untrusted artifact automatically.
        prior=sqlite3.connect(cache_input.resolve().as_uri()+'?mode=ro',uri=True)
        if prior.execute('PRAGMA quick_check').fetchone()!=('ok',) or prior.execute("SELECT value FROM metadata WHERE key='parser_sha256'").fetchone()!=(fp,):
            raise ValueError('Input cache integrity/fingerprint mismatch')
    counts=collections.Counter({k:0 for k in ('mets_verified','parsed_mets','mets_parse_errors','identity_unresolved','with_crosswalk_identifiers','cache_hits','cache_misses','file_elements','location_references','with_location','with_structmap','mets_SIZE','mets_MIMETYPE','mets_CHECKSUM','mets_CHECKSUMTYPE','mets_CREATED','premis_size','premis_formatName','premis_messageDigest')}); totals=collections.Counter(); errors=[]; ids=collections.Counter(); crosswalk_ids=collections.Counter(); target=collections.defaultdict(set); identities=[]
    with (out/'mets-observations.jsonl').open('w',encoding='utf-8') as f:
        for path,oid in sorted(entries.items()):
            if not path.startswith('mets/'): continue
            raw=verified(repo,path,oid); totals['mets']+=len(raw); counts['mets_verified']+=1
            row={'path':path,'git_blob_sha':oid,'xml_sha256':sha(raw),'bytes':len(raw)}
            try:
                found=prior.execute('SELECT payload FROM observations WHERE blob=?',(oid,)).fetchone() if prior else None
                if found: result=json.loads(found[0]); counts['cache_hits']+=1
                else: result=observe(raw); counts['cache_misses']+=1
                db.execute('INSERT OR REPLACE INTO observations VALUES (?,?)',(oid,json.dumps(result,ensure_ascii=False,separators=(',',':'))))
                row.update(result); summarize_obs(result['observation'],counts)
                local_ids={i['text'] for i in result['observation']['identifiers'] if i['attributes'].get('type')=='local' and i['text']}
                ids.update(local_ids)
                if len(local_ids)!=1: counts['mets_local_id_missing_or_ambiguous']+=1
                ident=result['identity']
                if ident:
                    counts['with_crosswalk_identifiers']+=1; crosswalk_ids[ident['digital_id']]+=1
                    if ident['finding_aid']!=ident['finding_aid_raw']: counts['mets_aid_normalized']+=1
                    target[ident['finding_aid']].add(ident['component_id']); identities.append((path,ident))
                else: counts['identity_unresolved']+=1
            except (ValueError,ET.ParseError) as e:
                row['error']=str(e); errors.append({'path':path,'error':str(e)}); counts['mets_parse_errors']+=1
            f.write(json.dumps(row,ensure_ascii=False,separators=(',',':'))+'\n')
    db.commit(); db.close()
    if prior: prior.close()
    counts['unique_digital_ids']=len(ids); counts['duplicate_digital_id_values']=sum(v>1 for v in ids.values())
    counts['unique_crosswalk_digital_ids']=len(crosswalk_ids); counts.setdefault('mets_aid_normalized',0); counts.setdefault('mets_local_id_missing_or_ambiguous',0)
    counts['referenced_finding_aids']=len(target); counts['unique_aid_component_pairs']=sum(map(len,target.values()))
    dump(out/'referenced-finding-aids.json',{k:sorted(v) for k,v in sorted(target.items())})
    ead_results={}; ead_source={}; ead_counts=[]; repairs=[]
    if 'ead' in expected:
        counts.update({k:0 for k in ('ead_verified','ead_parsed','ead_components','ead_file_item_components','ead_parse_errors','crosswalk_exact','crosswalk_ambiguous','crosswalk_missing_or_unparsed','crosswalk_aid_absent','crosswalk_aid_unparsed','crosswalk_component_missing','ead_header_normalized','ead_header_reviewed_exceptions','ead_repaired','ead_original_xml_parse_errors','ead_components_from_repaired','ead_file_item_components_from_repaired')})
        with (out/'ead-matched-components.jsonl').open('w',encoding='utf-8') as f:
            for path,oid in sorted(entries.items()):
                if not path.startswith('ead/'): continue
                raw=verified(repo,path,oid); totals['ead']+=len(raw); counts['ead_verified']+=1; aid=Path(path).name
                try:
                    working,repair=prepare_ead(raw,aid)
                    parsed_sha=sha(working)
                    result=cw.ead_components(working,aid,target.get(aid,set()))
                    # Count levels separately; no assumption that file/item equals DIMES object.
                    root=cw.parse_xml(working); levels=collections.Counter((n.get('level') or '(unspecified)') for n in root.iter() if cw.ns(n.tag)==cw.EAD_NS and re.fullmatch(r'c(?:\d{2})?',cw.local(n.tag)))
                    if sum(levels.values())!=result['component_count']: raise ValueError('EAD component count disagreement')
                    counts['ead_parsed']+=1; counts['ead_components']+=result['component_count']; counts['ead_file_item_components']+=levels['file']+levels['item']
                    if repair:
                        for key,content in [('original_file',raw),('derived_file',working)]:
                            dest=out/repair[key]; dest.parent.mkdir(parents=True,exist_ok=True); dest.write_bytes(content)
                        repairs.append(repair); counts['ead_repaired']+=1; counts['ead_original_xml_parse_errors']+=1
                        counts['ead_components_from_repaired']+=result['component_count']; counts['ead_file_item_components_from_repaired']+=levels['file']+levels['item']
                    ead_counts.append({'finding_aid':aid,'blob_sha':oid,'xml_sha256':sha(raw),'components':result['component_count'],'levels':dict(levels),'xml_status':'derived_repair' if repair else 'original','parsed_xml_sha256':parsed_sha,**{k:result[k] for k in ('eadid_raw','eadid_url','eadid_status','root_unitids')}})
                    if result['eadid_status']=='normalized_with_root_unitid': counts['ead_header_normalized']+=1
                    if result['eadid_status']=='reviewed_blob_exception': counts['ead_header_reviewed_exceptions']+=1
                    ead_results[aid]={k:len(v) for k,v in result['matches'].items()}
                    ead_source[aid]='derived_repair' if repair else 'original'
                    for component, matches in result['matches'].items():
                        # Keep full own and ancestor context only for METS-linked components.
                        f.write(json.dumps({'finding_aid':aid,'git_blob_sha':oid,'component_id':component,'xml_status':'derived_repair' if repair else 'original','parsed_xml_sha256':parsed_sha,'matches':matches},ensure_ascii=False,separators=(',',':'))+'\n')
                except (ValueError,ET.ParseError) as e:
                    # Save original invalid XML for offline diagnosis, without changing its bytes.
                    if isinstance(e,ET.ParseError): counts['ead_original_xml_parse_errors']+=1
                    failed=out/'failed-ead'; failed.mkdir(exist_ok=True)
                    (failed/aid).write_bytes(raw)
                    errors.append({'path':path,'error':str(e),'error_type':type(e).__name__,'git_blob_sha':oid,'xml_sha256':sha(raw),'raw_file':'failed-ead/'+aid}); counts['ead_parse_errors']+=1
                    print(f'EAD excluded: {path}: {e}',file=sys.stderr)
        dump(out/'ead-counts.json',ead_counts)
        dump(out/'ead-repairs.json',repairs)
        with (out/'crosswalk-status.jsonl').open('w',encoding='utf-8') as f:
            for path,i in identities:
                n=ead_results.get(i['finding_aid'],{}).get(i['component_id'],0)
                status='exact' if n==1 else 'ambiguous' if n>1 else 'missing_or_unparsed'
                counts['crosswalk_'+status]+=1
                reason=None
                if status=='missing_or_unparsed':
                    reason='aid_absent' if 'ead/'+i['finding_aid'] not in entries else 'aid_unparsed' if i['finding_aid'] not in ead_results else 'component_missing'
                    counts['crosswalk_'+reason]+=1
                f.write(json.dumps({'mets_path':path,**i,'ead_status':status,'ead_missing_reason':reason,'ead_xml_status':ead_source.get(i['finding_aid'])},ensure_ascii=False,separators=(',',':'))+'\n')
    for scope,(_,count,size) in expected.items():
        if counts[scope+'_verified']!=count or totals[scope]!=size: raise ValueError('Verified count/size mismatch: '+scope)
    dump(out/'parse-errors.json',errors)
    return dict(counts),dict(totals),fp

def render(out,s):
    c=s.get('counts',{}); n=c.get('parsed_mets',0)
    lines=['# RAC bulk metadata preview','',f"Status: **{s['status']}**",f"Source commit: `{s['commit']}`",f"Started UTC: {s['started_utc']}",'','No requests to RAC services; public Git metadata only. No PDF or manifest downloads.','']
    if s.get('error'): lines+=['Error: '+s['error'].replace('\n',' '),'']
    lines+=['| Metric | Value |','|---|---:|']+[f'| {k} | {v:,} |' for k,v in sorted(c.items())]
    lines+=['','XML sizes are not digital asset sizes. PREMIS size is export metadata, not a verified public PDF Content-Length. Structure maps are not scan page counts. EAD components are not physical documents. METS/EAD exact ID matches do not establish DIMES identity or online availability.']
    if c.get('ead_repaired',0):
        lines+=['', 'EAD totals include explicitly documented derived XML repairs. Original bytes, derived bytes, exact edits and both hashes are saved; see ead-repairs.json. Original XML is not claimed to be valid. Components from repaired copies are reported separately.']
    if n:
        vals=[('METS file location',c.get('with_location',0)),('Crosswalk identifiers',c.get('with_crosswalk_identifiers',0)),('METS SIZE',c.get('mets_SIZE',0)),('PREMIS size',c.get('premis_size',0)),('PREMIS format',c.get('premis_formatName',0)),('PREMIS digest',c.get('premis_messageDigest',0))]
        svg=ET.Element('svg',{'xmlns':'http://www.w3.org/2000/svg','viewBox':'0 0 820 350','role':'img','aria-label':'METS metadata field availability'})
        def el(tag,a,txt=None): x=ET.SubElement(svg,tag,a); x.text=txt
        def label(x,y,t,size=13): el('text',{'x':str(x),'y':str(y),'font-size':str(size),'font-family':'sans-serif','fill':'#172b42'},t)
        el('rect',{'width':'820','height':'350','fill':'#fff'}); label(24,30,'METS metadata field availability',22)
        for j,(k,v) in enumerate(vals):
            y=65+j*39; label(24,y,k); el('rect',{'x':'220','y':str(y-13),'width':'450','height':'16','rx':'3','fill':'#e4e9ef'}); el('rect',{'x':'220','y':str(y-13),'width':str(450*v/n),'height':'16','rx':'3','fill':'#207c68' if j<2 else '#356aa0'}); label(685,y,f'{v:,}/{n:,}')
        label(24,313,'Source: RAC public METS export | '+s['commit'][:12]+' | '+s['started_utc'][:10],11); label(24,331,'Field presence among parsed XML files; not verified digital file properties.',11)
        folder=out/'assets'/s['started_utc'].replace(':','').replace('+','_')/'v1'; folder.mkdir(parents=True,exist_ok=False); chart=folder/'mets-field-coverage.svg'; ET.ElementTree(svg).write(chart,encoding='utf-8',xml_declaration=True)
        s['svg']={'path':chart.relative_to(out).as_posix(),'sha256':sha(chart.read_bytes())}; lines+=['',f"![METS metadata field coverage]({s['svg']['path']})"]
    (out/'report.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')

def main():
    p=argparse.ArgumentParser(); p.add_argument('--out',type=Path,default=Path('bulk-metadata')); p.add_argument('--checkout',type=Path,required=True); p.add_argument('--include-ead',action='store_true'); p.add_argument('--reuse-cache',type=Path); a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=False); s={'status':'partial','commit':COMMIT,'started_utc':utc(),'include_ead':a.include_ead}; scopes=['mets','ead'] if a.include_ead else ['mets']; expected={k:EXPECTED[k] for k in scopes}
    try:
        entries=acquire(a.checkout,a.out,scopes); s['checkout_complete']=True
        c,t,fp=analyze(a.checkout,a.out,entries,expected,a.reuse_cache); s.update(counts=c,xml_bytes=t,parser_sha256=fp,status='complete_with_parse_errors' if c.get('mets_parse_errors',0) or c.get('ead_parse_errors',0) else 'complete_with_documented_repairs' if c.get('ead_repaired',0) else 'complete')
    except Exception as e:
        s['error']=str(e); print('Bulk metadata stopped: '+str(e),file=sys.stderr)
    finally:
        s['finished_utc']=utc(); s['git_pack_bytes_on_disk']=sum(p.stat().st_size for p in (a.checkout/'.git/objects/pack').glob('*.pack'))
        render(a.out,s); dump(a.out/'summary.json',s)
        dump(a.out/'artifact-sha256.json',{p.relative_to(a.out).as_posix():sha(p.read_bytes()) for p in sorted(a.out.rglob('*')) if p.is_file() and p.name!='artifact-sha256.json'})
    print('Bulk metadata status:',s['status']); print(json.dumps(s.get('counts',{}),sort_keys=True)); return 0 if s['status'] in ('complete','complete_with_documented_repairs') else 1

if __name__=='__main__': sys.exit(main())
