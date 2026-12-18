"""Compare all values/order; tolerate only floating BM25 rounding, not changed ranking."""
import json, math, sys
from pathlib import Path
CASES = ('signature','nelson-1947','sam-phrase','unicode','unlinked','unknown-dates','resources','no-match')

def compare(a,b,path=()):
    if path and path[-1]=='score' and type(a) in (float,int) and type(b) in (float,int):
        if math.isclose(a,b,rel_tol=1e-10,abs_tol=1e-12): return
    if type(a) is not type(b):
        raise ValueError(f'{path}: type {type(a).__name__} != {type(b).__name__}')
    if isinstance(a,dict):
        if a.keys()!=b.keys(): raise ValueError(f'{path}: keys differ: {a.keys() ^ b.keys()}')
        for k in a: compare(a[k],b[k],(*path,k))
    elif isinstance(a,list):
        if len(a)!=len(b): raise ValueError(f'{path}: length {len(a)} != {len(b)}')
        for i,(x,y) in enumerate(zip(a,b)): compare(x,y,(*path,i))
    elif a!=b: raise ValueError(f'{path}: {str(a)[:120]!r} != {str(b)[:120]!r}')

def main(root):
    results=[]
    for case in CASES:
        try:
            a,b=(json.loads((root/f'{case}-{lang}.json').read_text(encoding='utf-8-sig')) for lang in ('ps','py'))
            compare(a,b)
            results.append({'case':case,'status':'pass','returned':a['returned']})
        except Exception as e: results.append({'case':case,'status':'fail','error':str(e)})
    report={'cases':results,'passed':sum(x['status']=='pass' for x in results),'total':len(CASES),'score_tolerance':{'relative':1e-10,'absolute':1e-12}}
    (root/'comparison.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report,indent=2)); return 0 if report['passed']==report['total'] else 1
if __name__=='__main__': sys.exit(main(Path(sys.argv[1])))
