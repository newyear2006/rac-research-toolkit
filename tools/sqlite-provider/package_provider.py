"""Package runtime files, NuGet metadata and required upstream license texts. No binaries committed."""
import argparse, hashlib, json, re, zipfile
from pathlib import Path

PACKAGES = {'microsoft.data.sqlite.core':'10.0.16','sqlitepclraw.core':'2.1.14','sqlitepclraw.provider.e_sqlite3':'2.1.14','sqlitepclraw.lib.e_sqlite3':'2.1.14'}
TAG = 'sqlite-provider-10.0.16-r1'
REQUIRED_NOTICES = ('notice-microsoft-MIT-LICENSE.txt','notice-sqlitepclraw-Apache-LICENSE.txt','notice-sqlitepclraw-legacy-NOTICE.txt','notice-sqlitepclraw-current-NOTICE.txt')
def metadata(p):
    with p.open('rb') as f:
        return {'bytes':p.stat().st_size,'sha256':hashlib.file_digest(f,'sha256').hexdigest()}
def package(source, output, cache, rid, commit, notices):
    if rid not in ('win-x64','linux-x64') or not re.fullmatch('[0-9a-f]{40}',commit): raise ValueError('bad RID or commit')
    output.mkdir(parents=True,exist_ok=True)
    names=['SQLitePCLRaw.core.dll','SQLitePCLRaw.provider.e_sqlite3.dll','Microsoft.Data.Sqlite.dll','e_sqlite3.dll' if rid=='win-x64' else 'libe_sqlite3.so']
    files={n:source/n for n in names}
    for pkg,version in PACKAGES.items():
        base=cache/pkg/version
        nuspec=base/f'{pkg}.nuspec'
        if not nuspec.is_file(): raise ValueError(f'No NuGet metadata: {pkg}')
        files[f'notice-{pkg}.nuspec']=nuspec
        for p in sorted(base.rglob('*')):
            if p.is_file() and re.search(r'license|notice|copyright|third.party',p.name,re.I) and not p.name.endswith('.dll'):
                key='notice-'+pkg+'-'+re.sub('[^A-Za-z0-9._-]','_',p.relative_to(base).as_posix())
                if key in files: raise ValueError('duplicate notice path')
                files[key]=p
    provenance=notices/'notice-upstream-provenance.json'
    info=json.loads(provenance.read_text(encoding='utf-8'))
    if set(info['files']) != set(REQUIRED_NOTICES): raise ValueError('Incomplete upstream notice inventory')
    for n in REQUIRED_NOTICES:
        path=notices/n
        if not path.is_file() or not path.stat().st_size: raise ValueError(f'Missing upstream notice: {n}')
        recorded=info['files'][n]
        if metadata(path) != {k:recorded[k] for k in ('bytes','sha256')}: raise ValueError(f'Upstream notice hash mismatch: {n}')
        if n in files: raise ValueError('Duplicate notice path')
        files[n]=path
    files[provenance.name]=provenance
    z=output/f'provider-{rid}.zip'
    with zipfile.ZipFile(z,'x',zipfile.ZIP_DEFLATED,compresslevel=6) as out:
        for name,p in sorted(files.items()):
            if not p.is_file() or not p.stat().st_size: raise ValueError(f'missing or empty: {p}')
            out.write(p,name)
    m={'tag':TAG,'rid':rid,'toolkit_commit':commit,'microsoft_data_sqlite':PACKAGES['microsoft.data.sqlite.core'],'sqlitepclraw':PACKAGES['sqlitepclraw.core'],'files':{n:metadata(p) for n,p in sorted(files.items())},'archive':metadata(z),'packages':PACKAGES}
    (output/f'provider-{rid}.json').write_text(json.dumps(m,indent=2)+'\n',encoding='utf-8')
    return m
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--source',type=Path,required=True); p.add_argument('--output',type=Path,required=True); p.add_argument('--cache',type=Path,required=True); p.add_argument('--rid',required=True); p.add_argument('--commit',required=True); p.add_argument('--notices',type=Path,required=True); a=p.parse_args(); package(a.source,a.output,a.cache,a.rid,a.commit,a.notices)
