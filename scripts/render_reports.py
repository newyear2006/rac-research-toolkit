#!/usr/bin/env python3
"""Deterministic, network-free SVG publication from saved RAC observations."""
import argparse, hashlib, json, math, re, textwrap
from pathlib import Path
from dataclasses import replace
from xml.sax.saxutils import escape, quoteattr

from report_hierarchy import hierarchy, treemap, sunburst, RF, resource_url

VERSION = 'v4'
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
def canvas(title,subtitle,foot,stamp,body,h,interactive=False):
    height=h+112
    role='group' if interactive else 'img'
    parts=[f'<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="{height*0.9:.1f}" viewBox="0 0 1200 {height}" role="{role}" data-observation={quoteattr(stamp)} font-family="Arial, Helvetica, sans-serif">',f'<title>{xml(title)}</title>',f'<desc>{xml(subtitle+". "+foot)}</desc>',f'<rect x="2" y="2" width="1196" height="{height-4}" rx="12" fill="#ffffff" stroke="#aab7c4" stroke-width="3"/>',rect(0,0,1200,8,GREEN),txt(48,58,title,34,bold=True),txt(48,94,subtitle,19)]
    if interactive:
        parts.append('<style>a { cursor: pointer; } a:hover > rect, a:focus > rect, a:hover > path, a:focus > path { stroke: #111827; stroke-width: 3; }</style>')
    parts+=body+[f'<line x1="48" x2="1152" y1="{h+12}" y2="{h+12}" stroke="#d5dce3"/>']
    for i,line in enumerate(wrap(foot,115)): parts.append(txt(48,h+36+i*19,line,15,'#46566a'))
    parts += [txt(48,height-17,'Source: Rockefeller Archive Center / DIMES API · '+stamp,15,'#46566a'),txt(1152,height-17,'RAC Research Toolkit · SVG '+VERSION,15,'#46566a','end'),'</svg>']
    return ('\n'.join(parts)+'\n').encode()
def with_navigation(body,h,links):
    """Independent, visible keyboard/touch links; chart coordinates stay unchanged."""
    nav=[]
    for i,(href,label) in enumerate(links):
        x=48+i*368
        nav.append(f'<a class="chart-navigation" href={quoteattr(href)} aria-label={quoteattr(label)}><title>{xml(label)}</title>'
                   f'<rect x="{x}" y="110" width="348" height="42" rx="6" fill="#eef4f7" stroke="#56758d"/>'
                   f'<text x="{x+174}" y="137" text-anchor="middle" font-size="19" fill="#24354a" pointer-events="none">{xml(label)}</text></a>')
    return nav+['<g transform="translate(0 56)">',*body,'</g>'],h+56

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
    tree=hierarchy(s)
    if tree:
        rf_node=next((n for n in tree.children if n.uri==RF and any(c.kind=='scope' for c in n.children)),None)
        for name,layout,title,other in [('online-treemap.svg',treemap,'Online archive – treemap','online-sunburst.svg'),('online-sunburst.svg',sunburst,'Online archive – sunburst','online-treemap.svg')]:
            detail_name=name.replace('.svg','-rf.svg')
            body,h=layout(tree,drill_href=detail_name if rf_node else '')
            links=[(other,'Switch chart')]
            if rf_node:
                links=[(detail_name,'Explore RF'),(resource_url(RF),'Open RF in DIMES'),*links]
            body,h=with_navigation(body,h,links)
            out[name]=canvas(title,'Area = unique observed online records' if layout is treemap else 'Angle = share of unique observed online records','Reconciled scopes; RF direct children expanded. Not the entire archive, not PDFs or bytes. Zero-online scopes absent.',stamp,body,h,interactive=True)
            if rf_node:
                # New local denominator; retain the global denominator in each node's metadata and title.
                focus=replace(rf_node,name='Rockefeller Foundation online records')
                body,h=layout(focus,global_total=tree.value)
                body,h=with_navigation(body,h,[(name,'Back to overview'),(other.replace('.svg','-rf.svg'),'Switch chart'),(resource_url(RF),'Open RF in DIMES')])
                out[detail_name]=canvas('RF online archive – '+('treemap' if layout is treemap else 'sunburst'),f'Online archive / Rockefeller Foundation · {focus.value:,} observed records','Local denominator: RF online records. Global share is also in each tooltip. Child scopes only as saved; not a new observation. Live DIMES may differ.',stamp,body,h,interactive=True)
    tree=hierarchy(s,True)
    if tree:
        body,h=treemap(tree,unit='catalogued descriptions')
        body,h=with_navigation(body,h,[(resource_url(RF),'Open RF in DIMES')]+([('online-treemap.svg','Online overview')] if 'online-treemap.svg' in out else []))
        out['rf-total-treemap.svg']=canvas('Rockefeller Foundation – collection size','Area = all descriptions in direct-child scopes, including each child root','Includes online and other descriptions and hierarchy levels; excludes the RF root. Not a global archive total or physical volume.',stamp,body,h,interactive=True)
    monitored=s.get('collections',[])
    if monitored:out['monitored-objects.svg']=bars('Selected collections: online object coverage','Green: online objects · grey: remaining objects','Only archival objects in fully inventoried selected scopes; hierarchy levels excluded.',stamp,[(x['name'],x['online_objects'],x['objects'],False) for x in monitored])
    dates=s.get('extended',{}).get('dates',[])
    if dates: out['historical-dates.svg']=bars('Online objects by indexed start year','Reported counts by start-year filter','Gold / ≥ marks potentially capped counts. Not document creation dates. Filters may overlap or omit undated records.',stamp,[(x['name'].removeprefix('start-'),x['count'],None,x['status']=='potentially_capped') for x in dates])
    h=chart_history(history,stamp)
    if h:out['catalogue-history.svg']=h
    return out

def publish(root,s,history):
    rid=s['run_id']; assert RUN.fullmatch(rid),rid
    legacy=root/'reports'/rid[:4]/(rid+'_RAC_Monitor.md')
    snapshot_source=root/'data/snapshots'/rid/'report-source.md.txt'
    if legacy.exists() and snapshot_source.exists():
        raise ValueError(f'Ambiguous report source: {rid}')
    source=legacy if legacy.exists() else snapshot_source
    original=source.read_text(encoding='utf-8-sig')
    report=legacy.with_name(rid+'_RAC_Monitor_'+VERSION+'.md')
    source_note=(f'[Original dated report]({legacy.name})' if source==legacy else
                 f'[Original report text (rendering input)](../../data/snapshots/{rid}/report-source.md.txt)')
    original=re.sub(r'<!-- RAC_VISUAL_REPORT_V1 -->.*?<!-- /RAC_VISUAL_REPORT_V1 -->\s*','',original,flags=re.S)
    folder=report.parent/'assets'/rid/VERSION; manifest=folder/'manifest.json'
    if folder.exists():
        saved=read(manifest)
        for name,sha in saved['files'].items():
            if digest((folder/name).read_bytes())!=sha: raise ValueError(f'Historical graphic changed: {folder/name}')
        for item in saved['history_inputs']:
            if digest((root/item['path']).read_bytes())!=item['sha256']:raise ValueError('Historical chart input changed')
        if saved['summary_sha256']!=digest((root/'data/snapshots'/rid/'summary.json').read_bytes()):raise ValueError('Historical source changed; create a new revision instead')
        if source==snapshot_source and saved.get('source_report_sha256')!=digest(source.read_bytes()):
            raise ValueError('Historical report text changed')
        names=list(saved['files'])
    else:
        images=charts(s,history);folder.mkdir(parents=True,exist_ok=False)
        for name,data in images.items(): (folder/name).write_bytes(data)
        saved={'run_id':rid,'renderer':VERSION,'summary_sha256':digest((root/'data/snapshots'/rid/'summary.json').read_bytes()),'history_run_ids':[x['run_id'] for x in history], 'history_inputs':[{ 'run_id':x['run_id'], 'path':str(Path('data/baseline/2026-12-17.json') if x.get('source')=='manual_transcription' else Path('data/snapshots')/x['run_id']/'summary.json').replace('\\','/'), 'sha256':digest((root/(Path('data/baseline/2026-12-17.json') if x.get('source')=='manual_transcription' else Path('data/snapshots')/x['run_id']/'summary.json')).read_bytes()) } for x in history],'files':{n:digest(b) for n,b in images.items()}}
        if source==snapshot_source: saved['source_report_sha256']=digest(source.read_bytes())
        manifest.write_text(json.dumps(saved,indent=2)+'\n',encoding='utf-8');names=list(images)
    block=visual_block(rid,names)
    pos=original.find('\n');pos=len(original) if pos<0 else pos+1
    result=original[:pos]+'\n'+f'> Visual edition {VERSION}. {source_note}. Observation and measurements unchanged.\n\n'+block+original[pos:]
    if report.exists():
        if report.read_text(encoding='utf-8')!=result:raise ValueError(f'Existing {VERSION} report differs; do not overwrite')
    else:report.write_text(result,encoding='utf-8')
    return report,names

ORDER=[('online-treemap.svg','Online archive: relative sizes and nested scopes'),('online-sunburst.svg','Online archive: hierarchy'),('rf-total-treemap.svg','Rockefeller Foundation: total collection size'),('online-distribution.svg','Online archive: composition'),('online-scopes.svg','Largest online collection scopes'),('collection-coverage.svg','Observed collection sizes and online coverage'),('rf-record-groups.svg','Rockefeller Foundation: online record groups'),('monitored-objects.svg','Selected collections: object coverage'),('catalogue-history.svg','Catalogue history'),('media-formats.svg','Media format assignments'),('historical-dates.svg','Indexed start years'),('top-creators.svg','Creator facet buckets'),('top-subjects.svg','Subject facet buckets')]

def visual_block(rid,names,prefix=''):
    base=f'{prefix}assets/{rid}/{VERSION}'
    sections=[f'<!-- RAC_VISUAL_REPORT_{VERSION.upper()} -->','## Visual summary','Saved observation, not live API data. Select an image to open its full-size SVG. For native tooltips and links, open the standalone SVG via GitHub Raw (or download all SVGs for local navigation). Explore RF via the overview navigation or RF outline/inner ring; Back to overview and Switch chart stay in the saved observation. Other scopes open live DIMES. Embedded GitHub images are not interactive. DIMES links lead to live descriptions, not frozen observations. Counts are not file sizes.']
    if 'online-treemap-rf.svg' in names and 'online-sunburst-rf.svg' in names:
        sections.append(f'RF detail views: [Treemap]({base}/online-treemap-rf.svg) · [Sunburst]({base}/online-sunburst-rf.svg). Use Raw for interactive navigation.')
    for name,title in ORDER:
        if name in names:sections.extend([f'### {title}',f'<a href="{base}/{name}"><img src="{base}/{name}" width="90%" alt="{xml(title)}"></a>','---'])
    sections.extend([f'[Graphic provenance and SHA-256]({base}/manifest.json)',f'<!-- /RAC_VISUAL_REPORT_{VERSION.upper()} -->'])
    return '\n\n'.join(sections)+'\n\n'


def latest_page(root,rid,report,names):
    path=root/'reports/latest.md'
    relative=report.relative_to(path.parent).as_posix()
    content=(f'# Latest RAC Archive Monitor\n\nObservation: `{rid}` (UTC). Independent research, not an official RAC report.\n\n'
             f'**[Read the complete dated report]({relative})** · [Original observations](../data/snapshots/{rid}/) · [Methodology](../docs/methodology.md)\n\n'
             'This moving overview is refreshed only after a successful offline render. Cite the dated report and a pinned Git commit instead.\n\n'
             +visual_block(rid,names,rid[:4]+'/'))
    path.write_text(content,encoding='utf-8')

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
    if latest not in [s['run_id'] for s in history]:raise ValueError('Latest observation missing')
    for s in history:
        if a.all or s['run_id']==latest:
            report,names=publish(root,s,[x for x in earlier+history if x['run_id']<=s['run_id']])
            if s['run_id']==latest:latest_page(root,latest,report,names)
if __name__=='__main__':main()
