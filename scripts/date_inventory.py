#!/usr/bin/env python3
"""Read-only inventory of explicitly retained EAD unitdate values (schema 1)."""
import argparse
import calendar
from collections import Counter, defaultdict
from contextlib import closing
from datetime import date
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import tempfile
import urllib.request
import zipfile

TAG = re.compile(r'catalogue-\d{4}-\d{2}-\d{2}-v[1-9]\d*', re.ASCII)
ISO = re.compile(r'[0-9]{4}(?:-[0-9]{2}(?:-[0-9]{2})?)?')
PRECISION = {'year': 1, 'month': 2, 'day': 3}
EXAMPLES_PER_CLASS = 5


def endpoint(value):
    """Return inclusive possible bounds and source precision, never an asserted day."""
    if not ISO.fullmatch(value):
        raise ValueError('unsupported syntax')
    parts = [int(x) for x in value.split('-')]
    y = parts[0]
    if len(parts) == 1:
        return date(y, 1, 1), date(y, 12, 31), 'year'
    m = parts[1]
    if len(parts) == 2:
        return date(y, m, 1), date(y, m, calendar.monthrange(y, m)[1]), 'month'
    d = date(y, m, parts[2])
    return d, d, 'day'


def classify(normal):
    if normal is None or normal.strip() == '':
        return 'missing_normal', None, None
    parts = normal.split('/')
    if len(parts) == 2 and not all(parts):
        return 'open_range', None, None
    if len(parts) not in (1, 2) or not all(ISO.fullmatch(p) for p in parts):
        return 'unsupported_normal', None, None
    try:
        a, b = endpoint(parts[0]), endpoint(parts[-1])
    except (ValueError, calendar.IllegalMonthError):
        return 'invalid_calendar', None, None
    if a[0] > b[1]:
        return 'reversed_range', None, None
    if len(parts) == 1:
        return 'single_' + a[2], a, b
    return 'range_' + a[2] + '_' + b[2], a, b


def scan(db):
    counts, field_classes, node_classes, attributes, types, certainty, endpoint_counts = (Counter() for _ in range(7))
    per_kind = defaultdict(Counter)
    examples = defaultdict(list)
    extra_shapes = Counter()
    for node_id, aid, component_id, kind, raw, ys, ye in db.execute(
            'SELECT id,aid,component_id,kind,raw_fields,year_start,year_end FROM nodes ORDER BY id'):
        counts['nodes'] += 1
        per_kind[kind]['nodes'] += 1
        obj = json.loads(raw)
        dates = obj['dates']
        if not isinstance(dates, list):
            raise ValueError(f'Invalid dates array in node {node_id}')
        if dates:
            counts['nodes_with_unitdate'] += 1
        if len(dates) > 1:
            counts['nodes_with_multiple_unitdates'] += 1
        if ys is not None or ye is not None:
            counts['nodes_with_existing_year_bounds'] += 1
        highest, day_single, valid, with_text, unknown = 0, False, [], False, False
        for item in dates:
            attrs, text = item['attributes'], item['value']
            if not isinstance(attrs, dict) or not isinstance(text, str) or not all(isinstance(k, str) and isinstance(v, str) for k,v in attrs.items()):
                raise ValueError(f'Invalid unitdate structure in node {node_id}')
            normal = attrs.get('normal')
            category, a, b = classify(normal)
            counts['unitdates'] += 1
            field_classes[category] += 1
            attributes.update(attrs.keys())
            types[attrs.get('type', '(absent)')] += 1
            certainty[attrs.get('certainty', '(absent)')] += 1
            with_text |= bool(text.strip())
            if a is not None:
                valid.append((a[0], b[1]))
                highest = max(highest, PRECISION[a[2]], PRECISION[b[2]])
                endpoint_counts[a[2]] += 1
                if '/' in normal:
                    endpoint_counts[b[2]] += 1
                day_single |= category == 'single_day'
            else:
                unknown = True
                if category == 'unsupported_normal':
                    # Shape only, not a guessed normalization. Limit unbounded strings.
                    extra_shapes[re.sub(r'[0-9]', '9', normal)[:120]] += 1
            if len(examples[category]) < EXAMPLES_PER_CLASS:
                examples[category].append({'node_id': node_id, 'aid': aid, 'component_id': component_id,
                                           'kind': kind, 'text': text, 'attributes': attrs})
        if with_text:
            counts['nodes_with_nonempty_date_text'] += 1
        if day_single:
            counts['nodes_with_single_day_normal'] += 1
        if valid and unknown:
            counts['nodes_with_valid_and_unresolved_dates'] += 1
        if valid:
            counts['nodes_with_valid_normal'] += 1
            if ys is None or ye is None:
                counts['nodes_valid_normal_without_existing_year_bounds'] += 1
            # Distinct disjoint intervals are not merged into one artificial date range.
            end = None
            disjoint = False
            for lo, hi in sorted(valid):
                if end is not None and (lo - end).days > 1:
                    disjoint = True
                end = max(end, hi) if end is not None else hi
            if disjoint:
                counts['nodes_with_disjoint_intervals'] += 1
            node_class = {1:'year', 2:'month', 3:'day'}[highest] + '_precision'
        elif not dates:
            node_class = 'no_unitdate'
        elif with_text:
            node_class = 'text_without_valid_normal'
        else:
            node_class = 'no_text_or_valid_normal'
        node_classes[node_class] += 1
        per_kind[kind][node_class] += 1
    if sum(node_classes.values()) != counts['nodes'] or sum(field_classes.values()) != counts['unitdates']:
        raise ValueError('Inventory reconciliation failed')
    # Include zeros explicitly for report consumers.
    for name in ('nodes_with_unitdate','nodes_with_multiple_unitdates','nodes_with_existing_year_bounds',
                 'nodes_with_nonempty_date_text','nodes_with_single_day_normal','nodes_with_valid_and_unresolved_dates',
                 'nodes_with_valid_normal','nodes_valid_normal_without_existing_year_bounds','nodes_with_disjoint_intervals'):
        counts.setdefault(name,0)
    return {'counts': dict(counts), 'node_classes': dict(node_classes), 'unitdate_classes': dict(field_classes),
            'endpoint_precision': dict(endpoint_counts), 'attribute_names': dict(attributes), 'date_types': dict(types),
            'certainty_values': dict(certainty), 'by_kind': {k:dict(v) for k,v in per_kind.items()},
            'unsupported_normal_shapes_top_50': extra_shapes.most_common(50), 'examples': dict(examples)}


def check_bytes(path, expected):
    if path.stat().st_size != expected['bytes']:
        raise ValueError(f'Size mismatch: {path.name}')
    with path.open('rb') as f:
        digest = hashlib.file_digest(f, 'sha256').hexdigest()
    if digest != expected['sha256']:
        raise ValueError(f'SHA-256 mismatch: {path.name}')
    return digest


def unpack(archive, dest, manifest):
    check_bytes(archive, manifest['assets']['catalogue.sqlite.zip'])
    expected = manifest['database']
    with zipfile.ZipFile(archive) as z:
        entries = z.infolist()
        if len(entries) != 1 or entries[0].filename != 'catalogue.sqlite' or entries[0].file_size != expected['bytes']:
            raise ValueError('Unexpected catalogue ZIP members or size')
        with z.open(entries[0]) as src, dest.open('xb') as dst:
            while chunk := src.read(1024 * 1024):
                dst.write(chunk)
    check_bytes(dest, expected)


def download(archive, manifest):
    url = 'https://github.com/newyear2006/rac-research-data/releases/download/' + manifest['tag'] + '/catalogue.sqlite.zip'
    maximum = manifest['assets']['catalogue.sqlite.zip']['bytes']
    size = 0
    with urllib.request.urlopen(url, timeout=120) as src, archive.open('xb') as dst:
        while chunk := src.read(1024 * 1024):
            size += len(chunk)
            if size > maximum:
                raise ValueError('ZIP exceeds pinned size')
            dst.write(chunk)
    if size != maximum:
        raise ValueError('Incomplete ZIP download')


def inventory(path, manifest):
    with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro&immutable=1', uri=True)) as db:
        db.execute('PRAGMA query_only=ON')
        meta = dict(db.execute('SELECT key,value FROM meta'))
        for db_key, manifest_key in [('schema','schema_version'), ('source_commit','source_commit'), ('status','status')]:
            if meta.get(db_key) != str(manifest[manifest_key]):
                raise ValueError(f'Catalogue metadata mismatch: {db_key}')
        result = scan(db)
    if result['counts']['nodes'] != manifest['node_rows']:
        raise ValueError('Catalogue node count mismatch')
    result['catalogue'] = {'tag':manifest['tag'], 'source_commit':manifest['source_commit'],
                           'schema_version':manifest['schema_version'], 'database_sha256':manifest['database']['sha256'],
                           'database_bytes':manifest['database']['bytes']}
    return result


def report(result):
    c = result['catalogue']
    lines = ['# RAC Historical Date Inventory', '', f"Catalogue: `{c['tag']}` · schema `{c['schema_version']}`", '',
             f"Source commit: `{c['source_commit']}`", '', f"Database SHA-256: `{c['database_sha256']}`", '',
             'Own EAD unitdate fields from raw_fields.dates; no inherited dates or inferred text dates.',
             'Precision means syntactically valid normalized endpoints, not certainty or event dates.',
             'Node classes are mutually exclusive (highest endpoint precision); unitdate classes count fields, not nodes.',
             'A day-precision endpoint is not necessarily a single-day dating. Bounds of partial dates are possible bounds only.', '']
    for title,key in [('Coverage','counts'),('Node precision classes','node_classes'),('Unitdate forms','unitdate_classes'),('Endpoint precision','endpoint_precision')]:
        lines += ['## '+title, '', '| Metric | Count |', '|---|---:|']
        lines += [f'| {k} | {v:,} |' for k,v in sorted(result[key].items())]
        lines += ['']
    lines += ['See `date-inventory.json` for original example fields, certainty/type attributes, unsupported forms and breakdown by node kind.', '']
    return '\n'.join(lines)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--manifest', type=Path, default=Path('config/catalogue-schema1-source.json'))
    p.add_argument('--out', type=Path, required=True)
    source = p.add_mutually_exclusive_group(required=True)
    source.add_argument('--download', action='store_true')
    source.add_argument('--zip', type=Path)
    source.add_argument('--db', type=Path)
    args = p.parse_args()
    m = json.loads(args.manifest.read_text(encoding='utf-8'))
    if not TAG.fullmatch(m['tag']) or str(m['schema_version']) != '1' or m['database']['file'] != 'catalogue.sqlite':
        raise ValueError('Unsupported pinned manifest')
    with tempfile.TemporaryDirectory(prefix='rac-date-inventory-') as tmp:
        db = args.db
        if db is None:
            archive = args.zip or Path(tmp)/'catalogue.sqlite.zip'
            if args.download:
                download(archive,m)
            db = Path(tmp)/'catalogue.sqlite'
            unpack(archive,db,m)
        else:
            check_bytes(db,m['database'])
        result = inventory(db,m)
    args.out.mkdir(parents=True,exist_ok=True)
    (args.out/'date-inventory.json').write_text(json.dumps(result,ensure_ascii=False,indent=2,sort_keys=True)+'\n',encoding='utf-8')
    (args.out/'date-inventory.md').write_text(report(result),encoding='utf-8')
    print(report(result))


if __name__ == '__main__':
    main()
