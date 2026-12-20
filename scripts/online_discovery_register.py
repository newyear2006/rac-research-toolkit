#!/usr/bin/env python3
"""Deterministic, catalogue-bound discovery sidecar from pinned offline evidence.

No network code. No generated media URLs. A saved online observation is not
proof of current media access, and absence from the snapshot is not offline.
"""
import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import re
import sqlite3

import media_availability_register as reg
import media_identity_preview as preview
import media_offline_crosswalk as cross
import measure_ead_crosswalk as cw

CROSS_RUN = 50662087979
REGISTER_RUN = 50657017109
CROSS_MANIFEST = '91b6d9476b9da0608aa28720a462544f3423b20678ab75f7215c68ee78644694'
REGISTER_MANIFEST = 'ab150943b0e972247c800be7bf6e2e38ea626e94a32a20cefd7db5380068b832'
CROSS_COMPACT = {'summary.json', 'controls.json', 'saved-child-links.json', 'report.md'}
REGISTER_FILES = {'summary.json', 'media-register.json', 'report.md'}
VERSION = 'rac-online-discovery-2026-12-18-v1'
FILENAME = 'online-discovery.json'
EXPECTED = {'catalogue_nodes': 683644, 'canonical_aspace_nodes': 683644,
            'saved_online_index_records': 23902, 'matched_nodes': 23902,
            'matched_exact_mets_nodes': 22531, 'matched_without_exact_mets_nodes': 1371,
            'exact_mets_nodes': 22809, 'exact_mets_nodes_without_rule_match': 278,
            'observed_uris_matched': 23902, 'observed_uris_ambiguous': 0,
            'observed_uris_unmatched': 0, 'observed_uris_type_conflict': 0}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode('utf-8')


def crosswalk_sha(rows):
    """Use exactly the JSONL serialization from the reviewed crosswalk run."""
    h = hashlib.sha256()
    for row in rows:
        h.update((json.dumps(row, ensure_ascii=False, sort_keys=True) + '\n').encode('utf-8'))
    return h.hexdigest()


def verify_compact(root, manifest_sha, required):
    path = root / 'artifact-sha256.json'
    if reg.file_sha(path) != manifest_sha:
        raise ValueError('Reviewed evidence manifest hash mismatch')
    manifest = reg.read_json(path)
    if not required <= manifest.keys():
        raise ValueError('Reviewed evidence missing required manifest entries')
    if {p.name for p in root.iterdir()} != required | {path.name}:
        raise ValueError('Unexpected compact evidence contents')
    for name in required:
        if reg.file_sha(root / name) != manifest[name]:
            raise ValueError('Reviewed evidence file hash mismatch: ' + name)
    return manifest


def checked_link(link, source, source_sha, observed_utc):
    field = link['field']
    url = link['url']
    prefix = {'download': 'pdfs', 'manifest': 'manifests'}.get(field)
    if (prefix is None or not isinstance(url, str) or not re.fullmatch(
            r'https://iiif\.rockarch\.org/' + prefix + r'/[A-Za-z0-9]+', url)
            or link['policy'] != 'explicit_iiif_candidate' or link['media_access'] != 'not_checked'
            or digest(url.encode()) != link['address_sha256']
            or not re.fullmatch(r'[a-f0-9]{64}', source_sha)):
        raise ValueError('Unsafe or unverified link evidence')
    manual = link.get('manual_access_observation')
    if manual is not None and (source != 'exact_detail' or field != 'download'
            or url not in reg.MANUAL_PDFS or manual.get('status') != 'user_reported_pdf_opened'
            or manual.get('date') != '2026-12-20'):
        raise ValueError('Invalid manual access observation')
    return {'url': url, 'kind': 'pdf' if field == 'download' else 'iiif_manifest',
            'source': source, 'source_sha256': source_sha, 'observed_utc': observed_utc,
            'address_sha256': link['address_sha256'], 'media_access': 'not_checked',
            'manual_access_observation': manual}


def assemble(rows, mets_nodes, reviewed, children, index_info, child_observed):
    """All rows are from the independently reproduced, checked crosswalk.

    Sparse link table keeps the snapshot index small; missing link rows mean
    no explicit current media address in this register, not inaccessible.
    """
    matched = {}
    uri_set = set()
    for r in rows:
        if r['status'] != 'matched_by_rule':
            raise ValueError('Unexpected unresolved reviewed crosswalk row')
        if len(r['local_candidates']) != 1 or len(r['observed_uris']) != 1:
            raise ValueError('Ambiguous crosswalk row')
        c, uri = r['local_candidates'][0], r['observed_uris'][0]
        node = c['node_id']
        if (type(node) is not int or node <= 0 or node in matched or uri in uri_set
                or not cross.check_pair(c['aspace_uri'], uri) or c['exact_mets'] != (node in mets_nodes)):
            raise ValueError('Conflicting node, URI or METS identity')
        matched[node] = (c, uri)
        uri_set.add(uri)
    links_by_node = {}
    detail_nodes = set()
    child_nodes = set()
    # Separate evidence groups: a manual access observation only attaches to
    # its original URL, never to the node or an alternative manifestation.
    for row in reviewed:
        n = row['node_id']
        if n not in matched or n in detail_nodes:
            raise ValueError('Duplicate or unmatched exact-detail node')
        c, uri = matched[n]
        if (row['dimes_uri'] != uri or row['aspace_uri'] != c['aspace_uri']
                or row['aid'] != c['aid'] or row['component_id'] != c['component_id']
                or n not in mets_nodes or row['online_reported'] is not True
                or row['identity'] != 'exact_aspace_and_pinned_catalogue_mets'):
            raise ValueError('Exact-detail record conflicts with catalogue')
        detail_nodes.add(n)
        links_by_node[n] = [checked_link(l, 'exact_detail', row['detail_sha256'], row['observed_utc']) for l in row['links']]
    for row in children:
        n = row['node_id']
        if (n not in matched or n in child_nodes or n in detail_nodes or row['uri'] != matched[n][1]
                or row['source_sha256'] != reg.COLTON_SHA or row['media_access'] != 'not_checked'
                or row['identity'] != 'rule_match_not_independent_detail_confirmation'):
            raise ValueError('Child record conflicts with catalogue or reviewed evidence scope')
        child_nodes.add(n)
        links_by_node[n] = [checked_link(l, 'saved_children_rule_match', row['source_sha256'], child_observed) for l in row['links']]
    ids = sorted(mets_nodes | matched.keys())
    # Positional rows are versioned in the manifest and top-level columns.
    # Null URI means not observed in the pinned online snapshot, never offline.
    records = [[n, matched[n][1] if n in matched else None, n in mets_nodes] for n in ids]
    all_links = [l for ls in links_by_node.values() for l in ls]
    if len({l['url'] for l in all_links}) != len(all_links):
        raise ValueError('Unexpected repeated link in reviewed scope; review provenance')
    counts = {'historical_mets_nodes': len(mets_nodes), 'snapshot_online_nodes': len(matched),
              'both': len(mets_nodes & matched.keys()), 'snapshot_only': len(matched.keys() - mets_nodes),
              'mets_only': len(mets_nodes - matched.keys()), 'union_nodes': len(ids),
              'exact_detail_nodes': len(detail_nodes), 'saved_children_nodes': len(child_nodes),
              'nodes_with_explicit_media_links': sum(bool(ls) for ls in links_by_node.values()),
              'explicit_media_links': len(all_links),
              'manual_pdf_observations': sum(l['manual_access_observation'] is not None for l in all_links)}
    return {'schema_version': 1, 'kind': 'rac_online_discovery_register', 'version': VERSION,
            'catalogue': {'tag': reg.TAG, 'sha256': reg.DB_SHA, 'source_commit': reg.SOURCE, 'schema': 2},
            'snapshot': {k: index_info[k] for k in ('sha256', 'started_utc', 'finished_utc')},
            'identity_rule': cross.RULE,
            'evidence': {'crosswalk_run': CROSS_RUN, 'crosswalk_manifest_sha256': CROSS_MANIFEST,
                         'register_run': REGISTER_RUN, 'register_manifest_sha256': REGISTER_MANIFEST,
                         'children_sha256': reg.COLTON_SHA},
            'columns': ['node_id', 'observed_dimes_uri', 'historical_exact_mets'],
            'records': records, 'media': {str(n): links_by_node[n] for n in sorted(links_by_node)},
            'counts': counts, 'scope': 'saved_online_observations_not_current_availability'}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('crosswalk', 'register', 'zip', 'db', 'out'):
        p.add_argument('--' + name, type=Path, required=True)
    a = p.parse_args()
    manifest = verify_compact(a.crosswalk, CROSS_MANIFEST, CROSS_COMPACT)
    verify_compact(a.register, REGISTER_MANIFEST, REGISTER_FILES)
    prior = reg.read_json(a.crosswalk / 'summary.json')
    reviewed = reg.read_json(a.register / 'media-register.json')
    if (prior['status'] != 'complete' or prior['rule'] != cross.RULE or prior['catalogue_tag'] != reg.TAG
            or prior['catalogue_sha256'] != reg.DB_SHA or prior['source_commit'] != reg.SOURCE
            or reviewed['catalogue'] != reg.TAG or reviewed['catalogue_sha256'] != reg.DB_SHA
            or reviewed['source_commit'] != reg.SOURCE or reviewed['evidence_run'] != reg.RUN
            or reviewed['evidence_manifest_sha256'] != reg.MANIFEST_SHA):
        raise ValueError('Evidence catalogue or rule mismatch')
    index, _, info = cw.load_index(cw.INDEX)
    if info != prior['online_index'] or info['sha256'] != preview.INDEX_SHA:
        raise ValueError('Saved index differs from reviewed crosswalk')
    reg.unpack_catalogue(a.zip, a.db)
    with closing(sqlite3.connect(a.db.resolve().as_uri() + '?mode=ro&immutable=1', uri=True)) as db:
        db.execute('PRAGMA query_only=ON')
        meta = dict(db.execute('SELECT key,value FROM meta'))
        if meta.get('schema') != '2' or meta.get('source_commit') != reg.SOURCE:
            raise ValueError('Catalogue metadata mismatch')
        rows, stats = cross.crosswalk(db, index)
        if (any(stats.get(k) != v or prior['counts'].get(k) != v for k, v in EXPECTED.items())
                or crosswalk_sha(rows) != manifest['crosswalk.jsonl']):
            raise ValueError('Recomputed crosswalk differs from reviewed run')
        mets_nodes = {r[0] for r in db.execute("SELECT DISTINCT node_id FROM digital_objects WHERE status='exact' AND node_id IS NOT NULL")}
    children = cross.child_links(rows)
    if children != reg.read_json(a.crosswalk / 'saved-child-links.json'):
        raise ValueError('Saved child evidence does not reproduce')
    provenance = reg.read_json(reg.COLTON.with_suffix('.provenance.json'))['request']
    if provenance['sha256'] != reg.COLTON_SHA or provenance['http_status'] != 200 or provenance['error']:
        raise ValueError('Child provenance mismatch')
    output = assemble(rows, mets_nodes, reviewed['records'], children, info, provenance['finished_utc'])
    expected = {'union_nodes': 24180, 'snapshot_online_nodes': 23902, 'historical_mets_nodes': 22809,
                'both': 22531, 'snapshot_only': 1371, 'mets_only': 278, 'exact_detail_nodes': 7,
                'saved_children_nodes': 8, 'nodes_with_explicit_media_links': 15,
                'explicit_media_links': 30, 'manual_pdf_observations': 3}
    if output['counts'] != expected:
        raise ValueError('Discovery register counts differ from reviewed scope')
    raw = json_bytes(output)
    a.out.mkdir(parents=True, exist_ok=False)
    candidate = a.out / 'candidate'
    candidate.mkdir()
    (candidate / FILENAME).write_bytes(raw)
    release = {'schema_version': 1, 'kind': 'rac_online_discovery_manifest', 'version': VERSION,
               'catalogue': output['catalogue'], 'snapshot': output['snapshot'], 'counts': output['counts'],
               'file': {'name': FILENAME, 'sha256': digest(raw), 'bytes': len(raw)}, 'evidence': output['evidence']}
    (candidate / 'online-discovery-manifest.json').write_bytes(json_bytes(release))
    summary = {**release, 'status': 'unpublished_candidate', 'rac_requests': 0, 'media_requests': 0,
               'recomputed_crosswalk_sha256': manifest['crosswalk.jsonl'],
               'manifest_sha256': reg.file_sha(candidate / 'online-discovery-manifest.json')}
    cw.dump(a.out / 'summary.json', summary)
    lines = ['# Online discovery register candidate', '', 'Unpublished; exact V2 only. No live RAC or media calls.',
             '', f"Snapshot: {info['started_utc']} – {info['finished_utc']}", '', '| Measure | Count |', '|---|---:|']
    lines += [f'| {k} | {v:,} |' for k, v in output['counts'].items()]
    lines += ['', f'Register bytes: {len(raw):,}', f'Register SHA-256: `{digest(raw)}`',
              'Snapshot absence is not evidence of offline status. Explicit media links are metadata, not media checks.', '']
    (a.out / 'report.md').write_text('\n'.join(lines), encoding='utf-8')
    cw.dump(a.out / 'artifact-sha256.json', {str(f.relative_to(a.out)): reg.file_sha(f)
            for f in sorted(a.out.rglob('*')) if f.is_file()})


if __name__ == '__main__':
    main()
