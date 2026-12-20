#!/usr/bin/env python3
"""Local read-only search of catalogue metadata. No network or query logging."""
import argparse
from catalogue_dates import date_filter, read_node_dates
import json
from pathlib import Path
import re
import sqlite3
import sys


def literal_query(text,phrase=False):
    words=re.findall(r'[^\W_]+',text,flags=re.UNICODE)
    if not words: raise ValueError('Search must contain letters or digits')
    return '"'+' '.join(words)+'"' if phrase else ' AND '.join('"'+w+'"' for w in words)


def search(db,a):
    where=[]; args=[]; join=''; order='n.aid,n.id'; score='NULL'
    scope=getattr(a,'search_scope','legacy')
    if scope not in ('legacy','global','direct'): raise ValueError('Invalid search scope')
    if scope!='legacy':
        if not a.query: raise ValueError('Global/direct search requires a query')
        if db.execute("SELECT value FROM meta WHERE key='schema'").fetchone()[0]!='2': raise ValueError('Global/direct search requires catalogue schema 2')
        from catalogue_schema import global_probe
        sql,values=global_probe(a.query,a.phrase,scope=scope)
        where.append('n.id IN ('+sql+')');args.extend(values)
    elif a.query:
        join='JOIN catalogue_fts ON catalogue_fts.rowid=n.id'; where.append('catalogue_fts MATCH ?'); args.append(literal_query(a.query,a.phrase)); score='bm25(catalogue_fts,5,1,1,2,2,1)'; order='score,n.aid,n.id'
    if not a.include_resources: where.append("n.kind='component'")
    for key in ('aid','level','aspace_uri'):
        v=getattr(a,key)
        if v:
            where.append('n.'+key+'=?'); args.append(v+'.xml' if key=='aid' and not v.endswith('.xml') else v)
    if a.year_from is not None or a.year_to is not None:
        dates=[]
        if a.year_from is not None: dates.append('n.year_end>=?'); args.append(a.year_from)
        if a.year_to is not None: dates.append('n.year_start<=?'); args.append(a.year_to)
        condition=' AND '.join(dates)
        if a.include_unknown_dates: condition='('+condition+' OR n.year_start IS NULL)'
        where.append('('+condition+')')
    clause, values = date_filter(db, a)
    if clause:
        where.append(clause); args.extend(values)
    for typ in ('box','folder'):
        val=getattr(a,typ)
        if val:
            where.append('EXISTS (SELECT 1 FROM containers c WHERE c.node_id=n.id AND c.type=? AND c.value=?)'); args.extend((typ,val))
    if a.mets!='any': where.append(('NOT ' if a.mets=='unlinked' else '')+'EXISTS (SELECT 1 FROM digital_objects d WHERE d.node_id=n.id)')
    if not where: raise ValueError('At least one search/filter required')
    if not (clause or a.query or any(getattr(a,k) is not None for k in ('aid','level','aspace_uri','year_from','year_to','box','folder')) or a.mets!='any'): raise ValueError('At least one search/filter required')
    if getattr(a,'statistics',False):
        if getattr(a,'count_only',False): raise ValueError('Statistics and count-only are mutually exclusive')
        return statistics(db,a,f"SELECT n.id,n.aid FROM nodes n {join} WHERE "+' AND '.join(where),args)
    if getattr(a,'count_only',False):
        return db.execute(f'SELECT count(*) FROM nodes n {join} WHERE '+ ' AND '.join(where),args).fetchone()[0]
    sql=f'SELECT n.*, {score} AS score, f.blob, f.xml_status, f.header_status FROM nodes n JOIN findings f ON f.aid=n.aid {join} WHERE '+ ' AND '.join(where)+f' ORDER BY {order} LIMIT ?'
    rows=[dict(r) for r in db.execute(sql,(*args,a.limit))]
    for r in rows:
        r['raw_fields']=json.loads(r['raw_fields']); r['dimes_links']=json.loads(r['dimes_links']); r['digital_objects']=[dict(x) for x in db.execute('SELECT digital_id,path,blob FROM digital_objects WHERE node_id=? ORDER BY path',(r['id'],))]
        r['effective_containers']=[dict(x) for x in db.execute('SELECT type,value,source_id FROM containers WHERE node_id=? ORDER BY type,value',(r['id'],))]
        if clause: r['archival_dates']=read_node_dates(db,r['id'],r['raw_fields'])
        r['ancestor_context']=[]; parent=r['parent_id']
        while parent is not None:
            row=dict(db.execute('SELECT id,parent_id,title,level,component_id,aspace_uri,access_notes,use_notes,raw_fields FROM nodes WHERE id=?',(parent,)).fetchone())
            raw=json.loads(row.pop('raw_fields')); row['unitids']=raw['ids']; row['containers']=raw['containers']; row['dates']=raw['dates']; r['ancestor_context'].append(row); parent=row['parent_id']
        r['ancestor_context'].reverse()
        r['source_url']='https://github.com/RockefellerArchiveCenter/data/blob/'+a.commit+'/ead/'+r['aid']
        r['online_status']='not_verified'
        r['mets_evidence']='exact_export_link' if r['digital_objects'] else 'no_exact_export_link'
    return rows


def statistics(db,a,matched,args):
    scope=getattr(a,'search_scope','legacy')
    fields=[(f,'catalogue_fts') for f in ('title','hierarchy','description','terms','signature','date_text') if scope!='direct' or f!='hierarchy']
    if scope!='legacy': fields.extend((f,'catalogue_extra_fts') for f in ('access_notes','use_notes','aspace_uri'))
    if scope=='global': fields.append(('mets_title','catalogue_mets_fts'))
    parts=["SELECT 'finding_aid' AS kind,m.aid AS key,count(*) AS total,count(d.node_id) AS linked_descriptions,coalesce(sum(d.objects),0) AS digital_objects FROM matched m LEFT JOIN digital d ON d.node_id=m.id GROUP BY m.aid"]
    bind=list(args)
    if a.query:
        term=literal_query(a.query,True) if a.phrase else ' OR '.join('"'+w+'"' for w in re.findall(r'[^\W_]+',a.query))
        for field,table in fields:
            ids="SELECT d.node_id FROM catalogue_mets_fts f JOIN catalogue_mets_titles t ON t.id=f.rowid JOIN digital_objects d ON d.path=t.path WHERE catalogue_mets_fts MATCH ? AND d.status='exact' AND d.node_id IS NOT NULL" if field=='mets_title' else f'SELECT rowid FROM {table} WHERE {table} MATCH ?'
            bind.append(term if field=='mets_title' else f'{field} : ({term})')
            parts.append(f"SELECT 'field' AS kind,'{field}' AS key,count(*) AS total,NULL AS linked_descriptions,NULL AS digital_objects FROM matched WHERE id IN ({ids})")
    sql=f"WITH matched AS MATERIALIZED ({matched}), digital AS MATERIALIZED (SELECT node_id,count(*) AS objects FROM digital_objects WHERE status='exact' AND node_id IS NOT NULL GROUP BY node_id) "+' UNION ALL '.join(parts)+' ORDER BY kind,total DESC,key'
    return [dict(r) for r in db.execute(sql,bind)]


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--db',type=Path,required=True); p.add_argument('query',nargs='?'); p.add_argument('--phrase',action='store_true'); p.add_argument('--aid'); p.add_argument('--level'); p.add_argument('--aspace-uri'); p.add_argument('--year-from',type=int); p.add_argument('--year-to',type=int); p.add_argument('--include-unknown-dates',action='store_true'); p.add_argument('--box'); p.add_argument('--folder'); p.add_argument('--mets',choices=['any','linked','unlinked'],default='any'); p.add_argument('--include-resources',action='store_true'); p.add_argument('--limit',type=int,default=20); p.add_argument('--json',action='store_true'); p.add_argument('--date'); p.add_argument('--date-from'); p.add_argument('--date-to'); p.add_argument('--date-match',choices=['overlap','contained','exact'],default='overlap'); p.add_argument('--count-only',action='store_true'); p.add_argument('--search-scope',choices=['legacy','global','direct'],default='legacy'); p.add_argument('--all-fields',action='store_const',const='global',dest='search_scope'); p.add_argument('--statistics',action='store_true'); a=p.parse_args()
    if not 1<=a.limit<=1000: p.error('limit must be 1..1000')
    if any(v is not None and not 1<=v<=9999 for v in (a.year_from,a.year_to)) or a.year_from is not None and a.year_to is not None and a.year_from>a.year_to: p.error('invalid year range')
    try:
        with sqlite3.connect(a.db.resolve().as_uri()+'?mode=ro',uri=True) as db:
            db.row_factory=sqlite3.Row; db.execute('PRAGMA query_only=ON')
            meta=dict(db.execute('SELECT key,value FROM meta'))
            if meta.get('schema') not in ('1','2') or meta.get('status') not in ('complete','complete_with_documented_repairs'): raise ValueError('Unsupported or incomplete index')
            from catalogue_schema import validate_readable
            validate_readable(db,meta['schema'])
            a.commit=meta['source_commit']; rows=search(db,a)
        if a.statistics:
            print(json.dumps({'source_commit':a.commit,'statistics':rows},ensure_ascii=False,indent=2))
            return 0
        if a.count_only:
            print(json.dumps({'source_commit':a.commit,'total_matches':rows}) if a.json else rows)
            return 0
        if a.json: print(json.dumps({'source_commit':a.commit,'returned':len(rows),'limit':a.limit,'results':rows},ensure_ascii=False,indent=2))
        else:
            print(f'Source commit: {a.commit} | returned {len(rows)} (limit {a.limit})')
            for i,r in enumerate(rows,1):
                print(f"\n{i}. {r['title']} [{r['level']}] | {r['aid']} | {r['date_text'] or 'date unknown'}")
                print('   '+r['hierarchy']); print('   '+r['signature']); print('   '+(r['aspace_uri'] or 'ArchivesSpace URI unavailable'))
                print('   METS: '+r['mets_evidence']+'; current online status: not verified')
                if r['access_notes'] or any(x['access_notes'] for x in r['ancestor_context']): print('   Access notes recorded: inspect --json and original finding aid.')
                print('   '+r['source_url'])
    except (ValueError,sqlite3.Error,OSError,KeyError) as e: print(f'Search failed: {e}',file=sys.stderr); return 1
    return 0
if __name__=='__main__': sys.exit(main())
