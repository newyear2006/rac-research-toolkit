#!/usr/bin/env python3
"""RAC-specific deterministic identifier hypothesis, tested against saved public evidence.

No network service calls. The CLI acquires only pinned Git metadata from GitHub.
No generated media URLs, no extrapolated online status or file identity.
"""
import argparse
from collections import Counter, defaultdict
from contextlib import closing
import json
from pathlib import Path
import re
import sqlite3
import uuid

import measure_bulk_metadata as bulk
import measure_ead_crosswalk as cw
import media_availability_register as reg
import media_identity_preview as preview
import media_inventory as inventory

ALPHABET = '23456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz'
RULE = 'rac-aspace-uri-uuid5-dns-base57-v1-hypothesis'
ASPACE = re.compile(r'/repositories/[1-9][0-9]*/(archival_objects|resources)/[1-9][0-9]*\Z')
LOG_SHA = 'e4743cc3505df6f017aa1d7eb91db2a2358794aee201c2e20feec4a6d0f5ecc6'


def short_id(aspace_uri):
    """Only exact canonical URI strings; do not normalize, guess, or request anything."""
    if not isinstance(aspace_uri, str) or not ASPACE.fullmatch(aspace_uri):
        raise ValueError('Noncanonical ArchivesSpace URI')
    n = uuid.uuid5(uuid.NAMESPACE_DNS, aspace_uri).int
    digits = []
    while n:
        n, r = divmod(n, len(ALPHABET))
        digits.append(ALPHABET[r])
    return ''.join(reversed(digits)).rjust(22, ALPHABET[0])


def check_pair(aspace, uri):
    return (isinstance(uri, str) and cw.URI.fullmatch(uri) is not None
            and isinstance(aspace, str) and ASPACE.fullmatch(aspace) is not None
            and short_id(aspace) == uri.rsplit('/', 1)[-1]
            and ('/resources/' not in aspace or uri.startswith('/collections/')))


def holdout(root):
    """Independent older public collection details, byte-checked against request log."""
    log = root / 'requests.jsonl'
    if reg.file_sha(log) != LOG_SHA:
        raise ValueError('Saved holdout request log hash mismatch')
    events = defaultdict(list)
    for line in log.read_text(encoding='utf-8-sig').splitlines():
        e = json.loads(line)
        if e.get('http_status') == 200 and not e.get('error'):
            events[e['url']].append(e)
    rows = []
    for path in sorted(root.glob('group-collections-*-detail.json')):
        raw = path.read_bytes()
        d = json.loads(raw)
        uri = d['uri']
        matching = [e for e in events[preview.API + uri] if e['sha256'] == cw.sha(raw)]
        ids = sorted({i['identifier'] for i in d['external_identifiers'] if i['source'] == 'archivesspace'})
        if (len(matching) != 1 or len(ids) != 1 or d['type'] != 'collection'
                or path.name != 'group-collections-' + uri.rsplit('/', 1)[-1] + '-detail.json'):
            raise ValueError('Holdout response provenance or identity mismatch: ' + path.name)
        rows.append({'uri': uri, 'aspace_uri': ids[0], 'response_sha256': cw.sha(raw),
                     'observed_utc': matching[0]['finished_utc'], 'match': check_pair(ids[0], uri)})
    if len(rows) != 27 or len({r['uri'] for r in rows}) != 27:
        raise ValueError('Holdout scope changed')
    return rows


def reviewed_pairs(evidence):
    positives, negatives = [], []
    for sample in evidence['samples']:
        for observation in sample['observations']:
            if observation['status'] not in ('exact_aspace_identity', 'different_aspace_identity'):
                continue
            if len(sample['aspace_uris']) != 1:
                raise ValueError('Unexpected reviewed sample identity')
            a = sample['aspace_uris'][0]
            u = observation['uri']
            row = {'aspace_uri': a, 'uri': u, 'match': check_pair(a, u)}
            (positives if observation['status'] == 'exact_aspace_identity' else negatives).append(row)
    if len(positives) != 7 or len(negatives) != 1:
        raise ValueError('Reviewed sample scope changed')
    return positives, negatives


def crosswalk(db, index):
    """Join only to *observed* public online identifiers, not a generated URL list.

    No title-based acceptance. Any competing local row or observed URI is ambiguous.
    An archival component may be an object or collection; a resource must be a collection.
    """
    by_id = defaultdict(list)
    for uri in index:
        by_id[uri.rsplit('/', 1)[-1]].append(uri)
    mets = {r[0] for r in db.execute("SELECT DISTINCT node_id FROM digital_objects WHERE status='exact' AND node_id IS NOT NULL")}
    matches = defaultdict(list)
    counts = Counter(catalogue_nodes=0, canonical_aspace_nodes=0, missing_aspace_nodes=0,
                     invalid_aspace_nodes=0, matched_nodes=0, matched_exact_mets_nodes=0,
                     matched_without_exact_mets_nodes=0, observed_uris_matched=0,
                     observed_uris_ambiguous=0, observed_uris_unmatched=0, observed_uris_type_conflict=0,
                     matched_title_equal=0, matched_title_different=0)
    for node, aid, comp, kind, a, title in db.execute('SELECT id,aid,component_id,kind,aspace_uri,title FROM nodes ORDER BY id'):
        counts['catalogue_nodes'] += 1
        if not a:
            counts['missing_aspace_nodes'] += 1
            continue
        if not isinstance(a, str) or not ASPACE.fullmatch(a):
            counts['invalid_aspace_nodes'] += 1
            continue
        counts['canonical_aspace_nodes'] += 1
        key = short_id(a)
        if key in by_id:
            matches[key].append({'node_id': node, 'aid': aid, 'component_id': comp, 'kind': kind,
                                 'aspace_uri': a, 'title': title, 'exact_mets': node in mets})
    rows = []
    for key, uris in sorted(by_id.items()):
        candidates = matches[key]
        if not candidates:
            status = 'unmatched'
        elif len(uris) != 1 or len(candidates) != 1:
            status = 'ambiguous'
        else:
            local = candidates[0]
            expected_kind = 'resource' if '/resources/' in local['aspace_uri'] else 'component'
            if local['kind'] != expected_kind or not check_pair(local['aspace_uri'], uris[0]):
                status = 'type_conflict'
            else:
                status = 'matched_by_rule'
                counts['matched_nodes'] += 1
                counts['matched_exact_mets_nodes' if local['exact_mets'] else 'matched_without_exact_mets_nodes'] += 1
                counts['matched_title_equal' if local['title'] == index[uris[0]]['title'] else 'matched_title_different'] += 1
        counts['observed_uris_' + ('matched' if status == 'matched_by_rule' else status)] += len(uris)
        rows.append({'observed_uris': sorted(uris), 'rule_id': key, 'status': status, 'local_candidates': candidates,
                     'online_evidence': 'saved_online_inventory_only', 'media_access': 'not_checked'})
    counts.update(exact_mets_nodes=len(mets), exact_mets_nodes_without_rule_match=len(mets)-counts['matched_exact_mets_nodes'],
                  saved_online_index_records=len(index))
    return rows, dict(counts)


def inspect_xml(repo, entries, db, rows, out):
    """Compare all original METS blobs with their exact catalogue rows and literal IDs."""
    db_rows = {r[0]:r[1:] for r in db.execute('SELECT path,blob,digital_id,node_id,status FROM digital_objects')}
    if set(db_rows) != set(entries):
        raise ValueError('METS paths differ between pinned catalogue and Git tree')
    accepted = {r['local_candidates'][0]['node_id']:r['observed_uris'][0] for r in rows if r['status']=='matched_by_rule'}
    observed = {uri.rsplit('/',1)[-1] for r in rows for uri in r['observed_uris']}
    counts = Counter(mets_verified=0, mets_bytes=0, mets_local_id_in_online_index=0,
                     mets_filename_id_in_online_index=0, mets_originalsloc_in_online_index=0,
                     mets_component_id_in_online_index=0, mets_local_id_agrees_with_rule=0,
                     mets_local_id_other_observed_id=0, mets_linked_to_rule_match=0,
                     mets_with_direct_iiif_candidate=0, mets_with_iiif_id_agreeing_with_rule=0,
                     mets_identity_unresolved=0)
    with (out/'mets-identities.jsonl').open('w', encoding='utf-8') as stream:
        for path, oid in sorted(entries.items()):
            blob, digital, node, status = db_rows[path]
            if blob != oid:
                raise ValueError('Catalogue METS blob mismatch: ' + path)
            raw = bulk.verified(repo, path, oid)
            counts['mets_verified'] += 1
            counts['mets_bytes'] += len(raw)
            root = cw.parse_xml(raw)
            parsed = inventory.inspect_mets(raw)
            mods = [n for n in root.iter() if cw.ns(n.tag) in cw.MODS_NS and cw.local(n.tag)=='mods']
            ids = {''.join(x.itertext()).strip() for x in root.iter()
                   if cw.ns(x.tag) in cw.MODS_NS and cw.local(x.tag) in ('identifier','recordIdentifier')
                   and x.get('type')=='local' and ''.join(x.itertext()).strip()}
            if ids != {digital}:
                raise ValueError('METS local ID differs from pinned catalogue: ' + path)
            originals = {cw.text(x) for m in mods for x in m if cw.local(x.tag)=='note' and x.get('type')=='originalsloc'}
            identity = parsed['identity']
            component = identity['component_id'] if identity else None
            match = accepted.get(node) if status == 'exact' else None
            derived = match.rsplit('/',1)[-1] if match else None
            literal_iiif = [l['url'] for l in parsed['locations'] if l['direct_file_location'] and l['policy']=='explicit_iiif_candidate']
            counts['mets_local_id_in_online_index'] += digital in observed
            counts['mets_filename_id_in_online_index'] += Path(path).stem in observed
            counts['mets_originalsloc_in_online_index'] += bool(originals & observed)
            counts['mets_component_id_in_online_index'] += component in observed
            counts['mets_local_id_agrees_with_rule'] += digital == derived
            counts['mets_local_id_other_observed_id'] += digital in observed and derived is not None and digital != derived
            counts['mets_linked_to_rule_match'] += match is not None
            counts['mets_with_direct_iiif_candidate'] += bool(literal_iiif)
            counts['mets_with_iiif_id_agreeing_with_rule'] += bool(derived and any(u.rsplit('/',1)[-1]==derived for u in literal_iiif))
            counts['mets_identity_unresolved'] += identity is None
            stream.write(json.dumps({'path':path,'blob':oid,'xml_sha256':bulk.sha(raw),'node_id':node,
                'catalogue_mets_status':status,'digital_id':digital,'component_id':component,
                'literal_id_in_index':digital in observed,'rule_observed_uri':match,
                'literal_iiif_candidates':literal_iiif,'media_access':'not_checked'},sort_keys=True)+'\n')
    return dict(counts)


def child_links(rows):
    if reg.file_sha(reg.COLTON) != reg.COLTON_SHA:
        raise ValueError('Saved child list hash mismatch')
    matched = {r['observed_uris'][0]:r['local_candidates'][0]['node_id'] for r in rows if r['status']=='matched_by_rule'}
    children = reg.read_json(reg.COLTON)['results']
    result = []
    for child in children:
        uri = child['uri']
        if uri not in matched or child.get('online') is not True:
            continue
        d = preview.detail_record(json.dumps(child).encode(), uri)
        result.append({'uri':uri,'node_id':matched[uri], 'source_sha256':reg.COLTON_SHA,
                       'identity':'rule_match_not_independent_detail_confirmation',
                       'links':[l for l in d['links'] if l['url']], 'media_access':'not_checked'})
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('raw', 'zip', 'db', 'checkout', 'out'):
        p.add_argument('--'+name, type=Path, required=True)
    a = p.parse_args()
    evidence = reg.verify_evidence(a.raw)
    positive, negative = reviewed_pairs(evidence)
    controls = holdout(cw.INDEX.parent)
    if not all(r['match'] for r in positive+controls) or any(r['match'] for r in negative):
        raise ValueError('Identifier hypothesis did not reproduce; do not promote candidates')
    index, _, info = cw.load_index(cw.INDEX)
    if info['sha256'] != preview.INDEX_SHA:
        raise ValueError('Online index hash mismatch')
    reg.unpack_catalogue(a.zip, a.db)
    a.out.mkdir(parents=True, exist_ok=False)
    with closing(sqlite3.connect(a.db.resolve().as_uri()+'?mode=ro&immutable=1', uri=True)) as db:
        db.execute('PRAGMA query_only=ON')
        meta = dict(db.execute('SELECT key,value FROM meta'))
        if meta.get('schema') != '2' or meta.get('source_commit') != reg.SOURCE:
            raise ValueError('Catalogue metadata mismatch')
        rows, counts = crosswalk(db, index)
        if counts['catalogue_nodes'] != 683644 or counts['exact_mets_nodes'] != 22809:
            raise ValueError('Unexpected catalogue coverage denominator')
        # The prior API-confirmed cases must also match the independent catalogue scan.
        previous = reg.register(db, evidence)['records']
        matched = {(r['local_candidates'][0]['node_id'], r['observed_uris'][0]) for r in rows if r['status']=='matched_by_rule'}
        if len(previous) != 7 or not all((r['node_id'], r['dimes_uri']) in matched for r in previous):
            raise ValueError('Previously confirmed exact catalogue joins did not reproduce')
        with (a.out/'crosswalk.jsonl').open('w',encoding='utf-8') as stream:
            for row in rows:
                stream.write(json.dumps(row,ensure_ascii=False,sort_keys=True)+'\n')
        children = child_links(rows)
        entries = bulk.acquire(a.checkout, a.out, ['mets'])
        counts.update(inspect_xml(a.checkout, entries, db, rows, a.out))
        if counts['mets_verified'] != bulk.EXPECTED['mets'][1] or counts['mets_bytes'] != bulk.EXPECTED['mets'][2]:
            raise ValueError('Incomplete original METS inventory')
    counts.update(reviewed_positive_matches=len(positive), reviewed_negative_rejected=len(negative),
                  independent_collection_matches=len(controls), saved_children_rule_matches=len(children),
                  saved_children_explicit_links=sum(len(r['links']) for r in children), rac_requests=0, media_requests=0)
    result = {'status':'complete','rule':RULE,'counts':counts,'source_commit':reg.SOURCE,
              'catalogue_tag':reg.TAG,'catalogue_sha256':reg.DB_SHA,'mets_tree':bulk.EXPECTED['mets'][0],
              'online_index':info,'identity_evidence_manifest_sha256':reg.MANIFEST_SHA,
              'holdout_log_sha256':LOG_SHA,'parser_sha256':reg.file_sha(Path(__file__)),
              'dependencies_sha256':{Path(m.__file__).name:reg.file_sha(Path(m.__file__)) for m in (bulk,cw,reg,preview,inventory)},
              'observed_utc':bulk.utc(),'availability':'not_checked','scope':'offline derived candidate crosswalk; no generated media URLs'}
    cw.dump(a.out/'summary.json',result)
    cw.dump(a.out/'controls.json',{'reviewed_positive':positive,'reviewed_negative':negative,'independent_collections':controls})
    cw.dump(a.out/'saved-child-links.json',children)
    lines = ['# Offline RAC identity crosswalk', '', 'Rule: UUIDv5 (DNS namespace), exact ArchivesSpace URI, base57 ShortUUID.', '',
             'Matches are deterministic identity candidates backed by a saved public online index, not independent per-object detail confirmations. No direct media requests or new RAC API calls. No inferred media URLs.', '',
             '| Measure | Count |','|---|---:|']
    lines.extend(f'| {k} | {v:,} |' for k,v in counts.items())
    lines.extend(['','Unmatched means not reconciled against this snapshot, never offline. Title differences do not decide identity.',''])
    (a.out/'report.md').write_text('\n'.join(lines),encoding='utf-8')
    cw.dump(a.out/'artifact-sha256.json',{f.name:reg.file_sha(f) for f in sorted(a.out.iterdir()) if f.is_file()})


if __name__ == '__main__':
    main()
