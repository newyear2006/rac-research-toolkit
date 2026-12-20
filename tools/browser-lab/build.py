#!/usr/bin/env python3
"""Build static lab with exact npm dependencies (no install scripts or runtime CDN)."""
import argparse, base64, hashlib, json, re, shutil, subprocess, tarfile, tempfile
from pathlib import Path
from pwa import generate
from discovery import install as install_discovery
ROOT=Path(__file__).resolve().parents[2]
PACKAGES={'sqlite':('@sqlite.org/sqlite-wasm','3.54.1-build1','dist/index.mjs'), 'hash':('hash-wasm','4.12.0','dist/index.esm.js')}

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def install_license_assets(root,out,commit):
 if not re.fullmatch(r'[0-9a-f]{40}',commit): raise ValueError('Exact source commit required')
 # Keep the license and exact source reference with every built distribution.
 for name in ('LICENSE','LICENSING.md','COPYRIGHT.md','THIRD-PARTY-NOTICES.md','CONTRIBUTING.md','LICENSES/CC0-1.0.txt'):
  target=out/name; target.parent.mkdir(parents=True,exist_ok=True); shutil.copyfile(root/name,target)
 index=out/'index.html'; html=index.read_text(encoding='utf-8'); assert html.count('__RAC_SOURCE_COMMIT__')==1
 index.write_text(html.replace('__RAC_SOURCE_COMMIT__',commit),encoding='utf-8',newline='\n')

def main():
 p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);a=p.parse_args();out=a.out.resolve()
 if out.exists():raise SystemExit('Output directory must not exist')
 shutil.copytree(ROOT/'browser-lab',out); (out/'.nojekyll').touch(); info={'toolkitCommit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),'packages':{}}
 install_license_assets(ROOT,out,info['toolkitCommit'])
 with tempfile.TemporaryDirectory() as tmp:
  for alias,(name,version,entry) in PACKAGES.items():
   spec=f'{name}@{version}'; pack=json.loads(subprocess.check_output(['npm','pack',spec,'--ignore-scripts','--json','--pack-destination',tmp],text=True))[0]; archive=Path(tmp)/pack['filename']; expected=pack['integrity']; actual='sha512-'+base64.b64encode(hashlib.sha512(archive.read_bytes()).digest()).decode(); assert actual==expected and pack['version']==version
   dest=out/'vendor'/alias;dest.mkdir(parents=True)
   with tarfile.open(archive) as tar:
    for member in tar.getmembers():
     rel=Path(member.name);assert rel.parts[0]=='package' and '..' not in rel.parts and not rel.is_absolute(); rel=Path(*rel.parts[1:]);
     if not member.isfile():continue
     if not (rel.parts[0]=='dist' or len(rel.parts)==1):continue
     target=dest/rel;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(tar.extractfile(member).read())
   assert (dest/entry).is_file(),f'Missing {entry} in {spec}'
   meta=json.loads((dest/'package.json').read_text());assert meta['name']==name and meta['version']==version
   licenses=[str(f.relative_to(dest)) for f in dest.iterdir() if f.is_file() and f.name.lower().startswith(('license','licence','copying','notice'))]
   # Some SQLite npm wrapper versions lack a LICENSE file in the tarball. Include the
   # canonical Apache text from the runner's installed OS copy if necessary, with provenance.
   if not licenses and alias=='sqlite' and meta.get('license')=='Apache-2.0':
    src=Path('/usr/share/common-licenses/Apache-2.0');assert src.is_file();shutil.copyfile(src,dest/'LICENSE-Apache-2.0.txt');licenses=['LICENSE-Apache-2.0.txt'];license_origin='Ubuntu /usr/share/common-licenses/Apache-2.0; package metadata declares Apache-2.0'
   else:license_origin='Original npm package'
   assert licenses,f'Missing license file in {spec}; do not publish'
   info['packages'][alias]={'name':name,'version':version,'integrity':expected,'tarballSha256':sha(archive),'license':meta.get('license'),'licenseFiles':licenses,'licenseOrigin':license_origin,'files':{str(f.relative_to(dest)):sha(f) for f in sorted(dest.rglob('*')) if f.is_file()}}
 (out/'build-info.json').write_text(json.dumps(info,indent=2)+'\n');print(json.dumps({a:{'version':v['version'],'licenseFiles':v['licenseFiles']} for a,v in info['packages'].items()},indent=2))
 install_discovery(out)
 generate(out)
if __name__=='__main__':main()
