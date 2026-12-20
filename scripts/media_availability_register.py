#!/usr/bin/env python3
"""Build a small, auditable media register from existing evidence; no RAC requests."""
import argparse
import collections
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import zipfile

import measure_ead_crosswalk as cw
import media_identity_preview as preview

RUN = 50650012949
SOURCE = '70e53b6748e7b206585fa25be6c5be265ff9cb5d'
TAG = 'catalogue-2026-12-19-v2'
DB_SHA = '43885d2ef3f9711bf3b53a7835aa4b67ea4d8cfb043554e35e3dc102b21b21d7'
ZIP_SHA = 'e7a579f4c9e753864f37c06085759fb88414f516e1c97b288ddc10164841a111'
DB_BYTES = 1308585984
MANIFEST_SHA = 'e68a12a40852b1101d92fe2aa02f3a998ddc0a0f992fc9bde5f259492f11f08c'
COLTON = Path('data/reference/colton-batch-2026-12-18.json')
COLTON_SHA = '8ac6194eb8669e0f52e61a23844f8001c5513ef7a379dcb7daa4d247467529dd'
MANUAL_PDFS = {
    'https://iiif.rockarch.org/pdfs/DjzRLg9zn6HqHRG2JuT29D',
    'https://iiif.rockarch.org/pdfs/6vrGwdyJDU8LYYmWsRhaUW',
    'https://iiif.rockarch.org/pdfs/ckpxvhonmS4YGarxk8DNTj',
}


def file_sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def read_json(path):
    return json.loads(path.read_bytes())


def verify_evidence(root):
    manifest_path = root / 'artifact-sha256.json'
    if file_sha(manifest_path) != MANIFEST_SHA:
        raise ValueError('Identity evidence manifest differs from reviewed run')
    manifest = read_json(manifest_path)
    for name, digest in manifest.items():
        if Path(name).name != name or file_sha(root / name) != digest:
            raise ValueError('Raw evidence missing or changed: ' + name)
    plan = read_json(root / 'plan.json')
    if plan['source_commit'] != SOURCE:
        raise ValueError('Wrong source export')
    requests = preview.validate_plan(plan)
    events = [json.loads(x) for x in (root / 'rac-requests.jsonl').read_text(encoding='utf-8-sig').splitlines()]
    if len(events) != len(requests) or len(events) != 8:
        raise ValueError('Expected complete reviewed detail experiment')
    details = {}
    for r, event in zip(requests, events):
        raw = preview.response_bytes(root / r['file'])
        if (event['url'] != preview.API + r['uri'] or event['http_status'] != 200 or event['error'] or
                event['attempt'] != 1 or cw.sha(raw) != event['sha256']):
            raise ValueError('Invalid detail provenance')
        d = preview.detail_record(raw, r['uri'])
        d['observed_utc'] = event['finished_utc']
        details[r['uri']] = d
    rows = preview.compare(plan, details)
    observed = read_json(root / 'identity-observations.json')
    if observed != {'samples': rows, 'details': list(details.values())}:
        raise ValueError('Derived identity observations do not reproduce')
    return observed


def unpack_catalogue(archive, target):
    if file_sha(archive) != ZIP_SHA:
        raise ValueError('Catalogue ZIP hash mismatch')
    with zipfile.ZipFile(archive) as z:
        i = z.getinfo('catalogue.sqlite')
        if i.file_size != DB_BYTES:
            raise ValueError('Catalogue size mismatch')
        with z.open(i) as src, target.open('xb') as dst:
            while block := src.read(1024 * 1024):
                dst.write(block)
    if file_sha(target) != DB_SHA:
        raise ValueError('Catalogue hash mismatch')


def register(db, evidence):
    details = {d['uri']: d for d in evidence['details']}
    accepted, unresolved = [], []
    for s in evidence['samples']:
        if s['match_status'] != 'one_observed_exact_candidate' or s['untested_candidate_count']:
            unresolved.append({'path': s['path'], 'status': s['match_status'], 'untested': s['untested_candidate_count']})
            continue
        matches = [o for o in s['observations'] if o['status'] == 'exact_aspace_identity']
        if len(matches) != 1 or len(s['aspace_uris']) != 1:
            raise ValueError('Inconsistent identity evidence')
        d = details[matches[0]['uri']]
        if d['aspace_uris'] != s['aspace_uris']:
            raise ValueError('Detail identity differs')
        nodes = db.execute('SELECT id,aid,component_id FROM nodes WHERE aspace_uri=?', s['aspace_uris']).fetchall()
        if len(nodes) != 1 or tuple(nodes[0][1:]) != (s['finding_aid'], s['component_id']):
            unresolved.append({'path': s['path'], 'status': 'catalogue_identity_missing_or_ambiguous'}); continue
        node = nodes[0][0]
        met = db.execute('SELECT path,blob FROM digital_objects WHERE node_id=? AND status=\'exact\'', (node,)).fetchall()
        if not any(Path(p).name == s['path'] and blob == s['git_blob_sha'] for p, blob in met):
            unresolved.append({'path': s['path'], 'status': 'catalogue_mets_not_confirmed'}); continue
        links = []
        for l in d['links'] if d['online'] else []:
            if l['policy'] != 'explicit_iiif_candidate' or not l['url']:
                continue
            if cw.sha(l['url'].encode()) != l['address_sha256']:
                raise ValueError('Address digest mismatch')
            links.append({**l, 'manual_access_observation': ({'date': '2026-12-20', 'status': 'user_reported_pdf_opened',
                         'scope': 'manual browser observation, no byte hash or page count'} if l['url'] in MANUAL_PDFS else None),
                          'document_processing': {'page_count': None, 'text_layer': 'not_measured', 'ocr_quality': 'not_measured'}})
        accepted.append({'node_id': node, 'aid': s['finding_aid'], 'component_id': s['component_id'],
                         'aspace_uri': s['aspace_uris'][0], 'mets_path': s['path'], 'mets_sha256': s['xml_sha256'],
                         'dimes_uri': d['uri'], 'title': d['title'], 'online_reported': d['online'],
                         'observed_utc': d['observed_utc'], 'detail_sha256': d['sha256'],
                         'identity': 'exact_aspace_and_pinned_catalogue_mets', 'links': links})
    # Multiple distinct DIMES IDs for a node must not silently win.
    by_node = collections.defaultdict(set)
    for r in accepted:
        by_node[r['node_id']].add(r['dimes_uri'])
    keep = []
    for r in accepted:
        if len(by_node[r['node_id']]) == 1:
            keep.append(r)
        else:
            unresolved.append({'path': r['mets_path'], 'status': 'multiple_dimes_ids_for_node'})
    return {'schema_version': 1, 'kind': 'partial_media_availability_register', 'catalogue': TAG,
            'catalogue_sha256': DB_SHA, 'source_commit': SOURCE, 'evidence_run': RUN,
            'evidence_manifest_sha256': MANIFEST_SHA, 'coverage': 'exploratory_sample_not_complete',
            'records': sorted(keep, key=lambda x: (x['node_id'], x['mets_path'])), 'unresolved': unresolved}


def coverage(db, reg):
    by_uri = collections.defaultdict(set)
    mets_nodes = {r[0] for r in db.execute("SELECT DISTINCT node_id FROM digital_objects WHERE status='exact' AND node_id IS NOT NULL")}
    explicit_nodes = set()
    for node, raw in db.execute("SELECT id,dimes_links FROM nodes WHERE dimes_links <> '[]'"):
        for uri in json.loads(raw):
            if cw.URI.fullmatch(uri):
                by_uri[uri].add(node); explicit_nodes.add(node)
    if file_sha(COLTON) != COLTON_SHA:
        raise ValueError('Saved child list hash mismatch')
    children = read_json(COLTON)['results']
    child_candidates = [{'uri': r['uri'], 'nodes': sorted(by_uri.get(r['uri'], ())), 'files_present': bool(r.get('files'))}
                        for r in children if r.get('online') is True and cw.URI.fullmatch(r['uri'])]
    index, _, info = cw.load_index(cw.INDEX)
    if info['sha256'] != preview.INDEX_SHA:
        raise ValueError('Saved online index hash mismatch')
    return {'catalogue_nodes': db.execute('SELECT count(*) FROM nodes').fetchone()[0], 'exact_mets_nodes': len(mets_nodes),
            'nodes_with_explicit_dimes_links': len(explicit_nodes), 'explicit_dimes_uris': len(by_uri),
            'explicit_dimes_uris_unique_node': sum(len(v)==1 for v in by_uri.values()),
            'explicit_dimes_uris_multiple_nodes': sum(len(v)>1 for v in by_uri.values()),
            'mets_nodes_with_explicit_dimes_links': len(mets_nodes & explicit_nodes),
            'explicit_uris_in_saved_online_index': len(by_uri.keys() & index.keys()),
            'saved_online_index_records': len(index), 'saved_children_candidates': child_candidates,
            'saved_children_with_external_identifiers': sum(bool(r.get('external_identifiers')) for r in children),
            'registered_nodes': len({r['node_id'] for r in reg['records']}),
            'registered_links': sum(len(r['links']) for r in reg['records']),
            'manual_pdf_observations': len({l['url'] for r in reg['records'] for l in r['links'] if l['manual_access_observation']}),
            'unresolved_sample_rows': len(reg['unresolved']), 'rac_requests': 0, 'media_requests': 0}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--raw', type=Path, required=True)
    p.add_argument('--zip', type=Path, required=True)
    p.add_argument('--db', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True)
    a = p.parse_args()
    evidence = verify_evidence(a.raw)
    unpack_catalogue(a.zip, a.db)
    with closing(sqlite3.connect(a.db.resolve().as_uri()+'?mode=ro&immutable=1', uri=True)) as db:
        db.execute('PRAGMA query_only=ON')
        meta = dict(db.execute('SELECT key,value FROM meta'))
        if meta.get('schema') != '2' or meta.get('source_commit') != SOURCE:
            raise ValueError('Catalogue metadata mismatch')
        reg = register(db, evidence)
        stats = coverage(db, reg)
    a.out.mkdir(parents=True, exist_ok=False)
    cw.dump(a.out/'media-register.json', reg)
    cw.dump(a.out/'summary.json', stats)
    lines = ['# Media availability register — offline preview', '', 'Partial sample, not a complete availability index. No new RAC or media requests.', '', '| Measure | Count |', '|---|---:|']
    lines += [f'| {k} | {v} |' for k,v in stats.items() if isinstance(v,int)]
    lines += ['', 'Saved child list links are candidates only; they are not promoted to exact identity. Manual PDF observations are not automated checks. Missing entries never mean offline.']
    (a.out/'report.md').write_text('\n'.join(lines)+'\n', encoding='utf-8')
    cw.dump(a.out/'artifact-sha256.json', {p.name:file_sha(p) for p in sorted(a.out.iterdir())})
    if stats['registered_nodes'] != 7 or stats['registered_links'] != 14 or stats['manual_pdf_observations'] != 3:
        raise ValueError('Reviewed sample did not reproduce in catalogue; see evidence')


if __name__ == '__main__':
    main()
