#!/usr/bin/env python3
"""Read/write local RAC research lists (format 1), with snapshot and identity checks."""
import argparse
import hashlib
import json
import os
import re
import sqlite3
import tempfile
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

IDENTITY = ('id','aid','kind','component_id','aspace_uri','blob','source_url')
FIELDS = IDENTITY + ('title','date_text','signature')
MAX_BYTES = 10 * 1024 * 1024


def digest(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


@contextmanager
def catalogue(path):
    path = Path(path).resolve(strict=True)
    sha = digest(path)
    db = sqlite3.connect(path.as_uri()+'?mode=ro', uri=True)
    try:
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA query_only=ON')
        meta = dict(db.execute('SELECT key,value FROM meta'))
        if meta.get('schema') not in ('1','2') or meta.get('status') not in ('complete','complete_with_documented_repairs') or not re.fullmatch('[a-f0-9]{40}',meta.get('source_commit','')):
            raise ValueError('Unsupported catalogue')
        from catalogue_schema import validate_readable
        validate_readable(db,meta['schema'])
        yield db, {'schema':meta['schema'],'source_commit':meta['source_commit'],'database_sha256':sha}
    finally:
        db.close()


def entry(db, identity, node_id):
    if type(node_id) is not int or node_id <= 0 or node_id > 2**53-1:
        raise ValueError('Invalid node ID')
    r = db.execute('SELECT n.id,n.aid,n.kind,n.component_id,n.aspace_uri,f.blob,n.title,n.date_text,n.signature FROM nodes n JOIN findings f ON f.aid=n.aid WHERE n.id=?',(node_id,)).fetchone()
    if r is None:
        raise ValueError('Node not found')
    row = dict(r)
    row['source_url'] = 'https://github.com/RockefellerArchiveCenter/data/blob/'+identity['source_commit']+'/ead/'+row['aid']
    return {k:row[k] for k in FIELDS}


def make_selection(db, identity, ids, label=''):
    ids=list(ids)
    if not 1<=len(ids)<=10000 or not isinstance(label,str) or len(label)>200:
        raise ValueError('Invalid selection size or label')
    if any(type(x) is not int for x in ids):
        raise ValueError('Invalid node ID')
    return {'format':'rac-research-selection','version':1,**identity,'created_utc':datetime.now(timezone.utc).isoformat(),'label':label,'entries':[entry(db,identity,i) for i in dict.fromkeys(ids)]}


def read_selection(db, identity, doc):
    if not isinstance(doc,dict) or doc.get('format')!='rac-research-selection' or type(doc.get('version')) is not int or doc['version']!=1 or any(doc.get(k)!=v for k,v in identity.items()):
        raise ValueError('Selection snapshot mismatch')
    entries=doc.get('entries')
    if not isinstance(entries,list) or not 1<=len(entries)<=10000:
        raise ValueError('Invalid selection count')
    result=[]; seen=set()
    for e in entries:
        if not isinstance(e,dict): raise ValueError('Invalid selection entry')
        r=entry(db,identity,e.get('id'))
        if r['id'] in seen: raise ValueError('Duplicate selection entry')
        if any(k not in e or e[k]!=r[k] for k in IDENTITY): raise ValueError('Catalogue identity mismatch')
        seen.add(r['id']);result.append(r)
    return result


def load(path):
    with Path(path).open('rb') as f: data=f.read(MAX_BYTES+1)
    if not 0<len(data)<=MAX_BYTES: raise ValueError('Invalid selection file size')
    return json.loads(data.decode('utf-8-sig'))


def save(path, doc):
    # Reject symlink directories and Git worktrees. Never overwrite. The temporary
    # file and final link are on the same filesystem; no partially written result.
    path=Path(os.path.abspath(path))
    if path.suffix.lower()!='.json': raise ValueError('Expected .json destination')
    for parent in path.parents:
        if parent.is_symlink() or getattr(parent,'is_junction',lambda:False)() or (parent/'.git').exists() or (parent/'.git').is_symlink(): raise ValueError('Selection destination must be outside Git and symlink directories')
    data=json.dumps(doc,ensure_ascii=False,indent=2).encode('utf-8')
    if len(data)>MAX_BYTES: raise ValueError('Selection exceeds 10 MiB')
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        tmp=Path(f.name)
        try:
            f.write(data); f.flush(); os.fsync(f.fileno()); f.close()
            os.link(tmp,path)
        finally: tmp.unlink(missing_ok=True)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--db',required=True,type=Path)
    op=p.add_mutually_exclusive_group(required=True);op.add_argument('--export',type=Path);op.add_argument('--import',dest='import_path',type=Path)
    p.add_argument('--id',type=int,action='append',default=[]);p.add_argument('--label',default='');p.add_argument('--json',action='store_true')
    a=p.parse_args()
    try:
        with catalogue(a.db) as (db,identity):
            if a.export:
                doc=make_selection(db,identity,a.id,a.label);save(a.export,doc);print(f'{len(doc["entries"])} entries saved locally.')
            else:
                rows=read_selection(db,identity,load(a.import_path))
                if a.json: print(json.dumps(rows,ensure_ascii=False,indent=2))
                else:
                    for row in rows: print(f'{row["id"]}: {row["title"]} | {row["date_text"]} | {row["signature"]}')
    except (ValueError,OSError,sqlite3.Error) as e: p.exit(1,f'Selection failed: {e}\n')

if __name__=='__main__':main()
