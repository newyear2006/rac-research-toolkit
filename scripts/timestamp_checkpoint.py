#!/usr/bin/env python3
"""Create a deterministic SHA-256 manifest of two committed Git trees; no network."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess


def git(repo, *args):
    return subprocess.check_output(['git', '-C', str(repo), *args])


def sha(data):
    return hashlib.sha256(data).hexdigest()


def snapshot(repo, name, commit):
    if not re.fullmatch(r'[0-9a-f]{40}', commit):
        raise ValueError('Require a full lowercase Git SHA-1 commit ID')
    if git(repo, 'rev-parse', '--verify', commit + '^{commit}').decode().strip() != commit:
        raise ValueError('Not the exact commit')
    tree = git(repo, 'rev-parse', commit + '^{tree}').decode().strip()
    files = []
    for entry in git(repo, 'ls-tree', '-r', '-z', '--full-tree', commit).split(b'\0'):
        if not entry:
            continue
        meta, rawpath = entry.split(b'\t', 1)
        mode, kind, oid = meta.decode('ascii').split(' ')
        if kind != 'blob':
            raise ValueError('Non-blob entry requires explicit treatment: ' + repr(rawpath))
        data = git(repo, 'cat-file', 'blob', oid)
        files.append({'path': rawpath.decode('utf-8'), 'mode': mode, 'gitBlob': oid,
                      'bytes': len(data), 'sha256': sha(data)})
    return {'repository': name, 'commit': commit, 'tree': tree,
            'commitPayloadSha256': sha(git(repo, 'cat-file', 'commit', commit)),
            'files': sorted(files, key=lambda x: x['path'])}


def manifest(toolkit, toolkit_commit, data, data_commit):
    result = {'schema': 'rac-git-checkpoint-v1',
              'scope': 'tracked Git blobs only; external release assets and LFS targets are not downloaded',
              'repositories': [snapshot(toolkit, 'newyear2006/rac-research-toolkit', toolkit_commit),
                               snapshot(data, 'newyear2006/rac-research-data', data_commit)]}
    return (json.dumps(result, sort_keys=True, ensure_ascii=True, indent=2) + '\n').encode('utf-8')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('toolkit', 'data', 'out'):
        p.add_argument('--' + name, required=True, type=Path)
    for name in ('toolkit-commit', 'data-commit'):
        p.add_argument('--' + name, required=True)
    a = p.parse_args()
    payload = manifest(a.toolkit, a.toolkit_commit, a.data, a.data_commit)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    with a.out.open('xb') as f:
        f.write(payload)
    print('Manifest SHA-256:', sha(payload))


if __name__ == '__main__':
    main()
