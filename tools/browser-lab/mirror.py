#!/usr/bin/env python3
"""Copy only the pinned current release ZIP into the temporary Pages deployment."""
import argparse, hashlib, json, os, urllib.request
from pathlib import Path

def mirror(site):
    m=json.loads((site/'catalogue-manifest.json').read_text())
    import re
    assert re.fullmatch(r'catalogue-[A-Za-z0-9-]+',m['tag'])
    expected=m['assets']['catalogue.sqlite.zip']; assert 0<expected['bytes']<900_000_000
    dest=site/'catalogues'/m['tag']/'catalogue.sqlite.zip';dest.parent.mkdir(parents=True,exist_ok=True)
    url=f"https://github.com/newyear2006/rac-research-data/releases/download/{m['tag']}/catalogue.sqlite.zip"
    part=dest.with_suffix('.partial');h=hashlib.sha256();n=0
    try:
        with urllib.request.urlopen(url,timeout=120) as r,part.open('xb') as f:
            while b:=r.read(1024*1024):
                n+=len(b)
                if n>expected['bytes']:raise ValueError('ZIP larger than pinned manifest')
                h.update(b);f.write(b)
        if n!=expected['bytes'] or h.hexdigest()!=expected['sha256']:raise ValueError('Mirror SHA-256 or size mismatch')
        os.replace(part,dest)
        total=sum(p.stat().st_size for p in site.rglob('*') if p.is_file())
        if total>=1_000_000_000:raise ValueError('Pages site exceeds 1 GB limit')
        (site/'catalogue-mirror.json').write_text(json.dumps({'tag':m['tag'],**expected},indent=2)+'\n')
        print(f'Verified mirror: {n} bytes; site: {total} bytes')
    finally:part.unlink(missing_ok=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--site',type=Path,required=True);mirror(p.parse_args().site)
