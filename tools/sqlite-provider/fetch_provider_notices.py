"""Fetch upstream redistribution documents, with provenance. No binary downloads."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import urllib.request

MICROSOFT_COMMIT = '70751fcf866e05a69b085a8d9e233b5da81aef80'
SOURCEGEAR_REPO = 'https://github.com/ericsink/SQLitePCL.raw.git'


def resolve(ref):
    result = subprocess.run(['git', 'ls-remote', SOURCEGEAR_REPO, ref, ref+'^{}'], check=True, capture_output=True, text=True, timeout=60)
    refs = {name: sha for sha, name in (line.split() for line in result.stdout.splitlines())}
    sha = refs.get(ref+'^{}', refs.get(ref))
    if sha is not None and not re.fullmatch('[0-9a-f]{40}', sha):
        raise ValueError('Invalid source commit')
    return sha


def fetch(url):
    req = urllib.request.Request(url, headers={'User-Agent':'RAC-provider-notice-packaging/1.0'})
    with urllib.request.urlopen(req, timeout=30) as r:
        if r.geturl() != url or r.status != 200:
            raise ValueError(f'Unexpected response for {url}')
        data = r.read(256*1024+1)
    if not data or len(data)>256*1024:
        raise ValueError(f'Invalid notice size: {url}')
    data.decode('utf-8-sig')
    return data


def collect(output):
    output.mkdir(parents=True, exist_ok=False)
    # Prefer the exact upstream release if it can be resolved. Do not equate
    # an older tag or current main with the version of the binary package.
    exact = resolve('refs/tags/v2.1.14') or resolve('refs/tags/2.1.14')
    old = exact or resolve('refs/tags/v2.1.11')
    current = exact or resolve('refs/heads/main')
    if not old or not current:
        raise ValueError('Cannot resolve required SourceGear source references')
    root = 'https://raw.githubusercontent.com/'
    docs = {
        'notice-microsoft-MIT-LICENSE.txt': (root+f'dotnet/dotnet/{MICROSOFT_COMMIT}/LICENSE.TXT', ('Permission is hereby granted', 'THE SOFTWARE IS PROVIDED')),
        'notice-sqlitepclraw-Apache-LICENSE.txt': (root+f'ericsink/SQLitePCL.raw/{old}/LICENSE.TXT', ('Apache License', 'Version 2.0', 'Redistribution')),
        'notice-sqlitepclraw-legacy-NOTICE.txt': (root+f'ericsink/SQLitePCL.raw/{old}/NOTICE.TXT', ('SourceGear', 'License for SQLite')),
        'notice-sqlitepclraw-current-NOTICE.txt': (root+f'ericsink/SQLitePCL.raw/{current}/NOTICE.TXT', ('SourceGear', 'License for SQLite')),
    }
    provenance = {'microsoft_commit':MICROSOFT_COMMIT, 'sqlitepclraw_exact_tag_verified':bool(exact), 'sqlitepclraw_legacy_commit':old, 'sqlitepclraw_current_commit':current, 'files':{}}
    for name,(url,markers) in docs.items():
        data=fetch(url)
        text=data.decode('utf-8-sig')
        if not all(marker.casefold() in text.casefold() for marker in markers):
            raise ValueError(f'Unexpected notice content: {url}')
        (output/name).write_bytes(data)
        provenance['files'][name]={'url':url,'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}
    (output/'notice-upstream-provenance.json').write_text(json.dumps(provenance,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(provenance,indent=2))
    return provenance

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--output',type=Path,required=True); a=p.parse_args(); collect(a.output)
