#!/usr/bin/env python3
"""Build and validate an unpublished schema-2 candidate from a pinned schema-1 release."""
import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import tempfile
import time
import zipfile

import build_catalogue as builder
import catalogue_schema as model
import date_inventory as inventory
from catalogue_dates import one
from catalogue_model_benchmark import QUERIES, date_queries, timed

CORE = {'findings':'aid', 'nodes':'id', 'containers':'node_id,source_id,type,value', 'digital_objects':'path'}


def identity(db):
    result = {}
    for table, order in CORE.items():
        h = hashlib.sha256(); count = 0
        for row in db.execute(f'SELECT * FROM {table} ORDER BY {order}'):
            h.update(json.dumps(row,ensure_ascii=False,separators=(',',':')).encode('utf-8')+b'\n')
            count += 1
        result[table] = {'rows':count, 'sha256':h.hexdigest()}
    return result


def legacy(db):
    result = []
    for query in QUERIES:
        count = one(db,'SELECT count(*) FROM catalogue_fts WHERE catalogue_fts MATCH ?', (query,))
        rows = db.execute('SELECT rowid,bm25(catalogue_fts,5,1,1,2,2,1) AS score FROM catalogue_fts WHERE catalogue_fts MATCH ? ORDER BY score,rowid LIMIT 100',(query,)).fetchall()
        result.append({'query':query,'count':count,'top100':rows})
    return result


def readonly(path):
    db = sqlite3.connect(path.resolve().as_uri()+'?mode=ro&immutable=1',uri=True)
    db.execute('PRAGMA query_only=ON')
    return db


def prepare(source, manifest, candidate, evidence):
    if str(manifest['schema_version']) != '1' or not inventory.TAG.fullmatch(manifest['tag']) or manifest['database']['file']!='catalogue.sqlite':
        raise ValueError('Expected pinned schema-1 catalogue')
    inventory.check_bytes(source,manifest['database'])
    candidate.mkdir(parents=True,exist_ok=False)
    evidence.mkdir(parents=True,exist_ok=False)
    path = candidate/'catalogue.sqlite'
    with closing(readonly(source)) as old:
        meta = dict(old.execute('SELECT key,value FROM meta'))
        for k,m in [('schema','schema_version'),('source_commit','source_commit'),('status','status')]:
            if meta.get(k)!=str(manifest[m]): raise ValueError('Source identity mismatch: '+k)
        if one(old,'SELECT count(*) FROM nodes')!=manifest['node_rows'] or meta['status'] not in ('complete','complete_with_documented_repairs'):
            raise ValueError('Source incomplete')
        before, legacy_before = identity(old), legacy(old)
    shutil.copyfile(source,path)
    with closing(sqlite3.connect(path)) as db:
        db.execute('PRAGMA foreign_keys=ON')
        t=time.perf_counter(); dates=model.add_schema2(db); duration=round(time.perf_counter()-t,3)
        db.execute("UPDATE meta SET value='2' WHERE key='schema'")
        db.executemany('INSERT INTO meta VALUES (?,?)',[
            ('derived_from_database_sha256',manifest['database']['sha256']),
            ('derived_from_catalogue_tag',manifest['tag']),
            ('schema2_model_sha256',builder.hashfile(Path(model.__file__))),
            ('schema2_dates_sha256',builder.hashfile(Path(model.__file__).with_name('catalogue_dates.py'))),
            ('schema2_normalizer_sha256',builder.hashfile(Path(inventory.__file__))),
            ('schema2_preparer_sha256',builder.hashfile(Path(__file__)))])
        db.commit(); db.execute('VACUUM')
        model.check_indexes(db); db.commit()
        if one(db,'PRAGMA integrity_check')!='ok': raise ValueError('Integrity check failed')
        after,legacy_after=identity(db),legacy(db)
        if before!=after or legacy_before!=legacy_after:
            raise ValueError('Core rows or legacy FTS query/ranking changed')
        queries=[]
        for q,p in [('Kennedy',False),('Rockefeller',False),('correspondence',False),('John F. Kennedy',True),('Kennedy Rockefeller',False),('zzracnonexistenttokenzz',False)]:
            sql,params=model.global_probe(q,p)
            queries.append({'query':q,'phrase':p,**timed(db,'SELECT count(*) FROM ('+sql+')',params)})
        unlinked=one(db,"SELECT count(*) FROM digital_objects WHERE status!='exact' OR node_id IS NULL")
        date_samples=date_queries(db)
        final_meta=dict(db.execute('SELECT key,value FROM meta'))
    inventory.check_bytes(source,manifest['database'])
    archive=candidate/'catalogue.sqlite.zip'
    with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        z.write(path,'catalogue.sqlite')
    # Verify the packaged member independently, not only the uncompressed source.
    database={'file':'catalogue.sqlite','bytes':path.stat().st_size,'sha256':builder.hashfile(path)}
    with zipfile.ZipFile(archive) as z, z.open('catalogue.sqlite') as f:
        h=hashlib.sha256(); size=0
        while chunk:=f.read(1024*1024): h.update(chunk); size+=len(chunk)
    if size!=database['bytes'] or h.hexdigest()!=database['sha256']: raise ValueError('Candidate ZIP verification failed')
    asset={'bytes':archive.stat().st_size,'sha256':builder.hashfile(archive)}
    # A test-only manifest, never inserted into the public registry or released here.
    preview={'tag':'catalogue-schema2-preview','publication_status':'candidate_not_published','toolkit_commit':os.environ.get('GITHUB_SHA'),'schema_version':'2','source_commit':manifest['source_commit'],'status':manifest['status'],'node_rows':manifest['node_rows'],'database':database,'assets':{'catalogue.sqlite.zip':asset},'derived_from':{'tag':manifest['tag'],'database_sha256':manifest['database']['sha256']},'search_coverage':model.SEARCH_COVERAGE,'checks':{'meta':final_meta,'core_rows_unchanged':True,'legacy_query_counts_and_top100_scores_unchanged':True,'fts_external_content_integrity':'ok','sqlite_integrity':'ok','foreign_keys':'ok'}}
    result={'candidate':preview,'source_database':manifest['database'],'source_zip':manifest['assets']['catalogue.sqlite.zip'],'sqlite_version':sqlite3.sqlite_version,'build_seconds':duration,'core':after,'date_counts':dates,'date_queries':date_samples,'legacy_queries':[{'query':q['query'],'count':q['count'],'ranked_rows_checked':len(q['top100'])} for q in legacy_after],'global_queries':queries,'unlinked_mets_titles':unlinked}
    for target,data in [(candidate/'candidate-manifest.json',preview),(evidence/'schema2-evidence.json',result)]:
        target.write_text(json.dumps(data,ensure_ascii=False,indent=2,sort_keys=True)+'\n',encoding='utf-8')
    lines=['# RAC catalogue schema 2 candidate','', 'Unpublished derivative of a verified immutable schema-1 release; no RAC requests.','',f"Source: `{manifest['tag']}` / `{manifest['database']['sha256']}`",f"Candidate SHA-256: `{database['sha256']}`",'', '| Metric | Source | Candidate | Delta |','|---|---:|---:|---:|',f"| SQLite bytes | {manifest['database']['bytes']:,} | {database['bytes']:,} | {database['bytes']-manifest['database']['bytes']:+,} |", f"| ZIP bytes (compression may differ) | {manifest['assets']['catalogue.sqlite.zip']['bytes']:,} | {asset['bytes']:,} | {asset['bytes']-manifest['assets']['catalogue.sqlite.zip']['bytes']:+,} |",'', f'Additive model build + FTS integrity: {duration} s (excludes VACUUM and packaging).', '', 'All four core-table row digests unchanged; legacy query counts and top-100 scores unchanged on all seven probes. All three FTS indexes, SQLite, foreign keys and candidate ZIP verified.', '', f"Date fields: {dates['fields']:,}; single-day nodes: {dates['single_day_nodes']:,}; unresolved fields: {dates['unresolved_fields']:,}.", f'METS titles without exact node link: {unlinked:,} (indexed independently, not assigned to a node).', '', '| Literal global probe | Distinct nodes | Median ms |','|---|---:|---:|']
    lines += [f"| {q['query']} ({'phrase' if q['phrase'] else 'AND'}) | {q['count']:,} | {q['median_ms']} |" for q in queries]
    lines += ['', 'Global probe includes resource nodes, uses token AND across indexes and deduplicates node IDs. Phrases cannot cross METS title boundaries. No arbitrary FTS expression support in this probe; no OCR or exhaustive original XML coverage. Date interfaces are validated separately in the client evidence; the public expanded global search UI is not implemented. See JSON for coverage and query results.', '']
    (evidence/'schema2-evidence.md').write_text('\n'.join(lines),encoding='utf-8')
    print('\n'.join(lines))
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--manifest',type=Path,default=Path('config/catalogue-schema1-source.json'));p.add_argument('--candidate',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    source=p.add_mutually_exclusive_group(required=True);source.add_argument('--download',action='store_true');source.add_argument('--zip',type=Path);source.add_argument('--db',type=Path)
    a=p.parse_args(); m=json.loads(a.manifest.read_text(encoding='utf-8'))
    if str(m['schema_version'])!='1' or not inventory.TAG.fullmatch(m['tag']) or m['database']['file']!='catalogue.sqlite': raise ValueError('Unsupported source manifest')
    with tempfile.TemporaryDirectory(prefix='rac-schema2-') as tmp:
        path=a.db
        if path is None:
            archive=a.zip or Path(tmp)/'source.zip'
            if a.download: inventory.download(archive,m)
            path=Path(tmp)/'catalogue.sqlite';inventory.unpack(archive,path,m)
        prepare(path,m,a.candidate,a.out)


if __name__=='__main__': main()
