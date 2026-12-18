#!/usr/bin/env python3
"""Bounded, read-only exploration of RAC's public GitHub METS export."""
import base64
import collections
import datetime as dt
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET

REPO = 'RockefellerArchiveCenter/data'
API = 'https://api.github.com/repos/' + REPO
REF = Path('data/reference/colton-batch-2026-12-18.json')
REF_SHA = '8ac6194eb8669e0f52e61a23844f8001c5513ef7a379dcb7daa4d247467529dd'
MAX_SAMPLE = 16
MAX_BLOB = 1024 * 1024
MAX_RESPONSE = 32 * 1024 * 1024
FIELDS = ('SIZE', 'MIMETYPE', 'CHECKSUM', 'CHECKSUMTYPE', 'CREATED')
METS = '{http://www.loc.gov/METS/}'
MODS = '{http://www.loc.gov/mods/v3}'
XLINK = '{http://www.w3.org/1999/xlink}'

def now():
    return dt.datetime.now(dt.timezone.utc).isoformat()

def sha(data):
    return hashlib.sha256(data).hexdigest()

def dump(path, obj):
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')

def oid(value):
    if not isinstance(value, str) or not re.fullmatch(r'[0-9a-f]{40}|[0-9a-f]{64}', value):
        raise ValueError('Invalid Git object ID')
    return value

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

class GitHub:
    def __init__(self, out, token):
        self.out, self.token = out, token
        self.opener = urllib.request.build_opener(NoRedirect())
        self.count = 0
        self.last = None

    def get(self, suffix, name):
        if self.count >= 3 + MAX_SAMPLE:
            raise RuntimeError('Request budget exhausted')
        if self.last is not None:
            time.sleep(max(0, 1 - (time.monotonic() - self.last)))
        self.count += 1
        url = API + suffix
        headers = {'Accept': 'application/vnd.github+json', 'X-GitHub-Api-Version': '2022-11-28', 'User-Agent': 'rac-research-toolkit-mets-preview'}
        if self.token:
            headers['Authorization'] = 'Bearer ' + self.token
        entry = {'url': url, 'started_utc': now(), 'status': None}
        try:
            with self.opener.open(urllib.request.Request(url, headers=headers), timeout=90) as r:
                entry['status'] = r.status
                for key in ('X-RateLimit-Remaining', 'X-RateLimit-Reset', 'Retry-After'):
                    entry[key] = r.headers.get(key)
                data = r.read(MAX_RESPONSE + 1)
                if len(data) > MAX_RESPONSE:
                    raise ValueError('GitHub response exceeds safety limit')
            (self.out / name).write_bytes(data)
            entry.update(file=name, sha256=sha(data), bytes=len(data))
            return json.loads(data)
        except urllib.error.HTTPError as e:
            entry.update(status=e.code, error=f'HTTP {e.code}', retry_after=e.headers.get('Retry-After'), rate_remaining=e.headers.get('X-RateLimit-Remaining'))
            e.close()
            raise RuntimeError(f'GitHub HTTP {e.code} for {suffix}; stopped without retry') from None
        except Exception as e:
            entry['error'] = type(e).__name__
            raise
        finally:
            self.last = time.monotonic()
            entry['finished_utc'] = now()
            with (self.out / 'requests.jsonl').open('a', encoding='utf-8') as f:
                f.write(json.dumps(entry) + '\n')

def reference(path=REF):
    data = path.read_bytes()
    if sha(data) != REF_SHA:
        raise ValueError('Colton reference SHA-256 mismatch')
    rows = json.loads(data)['results']
    ids = {r['uri'].split('/')[-1] for r in rows}
    if len(ids) != 8:
        raise ValueError('Expected eight distinct Colton IDs')
    return ids

def select_samples(entries, targets):
    eligible = sorted((e for e in entries if 0 < e['size'] <= MAX_BLOB), key=lambda e: e['path'])
    # Prefer exact filename/stem matches, then deterministic spread over sorted paths.
    selected = [e for e in eligible if PurePosixPath(e['path']).stem in targets][:MAX_SAMPLE]
    seen = {e['path'] for e in selected}
    rest = [e for e in eligible if e['path'] not in seen]
    n = min(MAX_SAMPLE - len(selected), len(rest))
    if n == 1:
        selected.append(rest[len(rest)//2])
    elif n > 1:
        selected.extend(rest[i*(len(rest)-1)//(n-1)] for i in range(n))
    return selected

def xml_observation(data, targets):
    # Reject DTD/entity declarations even in UTF-16/32 encodings. ElementTree performs no network fetching.
    normalized = data.replace(b'\x00', b'').upper()
    if b'<!DOCTYPE' in normalized or b'<!ENTITY' in normalized:
        raise ValueError('DTD/entity declaration not accepted in preview')
    root = ET.fromstring(data)
    if root.tag not in (METS + 'mets', '{https://www.loc.gov/METS/}mets'):
        raise ValueError('Not a recognized METS namespace document')
    # Match the actual namespace of the document, not a dereferenced URL.
    mets = root.tag.split('}')[0] + '}'
    mods_namespaces = (MODS, '{https://www.loc.gov/mods/v3}')
    xlink_namespaces = (XLINK, '{https://www.w3.org/1999/xlink}')
    def href(node):
        values = {node.get(ns + 'href') for ns in xlink_namespaces if node.get(ns + 'href')}
        if len(values) > 1:
            raise ValueError('Conflicting XLink href values')
        return next(iter(values), None)
    parents = {child: parent for parent in root.iter() for child in parent}
    files = []
    for node in root.iter(mets + 'file'):
        group = parents.get(node)
        while group is not None and group.tag != mets + 'fileGrp':
            group = parents.get(group)
        files.append({'attributes': dict(node.attrib), 'group_use': group.get('USE') if group is not None else None,
                      'locations': [dict(x.attrib) for x in node.findall(mets + 'FLocat')]})
    locations = [href(x) for x in root.iter(mets + 'FLocat') if href(x)]
    identifiers = [{'tag': x.tag, 'attributes': dict(x.attrib), 'text': ''.join(x.itertext()).strip()} for ns in mods_namespaces for tag in ('identifier','recordIdentifier') for x in root.iter(ns + tag)]
    # Literal identifier evidence, not a confirmed crosswalk. No URL is dereferenced.
    matches = []
    for x in root.iter():
        values = list(x.attrib.values()) + ([x.text] if x.text else [])
        for v in values:
            for target in targets:
                if re.search(r'(?<![A-Za-z0-9])' + re.escape(target) + r'(?![A-Za-z0-9])', v):
                    matches.append({'target': target, 'tag': x.tag, 'value': v[:500]})
    maps = [{'attributes': dict(x.attrib), 'div_count': sum(1 for _ in x.iter(mets+'div')), 'fptr_count': sum(1 for _ in x.iter(mets+'fptr')),
             'fileids': [p.get('FILEID') for p in x.iter(mets+'fptr') if p.get('FILEID')]} for x in root.iter(mets+'structMap')]
    # Keep MODS resource/component relationships explicit, rather than flattening IDs.
    related = []
    for ns in mods_namespaces:
        for item in root.iter(ns + 'relatedItem'):
            related.append({'attributes': dict(item.attrib), 'name': item.findtext(ns+'name'),
                            'identifiers': [x.text for x in item.findall(ns+'identifier')]})
    # ArchivesSpace exports PREMIS objectCharacteristics using METS-qualified
    # children in this corpus. Also accept actual PREMIS-qualified children.
    # Preserve techMD ID for later linkage via file AMDID; never assume public PDF size.
    premis_namespaces = (mets, '{info:lc/xmlns/premis-v2}', '{http://www.loc.gov/premis/v3}', '{https://www.loc.gov/premis/v3}')
    premis = []
    for tech in root.iter(mets+'techMD'):
        for wrap in tech.findall(mets+'mdWrap'):
            if wrap.get('MDTYPE') != 'PREMIS:OBJECT':
                continue
            for ns in premis_namespaces:
                for ch in wrap.iter(ns+'objectCharacteristics'):
                    values = {}
                    for key in ('size','messageDigest','messageDigestAlgorithm','formatName','formatVersion'):
                        hits = [x.text.strip() for n in premis_namespaces for x in ch.iter(n+key) if x.text and x.text.strip()]
                        values[key] = hits
                    premis.append({'tech_md_id': tech.get('ID'), 'values': values})
    return {'namespace': mets[1:-1], 'related_items': related, 'premis_characteristics': premis, 'root_attributes': dict(root.attrib), 'files': files, 'locations': locations, 'identifiers': identifiers, 'struct_maps': maps, 'colton_literal_matches': matches}

def verify_blob(obj, entry):
    expected = oid(entry['sha'])
    if obj.get('sha') != expected or obj.get('encoding') != 'base64':
        raise ValueError('Unexpected Git blob identity or encoding')
    raw = base64.b64decode(''.join(obj['content'].split()), validate=True)
    if len(raw) != entry['size'] or len(raw) != obj.get('size') or len(raw) > MAX_BLOB:
        raise ValueError('Git blob size mismatch')
    h = hashlib.sha1 if len(expected) == 40 else hashlib.sha256
    if h(f'blob {len(raw)}\0'.encode() + raw).hexdigest() != expected:
        raise ValueError('Git blob hash mismatch')
    return raw

def collect(api, out, targets, summary):
    commit = api.get('/commits/base', 'commit.json')
    commit_id = oid(commit['sha'])
    root_id = oid(commit['commit']['tree']['sha'])
    summary['commit'] = commit_id
    root = api.get('/git/trees/' + root_id, 'root-tree.json')
    if root.get('sha') != root_id or root.get('truncated') is not False:
        raise ValueError('Root tree mismatch or truncation')
    mets = [x for x in root['tree'] if x['path'] == 'mets' and x['type'] == 'tree']
    if len(mets) != 1:
        raise ValueError('Expected one METS tree')
    mets_id = oid(mets[0]['sha'])
    summary['mets_tree'] = mets_id
    tree = api.get('/git/trees/' + mets_id + '?recursive=1', 'mets-tree.json')
    if tree.get('sha') != mets_id:
        raise ValueError('METS tree SHA mismatch')
    summary['tree_truncated'] = tree.get('truncated')
    if tree.get('truncated') is not False:
        raise ValueError('METS tree incomplete; no completeness claim or sample')
    entries = [x for x in tree['tree'] if x['type'] == 'blob' and x.get('mode') in ('100644','100755') and x['path'].lower().endswith('.xml')]
    if len({x['path'] for x in entries}) != len(entries):
        raise ValueError('Duplicate METS paths')
    for e in entries:
        oid(e['sha'])
        if type(e['size']) is not int or e['size'] < 0:
            raise ValueError('Invalid tree entry size')
    summary.update(xml_paths=len(entries), xml_blob_bytes=sum(e['size'] for e in entries), unique_xml_blob_ids=len({e['sha'] for e in entries}),
                   exact_colton_filename_matches=[e['path'] for e in entries if PurePosixPath(e['path']).stem in targets], oversized_xml_paths=sum(e['size'] > MAX_BLOB for e in entries))
    dump(out/'xml-inventory.json', [{'path':e['path'],'sha':e['sha'],'size':e['size']} for e in entries])
    selected = select_samples(entries, targets)
    summary['selected_paths'] = [e['path'] for e in selected]
    if not selected:
        raise ValueError('No eligible METS XML sample')
    for i, e in enumerate(selected):
        name = f'sample-{i+1:02d}'
        obj = api.get('/git/blobs/' + e['sha'], name+'.blob.json')
        data = verify_blob(obj, e)
        (out/(name+'.xml')).write_bytes(data)
        obs = {'path':e['path'], 'git_blob_sha':e['sha'], 'xml_sha256':sha(data), 'xml_file':name+'.xml'}
        try:
            obs.update(xml_observation(data, targets), status='parsed')
        except (ValueError, ET.ParseError) as err:
            obs.update(status='unparsed', error=str(err))
        summary['samples'].append(obs)
        dump(out/'sample-observations.json', summary['samples'])
    summary['status'] = 'complete' if all(s['status']=='parsed' for s in summary['samples']) else 'completed_with_parse_errors'

def report(out, s):
    parsed = [x for x in s['samples'] if x['status']=='parsed']
    files = [f for x in parsed for f in x['files']]
    stats = {k:sum(bool(f['attributes'].get(k)) for f in files) for k in FIELDS}
    premis = [p for x in parsed for p in x['premis_characteristics']]
    premis_stats = {k:sum(bool(p['values'][k]) for p in premis) for k in ('size','messageDigest','messageDigestAlgorithm','formatName','formatVersion')}
    s.update(sampled_premis_characteristics=len(premis), premis_field_presence=premis_stats, parsed_samples=len(parsed), sampled_file_elements=len(files), file_attribute_presence=stats,
             sampled_structmaps=sum(len(x['struct_maps']) for x in parsed), sampled_literal_matches=sum(len(x['colton_literal_matches']) for x in parsed),
             sampled_mimetypes=dict(collections.Counter(f['attributes'].get('MIMETYPE') or '(missing)' for f in files)))
    dump(out/'summary.json', s)
    lines=['# RAC METS Metadata Discovery (preview)', '', f"Status: `{s['status']}`  ", f"Observed UTC: {s['started_utc']} – {s['finished_utc']}  ", f"Source commit: `{s.get('commit','unknown')}`  ", f"GitHub requests: {s['requests']}  ", 'RAC API / IIIF requests: 0', '',
           '| Metric | Observation |','|---|---:|', f"| XML paths in complete METS tree | {s.get('xml_paths','unknown')} |",f"| XML blob bytes (metadata, not PDFs) | {s.get('xml_blob_bytes','unknown')} |",f"| Exact Colton filename matches | {len(s['exact_colton_filename_matches']) if 'exact_colton_filename_matches' in s else 'unknown'} |",f'| Parsed sample documents | {len(parsed)} |',f'| Sample file elements | {len(files)} |']
    lines += [f'| Sample file elements with `{k}` | {v} / {len(files)} |' for k,v in stats.items()]
    lines += [f'| PREMIS characteristics with `{k}` | {v} / {len(premis)} |' for k,v in premis_stats.items()]
    lines += [f'| Sample structure maps | {s["sampled_structmaps"]} |', f'| Literal Colton ID occurrences | {s["sampled_literal_matches"]} |', '', '## Limitations', '', 'Deterministic small sample, not a representative estimate. XML path count is not a DIMES object count. XML sizes and Git blob hashes describe metadata, not asset bytes. File elements may reference non-PDF files or multiple versions. Structure-map divisions are not validated page counts. Literal ID matches are candidate crosswalk evidence, not proof. No referenced URLs were fetched. A missing match in this sample does not establish absence from the export.']
    if s.get('error'): lines += ['', '## Error', '', s['error']]
    (out/'report.md').write_text('\n'.join(lines)+'\n', encoding='utf-8')

def main():
    out = Path('mets-discovery')
    out.mkdir(exist_ok=False)
    s = {'source':REPO,'branch':'base','started_utc':now(),'status':'partial','samples':[]}
    api = GitHub(out, os.environ.get('GH_TOKEN',''))
    try:
        targets = reference()
        s['reference_sha256'] = REF_SHA
        collect(api, out, targets, s)
    except Exception as e:
        s['error'] = f'{type(e).__name__}: {e}'
        print(s['error'], file=sys.stderr)
    finally:
        s.update(finished_utc=now(),requests=api.count)
        report(out,s)
        print(f"METS discovery: {s['status']}; GitHub requests: {api.count}")
    return 0 if s['status']=='complete' else 1

if __name__ == '__main__':
    sys.exit(main())
