#!/usr/bin/env python3
"""Generate a content-addressed, exact allowlisted offline shell. Never cache catalogue ZIPs."""
import argparse, hashlib, json
from pathlib import Path

FILES = ('index.html','style.css','manifest.webmanifest','icon-192.png','icon-512.png',
         'LICENSE','LICENSING.md','COPYRIGHT.md','THIRD-PARTY-NOTICES.md','CONTRIBUTING.md','LICENSES/CC0-1.0.txt',
         'preview-demo-landscape.svg','preview-demo-portrait.svg','preview-demo-document.svg',
         'build-info.json','catalogue-manifest.json','catalogue-history.json','catalogue-mirror.json',
         'vendor/sqlite/dist/index.mjs','vendor/sqlite/dist/sqlite3.wasm',
         'vendor/sqlite/dist/sqlite3-opfs-async-proxy.js','vendor/hash/dist/index.esm.js')

def generate(site):
    site = Path(site)
    sidecar = {'online-discovery.json','online-discovery-manifest.json'}
    present = {name for name in sidecar if (site/name).is_file()}
    if present and present != sidecar:
        raise ValueError('Incomplete discovery sidecar')
    files = sorted(set(FILES) | present | {p.name for p in site.glob('*.mjs')})
    assets = {}
    for name in files:
        data = (site/name).read_bytes()
        if not data or len(data)>16*1024*1024:
            raise ValueError(f'Unexpected shell asset size: {name}')
        assets[name] = hashlib.sha256(data).hexdigest()
    if sum((site/n).stat().st_size for n in files)>32*1024*1024:
        raise ValueError('Offline shell exceeds size ceiling')
    identity = hashlib.sha256(json.dumps(assets,sort_keys=True).encode()).hexdigest()
    template = Path(__file__).with_name('service-worker.js').read_text(encoding='utf-8')
    # Include the worker logic in the cache version as well as assets.
    version = hashlib.sha256((identity+template).encode()).hexdigest()
    (site/'sw.js').write_text('const SHELL='+json.dumps(assets,sort_keys=True)+';\nconst VERSION='+json.dumps(version)+';\n'+template,encoding='utf-8')
    print(f'Offline shell {version}: {len(assets)} assets, {sum((site/n).stat().st_size for n in files)} bytes')
    return assets

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--site',type=Path,required=True);generate(p.parse_args().site)
