#!/usr/bin/env python3
"""Offline photo/IIIF candidate inventory. No RAC API, manifest or image requests."""
import argparse
from collections import Counter, defaultdict
from contextlib import closing
import json
from pathlib import Path
import re
import sqlite3

import measure_bulk_metadata as bulk
import measure_ead_crosswalk as cw
import media_availability_register as reg
import media_offline_crosswalk as cross
import media_inventory as media
import media_identity_preview as preview
import online_discovery_register as discovery

PHOTO_LIST = cw.INDEX.parent.parent / 'list_online-photographs.json'
PHOTO_SHA = '1a32c793ea7ff87b510422817b74d4f36120275e4a7f5270e506984ce538e4f6'
REGISTER_SHA = 'ce55b73b39478fe5f8e3a19ffd2e79e727d741e5652110735b428921255d0562'
MANIFEST_SHA = '660c78a0b3dbba06588d48f617fd3495c784b80b7106a34cc4d45a73289d62c5'
Q = '{' + cw.EAD_NS + '}'
PHOTO_TERMS = re.compile(r'(?:photographs?|photographic prints?|photographic negatives?|photographic slides?|photograph albums?|fotografien?|photographien?|fotos?|photos?)\Z', re.I)
TITLE_HINT = re.compile(r'\b(?:photographs?|photograph albums?|photographic (?:prints?|negatives?|slides?)|photos?|portraits?|fotografien?|fotos?)\b', re.I)


def photo_term(value):
    return bool(PHOTO_TERMS.fullmatch(' '.join(value.strip(' .;').split())))


def photo_list(path=PHOTO_LIST):
    raw = path.read_bytes()
    if bulk.sha(raw) != PHOTO_SHA:
        raise ValueError('Saved photograph query hash mismatch')
    d = json.loads(raw)
    if d['count'] != 364 or len(d['results']) != 1 or not d['next']:
        raise ValueError('Unexpected photograph query coverage')
    r = d['results'][0]
    if r['type'] != 'object' or not re.fullmatch(r'/objects/[A-Za-z0-9]+', r['uri']):
        raise ValueError('Invalid photo query identity')
    return d['count'], {r['uri']}


def verify_register(path, manifest_path, index):
    raw, man = path.read_bytes(), manifest_path.read_bytes()
    if bulk.sha(raw) != REGISTER_SHA or bulk.sha(man) != MANIFEST_SHA:
        raise ValueError('Published sidecar hash mismatch')
    d, m = json.loads(raw), json.loads(man)
    expected = {'tag':reg.TAG,'sha256':reg.DB_SHA,'source_commit':reg.SOURCE,'schema':2}
    if (d['version'] != discovery.VERSION or m['version'] != discovery.VERSION
            or d['catalogue'] != expected or m['catalogue'] != expected
            or d['columns'] != ['node_id','observed_dimes_uri','historical_exact_mets']
            or m['file'] != {'name':'online-discovery.json','bytes':len(raw),'sha256':REGISTER_SHA}):
        raise ValueError('Sidecar catalogue/schema mismatch')
    rows = {r[0]:r[1] for r in d['records'] if r[1] is not None}
    if len(d['records']) != 24180 or len(rows) != 23902 or set(rows.values()) != set(index):
        raise ValueError('Sidecar coverage mismatch')
    return d, rows


def ead_photo_terms(node):
    """Only this component's structured genres and physical facets, never descendants."""
    fields = []
    for block in node.findall(Q+'controlaccess'):
        fields.extend(('ead_genreform', cw.text(el)) for el in block.iter(Q+'genreform'))
    for block in node.findall(Q+'did/'+Q+'physdesc'):
        fields.extend(('ead_physfacet', cw.text(el)) for el in block.iter(Q+'physfacet'))
        fields.extend(('ead_genreform', cw.text(el)) for el in block.iter(Q+'genreform'))
        for el in block.iter(Q+'extent'):
            value = cw.text(el)
            match = re.fullmatch(r'[0-9]+\s+(.+)', value)
            if match and photo_term(match[1]):
                fields.append(('ead_extent', value))
    return sorted(set((field,value) for field,value in fields if field == 'ead_extent' or photo_term(value)))


def mets_photo_terms(raw):
    root = cw.parse_xml(raw)
    return sorted({cw.text(el) for m in root.iter() if cw.ns(m.tag) in cw.MODS_NS and cw.local(m.tag)=='mods'
                   for el in m if cw.local(el.tag)=='genre' and cw.ns(el.tag)==cw.ns(m.tag) and photo_term(cw.text(el))})


def ancestors(node, parents):
    chain, seen = [], set()
    while node is not None:
        if node in seen or node not in parents:
            raise ValueError('Broken catalogue ancestor chain')
        seen.add(node)
        chain.append(node)
        node = parents[node]
    return chain


def candidates(db, index, register, online, sample, repo, entries, *, expected_nodes=683644, expected_objects=23899):
    parents = dict(db.execute('SELECT id,parent_id FROM nodes'))
    if len(parents)!=expected_nodes:
        raise ValueError('Unexpected catalogue size')
    nodes = {}
    groups = defaultdict(dict)
    for n, aid, comp, a, title, hierarchy, access, use in db.execute(
            'SELECT id,aid,component_id,aspace_uri,title,hierarchy,access_notes,use_notes FROM nodes ORDER BY id'):
        uri = online.get(n)
        if not uri or not uri.startswith('/objects/'):
            continue
        if not comp or not cross.check_pair(a,uri):
            raise ValueError('Online object identity mismatch')
        row = {'node_id':n,'aid':aid,'component_id':comp,'aspace_uri':a,'dimes_uri':uri,'title':title,
               'evidence':[], 'media_links':register['media'].get(str(n),[]), 'mets_image_locations':[],
               'own_access_note_present':bool(access), 'own_use_note_present':bool(use),
               'rights_status':'not_reviewed','thumbnail_status':'not_resolved'}
        if uri in sample:
            row['evidence'].append({'kind':'saved_api_genre_filter','value':'photographs','sha256':PHOTO_SHA})
        if TITLE_HINT.search(title) or TITLE_HINT.search(index[uri]['title']):
            row['evidence'].append({'kind':'own_title_hint','value':'photographic title token'})
        if TITLE_HINT.search(hierarchy):
            row['evidence'].append({'kind':'ancestor_title_hint','value':'photographic hierarchy token'})
        nodes[n]=row
        if comp in groups[aid]:
            raise ValueError('Duplicate online EAD component identity')
        groups[aid][comp]=row
    if len(nodes)!=expected_objects:
        raise ValueError('Unexpected observed object count')
    if len(sample & {r['dimes_uri'] for r in nodes.values()})!=len(sample):
        raise ValueError('Saved photograph observation unmatched')
    seen=set(); ead_bytes=0; ead_files=0
    for path, oid in sorted(entries.items()):
        if not path.startswith('ead/'):
            continue
        raw=bulk.verified(repo,path,oid); ead_bytes+=len(raw); ead_files+=1
        aid=Path(path).name
        if aid not in groups:
            continue
        working,_=bulk.prepare_ead(raw,aid)
        root=cw.parse_xml(working)
        for el in root.iter():
            if cw.ns(el.tag)!=cw.EAD_NS or not re.fullmatch(r'c(?:\d{2})?',cw.local(el.tag)):
                continue
            row=groups[aid].get(el.get('id'))
            if row is None:
                continue
            n=row['node_id']
            aspace={cw.text(x) for x in el.findall(Q+'did/'+Q+'unitid') if x.get('type')=='aspace_uri' and cw.ASPACE.fullmatch(cw.text(x))}
            if n in seen or aspace!={row['aspace_uri']}:
                raise ValueError('EAD component identity mismatch: '+aid)
            seen.add(n)
            row['evidence'] += [{'kind':k,'value':v,'path':path,'blob':oid} for k,v in ead_photo_terms(el)]
    if seen!=set(nodes):
        raise ValueError('Not all online objects matched original EAD')
    mets = {r[0]:r[1:] for r in db.execute('SELECT path,blob,node_id,status FROM digital_objects')}
    if set(mets)!={p for p in entries if p.startswith('mets/')}:
        raise ValueError('Pinned METS tree differs from catalogue')
    mets_bytes=0; mets_files=0
    for path, oid in sorted(entries.items()):
        if not path.startswith('mets/'):
            continue
        raw=bulk.verified(repo,path,oid); mets_bytes+=len(raw); mets_files+=1
        blob,n,status=mets[path]
        if blob!=oid:
            raise ValueError('METS blob mismatch')
        if status!='exact' or n not in nodes:
            continue
        row=nodes[n]
        row['evidence'] += [{'kind':'mets_genre','value':v,'path':path,'blob':oid} for v in mets_photo_terms(raw)]
        for l in media.inspect_mets(raw)['locations']:
            if l['direct_file_location'] and l['kind']=='image':
                row['mets_image_locations'].append({'path':path,'blob':oid,'policy':l['policy'],
                    'host':l['host'],'url':l['url'] if l['policy']=='explicit_iiif_candidate' else None,
                    'address_sha256':l.get('address_sha256'),'media_access':'not_checked'})
    for scope, count, size in [('ead',ead_files,ead_bytes),('mets',mets_files,mets_bytes)]:
        if (count,size)!=bulk.EXPECTED[scope][1:]:
            raise ValueError('Pinned XML coverage mismatch: '+scope)
    result=[]; counts=Counter({k:0 for k in ('api_photo_observation','structured_photo_metadata','title_hint','ancestor_hint','image_file_only','candidate_nodes','nodes_with_image_file_location','nodes_with_explicit_iiif_image_location','nodes_with_explicit_manifest','evidence_saved_api_genre_filter','evidence_ead_genreform','evidence_ead_physfacet','evidence_ead_extent','evidence_mets_genre','evidence_own_title_hint','evidence_ancestor_title_hint')}); aids=Counter(); represented=set()
    for n,row in sorted(nodes.items()):
        kinds={e['kind'] for e in row['evidence']}
        if not kinds and not row['mets_image_locations']:
            continue
        if 'saved_api_genre_filter' in kinds:
            tier='api_photo_observation'
        elif kinds & {'ead_genreform','ead_physfacet','ead_extent','mets_genre'}:
            tier='structured_photo_metadata'
        elif 'own_title_hint' in kinds:
            tier='title_hint'
        elif 'ancestor_title_hint' in kinds:
            tier='ancestor_hint'
        else:
            tier='image_file_only'
        counts[tier]+=1
        counts['candidate_nodes']+=1
        counts['nodes_with_image_file_location']+=bool(row['mets_image_locations'])
        counts['nodes_with_explicit_iiif_image_location']+=any(l['url'] for l in row['mets_image_locations'])
        counts['nodes_with_explicit_manifest']+=any(l['kind']=='iiif_manifest' for l in row['media_links'])
        for kind in kinds:
            counts['evidence_'+kind]+=1
        chain=ancestors(n,parents)
        row.update(tier=tier,ancestor_node_ids=chain[1:])
        if tier in ('api_photo_observation','structured_photo_metadata','title_hint'):
            represented.update(chain[1:]); aids[row['aid']]+=1
        result.append(row)
    return result, dict(counts), aids, len(represented)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('register','manifest','zip','db','checkout','out'):
        p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args()
    index,_,info=cw.load_index(cw.INDEX)
    if info['sha256']!=preview.INDEX_SHA:
        raise ValueError('Online index hash mismatch')
    register,online=verify_register(a.register,a.manifest,index)
    reported,sample=photo_list()
    reg.unpack_catalogue(a.zip,a.db)
    a.out.mkdir(parents=True,exist_ok=False)
    entries=bulk.acquire(a.checkout,a.out,['ead','mets'])
    with closing(sqlite3.connect(a.db.resolve().as_uri()+'?mode=ro&immutable=1',uri=True)) as db:
        db.execute('PRAGMA query_only=ON')
        meta=dict(db.execute('SELECT key,value FROM meta'))
        if meta.get('schema')!='2' or meta.get('source_commit')!=reg.SOURCE:
            raise ValueError('Catalogue metadata mismatch')
        rows,counts,aids,ancestor_count=candidates(db,index,register,online,sample,a.checkout,entries)
    (a.out/'photo-candidates.json').write_bytes(discovery.json_bytes(rows))
    summary={'status':'complete','catalogue_tag':reg.TAG,'catalogue_sha256':reg.DB_SHA,'source_commit':reg.SOURCE,
        'register_sha256':REGISTER_SHA,'online_index':info,'reported_api_photo_count':reported,'saved_api_photo_rows':len(sample),
        'counts':counts,'verified_ead_files':bulk.EXPECTED['ead'][1],'verified_mets_files':bulk.EXPECTED['mets'][1],'verified_ead_bytes':bulk.EXPECTED['ead'][2],'verified_mets_bytes':bulk.EXPECTED['mets'][2],'observed_object_nodes':23899,'observed_collections_excluded':3,'aids_with_direct_photo_hints':len(aids),'ancestors_with_direct_photo_hints':ancestor_count,
        'top_aids':aids.most_common(20),'thumbnail_urls_confirmed':0,'rights_reviewed':0,
        'cache_headers_observed':0,'rac_api_requests':0,'manifest_requests':0,'image_requests':0,
        'candidate_sha256':reg.file_sha(a.out/'photo-candidates.json'),
        'examples':[{k:r[k] for k in ('node_id','aid','dimes_uri','title','tier')} for tier in
                    ('api_photo_observation','structured_photo_metadata','title_hint','ancestor_hint','image_file_only')
                    for r in [x for x in rows if x['tier']==tier][:5]]}
    bulk.dump(a.out/'summary.json',summary)
    lines=['# Offline IIIF thumbnail candidate inventory','',f"Reported API photograph count: {reported}; saved identities: {len(sample)}.",
           '', '| Metric | Count |','|---|---:|']
    lines += [f'| {k} | {v} |' for k,v in sorted(counts.items())]
    lines += ['',f'Ancestor nodes with direct photo hints: {ancestor_count}.','',
              'Metadata candidates only. An image file is not necessarily a photograph; an ancestor title is not item-level evidence.',
              'No thumbnail addresses, rights clearance, current availability or HTTP cache headers verified. Zero RAC, manifest or image requests.',
              '',f"Candidate SHA-256: `{summary['candidate_sha256']}`"]
    (a.out/'report.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    bulk.dump(a.out/'artifact-sha256.json',{x.name:reg.file_sha(x) for x in sorted(a.out.iterdir()) if x.is_file()})


if __name__=='__main__':
    main()
