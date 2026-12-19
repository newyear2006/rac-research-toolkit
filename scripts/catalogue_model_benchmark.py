#!/usr/bin/env python3
"""Experimental date model and expanded FTS on a disposable verified catalogue copy."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import shutil
import sqlite3
import statistics
import tempfile
import time
import zipfile

import date_inventory as inventory

BASE_FIELDS = ('title', 'hierarchy', 'description', 'terms', 'signature', 'date_text')
EXTRA_FIELDS = ('access_notes', 'use_notes', 'aspace_uri', 'digital_titles')
QUERIES = ('"Kennedy"', '"Rockefeller"', '"correspondence"', '"John F. Kennedy"',
           '"Kenned"*', '"Kennedy" AND "Rockefeller"', '"zzracnonexistenttokenzz"')
DATE_WINDOWS = (('1963-11-22', '1963-11-22'), ('1963-11-15', '1963-11-29'),
                ('1963-01-01', '1963-12-31'))
from catalogue_dates import DATE_SCHEMA, one, date_rows, build_dates, date_counts

def timed(db, sql, params=(), repeats=3):
    samples, value = [], None
    for _ in range(repeats):
        t = time.perf_counter()
        v = one(db, sql, params)
        samples.append(round((time.perf_counter()-t)*1000, 3))
        if value is not None and value != v:
            raise ValueError('Unstable query result')
        value = v
    return {'count': value, 'ms': samples, 'median_ms': statistics.median(samples)}


def date_queries(db):
    result = []
    for lo, hi in DATE_WINDOWS:
        row = {'from': lo, 'to': hi}
        base = 'SELECT count(DISTINCT node_id) FROM archival_date_fields WHERE lower_bound IS NOT NULL AND '
        row['overlap'] = timed(db, base+'lower_bound<=? AND upper_bound>=?', (hi,lo))
        row['contained_field'] = timed(db, base+'lower_bound>=? AND upper_bound<=?', (lo,hi))
        row['single_day_field'] = timed(db, base+"lower_bound=upper_bound AND start_precision='day' AND end_precision='day' AND lower_bound BETWEEN ? AND ?", (lo,hi))
        result.append(row)
    return result


def build_expanded_fts(db):
    # External content view: no second persisted copy of the metadata. Exact METS
    # links only; unlinked METS are separately counted, not attached speculatively.
    db.executescript('''
    DROP TABLE catalogue_fts;
    CREATE VIEW expanded_search_content AS
    SELECT n.id,n.title,n.hierarchy,n.description,n.terms,n.signature,n.date_text,
           n.access_notes,n.use_notes,coalesce(n.aspace_uri,'') AS aspace_uri,
           coalesce((SELECT group_concat(title,char(10)) FROM
               (SELECT title FROM digital_objects d WHERE d.node_id=n.id AND d.status='exact' ORDER BY d.path)), '') AS digital_titles
    FROM nodes n;
    ''')
    db.execute('CREATE VIRTUAL TABLE catalogue_fts USING fts5('+','.join(BASE_FIELDS+EXTRA_FIELDS)+
               ",content='expanded_search_content',content_rowid='id',tokenize='unicode61 remove_diacritics 2')")
    db.execute("INSERT INTO catalogue_fts(catalogue_fts) VALUES('rebuild')")
    db.execute("INSERT INTO catalogue_fts(catalogue_fts,rank) VALUES('integrity-check',1)")
    db.commit()


def search_queries(db, fields):
    result = []
    for query in QUERIES:
        row = {'query': query}
        row['nodes'] = timed(db, 'SELECT count(*) FROM catalogue_fts WHERE catalogue_fts MATCH ?', (query,))
        row['aids'] = timed(db, 'SELECT count(DISTINCT n.aid) FROM catalogue_fts f JOIN nodes n ON n.id=f.rowid WHERE catalogue_fts MATCH ?', (query,))
        row['fields'] = {field: timed(db, 'SELECT count(*) FROM catalogue_fts WHERE catalogue_fts MATCH ?',
                         ('{'+field+'}: ('+query+')',)) for field in fields}
        result.append(row)
    return result


def footprint(db, path, archive):
    db.commit()
    t = time.perf_counter()
    db.execute('VACUUM')
    vacuum_seconds = round(time.perf_counter()-t, 3)
    if one(db, 'PRAGMA integrity_check') != 'ok' or db.execute('PRAGMA foreign_key_check').fetchone() is not None:
        raise ValueError('SQLite integrity check failed')
    t = time.perf_counter()
    with zipfile.ZipFile(archive, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        z.write(path, 'catalogue.sqlite')
    compressed = archive.stat().st_size
    archive.unlink()
    return {'sqlite_bytes': path.stat().st_size, 'zip_bytes': compressed,
            'vacuum_seconds': vacuum_seconds, 'zip_seconds': round(time.perf_counter()-t,3),
            'page_size': one(db,'PRAGMA page_size'), 'freelist_pages': one(db,'PRAGMA freelist_count')}


def benchmark(source, manifest, work):
    inventory.check_bytes(source, manifest['database'])
    path, archive = work/'experiment.sqlite', work/'experiment.zip'
    shutil.copyfile(source, path)
    with closing(sqlite3.connect(path)) as db:
        db.execute('PRAGMA foreign_keys=ON')
        meta = dict(db.execute('SELECT key,value FROM meta'))
        for key, mk in [('schema','schema_version'), ('source_commit','source_commit'), ('status','status')]:
            if meta.get(key) != str(manifest[mk]):
                raise ValueError(f'Catalogue metadata mismatch: {key}')
        if one(db,'SELECT count(*) FROM nodes') != manifest['node_rows']:
            raise ValueError('Catalogue node count mismatch')
        db.execute("INSERT INTO catalogue_fts(catalogue_fts,rank) VALUES('integrity-check',1)")
        db.commit()
        r = {'catalogue': {'tag':manifest['tag'], 'source_commit':manifest['source_commit'],
              'database_sha256':manifest['database']['sha256'], 'node_rows':manifest['node_rows'],
              'original_bytes':manifest['database']['bytes'], 'original_zip_bytes':manifest['assets']['catalogue.sqlite.zip']['bytes']},
             'sqlite_version':sqlite3.sqlite_version,
             'unlinked_mets':one(db,"SELECT count(*) FROM digital_objects WHERE node_id IS NULL OR status!='exact'"),
             'baseline':footprint(db,path,archive)}
        r['baseline']['queries'] = search_queries(db, BASE_FIELDS)
        t = time.perf_counter()
        r['date_counts'] = build_dates(db)
        build_s = round(time.perf_counter()-t,3)
        r['dates'] = footprint(db,path,archive)
        r['dates']['build_seconds'] = build_s
        r['dates']['queries'] = date_queries(db)
        t = time.perf_counter()
        build_expanded_fts(db)
        build_s = round(time.perf_counter()-t,3)
        r['expanded'] = footprint(db,path,archive)
        r['expanded']['build_seconds'] = build_s
        r['expanded']['queries'] = search_queries(db, BASE_FIELDS+EXTRA_FIELDS)
        # Single-field counts of old fields must remain equal. All-field AND can
        # acquire matches across additional fields, never lose original matches.
        for a,b in zip(r['baseline']['queries'],r['expanded']['queries']):
            if b['nodes']['count'] < a['nodes']['count'] or any(a['fields'][f]['count'] != b['fields'][f]['count'] for f in BASE_FIELDS):
                raise ValueError('Expanded FTS changed original field coverage')
        r['combined_query'] = timed(db, '''SELECT count(*) FROM catalogue_fts f
            WHERE catalogue_fts MATCH ? AND EXISTS (SELECT 1 FROM archival_date_fields d
             WHERE d.node_id=f.rowid AND d.lower_bound<=? AND d.upper_bound>=?)''',
             ('"Kennedy"','1963-11-29','1963-11-15'))
    inventory.check_bytes(source, manifest['database'])
    return r


def report(r):
    c = r['catalogue']
    lines = ['# RAC date model and metadata search benchmark','',f"Catalogue: `{c['tag']}` · SHA-256 `{c['database_sha256']}`",
             f"SQLite {r['sqlite_version']} · {c['node_rows']:,} nodes · all resource and component nodes included",'',
             'Disposable copy only. No release, no RAC requests. All three size measurements use VACUUM and ZIP deflate level 6.', '',
             '| Stage | SQLite bytes | ZIP bytes | Incremental SQLite bytes | Incremental ZIP bytes | Build seconds |',
             '|---|---:|---:|---:|---:|---:|']
    prev = None
    for label,key in [('Baseline','baseline'),('Dates only','dates'),('Dates + replacement FTS','expanded')]:
        s=r[key]; d=s['sqlite_bytes']-prev['sqlite_bytes'] if prev else 0; z=s['zip_bytes']-prev['zip_bytes'] if prev else 0
        lines.append(f"| {label} | {s['sqlite_bytes']:,} | {s['zip_bytes']:,} | {d:+,} | {z:+,} | {s.get('build_seconds','—')} |")
        prev=s
    lines += ['', '## Date coverage','', '| Metric | Count |','|---|---:|']
    lines += [f'| {k} | {v:,} |' for k,v in r['date_counts'].items()]
    lines += ['', '## Date queries (distinct nodes, median ms of three sequential runs)','', '| Window | Overlap | Contained field | Single-day field | Overlap ms |','|---|---:|---:|---:|---:|']
    for q in r['dates']['queries']:
        lines.append(f"| {q['from']} – {q['to']} | {q['overlap']['count']:,} | {q['contained_field']['count']:,} | {q['single_day_field']['count']:,} | {q['overlap']['median_ms']} |")
    lines += ['', '## Metadata search (distinct descriptions)','', '| Query | Baseline | Expanded | Baseline ms | Expanded ms |', '|---|---:|---:|---:|---:|']
    for a,b in zip(r['baseline']['queries'],r['expanded']['queries']):
        lines.append(f"| `{a['query']}` | {a['nodes']['count']:,} | {b['nodes']['count']:,} | {a['nodes']['median_ms']} | {b['nodes']['median_ms']} |")
    lines += ['',f"METS records not exactly linked: {r['unlinked_mets']:,} (excluded from the node FTS).",
              'See JSON for field counts, finding-aid counts, individual timings and combined date/text query.',
              'Concatenated METS titles may create phrase matches across title boundaries; candidate index only.',
              'Field counts can overlap; dates are own archival descriptions, not event dates. Single-day precision does not establish certainty.',
              'Sequential native SQLite measurements, not cold-cache or browser/OPFS measurements. No OCR or document text.', '']
    return '\n'.join(lines)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--manifest',type=Path,default=Path('config/catalogue-schema1-source.json'))
    p.add_argument('--out',type=Path,required=True)
    s=p.add_mutually_exclusive_group(required=True)
    s.add_argument('--download',action='store_true'); s.add_argument('--zip',type=Path); s.add_argument('--db',type=Path)
    args=p.parse_args(); m=json.loads(args.manifest.read_text(encoding='utf-8'))
    if not inventory.TAG.fullmatch(m['tag']) or str(m['schema_version'])!='1' or m['database']['file']!='catalogue.sqlite':
        raise ValueError('Unsupported pinned manifest')
    with tempfile.TemporaryDirectory(prefix='rac-model-benchmark-') as tmp:
        work=Path(tmp); source=args.db
        if source is None:
            archive=args.zip or work/'source.zip'
            if args.download: inventory.download(archive,m)
            source=work/'catalogue.sqlite'; inventory.unpack(archive,source,m)
        r=benchmark(source,m,work)
    args.out.mkdir(parents=True,exist_ok=True)
    (args.out/'model-benchmark.json').write_text(json.dumps(r,ensure_ascii=False,indent=2,sort_keys=True)+'\n',encoding='utf-8')
    (args.out/'model-benchmark.md').write_text(report(r),encoding='utf-8')
    print(report(r))


if __name__=='__main__': main()
