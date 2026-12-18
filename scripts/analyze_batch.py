#!/usr/bin/env python3
import argparse, hashlib, json, re
from pathlib import Path

NAMES=['colton-page1','colton-page2','colton-all','colton-online','rg12-first','rg12-online','colton-control']
PATHS=['/collections/WBgsAabwTayvkT9f8huTSL/children?limit=4','/collections/WBgsAabwTayvkT9f8huTSL/children?limit=4&offset=4','/collections/WBgsAabwTayvkT9f8huTSL/children?limit=10','/collections/WBgsAabwTayvkT9f8huTSL/children?limit=10&online=true','/collections/iqYdKDR7vDiPyXDWrD9R9C/children?limit=10','/collections/iqYdKDR7vDiPyXDWrD9R9C/children?limit=10&online=true','/objects/WXQSqEjuAcafiT7cmDXXhQ']
def valid(r):
    if not re.fullmatch(r'/(objects|collections)/[A-Za-z0-9]+',r['uri']) or type(r['online']) is not bool or not isinstance(r['files'],list):raise ValueError('Unexpected record')
    for f in r['files']:
        if not isinstance(f,dict):raise ValueError('Unexpected file')
    return r

def mapping(rows):
    out={}
    for r in rows:
        valid(r)
        if r['uri'] in out:raise ValueError('Duplicate URI')
        out[r['uri']]=[r['online'],r['files']]
    return out

def analyze(data):
    pages={n:data[n] for n in NAMES[:-1]}; maps={n:mapping(p['results']) for n,p in pages.items()}
    for n,p in pages.items():
        if type(p['count']) is not int or p['count']<len(maps[n]) or len(maps[n])>(4 if 'page' in n else 10):raise ValueError('Invalid page size/count')
    a,b,c,d,e,f=[maps[n] for n in NAMES[:-1]];control=valid(data[NAMES[-1]])
    checks={'colton_pagination_equal':not(a.keys()&b.keys()) and (a|b)==c and len(c)==pages['colton-all']['count']==pages['colton-page1']['count']==pages['colton-page2']['count'] and pages['colton-all']['next'] is None and pages['colton-page2']['next'] is None,
            'colton_expected_eight_online':len(c)==8 and all(x[0] for x in c.values()),
            'colton_filter_same':c==d,
            'control_identity_and_files_match':control['uri']=='/objects/WXQSqEjuAcafiT7cmDXXhQ' and c.get(control['uri'])==[control['online'],control['files']],
            'rg12_first_page_same':e==f,
            'rg12_filtered_contains_offline':any(not x[0] for x in f.values())}
    stats={n:{'reported_count':p['count'],'rows':len(maps[n]),'online_rows':sum(v[0] for v in maps[n].values()),'rows_with_files':sum(bool(v[1]) for v in maps[n].values()),'download_links':sum(bool(x.get('download')) for v in maps[n].values() for x in v[1]),'manifest_links':sum(bool(x.get('manifest')) for v in maps[n].values() for x in v[1]),'next':p['next']} for n,p in pages.items()}
    return {'checks':checks,'pages':stats,'core_passed':all(checks[k] for k in ['colton_pagination_equal','colton_expected_eight_online','control_identity_and_files_match']),'note':'RG12 filter comparison is diagnostic only; first page is not the whole hierarchy. Links are not verified assets.'}

def main():
    p=argparse.ArgumentParser();p.add_argument('folder',type=Path);a=p.parse_args();d=a.folder
    events=[json.loads(line) for line in (d/'requests.jsonl').read_text(encoding='utf-8-sig').splitlines() if line.strip()]
    if len(events)!=len(NAMES):raise ValueError('Unexpected request count')
    data={}
    for n,path,event in zip(NAMES,PATHS,events):
        raw=(d/(n+'.json')).read_bytes()
        if event['url']!='https://api.rockarch.org'+path or event['http_status']!=200 or event['sha256']!=hashlib.sha256(raw).hexdigest():raise ValueError('Request integrity mismatch '+n)
        data[n]=json.loads(raw)
    result=analyze(data);result['requests_verified']=len(events)
    (d/'summary.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    lines=['# Batch metadata discovery (preview)','','Seven bounded requests; no PDF or manifest downloads.','', '| Query | Count | Rows | Online | With files | Download links | Manifest links |','|---|---:|---:|---:|---:|---:|---:|']
    for n,r in result['pages'].items():lines.append('| '+n+' | '+' | '.join(str(r[k]) for k in ['reported_count','rows','online_rows','rows_with_files','download_links','manifest_links'])+' |')
    lines+=['','## Checks','']+[f'- {k}: {v}' for k,v in result['checks'].items()]+['',result['note'],'',f"Core passed: {result['core_passed']}"]
    (d/'report.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    if not result['core_passed']:raise SystemExit('Control mismatch; see artifact')
if __name__=='__main__':main()
