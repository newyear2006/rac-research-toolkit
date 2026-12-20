#!/usr/bin/env python3
"""Inventory pinned public METS metadata; never contact advertised media URLs."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import time
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET

import measure_bulk_metadata as bulk
import measure_ead_crosswalk as cw

XLINK = ('{http://www.w3.org/1999/xlink}href', '{https://www.w3.org/1999/xlink}href')
KNOWN_HOSTS = {'iiif.rockarch.org', 'storage.rockarch.org', 'fedora.rockarch.org'}


def classify(value, mime=''):
    """Classify literal metadata only. Never repair, resolve or probe an address."""
    result = {'kind': 'unknown', 'host': None, 'scheme': None, 'url': None,
              'policy': 'missing', 'availability': 'not_checked'}
    if not value:
        return result
    result['address_sha256'] = bulk.sha(value.encode('utf-8'))
    try:
        if any(ord(c) <= 32 or ord(c) == 127 for c in value) or '\\' in value:
            raise ValueError('Unsafe characters')
        u = urlsplit(value)
        host, port = u.hostname, u.port
    except ValueError:
        result['policy'] = 'malformed'
        return result
    result['scheme'] = u.scheme.lower() if re.fullmatch(r'[a-zA-Z][a-zA-Z0-9+.-]*', u.scheme) else None
    result['host'] = host if host and re.fullmatch(r'[a-z0-9.-]+', host) else None
    path, mime = u.path.lower(), mime.lower().split(';', 1)[0].strip()
    if host == 'iiif.rockarch.org' and re.fullmatch(r'/manifests/[a-z0-9]+', path):
        kind = 'iiif_manifest'
    elif host == 'iiif.rockarch.org' and re.fullmatch(r'/pdfs/[a-z0-9]+', path) or mime == 'application/pdf' or path.endswith('.pdf'):
        kind = 'pdf'
    elif mime.startswith('image/') or re.search(r'\.(jpe?g|png|tiff?|gif|webp|jp2)$', path):
        kind = 'image'
    elif mime.startswith('audio/') or re.search(r'\.(mp3|wav|flac|m4a|ogg|aac)$', path):
        kind = 'audio'
    elif mime.startswith('video/') or re.search(r'\.(mp4|webm|mov|m4v)$', path):
        kind = 'video'
    else:
        kind = 'unknown'
    result['kind'] = kind
    if u.username is not None or u.password is not None or '?' in value or '#' in value:
        result['policy'] = 'redacted_credentials_or_parameters'
    elif result['scheme'] not in ('http', 'https') or not result['host']:
        result['policy'] = 'non_web_or_relative'
    elif host not in KNOWN_HOSTS:
        result['policy'] = 'other_host_review'
    else:
        # Public explicit RAC addresses, including historical HTTP; not a launch authorization.
        result['url'] = value
        if host in ('storage.rockarch.org', 'fedora.rockarch.org'):
            result['policy'] = 'historical_host_review'
        elif u.scheme != 'https' or port not in (None, 443):
            result['policy'] = 'nonstandard_transport_review'
        elif kind == 'unknown':
            result['policy'] = 'unclassified_review'
        else:
            result['policy'] = 'explicit_iiif_candidate'
    return result


def inspect_mets(raw):
    root = cw.parse_xml(raw)
    if cw.ns(root.tag) not in cw.METS_NS or cw.local(root.tag) != 'mets':
        raise ValueError('Unexpected METS root')
    q = '{' + cw.ns(root.tag) + '}'
    parents = {child: parent for parent in root.iter() for child in parent}
    locations = []
    for loc in root.iter(q + 'FLocat'):
        file = parents.get(loc)
        group = parents.get(file)
        # All FLocat entries are inventoried, including unusual placement; mark scope.
        file_element = file is not None and file.tag == q + 'file'
        direct = file_element and group is not None and group.tag == q + 'fileGrp' and parents.get(group) is not None and parents[group].tag == q + 'fileSec'
        mime = file.get('MIMETYPE', '') if file_element else ''
        values = sorted({loc.get(key) for key in XLINK if loc.get(key)})
        if len(values) > 1:
            link = classify(None, mime)
            link.update(policy='conflicting_href', href_sha256=[bulk.sha(v.encode('utf-8')) for v in values])
        else:
            link = classify(values[0] if values else None, mime)
        link.update(file_id=file.get('ID') if file_element else None,
                    group_use=group.get('USE') if group is not None and group.tag == q + 'fileGrp' else None,
                    mime=mime, direct_file_location=direct)
        locations.append(link)
    try:
        identity = cw.mets_metadata(raw)
        identity = {k: identity[k] for k in ('digital_id', 'finding_aid', 'component_id')}
    except ValueError:
        identity = None
    return {'identity': identity, 'locations': locations}


def inventory(repo, entries, out, expected_bytes):
    start = time.monotonic()
    counts = Counter(files_expected=len(entries), files_verified=0, files_parsed=0,
                     parse_errors=0, files_with_locations=0, files_with_iiif_candidates=0,
                     files_with_historical_host=0, location_occurrences=0, verified_xml_bytes=0,
                     files_with_identity=0)
    groups = {k: Counter() for k in ('kind', 'host', 'scheme', 'policy')}
    files_by = {k: Counter() for k in groups}
    unique = defaultdict(set)
    samples = defaultdict(list)
    with (out / 'media-records.jsonl').open('w', encoding='utf-8') as stream:
        for path, oid in sorted(entries.items()):
            raw = bulk.verified(repo, path, oid)  # mismatched bytes are fatal
            counts['files_verified'] += 1
            counts['verified_xml_bytes'] += len(raw)
            row = {'path': path, 'blob': oid, 'xml_sha256': bulk.sha(raw)}
            try:
                row.update(inspect_mets(raw))
                counts['files_parsed'] += 1
            except (ValueError, ET.ParseError) as exc:
                row.update(error=str(exc), identity=None, locations=[])
                counts['parse_errors'] += 1
            links = row['locations']
            counts['files_with_identity'] += row['identity'] is not None
            counts['files_with_locations'] += bool(links)
            counts['files_with_iiif_candidates'] += any(l['policy'] == 'explicit_iiif_candidate' and l['direct_file_location'] for l in links)
            counts['files_with_historical_host'] += any(l['policy'] == 'historical_host_review' for l in links)
            counts['location_occurrences'] += len(links)
            for k, counter in groups.items():
                vals = [l[k] or '(none)' for l in links]
                counter.update(vals)
                files_by[k].update(set(vals))
            for l in links:
                if l.get('address_sha256'):
                    unique['all'].add(l['address_sha256'])
                    unique['kind:'+l['kind']].add(l['address_sha256'])
                if l['url'] and len(samples[l['policy']]) < 4:
                    samples[l['policy']].append({'path':path, 'url':l['url'], 'kind':l['kind']})
            stream.write(json.dumps(row, ensure_ascii=False, sort_keys=True)+'\n')
    complete = counts['files_verified'] == len(entries) and counts['parse_errors'] == 0 and counts['verified_xml_bytes'] == expected_bytes
    return {'status': 'complete' if complete else 'partial', 'counts': dict(counts),
            'expected_xml_bytes': expected_bytes, 'location_counts': {k:dict(v) for k,v in groups.items()},
            'file_counts': {k:dict(v) for k,v in files_by.items()},
            'distinct_address_counts': {k:len(v) for k,v in unique.items()}, 'examples': dict(samples),
            'media_requests': 0, 'rac_api_requests': 0, 'availability': 'not_checked',
            'elapsed_seconds': round(time.monotonic()-start,3)}


def report(result):
    c = result['counts']
    lines = ['# METS media inventory', '', f"Status: **{result['status']}**", '',
             f"Source commit: `{result['source_commit']}`; METS tree: `{result['mets_tree']}`.", '',
             f"Verified: {c['files_verified']:,}/{c['files_expected']:,} XML files; parsed: {c['files_parsed']:,}; parse errors: {c['parse_errors']:,}.",
             f"Files with FLocat: {c['files_with_locations']:,}; location occurrences: {c['location_occurrences']:,}.",
             f"Files with direct explicit IIIF candidates: {c['files_with_iiif_candidates']:,}; historical host references: {c['files_with_historical_host']:,}.", '',
             'No media URL or RAC API endpoint contacted. Availability is not checked. Counts are metadata evidence, not accessible documents.', '']
    for key in ('kind', 'host', 'policy', 'scheme'):
        lines += [f'## By {key}', '', '| Category | Location occurrences | METS files |', '|---|---:|---:|']
        for label, n in sorted(result['location_counts'][key].items(), key=lambda item:(-item[1],item[0])):
            lines.append(f"| {label} | {n:,} | {result['file_counts'][key][label]:,} |")
        lines.append('')
    lines += ['Categories can overlap at file level. Address hashes deduplicate literal addresses, not documents. No replacement URLs are inferred.', '']
    return '\n'.join(lines)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--checkout', type=Path, required=True)
    p.add_argument('--out', type=Path, default=Path('media-evidence'))
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    entries = bulk.acquire(args.checkout, args.out, ['mets'])
    tree, _, size = bulk.EXPECTED['mets']
    result = inventory(args.checkout, entries, args.out, size)
    result.update(source_commit=bulk.COMMIT, mets_tree=tree, source_repository=bulk.REMOTE,
                  observed_utc=bulk.utc(), parser_sha256=bulk.sha(Path(__file__).read_bytes()),
                  dependency_sha256=bulk.fingerprint())
    bulk.dump(args.out/'media-inventory.json', result)
    (args.out/'media-inventory.md').write_text(report(result), encoding='utf-8')
    bulk.dump(args.out/'artifact-sha256.json', {p.name: bulk.sha(p.read_bytes()) for p in sorted(args.out.iterdir()) if p.is_file()})
    return 0 if result['status'] == 'complete' else 1


if __name__ == '__main__':
    raise SystemExit(main())
