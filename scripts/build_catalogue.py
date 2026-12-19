#!/usr/bin/env python3
"""Pinned RAC public metadata catalogue. No RAC service requests or private input."""
import argparse
import collections
import datetime as dt
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import sys
import time
import xml.etree.ElementTree as ET

import measure_bulk_metadata as bulk
import measure_ead_crosswalk as cw

Q = '{'+cw.EAD_NS+'}'
SCHEMA = '1'
BASELINE = {'components':682394,'file_item':654702,'resources':1250,'mets':23106,
            'mets_exact':23083,'distinct_linked_components':22809,'repaired_resources':2}
NOTES = ('scopecontent','bioghist','arrangement','controlaccess','abstract','odd','relatedmaterial',
         'separatedmaterial','altformavail','bibliography','acqinfo','custodhist','processinfo',
         'originalsloc','phystech','prefercite','otherfindaid','appraisal','accruals','physdesc','langmaterial','note')
SCHEMA_SQL = '''
PRAGMA foreign_keys=ON;
CREATE TABLE meta(key TEXT PRIMARY KEY,value TEXT NOT NULL);
CREATE TABLE findings(aid TEXT PRIMARY KEY,blob TEXT NOT NULL,raw_sha256 TEXT NOT NULL,parsed_sha256 TEXT NOT NULL,xml_status TEXT NOT NULL,header_status TEXT NOT NULL,header_raw TEXT NOT NULL,component_count INTEGER NOT NULL);
CREATE TABLE nodes(id INTEGER PRIMARY KEY, aid TEXT NOT NULL REFERENCES findings(aid), parent_id INTEGER REFERENCES nodes(id), kind TEXT NOT NULL, component_id TEXT, level TEXT NOT NULL, title TEXT NOT NULL, hierarchy TEXT NOT NULL, description TEXT NOT NULL, terms TEXT NOT NULL, access_notes TEXT NOT NULL, use_notes TEXT NOT NULL, date_text TEXT NOT NULL, year_start INTEGER, year_end INTEGER, aspace_uri TEXT, signature TEXT NOT NULL, box_text TEXT NOT NULL, folder_text TEXT NOT NULL, raw_fields TEXT NOT NULL, dimes_links TEXT NOT NULL);
CREATE TABLE containers(node_id INTEGER NOT NULL REFERENCES nodes(id),source_id INTEGER NOT NULL REFERENCES nodes(id),type TEXT NOT NULL,value TEXT NOT NULL);
CREATE TABLE digital_objects(path TEXT PRIMARY KEY,blob TEXT NOT NULL,digital_id TEXT NOT NULL,aid TEXT,component_id TEXT,aid_raw TEXT,title TEXT NOT NULL,status TEXT NOT NULL,node_id INTEGER REFERENCES nodes(id));
CREATE INDEX node_pair ON nodes(aid,component_id);
CREATE INDEX node_parent ON nodes(parent_id);
CREATE INDEX node_aspace ON nodes(aspace_uri);
CREATE INDEX node_level ON nodes(level);
CREATE INDEX node_dates ON nodes(year_start,year_end);
CREATE INDEX container_lookup ON containers(type,value,node_id);
CREATE INDEX digital_node ON digital_objects(node_id);
CREATE VIRTUAL TABLE catalogue_fts USING fts5(title,hierarchy,description,terms,signature,date_text,content='nodes',content_rowid='id',tokenize='unicode61 remove_diacritics 2');
'''

def dump(path,obj): bulk.dump(path,obj)
def compact(obj): return json.dumps(obj,ensure_ascii=False,separators=(',',':'))
def year_bounds(dates):
    # Only explicit machine-readable YYYY or ISO YYYY-MM[-DD], closed intervals.
    years=[]
    for d in dates:
        val=d['attributes'].get('normal','')
        parts=val.split('/')
        if len(parts) not in (1,2): continue
        parsed=[]
        for p in parts:
            if not re.fullmatch(r'\d{4}(?:-\d{2}(?:-\d{2})?)?',p): break
            try:
                year=int(p[:4]); dt.date.fromisoformat(p if len(p)==10 else p+'-01' if len(p)==7 else p+'-01-01')
            except ValueError: break
            parsed.append(year)
        if len(parsed)==len(parts) and parsed==sorted(parsed): years.extend(parsed)
    return (min(years),max(years)) if years else (None,None)

def fields(n,tag): return [{'value':cw.text(x),'attributes':dict(x.attrib)} for x in n.findall(Q+tag)] if n is not None else []
def explicit_dimes(hrefs):
    links=[]
    for value in hrefs:
        try: link=cw.dimes_uri(value)
        except ValueError: continue  # preserve malformed original href in raw_fields
        if link: links.append(link)
    return cw.unique(links)

def own(n):
    did=n.find(Q+'did')
    def texts(tag): return '\n'.join(cw.text(x) for x in n.findall(Q+tag) if cw.text(x))
    ids=fields(did,'unitid'); dates=fields(did,'unitdate'); containers=fields(did,'container')
    aspace=cw.unique(x['value'] for x in ids if x['attributes'].get('type')=='aspace_uri' and cw.ASPACE.fullmatch(x['value']))
    notes={tag:texts(tag) for tag in NOTES if n.find(Q+tag) is not None}
    if did is not None:
        for tag in ('abstract','physdesc','langmaterial','note','origination','repository'):
            val='\n'.join(cw.text(x) for x in did.findall(Q+tag) if cw.text(x))
            if val: notes['did/'+tag]=val
    hrefs=cw.unique(v for x in did.iter() if cw.ns(x.tag)==cw.EAD_NS and cw.local(x.tag) in ('dao','daoloc') for k,v in x.attrib.items() if k in ('{http://www.w3.org/1999/xlink}href','{https://www.w3.org/1999/xlink}href','href')) if did is not None else []
    return {'title':cw.text(did.find(Q+'unittitle')) if did is not None else '', 'ids':ids,'dates':dates,'containers':containers,
            'aspace_uris':aspace,'notes':notes,'access':texts('accessrestrict'),'use':texts('userestrict'),'dao_hrefs':hrefs}

def insert_ead(db,raw,aid,blob):
    working,repair=bulk.prepare_ead(raw,aid)
    validated=cw.ead_components(working,aid,set())
    root=cw.parse_xml(working); arch=root.find(Q+'archdesc')
    db.execute('INSERT INTO findings VALUES (?,?,?,?,?,?,?,?)',(aid,blob,bulk.sha(raw),bulk.sha(working),'derived_repair' if repair else 'original',validated['eadid_status'],validated['eadid_raw'],validated['component_count']))
    levels=collections.Counter(); count=0
    def walk(n,parent,titles,inherited,is_root=False):
        nonlocal count
        component=cw.ns(n.tag)==cw.EAD_NS and re.fullmatch(r'c(?:\d{2})?',cw.local(n.tag)) is not None
        if component or is_root:
            o=own(n); level=n.get('level') or '(unspecified)'; ys,ye=year_bounds(o['dates']); kind='resource' if is_root else 'component'
            if component: count+=1; levels[level]+=1
            # Nearest explicit container values by type, with original source row preserved.
            effective=dict(inherited); own_by_type=collections.defaultdict(list)
            for x in o['containers']:
                typ=x['attributes'].get('type','').lower()
                if typ and x['value']: own_by_type[typ].append(x['value'])
            for typ,vals in own_by_type.items(): effective[typ]=[(None,v) for v in cw.unique(vals)]
            signature=' '.join([aid]+[x['value'] for x in o['ids']]+[typ+' '+v for typ,vs in effective.items() for _,v in vs])
            desc='\n'.join(v for k,v in o['notes'].items() if k!='controlaccess'); terms=o['notes'].get('controlaccess','')
            values=(aid,parent,kind,n.get('id') if component else None,level,o['title'],' / '.join(titles),desc,terms,o['access'],o['use'],
                    ' | '.join(x['value'] for x in o['dates']),ys,ye,o['aspace_uris'][0] if len(o['aspace_uris'])==1 else None,signature,
                    ' | '.join(v for _,v in effective.get('box',[])),' | '.join(v for _,v in effective.get('folder',[])),compact(o),compact(explicit_dimes(o['dao_hrefs'])))
            node=db.execute('INSERT INTO nodes(aid,parent_id,kind,component_id,level,title,hierarchy,description,terms,access_notes,use_notes,date_text,year_start,year_end,aspace_uri,signature,box_text,folder_text,raw_fields,dimes_links) VALUES ('+','.join('?'*len(values))+')',values).lastrowid
            effective={typ:[(node if src is None else src,v) for src,v in vs] for typ,vs in effective.items()}
            db.executemany('INSERT INTO containers VALUES (?,?,?,?)',((node,src,typ,v) for typ,vs in effective.items() for src,v in vs))
            parent=node; inherited=effective; titles=titles+[o['title']] if o['title'] else titles
        for child in n:
            if child.tag!=Q+'did': walk(child,parent,titles,inherited)
    walk(arch,None,[],{},True)
    if count!=validated['component_count']: raise ValueError('Component count mismatch: '+aid)
    return dict(levels),repair

def insert_mets(db,raw,path,blob):
    result=bulk.observe(raw); obs=result['observation']; ident=result['identity']
    ids={i['text'] for i in obs['identifiers'] if i['attributes'].get('type')=='local' and i['text']}
    if len(ids)!=1: raise ValueError('Missing or ambiguous METS local ID: '+path)
    did=next(iter(ids))
    if ident and ident['digital_id']!=did: raise ValueError('METS local ID disagreement: '+path)
    aid=ident['finding_aid'] if ident else None; comp=ident['component_id'] if ident else None
    matches=db.execute("SELECT id FROM nodes WHERE aid=? AND component_id=? AND kind='component'",(aid,comp)).fetchall() if ident else []
    status='exact' if len(matches)==1 else 'ambiguous' if len(matches)>1 else 'identity_unresolved' if not ident else 'component_missing' if db.execute('SELECT 1 FROM findings WHERE aid=?',(aid,)).fetchone() else 'aid_absent'
    db.execute('INSERT INTO digital_objects VALUES (?,?,?,?,?,?,?,?,?)',(path,blob,did,aid,comp,ident['finding_aid_raw'] if ident else None,ident['digital_title'] if ident else '',status,matches[0][0] if len(matches)==1 else None))

def counts(db):
    def one(sql): return db.execute(sql).fetchone()[0]
    return {'components':one("SELECT count(*) FROM nodes WHERE kind='component'"),'file_item':one("SELECT count(*) FROM nodes WHERE kind='component' AND level IN ('file','item')"),
            'resources':one('SELECT count(*) FROM findings'),'mets':one('SELECT count(*) FROM digital_objects'),
            'mets_exact':one("SELECT count(*) FROM digital_objects WHERE status='exact'"),'distinct_linked_components':one('SELECT count(DISTINCT node_id) FROM digital_objects'),
            'repaired_resources':one("SELECT count(*) FROM findings WHERE xml_status='derived_repair'")}

def hashfile(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''): h.update(b)
    return h.hexdigest()

def compare_inventory(current,previous):
    return {'added':sorted(current.keys()-previous.keys()),'removed':sorted(previous.keys()-current.keys()),'changed':sorted(k for k in current.keys()&previous.keys() if current[k]!=previous[k]),'unchanged':sum(current[k]==previous[k] for k in current.keys()&previous.keys())}

def render(out,s):
    lines=['# RAC Catalogue Statistics','',f"Status: **{s['status']}**",f"Source commit: `{s['commit']}`",f"Started UTC: {s['started_utc']}",'','Public EAD/METS metadata only. No direct RAC service requests or PDF downloads.','', '| Metric | Count |','|---|---:|']
    lines += [f'| {k} | {v:,} |' for k,v in s.get('counts',{}).items()]
    lines += ['', 'Resource descriptions are separate rows, not counted as EAD components. METS exact matches are export associations, not live online status. Missing links do not prove absence of digitization. Legacy year columns store normalized closed year intervals only; unknown dates are not inferred. Search indexes descriptions, not document contents.']
    if s.get('schema_version')=='2':
        lines += ['', 'Schema 2 additionally preserves own unitdate precision, possible bounds and unresolved values in archival_date_fields; separate metadata and METS title indexes do not include document text. The legacy year columns remain unchanged.']
    if 'error' in s: lines += ['', 'Error: '+s['error']]
    (out/'report.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    if not s.get('levels'): return
    dest=out/'assets'/s['stamp']/'v1'; dest.mkdir(parents=True,exist_ok=False)
    vals=sorted(s['levels'].items(),key=lambda x:-x[1]); w=840; h=100+32*len(vals)
    svg=ET.Element('svg',{'xmlns':'http://www.w3.org/2000/svg','viewBox':f'0 0 {w} {h}','role':'img','aria-label':'EAD components by level'})
    def el(tag,attrs,t=None): ET.SubElement(svg,tag,attrs).text=t
    el('rect',{'width':str(w),'height':str(h),'fill':'white'})
    el('text',{'x':'24','y':'29','font-size':'20','font-family':'sans-serif','fill':'#162238'},'RAC EAD components by description level')
    for i,(k,v) in enumerate(vals):
        y=52+i*32
        el('text',{'x':'24','y':str(y+16),'font-size':'13','font-family':'sans-serif','fill':'#162238'},k)
        el('rect',{'x':'180','y':str(y),'width':str(max(1,500*v/vals[0][1])),'height':'19','fill':'#356aa0'})
        el('text',{'x':'700','y':str(y+16),'font-size':'13','font-family':'sans-serif','fill':'#162238'},f'{v:,}')
    el('text',{'x':'24','y':str(h-15),'font-size':'11','font-family':'sans-serif','fill':'#44546a'},f"Source {s['commit'][:12]} | {s['started_utc'][:10]} UTC | includes documented repairs")
    path=dest/'ead-description-levels.svg'; ET.ElementTree(svg).write(path,encoding='utf-8',xml_declaration=True)
    s['svg']={'path':path.relative_to(out).as_posix(),'sha256':hashfile(path)}
    with (out/'report.md').open('a',encoding='utf-8') as f:
        f.write('\n![EAD description levels]('+s['svg']['path']+')\n')
        f.write('\nSVG SHA-256: `'+s['svg']['sha256']+'`\n')

def build(repo,out,db_path,entries,expected=BASELINE,schema_version=SCHEMA):
    if schema_version not in ('1','2'): raise ValueError('Unsupported catalogue schema')
    db=sqlite3.connect(db_path); db.executescript(SCHEMA_SQL); db.execute('PRAGMA synchronous=NORMAL')
    levels=collections.Counter(); repairs=[]; verified_bytes=collections.Counter()
    try:
        for path,blob in sorted(entries.items()):
            if not path.startswith('ead/'): continue
            raw=bulk.verified(repo,path,blob); verified_bytes['ead']+=len(raw)
            lvl,repair=insert_ead(db,raw,Path(path).name,blob); levels.update(lvl)
            if repair:
                working,_=bulk.prepare_ead(raw,Path(path).name)
                for key,data in [('original_file',raw),('derived_file',working)]:
                    p=out/repair[key]; p.parent.mkdir(parents=True,exist_ok=True); p.write_bytes(data)
                repairs.append(repair)
        db.commit()
        for path,blob in sorted(entries.items()):
            if not path.startswith('mets/'): continue
            raw=bulk.verified(repo,path,blob); verified_bytes['mets']+=len(raw); insert_mets(db,raw,path,blob)
        c=counts(db)
        if expected is not None and c!=expected: raise ValueError('Baseline mismatch: '+compact(c))
        if sum(levels.values())!=c['components']: raise ValueError('Level total mismatch')
        if db.execute('SELECT count(*) FROM digital_objects').fetchone()!=db.execute('SELECT count(DISTINCT digital_id) FROM digital_objects').fetchone(): raise ValueError('Duplicate digital IDs')
        if db.execute('PRAGMA foreign_key_check').fetchone(): raise ValueError('Foreign key check failed')
        db.execute("INSERT INTO catalogue_fts(catalogue_fts) VALUES('rebuild')")
        db.execute("INSERT INTO catalogue_fts(catalogue_fts,rank) VALUES('integrity-check',1)")
        if schema_version=='2':
            import catalogue_schema as model
            model.add_schema2(db)
            db.executemany('INSERT INTO meta VALUES (?,?)',[('schema2_model_sha256',hashfile(Path(model.__file__))), ('schema2_dates_sha256',hashfile(Path(model.__file__).with_name('catalogue_dates.py'))), ('schema2_normalizer_sha256',hashfile(Path(model.__file__).with_name('date_inventory.py')))])
        db.executemany('INSERT INTO meta VALUES (?,?)',[('schema',schema_version),('source_commit',bulk.COMMIT),('status','complete_with_documented_repairs' if repairs else 'complete'),('parser_sha256',bulk.fingerprint()),('catalogue_builder_sha256',hashfile(Path(__file__)))])
        db.commit()
        if db.execute('PRAGMA integrity_check').fetchone()!=('ok',): raise ValueError('SQLite integrity check failed')
        dump(out/'ead-repairs.json',repairs)
        dump(out/'finding-aids.json',[dict(zip(('aid','blob','raw_sha256','parsed_sha256','xml_status','header_status','header_raw','component_count'),r)) for r in db.execute('SELECT * FROM findings ORDER BY aid')])
        return {'counts':c,'levels':dict(levels),'verified_xml_bytes':dict(verified_bytes),'node_rows':db.execute('SELECT count(*) FROM nodes').fetchone()[0], 'mets_statuses':dict(db.execute('SELECT status,count(*) FROM digital_objects GROUP BY status')),'sqlite_version':sqlite3.sqlite_version,'fts_integrity_check':'ok','sqlite_integrity_check':'ok'}
    finally: db.close()

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--checkout',type=Path,required=True); p.add_argument('--out',type=Path,default=Path('catalogue-report')); p.add_argument('--db-dir',type=Path,default=Path('catalogue-index')); p.add_argument('--previous-inventory',type=Path); p.add_argument('--schema-version',choices=['1','2'],default=SCHEMA); a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=False); started=bulk.utc(); stamp=started.replace(':','').replace('+','_'); s={'started_utc':started,'stamp':stamp,'commit':bulk.COMMIT,'status':'failed','direct_rac_requests':0}
    try:
        a.db_dir.mkdir(parents=True,exist_ok=False); db_path=a.db_dir/'catalogue.sqlite'; temp=a.db_dir/'catalogue-building.sqlite'
        entries=bulk.acquire(a.checkout,a.out,['mets','ead']); s.update(build(a.checkout,a.out,temp,entries,schema_version=a.schema_version)); s['schema_version']=a.schema_version
        if s['verified_xml_bytes']!={k:v[2] for k,v in bulk.EXPECTED.items()}: raise ValueError('XML byte count mismatch')
        if a.previous_inventory:
            previous=json.loads(a.previous_inventory.read_text(encoding='utf-8'))
            if not isinstance(previous.get('entries'),dict): raise ValueError('Invalid previous inventory')
            diff=compare_inventory(entries,previous['entries']); diff['previous_commit']=previous.get('commit'); dump(a.out/'inventory-diff.json',diff)
        temp.rename(db_path); s['database']={'file':db_path.name,'bytes':db_path.stat().st_size,'sha256':hashfile(db_path)}
        s['status']='complete_with_documented_repairs' if s['counts']['repaired_resources'] else 'complete'
        dump(a.db_dir/'database-manifest.json',{'source_commit':bulk.COMMIT,'schema_version':a.schema_version,**s['database']})
    except Exception as e:
        s['error']=f'{type(e).__name__}: {e}'; print(s['error'],file=sys.stderr)
        if 'temp' in locals() and temp.exists(): temp.unlink()
    s['finished_utc']=bulk.utc(); render(a.out,s); dump(a.out/'summary.json',s)
    dump(a.out/'artifact-sha256.json',{p.relative_to(a.out).as_posix():hashfile(p) for p in sorted(a.out.rglob('*')) if p.is_file()})
    print('Catalogue status:',s['status']); print(compact(s.get('counts',{})))
    return 0 if s['status'] in ('complete','complete_with_documented_repairs') else 1
if __name__=='__main__': sys.exit(main())
