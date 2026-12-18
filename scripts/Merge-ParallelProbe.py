"""Offline merge and validation; never makes network requests."""
import hashlib
import json
import os
from datetime import datetime
from pathlib import Path

root = Path(__file__).resolve().parent.parent
samples = json.loads((root / 'config/parallel-probe.json').read_text(encoding='utf-8'))['samples']
live = os.environ.get('RAC_PROBE_LIVE', 'false') == 'true'
execution = os.environ.get('RAC_PROBE_EXECUTION', 'serial')
job_result = os.environ.get('RAC_PROBE_JOB_RESULT', 'unknown')
output = Path('probe-merged')
output.mkdir(exist_ok=True)
events, errors, seen, metadata = [], [], set(), []
for shard in range(2):
    directory = Path('probe-input') / f'rac-probe-shard-{shard}'
    log = directory / 'requests.jsonl'
    if not log.is_file():
        errors.append(f'Shard {shard}: missing log (possibly cancelled)')
        continue
    for line in log.read_text(encoding='utf-8-sig').splitlines():
        try:
            event = json.loads(line)
            i = event['index']
            if type(i) is not int or not 0 <= i < len(samples) or i % 2 != shard or i in seen:
                raise ValueError(f'Unexpected or duplicate index: {i}')
            seen.add(i)
            uri = samples[i]['uri']
            is_object = uri.startswith('/objects/')
            expected_url = 'https://api.rockarch.org' + uri + ('' if is_object else '/children?limit=1')
            if event['shard'] != shard or event['uri'] != uri or event['live'] != live or event['url'] != expected_url:
                raise ValueError('Request metadata mismatch')
            events.append(event)
            if event['status'] != 200 or event['error']:
                errors.append(f'Index {i}: request failed, status={event["status"]}, error={event["error"]}, Retry-After={event["retry_after"]}')
            if event['file']:
                if event['file'] != f'response-{i}.json':
                    raise ValueError('Unexpected response filename')
                data = (directory / event['file']).read_bytes()
                if hashlib.sha256(data).hexdigest() != event['sha256']:
                    raise ValueError('SHA-256 mismatch')
                if event['status'] == 200:
                    body = json.loads(data)
                    if not isinstance(body, dict):
                        raise ValueError('Expected JSON object')
                    if is_object:
                        if body.get('uri') != uri or not isinstance(body.get('files'), list) or type(body.get('online')) is not bool:
                            raise ValueError('Unexpected object detail shape or URI mismatch')
                        records = [body]
                    else:
                        records = body.get('results')
                        if not isinstance(records, list):
                            raise ValueError('Unexpected children response shape')
                    for record in records:
                        if not isinstance(record, dict):
                            raise ValueError('Unexpected record shape')
                        files = record.get('files')
                        if files is not None and (not isinstance(files, list) or any(not isinstance(f, dict) for f in files)):
                            raise ValueError('Unexpected files shape')
                        metadata.append({'index': i, 'scope': 'object_detail' if is_object else 'collection_first_child_page', 'uri': record.get('uri'), 'online': record.get('online'), 'files': files, 'file_count': len(files) if files is not None else None})
            elif event['status'] == 200:
                raise ValueError('Missing successful response file')
        except Exception as exc:
            errors.append(f'Shard {shard}: {exc}')
missing = sorted(set(range(len(samples))) - seen)
if missing:
    errors.append(f'Missing indexes: {missing}')
if job_result != 'success':
    errors.append(f'Matrix result: {job_result}')
intervals = []
for e in events:
    try:
        start = datetime.fromisoformat(e['started_utc'])
        end = datetime.fromisoformat(e['finished_utc'])
        if end < start:
            raise ValueError('Negative duration')
        intervals.append((start, end, e['shard']))
    except Exception as exc:
        errors.append(f'Invalid timestamps: {exc}')
span = (max(b for a,b,s in intervals)-min(a for a,b,s in intervals)).total_seconds() if intervals else None
cross_shard_overlap = sum(a < d and c < b for a,b,s in intervals for c,d,t in intervals if s == 0 and t == 1)
summary = {'live':live, 'execution':execution, 'matrix_result':job_result, 'expected_requests':len(samples), 'logged_requests':len(events), 'http_200':sum(e['status']==200 for e in events) if live else None, 'fixture_successes':sum(e['status']==200 for e in events) if not live else None, 'request_window_seconds':span, 'cross_shard_overlapping_request_pairs':cross_shard_overlap, 'missing_indexes':missing, 'complete':not errors, 'errors':errors, 'file_metadata':metadata, 'events':sorted(events,key=lambda e:e['index'])}
(output/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
rows = ['# RAC Parallel Metadata Probe', '', f'Mode: {execution}; {"live GET requests" if live else "synthetic fixtures (zero network requests)"}', '', f'- Complete and validated: {not errors}', f'- Logged requests or fixtures: {len(events)}/{len(samples)}', f'- Request window (seconds, excluding runner startup): {span}', f'- Cross-shard overlapping request pairs: {cross_shard_overlap}', '', '| Index | Shard | HTTP status (synthetic if offline) | Seconds |', '|---:|---:|---:|---:|']
for e in summary['events']:
    try:
        duration = (datetime.fromisoformat(e['finished_utc'])-datetime.fromisoformat(e['started_utc'])).total_seconds()
    except Exception:
        duration = None
    rows.append(f'| {e["index"]} | {e["shard"]} | {e["status"]} | {duration} |')
rows += ['', '## Observed file metadata (synthetic if offline)', '', '| Index | Record URI | File entries |', '|---:|---|---:|', *[f'| {m["index"]} | {m["uri"]} | {m["file_count"]} |' for m in metadata], '', '## Errors', '', *([f'- {e}' for e in errors] or ['None.']), '', 'This bounded probe does not establish a permitted request rate, maximum capacity or completeness of digital assets. Seven object details and only the first children result page of one collection are requested. File entries are metadata, not verified files or PDF counts. No PDF, manifest or image is downloaded.']
(output/'report.md').write_text('\n'.join(rows)+'\n',encoding='utf-8')
print('\n'.join(rows))
raise SystemExit(1 if errors else 0)
