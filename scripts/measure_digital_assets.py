#!/usr/bin/env python3
"""Bounded Colton asset metadata preview; never GET a PDF or image."""
import argparse
import hashlib
import http.client
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit
from xml.sax.saxutils import escape

HOST = 'iiif.rockarch.org'
SEED = 'colton-batch-2026-12-18'
SEED_SHA = '8ac6194eb8669e0f52e61a23844f8001c5513ef7a379dcb7daa4d247467529dd'
MAX_MANIFEST = 32 * 1024 * 1024
DELAY = 10
HEADERS = {'date', 'content-type', 'content-length', 'content-encoding', 'etag',
           'last-modified', 'accept-ranges', 'retry-after', 'location', 'server',
           'cache-control', 'age', 'x-amz-version-id', 'x-amz-checksum-sha256',
           'x-amz-checksum-sha1', 'x-amz-checksum-crc32', 'x-amz-checksum-crc32c'}


def now():
    return datetime.now(timezone.utc).isoformat(timespec='milliseconds')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def load_seed(folder):
    raw = (folder / (SEED + '.json')).read_bytes()
    provenance = json.loads((folder / (SEED + '.provenance.json')).read_bytes())
    if sha(raw) != SEED_SHA or provenance['request']['sha256'] != SEED_SHA:
        raise ValueError('Reference checksum mismatch')
    page = json.loads(raw)
    if page['count'] != 8 or page['next'] is not None or len(page['results']) != 8:
        raise ValueError('Reference is not the expected complete Colton batch')
    records = []
    for r in page['results']:
        uri = r['uri']
        if not re.fullmatch(r'/objects/[A-Za-z0-9]+', uri) or r['online'] is not True or len(r['files']) != 1:
            raise ValueError('Unexpected reference record')
        ident = uri.split('/')[-1]
        f = r['files'][0]
        # Validate advertised links; never manufacture URLs or follow arbitrary ones.
        for field, path in [('download', 'pdfs'), ('manifest', 'manifests')]:
            if f[field] != f'https://{HOST}/{path}/{ident}':
                raise ValueError('Unexpected advertised asset URL')
        records.append(dict(uri=uri, id=ident, title=r['title'], pdf_url=f['download'], manifest_url=f['manifest']))
    if len({r['uri'] for r in records}) != 8:
        raise ValueError('Duplicate reference URI')
    return records, raw, provenance


def fetch(method, url, out, stem):
    """One direct request only; no redirects, retries, or PDF body reads."""
    u = urlsplit(url)
    allowed = {'HEAD': 'pdfs', 'GET': 'manifests'}
    if (method not in allowed or u.scheme != 'https' or u.netloc != HOST or u.query or u.fragment
            or not re.fullmatch('/' + allowed[method] + r'/[A-Za-z0-9]+', u.path)):
        raise ValueError('Request outside fixed preview scope')
    entry = dict(method=method, url=url, started_utc=now(), status=None, error=None, files={})
    conn = None
    body = None
    try:
        conn = http.client.HTTPSConnection(HOST, timeout=30)
        conn.request(method, u.path)  # standard client; no credentials or custom UA
        res = conn.getresponse()
        entry['status'] = res.status
        headers = {k.lower(): v for k, v in res.getheaders() if k.lower() in HEADERS}
        entry['headers'] = headers
        # Preserve the selected response headers, not cookies or full wire bytes.
        p = out / (stem + '.headers.json')
        write_json(p, dict(method=method, url=url, status=res.status, headers=headers))
        entry['files'][p.name] = sha(p.read_bytes())
        if res.status != 200:
            raise ValueError(f'HTTP {res.status}; stop without retry or redirect')
        ctype = headers.get('content-type', '').split(';')[0].strip().lower()
        encoding = headers.get('content-encoding', 'identity').lower().strip()
        if encoding not in ('', 'identity'):
            raise ValueError('Unexpected content encoding; no size inference')
        if method == 'HEAD':
            if ctype != 'application/pdf':
                raise ValueError(f'Unexpected PDF content type: {ctype!r}')
        else:
            if ctype not in ('application/json', 'application/ld+json'):
                raise ValueError(f'Unexpected manifest content type: {ctype!r}')
            length = headers.get('content-length')
            if length is not None and (not length.isdecimal() or int(length) > MAX_MANIFEST):
                raise ValueError('Manifest exceeds limit or invalid Content-Length')
            body = res.read(MAX_MANIFEST + 1)
            if len(body) > MAX_MANIFEST or (length is not None and len(body) != int(length)):
                raise ValueError('Manifest too large or length mismatch')
            p = out / (stem + '.json')
            p.write_bytes(body)
            entry['files'][p.name] = sha(body)
    except Exception as e:
        entry['error'] = f'{type(e).__name__}: {e}'
    finally:
        if conn is not None:
            conn.close()
        entry['finished_utc'] = now()
        with (out / 'requests.jsonl').open('a', encoding='utf-8') as fp:
            fp.write(json.dumps(entry, ensure_ascii=False) + '\n')
    return entry, body


def pdf_metadata(headers):
    val = headers.get('content-length')
    size = int(val) if isinstance(val, str) and val.isascii() and val.isdecimal() and int(val) > 0 else None
    return dict(content_length_bytes=size, last_modified=headers.get('last-modified'),
                etag=headers.get('etag'), accept_ranges=headers.get('accept-ranges'),
                version_id=headers.get('x-amz-version-id'),
                advertised_checksums={k: v for k, v in headers.items() if k.startswith('x-amz-checksum-')})


def manifest_metadata(body, expected_url):
    doc = json.loads(body)
    ctx = doc.get('@context', [])
    if isinstance(ctx, str): ctx = [ctx]
    if not isinstance(ctx, list): raise ValueError('Invalid IIIF context')
    if doc.get('type') == 'Manifest' and any(isinstance(c, str) and '/presentation/3/' in c for c in ctx):
        version, ident, canvases, idkey, typekey, ctype = 3, doc.get('id'), doc.get('items'), 'id', 'type', 'Canvas'
    elif doc.get('@type') == 'sc:Manifest' and any(isinstance(c, str) and '/presentation/2/' in c for c in ctx):
        seq = doc.get('sequences')
        if not isinstance(seq, list) or len(seq) != 1:
            raise ValueError('IIIF v2 multiple/missing sequences require review')
        version, ident, canvases, idkey, typekey, ctype = 2, doc.get('@id'), seq[0].get('canvases'), '@id', '@type', 'sc:Canvas'
    else:
        raise ValueError('Unsupported IIIF manifest version or type')
    if not isinstance(ident, str) or ident.rstrip('/') != expected_url.rstrip('/'):
        raise ValueError('Manifest identifier differs from requested URL; review required')
    if not isinstance(canvases, list) or not canvases:
        raise ValueError('Missing canvas list')
    rows = []
    for i, c in enumerate(canvases, 1):
        if not isinstance(c, dict) or c.get(typekey) != ctype or not isinstance(c.get(idkey), str) or not c[idkey]:
            raise ValueError('Unexpected canvas structure')
        def dimension(key):
            v = c.get(key)
            return v if type(v) is int and v > 0 else None
        rows.append(dict(position=i, id=c[idkey], width=dimension('width'), height=dimension('height')))
    if len({r['id'] for r in rows}) != len(rows):
        raise ValueError('Duplicate canvas identifiers')
    dimensions = [r for r in rows if r['width'] is not None and r['height'] is not None]
    return dict(version=version, manifest_id=ident, canvas_count=len(rows), canvases=rows,
                canvases_with_dimensions=len(dimensions),
                width_range=[min(r['width'] for r in dimensions), max(r['width'] for r in dimensions)] if dimensions else None,
                height_range=[min(r['height'] for r in dimensions), max(r['height'] for r in dimensions)] if dimensions else None)


def svg(title, subtitle, note, stamp, rows, color):
    height = 190 + 53 * len(rows)
    def text(x,y,t,size=19,anchor='start'):
        return f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}" fill="#24354a">{escape(str(t))}</text>'
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 {height}" width="1200" height="{height}" role="img" font-family="Arial, Helvetica, sans-serif">',
             f'<title>{escape(title)}</title>', f'<desc>{escape(subtitle+". "+note)}</desc>',
             f'<rect width="1200" height="{height}" fill="white"/>', '<rect width="1200" height="8" fill="#207c68"/>',
             text(48,52,title,34), text(48,85,subtitle,20)]
    maximum = max([1]+[v for _,v,_ in rows])
    for i,(name,v,label) in enumerate(rows):
        y = 116+53*i
        parts.extend([text(48,y+19,name), f'<rect x="210" y="{y}" width="{820*v/maximum:.3f}" height="25" rx="3" fill="{color}"/>', text(1152,y+19,label,19,'end')])
    parts.extend([text(48,height-48,note,16),text(48,height-20,'Source: RAC IIIF · '+stamp+' · RAC Research Toolkit · SVG v1',15),'</svg>'])
    return ('\n'.join(parts)+'\n').encode()


def render(out, summary):
    stamp = summary['run_id']
    rows = summary['records']
    folder = out / 'assets' / stamp / 'v1'
    folder.mkdir(parents=True, exist_ok=False)
    files = {
        'pdf-sizes.svg': svg('Joel Colton diaries — PDF sizes', 'Eight advertised PDFs · HTTP HEAD · size in MiB', 'Content-Length only; PDF bytes not downloaded or verified.', stamp,
                             [(r['title'],r['pdf']['content_length_bytes'],f"{r['pdf']['content_length_bytes']/1048576:,.2f} MiB") for r in rows], '#356aa0'),
        'iiif-canvases.svg': svg('Joel Colton diaries — IIIF canvases', 'Eight manifests · ordered canvas count', 'Canvases represent views; PDF page counts and OCR are not verified.', stamp,
                               [(r['title'],r['manifest']['canvas_count'],str(r['manifest']['canvas_count'])) for r in rows], '#207c68')}
    for name,b in files.items(): (folder/name).write_bytes(b)
    write_json(folder/'manifest.json',dict(version='v1',summary_sha256=sha((out/'summary.json').read_bytes()),files={n:sha(b) for n,b in files.items()}))
    return [f'assets/{stamp}/v1/{name}' for name in files]


def run(out, seed_folder, requester=fetch, pause=time.sleep):
    records, raw, provenance = load_seed(seed_folder)
    out.mkdir(parents=True, exist_ok=False)
    (out/'reference.json').write_bytes(raw)
    write_json(out/'reference.provenance.json',provenance)
    started=now(); stamp=started[:10]+'_'+started[11:23].replace(':','').replace('.','')+'_UTC'
    results=[]; failure=None; attempts=0
    for record in records:
        row=dict(record,pdf=None,manifest=None)
        results.append(row)
        for key,method,url in [('pdf','HEAD',record['pdf_url']),('manifest','GET',record['manifest_url'])]:
            if attempts: pause(DELAY)
            attempts+=1
            print(f'[{attempts}/16] {method} {url}', flush=True)
            try:
                event,body=requester(method,url,out,record['id']+'-'+key)
                if event['error'] or event['status'] != 200:
                    raise ValueError(event['error'] or f"HTTP {event['status']}")
                row[key]=pdf_metadata(event['headers']) if key=='pdf' else manifest_metadata(body,url)
            except Exception as e:
                failure=f'{record["id"]} {key}: {e}'
                print(f'Stopped: {method} {url}: {e}. No further requests.', file=sys.stderr, flush=True)
                break
        if failure: break
    pdfs=[r['pdf'] for r in results if r['pdf'] is not None]
    manifests=[r['manifest'] for r in results if r['manifest'] is not None]
    sizes=[p['content_length_bytes'] for p in pdfs if p['content_length_bytes'] is not None]
    complete=not failure and len(sizes)==len(manifests)==8
    summary=dict(run_id=stamp,started_utc=started,finished_utc=now(),assessment='complete' if complete else 'partial',error=failure,
                 expected_records=8,requests_attempted=attempts,pdf_head_success=len(pdfs),pdf_sizes_known=len(sizes),manifests_parsed=len(manifests),
                 observed_pdf_bytes=sum(sizes),observed_canvases=sum(m['canvas_count'] for m in manifests),
                 unique_canvas_ids=len({c['id'] for m in manifests for c in m['canvases']}),reference_sha256=SEED_SHA,records=results)
    write_json(out/'summary.json',summary)
    paths=render(out,summary) if complete else []
    report=['# Digital Asset Inventory — Joel Colton diaries', '', f'Observation: {started} – {summary["finished_utc"]}',
            f'Assessment: **{summary["assessment"]}**. Requests: {attempts}/16.', '',
            f'PDF HEAD successes: {len(pdfs)}/8; sizes known: {len(sizes)}/8; manifests parsed: {len(manifests)}/8.',
            f'Observed PDF bytes (known sizes only): {sum(sizes):,} ({sum(sizes)/1048576:,.2f} MiB).',
            f'Observed IIIF canvases: {summary["observed_canvases"]:,}; distinct canvas IDs: {summary["unique_canvas_ids"]:,}.', '',
            '| Diary | PDF bytes (HEAD) | IIIF canvases | Last-Modified | ETag |', '|---|---:|---:|---|---|']
    for r in results:
        p=r['pdf'] or {}; m=r['manifest'] or {}; esc=lambda v: str(v if v is not None else 'unknown').replace('|','\\|').replace('\n',' ')
        report.append('| '+' | '.join(esc(v) for v in [r['title'],p.get('content_length_bytes'),m.get('canvas_count'),p.get('last_modified'),p.get('etag')])+' |')
    if failure: report+=['', 'Stopped: '+failure]
    if not sizes: report+=['', 'PDF sizes: unknown (no successful size observations).']
    if not manifests: report+=['', 'Canvas total: unknown (no parsed manifests).']
    for path in paths: report+=['',f'![{Path(path).stem}]({path})']
    report+=['','HEAD measures advertised representation size, not actual downloaded content. ETags are opaque, not PDF SHA-256 checksums. Canvas counts are views, not verified PDF pages or scans. No PDF/image GET, OCR, retries or redirects. Partial totals are not full cohort totals.', '',f'Reference: {provenance["artifact"]} / {provenance["entry"]}; SHA-256 `{SEED_SHA}`.', '']
    (out/'report.md').write_text('\n'.join(report),encoding='utf-8')
    if not complete and not failure:
        print('Incomplete: missing PDF sizes or manifests; see summary.json.', file=sys.stderr, flush=True)
    print(f'Assessment: {summary["assessment"]}; requests: {attempts}/16; diagnostics: {out}', flush=True)
    return complete


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=Path('digital-assets'))
    parser.add_argument('--reference',type=Path,default=Path(__file__).resolve().parents[1]/'data/reference')
    args=parser.parse_args()
    return 0 if run(args.output,args.reference) else 1

if __name__=='__main__': sys.exit(main())
