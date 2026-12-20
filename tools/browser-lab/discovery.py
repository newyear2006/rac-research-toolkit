"""Install the exact reviewed public discovery candidate into a static site."""
import hashlib
import json
from pathlib import Path
from urllib.request import urlopen

VERSION = 'rac-online-discovery-2026-12-18-v1'
BASE = 'https://raw.githubusercontent.com/newyear2006/rac-research-data/refs/tags/' + VERSION + '/registers/' + VERSION + '/'
PINS = {'online-discovery-manifest.json': ('660c78a0b3dbba06588d48f617fd3495c784b80b7106a34cc4d45a73289d62c5', 16384),
        'online-discovery.json': ('ce55b73b39478fe5f8e3a19ffd2e79e727d741e5652110735b428921255d0562', 1161951)}


def verify(files, catalogue):
    for name, (sha, cap) in PINS.items():
        raw = files[name]
        if not raw or len(raw) > cap or hashlib.sha256(raw).hexdigest() != sha:
            raise ValueError(f'Unreviewed discovery file: {name}')
    manifest = json.loads(files['online-discovery-manifest.json'])
    data = json.loads(files['online-discovery.json'])
    expected = {'tag': catalogue['tag'], 'sha256': catalogue['database']['sha256'],
                'source_commit': catalogue['source_commit'], 'schema': int(catalogue['schema_version'])}
    if (manifest['version'] != VERSION or data['version'] != VERSION or manifest['catalogue'] != expected
            or data['catalogue'] != expected or manifest['counts'] != data['counts']
            or manifest['file'] != {'name': 'online-discovery.json', 'bytes': len(files['online-discovery.json']),
                                     'sha256': PINS['online-discovery.json'][0]}):
        raise ValueError('Discovery identity mismatch')
    return manifest


def install(site):
    site = Path(site)
    files = {}
    for name, (_, cap) in PINS.items():
        with urlopen(BASE + name, timeout=30) as response:
            files[name] = response.read(cap + 1)
    manifest = verify(files, json.loads((site / 'catalogue-manifest.json').read_text()))
    for name, raw in files.items():
        (site / name).write_bytes(raw)
    print(f"Reviewed discovery sidecar {manifest['version']}: {manifest['file']['bytes']} bytes")
