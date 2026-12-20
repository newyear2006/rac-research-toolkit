#!/usr/bin/env python3
"""Bounded METS/EAD to DIMES identity experiment; never request media content."""
import argparse
import collections
import json
import os
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit

import measure_ead_crosswalk as cw

INDEX_SHA = '4f7f4abff0c0f35921a2cc217d4bdb53b3c5a772114a8f53c82c21f27cedd184'
MAX_REQUESTS = 8
MAX_RESPONSE = 8 * 1024 * 1024
API = 'https://api.rockarch.org'


def make_plan(rows, ead, by_uri, by_title):
    """Use explicit own EAD links and exact titles for discovery, never for identity."""
    samples = []
    for r in rows:
        matches = ead[r['finding_aid']]['matches'].get(r['component_id'], [])
        e = matches[0] if len(matches) == 1 else None
        titles = cw.unique([r['digital_title'], r['component_title'], e['title'] if e else ''])
        explicit = sorted(set(e['explicit_dimes_links'])) if e else []
        candidates = sorted({u for t in titles for u in by_title.get(t, [])} | set(explicit))
        samples.append({**r, 'ead_status': 'exact' if e else 'ambiguous' if matches else 'missing',
                        'ead_sha256': ead[r['finding_aid']].get('xml_sha256'),
                        'aspace_uris': e['aspace_uris'] if e else [], 'ead_title': e['title'] if e else None,
                        'explicit_links': explicit, 'candidate_uris': candidates})
    eligible = [r for r in samples if r['ead_status'] == 'exact' and len(r['aspace_uris']) == 1]
    # Prefer independently observed explicit links; include a small ambiguous title group
    # as a negative control, then diversify across finding aids before filling the budget.
    requests = {}
    def add(uri, reason):
        if len(requests) < MAX_REQUESTS and cw.URI.fullmatch(uri):
            requests.setdefault(uri, reason)
    for r in eligible:
        for uri in r['explicit_links']:
            add(uri, 'explicit_ead_link')
            if len(requests) >= 2: break
        if len(requests) >= 2: break
    ambiguous = sorted((r for r in eligible if 2 <= len(r['candidate_uris']) <= 3),
                       key=lambda r: (len(r['candidate_uris']), r['path']))
    if ambiguous:
        for uri in ambiguous[0]['candidate_uris']: add(uri, 'ambiguous_title_control')
    singles = sorted((r for r in eligible if len(r['candidate_uris']) == 1), key=lambda r: r['path'])
    seen = set()
    for r in singles:
        if r['finding_aid'] not in seen:
            add(r['candidate_uris'][0], 'unique_candidate_diverse_aid'); seen.add(r['finding_aid'])
    for r in singles: add(r['candidate_uris'][0], 'unique_title_candidate')
    return {'samples': samples, 'requests': [{'uri': u, 'reason': why, 'file': f'detail-{i:02d}.json'}
                                             for i, (u, why) in enumerate(requests.items(), 1)]}


def validate_plan(plan):
    requests = plan['requests']
    if not isinstance(requests, list) or len(requests) > MAX_REQUESTS:
        raise ValueError('Detail request budget exceeded')
    seen = set()
    for i, r in enumerate(requests, 1):
        if not cw.URI.fullmatch(r['uri']) or r['file'] != f'detail-{i:02d}.json' or r['uri'] in seen:
            raise ValueError('Invalid or duplicate planned detail request')
        seen.add(r['uri'])
    return requests


def response_bytes(path):
    if path.stat().st_size > MAX_RESPONSE: raise ValueError('Detail response exceeds 8 MiB')
    return path.read_bytes()


def detail_record(raw, uri):
    d = json.loads(raw)
    if not isinstance(d, dict) or d.get('uri') != uri or type(d.get('online')) is not bool:
        raise ValueError('Detail response identity/online flag mismatch')
    expected_type = 'object' if uri.startswith('/objects/') else 'collection'
    if d.get('type') != expected_type: raise ValueError('Detail record type mismatch')
    ids = d.get('external_identifiers')
    if ids is not None and (not isinstance(ids, list) or any(not isinstance(i, dict) for i in ids)):
        raise ValueError('Unexpected external_identifiers structure')
    aspace = sorted({i['identifier'] for i in ids or [] if i.get('source') == 'archivesspace'
                     and isinstance(i.get('identifier'), str) and cw.ASPACE.fullmatch(i['identifier'])})
    files = d.get('files')
    if files is not None and (not isinstance(files, list) or any(not isinstance(f, dict) for f in files)):
        raise ValueError('Unexpected files structure')
    links = []
    for i, f in enumerate(files or []):
        for field in ('download', 'manifest'):
            v = f.get(field)
            if not isinstance(v, str) or not v: continue
            # Explicit, public, known IIIF patterns only; never construct or request a media URL.
            try:
                u = urlsplit(v)
                safe = (not any(ord(c) <= 32 or ord(c) == 127 for c in v) and '\\' not in v and
                        '?' not in v and '#' not in v and u.scheme == 'https' and u.netloc == 'iiif.rockarch.org'
                        and bool(re.fullmatch(r'/(pdfs|manifests)/[A-Za-z0-9]+', u.path)) and
                        u.path.startswith('/' + ('pdfs' if field == 'download' else 'manifests') + '/'))
            except ValueError: safe = False
            links.append({'file_index': i, 'field': field, 'url': v if safe else None,
                          'address_sha256': cw.sha(v.encode()), 'policy': 'explicit_iiif_candidate' if safe else 'review',
                          'media_access': 'not_checked'})
    return {'uri': uri, 'title': d.get('title'), 'online': d['online'], 'aspace_uris': aspace,
            'external_identifiers_present': ids is not None, 'files_present': files is not None,
            'file_count': len(files or []), 'links': links, 'sha256': cw.sha(raw)}


def compare(plan, details):
    rows = []
    for sample in plan['samples']:
        evidence = []
        for uri in sample['candidate_uris']:
            if uri not in details: continue
            d = details[uri]
            local, remote = sample['aspace_uris'], d['aspace_uris']
            if sample['ead_status'] != 'exact' or len(local) != 1: status = 'local_identity_unresolved'
            elif not remote: status = 'api_identity_missing'
            elif remote == local: status = 'exact_aspace_identity'
            elif local[0] in remote: status = 'api_identity_ambiguous'
            else: status = 'different_aspace_identity'
            evidence.append({'uri': uri, 'status': status, 'online': d['online'],
                             'aspace_uris': remote, 'explicit_ead_link': uri in sample['explicit_links'],
                             'links': d['links'] if status == 'exact_aspace_identity' and d['online'] else []})
        matched = [x for x in evidence if x['status'] == 'exact_aspace_identity']
        status = ('multiple_exact_candidates' if len(matched) > 1 else 'one_observed_exact_candidate' if matched
                  else 'no_exact_candidate_observed' if evidence else 'not_tested')
        rows.append({**sample, 'observations': evidence, 'match_status': status,
                     'untested_candidate_count': len(set(sample['candidate_uris']) - details.keys())})
    return rows


def prepare(out):
    out.mkdir(parents=True, exist_ok=False)
    ref, rows = cw.load_reference(cw.REFERENCE)
    by_uri, by_title, idx = cw.load_index(cw.INDEX)
    if idx['sha256'] != INDEX_SHA: raise ValueError('Pinned online index SHA-256 mismatch')
    api = cw.GitHub(out, os.getenv('GH_TOKEN', ''))
    ead = cw.get_ead(api, ref, rows, out)
    plan = make_plan(rows, ead, by_uri, by_title)
    plan.update(source_commit=ref['commit'], ead_tree=ref['ead_tree'], reference_sha256=cw.REFERENCE_SHA,
                index=idx, github_requests=api.count, created_utc=cw.utc(), max_detail_requests=MAX_REQUESTS)
    validate_plan(plan)
    cw.dump(out/'plan.json', plan)


def analyze(out, live):
    plan = json.loads((out/'plan.json').read_bytes())
    requests = validate_plan(plan)
    log = out/'rac-requests.jsonl'
    events = [json.loads(x) for x in log.read_text(encoding='utf-8-sig').splitlines()] if log.exists() else []
    if len(events) > len(requests): raise ValueError('Unplanned RAC request')
    details = {}
    for i, event in enumerate(events):
        r = requests[i]
        if event.get('url') != API+r['uri'] or event.get('attempt') != 1:
            raise ValueError('Request log outside approved plan')
        if event.get('http_status') != 200 or event.get('error'):
            if i != len(events)-1: raise ValueError('Requests continued after failure')
            break
        raw = response_bytes(out/r['file'])
        if cw.sha(raw) != event.get('sha256'): raise ValueError('Response SHA-256 mismatch')
        d = detail_record(raw, r['uri']); d['observed_utc'] = event['finished_utc']; details[r['uri']] = d
    rows = compare(plan, details)
    summary = {'status': 'offline_plan' if not live else 'complete' if len(details) == len(requests) else 'partial',
               'samples': len(rows), 'planned_detail_requests': len(requests), 'attempted_detail_requests': len(events),
               'valid_detail_responses': len(details), 'github_requests': plan['github_requests'], 'media_requests': 0,
               'match_counts': dict(collections.Counter(r['match_status'] for r in rows)),
               'comparison_counts': dict(collections.Counter(x['status'] for r in rows for x in r['observations'])),
               'exact_candidates_online': sum(x['status']=='exact_aspace_identity' and x['online'] for r in rows for x in r['observations']),
               'exact_candidates_with_explicit_iiif': sum(any(l['url'] for l in x['links']) for r in rows for x in r['observations']),
               'source_commit': plan['source_commit'], 'index': plan['index'], 'finished_utc': cw.utc(),
               'media_access': 'not_checked', 'scope': 'exploratory nonrepresentative sample; not an archive-wide mapping'}
    cw.dump(out/'identity-observations.json', {'samples': rows, 'details': list(details.values())})
    cw.dump(out/'summary.json', summary)
    lines = ['# METS/EAD – DIMES identity preview', '', f"Status: **{summary['status']}**", '',
             f"Samples: {len(rows)}; detail requests: {len(events)}/{len(requests)}; valid responses: {len(details)}; media requests: 0.",
             f"Exact identity candidates reported online: {summary['exact_candidates_online']}; with explicit IIIF addresses: {summary['exact_candidates_with_explicit_iiif']}.", '',
             '| Comparison status | Count |', '|---|---:|']
    lines += [f'| {k} | {v} |' for k,v in sorted(summary['comparison_counts'].items())]
    lines += ['', 'Titles are candidates only. Exact ArchivesSpace URI equality identifies an archival description, not byte-identical media. All media access is untested. No automatic publication.']
    (out/'report.md').write_text('\n'.join(lines)+'\n', encoding='utf-8')
    cw.dump(out/'artifact-sha256.json', {p.name:cw.sha(p.read_bytes()) for p in sorted(out.iterdir()) if p.is_file() and p.name!='artifact-sha256.json'})
    return 0 if summary['status'] != 'partial' else 1


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('mode', choices=['prepare', 'check-response', 'analyze'])
    p.add_argument('--out', type=Path, default=Path('media-identity-evidence'))
    p.add_argument('--uri'); p.add_argument('--file', type=Path); p.add_argument('--live', action='store_true')
    a = p.parse_args()
    if a.mode == 'prepare': prepare(a.out)
    elif a.mode == 'check-response': detail_record(response_bytes(a.file), a.uri)
    else: return analyze(a.out, a.live)
    return 0


if __name__ == '__main__': sys.exit(main())
