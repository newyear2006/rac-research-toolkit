"""Verify historical report input bytes; optionally repair proven CRLF drift."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys


RUN = re.compile(r'\d{4}-\d{2}-\d{2}_\d{9}_UTC')
SHA = re.compile(r'[0-9a-f]{64}')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def input_hashes(root):
    expected = {}
    manifests = sorted(root.glob('reports/*/assets/*/v*/manifest.json'))
    if not manifests:
        raise ValueError('No published report manifests found')

    def register(path, sha):
        if not (re.fullmatch(r'data/baseline/\d{4}-\d{2}-\d{2}\.json', path)
                or re.fullmatch(r'data/snapshots/\d{4}-\d{2}-\d{2}_\d{9}_UTC/summary\.json', path)):
            raise ValueError(f'Unexpected historical input path: {path}')
        if not SHA.fullmatch(sha):
            raise ValueError(f'Invalid SHA-256: {path}')
        if path in expected and expected[path] != sha:
            raise ValueError(f'Conflicting published hashes: {path}')
        expected[path] = sha

    for manifest in manifests:
        record = json.loads(manifest.read_bytes())
        rid = record['run_id']
        if not RUN.fullmatch(rid) or rid != manifest.parent.parent.name:
            raise ValueError(f'Invalid manifest run ID: {manifest}')
        register(f'data/snapshots/{rid}/summary.json', record['summary_sha256'])
        for item in record['history_inputs']:
            register(item['path'], item['sha256'])
    return expected


def verify(root, repair=False):
    root = root.resolve()
    expected = input_hashes(root)
    planned = []
    # Validate every input before writing anything, including conflicts and paths.
    for relative, sha in sorted(expected.items()):
        path = root / relative
        if path.resolve() != path:
            raise ValueError(f'Refusing redirected input: {relative}')
        data = path.read_bytes()
        if digest(data) == sha:
            continue
        candidate = data.replace(b'\r\n', b'\n')
        if digest(candidate) != sha:
            raise ValueError(f'Historical input differs beyond CRLF: {relative}')
        planned.append((path, data, candidate, sha))
    if planned and not repair:
        raise ValueError('Recoverable CRLF drift (no files changed): '\
                         + ', '.join(str(p.relative_to(root)) for p, *_ in planned))
    for path, original, candidate, sha in planned:
        if path.read_bytes() != original:
            raise ValueError(f'Input changed during verification: {path}')
        path.write_bytes(candidate)
        if digest(path.read_bytes()) != sha:
            raise ValueError(f'Repair verification failed: {path}')
        print(f'Restored exact published bytes: {path.relative_to(root)}')
    print(f'Historical inputs verified: {len(expected)}; restored: {len(planned)}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--repair-line-endings', action='store_true',
                        help='Only write CRLF-to-LF bytes matching the published SHA-256')
    args = parser.parse_args()
    try:
        verify(args.root, args.repair_line_endings)
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f'ERROR: {error}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
