#!/usr/bin/env python3
"""Deterministic, network-free SVG publication from saved RAC observations."""
import argparse, hashlib, json, math, re, textwrap
from pathlib import Path
from xml.sax.saxutils import escape

VERSION = 'v1'
RUN = re.compile(r'\d{4}-\d{2}-\d{2}_\d{9}_UTC')
BLUE, GREEN, GOLD, GRAY = '#356aa0', '#207c68', '#aa6718', '#c4cbd3'

def read(p): return json.loads(p.read_text(encoding='utf-8-sig'))
def digest(b): return hashlib.sha256(b).hexdigest()
def number(n): return f'{n:,}'
def xml(s): return escape(str(s))
def txt(x,y,s,size=20,color='#24354a',anchor='start',bold=False):
    return f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" text-anchor="{anchor}" font-weight="{700 if bold else 400}">{xml(s)}</text>'
def rect(x,y,w,h,c): return f'<rect x="{x}" y="{y}" width="{w:.3f}" height="{h}" rx="3" fill="{c}"/>'
def wrap(s,n=72): return textwrap.wrap(str(s),width=n,break_long_words=True,break_on_hyphens=False) or ['']
def canvas(title,subtitle,foot,stamp,body,h):
    height=h+112
    parts=[f'<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="{height}" viewBox="0 0 1200 {height}" role="img" font-family="Arial, Helvetica, sans-serif">',f'<title>{xml(title)}</title>',f'<desc>{xml(subtitle+". "+foot)}</desc>',f'<rect width="1200" height="{height}" fill="#ffffff"/>',rect(0,0,1200,8,GREEN),txt(48,58,title,34,bold=True),txt(48,94,subtitle,19)]
    parts+=body+[f'<line x1="48" x2="1152" y1="{h+12}" y2="{h+12}" stroke="#d5dce3"/>']
    for i,line in enumerate(wrap(foot,115)): parts.append(txt(48,h+36+i*19,line,15,'#46566a'))
    parts += [txt(48,height-17,'Source: Rockefeller Archive Center / DIMES API · '+stamp,15,'#46566a'),txt(1152,height-17,'RAC Research Toolkit · SVG '+VERSION,15,'#46566a','end'),'</svg>']
    return ('\n'.join(parts)+'\n').encode()
def bars(title,subtitle,foot,stamp,rows):
    # (name, value, total or None, lower_bound); totals use common absolute scale
    maximum=max([1]+[t if t is not None else v for _,v,t,_ in rows]); body=[];y=125
    for label,v,total,cap in rows:
        lines=wrap(label,65)
        for i,line in enumerate(lines): body.append(txt(48,y+21*i,line,19,bold=True))
        y+=21*(len(lines)-1)
        value=('≥ ' if cap else '')+number(v)
        if total is not None: value+=f' / {number(total)}  ({100*v/total:.4f}%)' if total else ' / 0 (n/a)'
        body.append(txt(1152,y,value,19,anchor='end'))
        y+=12
        if total is not None: body.append(rect(48,y,1104*total/maximum,19,GRAY))
        body.append(rect(48,y,1104*v/maximum,19,GOLD if cap else GREEN if total is not None else BLUE))
        y+=45
    return canvas(title,subtitle,foot,stamp,body,y)
def donut(stamp,counts):
    total=sum(v for _,v in counts); body=[]; colors=[GREEN,BLUE,GOLD,'#8796a7'];radius=142; circumference=2*math.pi*radius;offset=0
    for i,(name,v) in enumerate(counts):
        length=circumference*v/total
        if v: body.append(f'<circle cx="300" cy="285" r="{radius}" fill="none" stroke="{colors[i]}" stroke-width="62" stroke-dasharray="{length:.6f} {circumference:.6f}" stroke-dashoffset="{-offset:.6f}" transform="rotate(-90 300 285)"/>')
        offset+=length;y=171+i*69
        body += [rect(540,y-18,24,24,colors[i]),txt(580,y,name,22,bold=True),txt(580,y+27,f'{number(v)} records · {100*v/total:.2f}%',20)]
    body += [txt(300,280,number(total),48,anchor='middle',bold=True),txt(300,315,'online records',22,anchor='middle')]
    return canvas('Composition of the online archive','Unique records · numerically reconciled inventory','Online status is not a digitization date. Includes online collections. Categories are disjoint in this observation.',stamp,body,465)
def chart_history(history,stamp):
    pts=[(s['run_id'],s['facets']['format']['documents']) for s in history if 'documents' in s.get('facets',{}).get('format',{})]
    if len(pts)<2:return None
    # Display observation sequence, explicitly not elapsed-time scale.
    pts=pts[-12:]; lo=min(v for _,v in pts);hi=max(v for _,v in pts);step=max(1,math.ceil((hi-lo)/4));lo=max(0,lo-step);hi+=step
    body=[];xs=[100+i*1000/(len(pts)-1) for i in range(len(pts))];ys=[390-(v-lo)/(hi-lo)*240 for _,v in pts]
    for i in range(5):
        value=round(lo+(hi-lo)*i/4);y=390-60*i
        body += [f'<line x1="100" x2="1100" y1="{y}" y2="{y}" stroke="#d5dce3"/>',txt(90,y+5,number(value),13,anchor='end')]
    body.append('<polyline fill="none" stroke="'+GREEN+'" stroke-width="4" points="'+' '.join(f'{x:.2f},{y:.2f}' for x,y in zip(xs,ys))+'"/>')
    for i,((rid,v),x,y) in enumerate(zip(pts,xs,ys)):
        body += [f'<circle cx="{x}" cy="{y}" r="5" fill="{GREEN}"/>',txt(x,y-13,number(v),14,anchor='middle',bold=True),txt(x,420+(i%2)*18,(rid[:10]+'*' if 'manual_baseline' in rid else rid[:10]),13,anchor='middle')]
    return canvas('Catalogue history','Document format assignments · last 12 observations at most','Observation order, not elapsed time. Axis truncated. Asterisk = transcribed baseline, if shown. Assignments are not unique objects.',stamp,body,465)
def charts(s,history):
    stamp=s['run_id'];f=s['facets'];g=s.get('global_inventory') or {};r=g.get('reconciliation') or {};out={}
    out['media-formats.svg']=bars('Catalogue media assignments','All returned format categories','Assignments may overlap; this is not a count of unique archival objects.',stamp,[(k,v,None,False) for k,v in sorted(f['format'].items(),key=lambda x:-x[1])])
    for field in ('creator','subject'):
        rows=sorted(f.get(field,[]),key=lambda x:(-x['doc_count'],x['key']))[:10]
        if rows:out['top-'+field+'s.svg']=bars('Top '+field+' facet buckets','Up to 10 returned buckets','Facet assignments can overlap. Returned buckets are not exhaustive or restricted to online objects.',stamp,[(x['key'],x['doc_count'],None,False) for x in rows])
    if g.get('assessment')=='numerically_reconciled':
        scopes=g['scopes'];b=g['rf_breakdown'];children=b['children'];total=r['unique_records'];rf=next(x for x in scopes if x['uri']=='/collections/WY7fpswEV3oLhyjiArpHES')
        n=lambda x:x['online_descendants']+int(x['self_online'])
        rf_n=n(rf);rg10=next((n(x) for x in children if x['uri']=='/collections/fxrAkQ7DgzQLPCXfVkxiBq'),0);rg12=next((n(x) for x in children if x['uri']=='/collections/iqYdKDR7vDiPyXDWrD9R9C'),0)
        if total>0 and r['multi_scope_uris']==0 and sum(map(n,scopes))==total and b['matched'] and sum(map(n,children))==rf_n and rg10+rg12<=rf_n:
            out['online-distribution.svg']=donut(stamp,[('RG 10 — Fellowships',rg10),('RG 12 — Officers’ Diaries',rg12),('Other Rockefeller Foundation records',rf_n-rg10-rg12),('Other collection scopes',total-rf_n)])
        rows=sorted(scopes,key=lambda x:(-n(x),x['title']))[:10]
        out['online-scopes.svg']=bars('Largest online collection scopes','Top 10 scopes · online records including root','Scope counts may overlap; only the global union is deduplicated.',stamp,[(x['title'],n(x),None,False) for x in rows])
        selected={x['uri']:(x['title'],x['online_descendants'],x['total_descendants']) for x in scopes}
        for x in s.get('extended',{}).get('scopes',[]):selected.setdefault('/collections/'+x['id'],(x['name'],x['online_descendants'],x['total_descendants']))
        out['collection-coverage.svg']=bars('Collection size and online coverage','Largest eight observed scopes · green: online, grey: remaining descendants','Denominators include hierarchy levels. Roots excluded from both numerator and denominator.',stamp,[(name,v,t,False) for name,v,t in sorted(selected.values(),key=lambda x:-x[2])[:8]])
        out['rf-record-groups.svg']=bars('Rockefeller Foundation online distribution','Top 12 direct-child scopes by online record count','Includes online child root if present. Counts reflect observed memberships, not PDF counts.',stamp,[(x['title'].removeprefix('Rockefeller Foundation records, '),n(x),None,False) for x in sorted(children,key=lambda x:(-n(x),x['title']))[:12]])
    monitored=s.get('collections',[])
    if monitored:out['monitored-objects.svg']=bars('Selected collections: online object coverage','Green: online objects · grey: remaining objects','Only archival objects in fully inventoried selected scopes; hierarchy levels excluded.',stamp,[(x['name'],x['online_objects'],x['objects'],False) for x in monitored])
    dates=s.get('extended',{}).get('dates',[])
    if dates: out['historical-dates.svg']=bars('Online objects by indexed start year','Reported counts by start-year filter','Gold / ≥ marks potentially capped counts. Not document creation dates. Filters may overlap or omit undated records.',stamp,[(x['name'].removeprefix('start-'),x['count'],None,x['status']=='potentially_capped') for x in dates])
    h=chart_history(history,stamp)
    if h:out['catalogue-history.svg']=h
    return out

def publish(root,s,history):
    rid=s['run_id']; assert RUN.fullmatch(rid),rid
    report=root/'reports'/rid[:4]/(rid+'_RAC_Monitor.md'); original=report.read_text(encoding='utf-8-sig')
    folder=report.parent/'assets'/rid/VERSION; manifest=folder/'manifest.json'
    marker='<!-- RAC_VISUAL_REPORT_V1 -->'; end='<!-- /RAC_VISUAL_REPORT_V1 -->'
    if folder.exists():
        saved=read(manifest)
        for name,sha in saved['files'].items():
            if digest((folder/name).read_bytes())!=sha: raise ValueError(f'Historical graphic changed: {folder/name}')
        if saved['summary_sha256']!=digest((root/'data/snapshots'/rid/'summary.json').read_bytes()):raise ValueError('Historical source changed; create a new revision instead')
        names=list(saved['files'])
    else:
        images=charts(s,history);folder.mkdir(parents=True,exist_ok=False)
        for name,data in images.items(): (folder/name).write_bytes(data)
        saved={'run_id':rid,'renderer':VERSION,'summary_sha256':digest((root/'data/snapshots'/rid/'summary.json').read_bytes()),'history_run_ids':[x['run_id'] for x in history], 'history_inputs':[{ 'run_id':x['run_id'], 'path':str(Path('data/baseline/2026-12-17.json') if x.get('source')=='manual_transcription' else Path('data/snapshots')/x['run_id']/'summary.json').replace('\\','/'), 'sha256':digest((root/(Path('data/baseline/2026-12-17.json') if x.get('source')=='manual_transcription' else Path('data/snapshots')/x['run_id']/'summary.json')).read_bytes()) } for x in history],'files':{n:digest(b) for n,b in images.items()}}
        manifest.write_text(json.dumps(saved,indent=2)+'\n',encoding='utf-8');names=list(images)
    if marker in original:
        if original.count(marker)!=1 or original.count(end)!=1:raise ValueError('Malformed visual section')
        return
    block=marker+'\n## Visual summary\n\nCharts use the saved observation, not live API data. Historical graphics are frozen at publication.\n\n'+ '\n\n'.join(f'![{n[:-4].replace("-"," ").capitalize()}](assets/{rid}/{VERSION}/{n})' for n in names)+f'\n\n[Graphic provenance and SHA-256](assets/{rid}/{VERSION}/manifest.json)\n\n'+end+'\n\n'
    pos=original.find('\n');pos=len(original) if pos<0 else pos+1
    report.write_text(original[:pos]+'\n'+block+original[pos:],encoding='utf-8')

def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1]);p.add_argument('--all',action='store_true');a=p.parse_args();root=a.root
    history=[]
    for path in sorted((root/'data/snapshots').glob('*/summary.json')):
        s=read(path)
        if s.get('source')=='automated_api' and RUN.fullmatch(s['run_id']) and path.parent.name==s['run_id']:history.append(s)
    if not history:raise ValueError('No automated observations')
    baseline=root/'data/baseline/2026-12-17.json'
    earlier=[read(baseline)] if baseline.is_file() else []
    latest=read(root/'data/latest.json')['run_id']
    for s in history:
        if a.all or s['run_id']==latest:publish(root,s,[x for x in earlier+history if x['run_id']<=s['run_id']])
    if latest not in [s['run_id'] for s in history]:raise ValueError('Latest observation missing')
if __name__=='__main__':main()
