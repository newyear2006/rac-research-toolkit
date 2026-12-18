#!/usr/bin/env python3
"""Read small public Pages metadata; never download a catalogue or execute remote code."""
import argparse
import json
from pathlib import Path
import re
import sys
import time
from urllib.request import Request, urlopen

SITE = 'https://newyear2006.github.io/rac-research-toolkit/'
ROOT = Path(__file__).resolve().parents[2]
MAX_BYTES = 512 * 1024


def read_json(name):
    url = SITE + name
    with urlopen(Request(url, headers={'Cache-Control': 'no-cache'}), timeout=15) as response:
        if response.geturl() != url:
            raise ValueError('Unexpected public metadata redirect')
        data = response.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError('Unexpectedly large public metadata')
    return json.loads(data)


def check(expected, manifest, reader=read_json):
    commit = reader('build-info.json')['toolkitCommit']
    if not isinstance(commit, str) or not re.fullmatch(r'[0-9a-f]{40}', commit):
        raise ValueError('Invalid deployed commit')
    if expected is not None and commit != expected:
        raise ValueError(f'Expected deployed commit {expected}, found {commit}')
    if reader('catalogue-manifest.json') != manifest:
        raise ValueError('Deployed catalogue differs from the checked-out pinned manifest')
    if reader('catalogue-mirror.json') != {'tag': manifest['tag'], **manifest['assets']['catalogue.sqlite.zip']}:
        raise ValueError('Deployed mirror metadata differs from the pinned manifest')
    # Detect a deployment during the preflight rather than mixing versions.
    if reader('build-info.json')['toolkitCommit'] != commit:
        raise ValueError('Public build changed during preflight')
    return commit


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--commit')
    p.add_argument('--attempts', type=int, default=1, choices=range(1, 13))
    args = p.parse_args()
    if args.commit is not None and not re.fullmatch(r'[0-9a-f]{40}', args.commit):
        p.error('Invalid expected commit')
    manifest = json.loads((ROOT / 'browser-lab/catalogue-manifest.json').read_text())
    for i in range(args.attempts):
        try:
            print(check(args.commit, manifest))
            return
        except (OSError, ValueError, KeyError, TypeError) as exc:
            print(f'Public preflight {i + 1}/{args.attempts}: {exc}', file=sys.stderr)
            if i + 1 == args.attempts:
                raise SystemExit(1)
            time.sleep(10)


if __name__ == '__main__':
    main()
