"""Deterministic, area-proportional layouts for reconciled saved observations."""
import math
import json
import re
from dataclasses import dataclass
from xml.sax.saxutils import escape, quoteattr

RF='/collections/WY7fpswEV3oLhyjiArpHES'
COLORS=('#227565','#3e70a0','#a06524','#80578f','#527b39','#a34d4d','#577786','#927b43')
RF_COLORS=('#328474','#479989','#69ab9b','#176958','#8bbdb0','#549589')

@dataclass(frozen=True)
class Node:
    name:str
    value:int
    color:str
    children:tuple=()
    full_name:str=""
    uri:str=""
    kind:str="scope"


def count(row,all_records=False):
    n=row['total_descendants' if all_records else 'online_descendants']
    if type(n) is not int or n<0 or type(row['self_online']) is not bool:
        raise ValueError('Invalid hierarchy count')
    return n+(1 if all_records else int(row['self_online']))


def hierarchy(s,all_records=False):
    g=s.get('global_inventory') or {}; r=g.get('reconciliation') or {}; b=g.get('rf_breakdown') or {}
    if g.get('assessment')!='numerically_reconciled' or r.get('count_match') is not True or r.get('multi_scope_uris')!=0 or b.get('matched') is not True:
        return None
    scopes=g['scopes']; children=b['children']; rf=next((x for x in scopes if x['uri']==RF),None)
    if rf is None or len({x['uri'] for x in scopes})!=len(scopes) or len({x['uri'] for x in children})!=len(children) or RF in {x['uri'] for x in children}:
        return None
    if r['unique_records']<=0 or sum(count(x) for x in scopes)!=r['unique_records'] or sum(count(x) for x in children)+int(rf['self_online'])!=count(rf):
        return None
    if any(b.get(k) for k in ('missing','extra','overlap')): return None
    def rf_nodes(all_records):
        items=sorted(children,key=lambda x:(-count(x,all_records),x['uri']))
        nodes=tuple(Node(x['title'].removeprefix('Rockefeller Foundation records, '),count(x,all_records),RF_COLORS[i%len(RF_COLORS)],full_name=x['title'],uri=x['uri']) for i,x in enumerate(items) if count(x,all_records)>0)
        return nodes
    if all_records:
        if b.get('descendant_totals_match') is not True or sum(count(x,True) for x in children)!=rf['total_descendants'] or rf['total_descendants']<=0:
            return None
        return Node('Rockefeller Foundation descendants',rf['total_descendants'],COLORS[0],rf_nodes(True),rf['title'],RF)
    nodes=[]
    for i,x in enumerate(sorted(scopes,key=lambda x:(-count(x),x['uri']))):
        if count(x)==0: continue
        kids=rf_nodes(False) if x['uri']==RF else ()
        if x['uri']==RF and x['self_online']: kids+=(Node('Online parent record',1,RF_COLORS[-1],full_name='Online parent record (RF root itself)',uri=RF,kind='self'),)
        nodes.append(Node(x['title'],count(x),COLORS[0] if x['uri']==RF else COLORS[1+i%7],kids,x['title'],x['uri']))
    return Node('Observed online records',r['unique_records'],'#24354a',tuple(nodes))


def partition(nodes,x,y,w,h):
    """Binary split on longest side, with exact proportional rectangle areas."""
    if not nodes:return
    if len(nodes)==1:
        yield nodes[0],x,y,w,h;return
    total=sum(n.value for n in nodes); running=0; choices=[]
    for i,n in enumerate(nodes[:-1],1):
        running+=n.value;choices.append((abs(total/2-running),i,running))
    _,i,left=min(choices); frac=left/total
    if w>=h:
        yield from partition(nodes[:i],x,y,w*frac,h)
        yield from partition(nodes[i:],x+w*frac,y,w*(1-frac),h)
    else:
        yield from partition(nodes[:i],x,y,w,h*frac)
        yield from partition(nodes[i:],x,y+h*frac,w,h*(1-frac))


DIMES_BASE = 'https://dimes.rockarch.org'
COLLECTION_URI = re.compile(r'/collections/[A-Za-z0-9_-]+', re.ASCII)


def resource_url(uri):
    """Use only collection identifiers actually present in the observation."""
    return DIMES_BASE + uri if isinstance(uri,str) and COLLECTION_URI.fullmatch(uri) else ''


def node_markup(n, root, parents, shape, *, unit, parent=None, drill_href="", global_total=None):
    """Native SVG interaction plus structured attributes for future inline HTML.

    No script or automatic network access. Labels and links are XML escaped.
    The root denominator is the exact chart population, not the entire RAC.
    """
    full = n.full_name or n.name
    path = tuple(parents) + (full,)
    url = resource_url(n.uri)
    share = 100*n.value/root.value
    lines = [full, 'Path: ' + ' → '.join(path),
             f'{n.value:,} {unit}',
             f'{share:.2f}% of {root.name} ({root.value:,})']
    if parent is not None:
        lines.append(f'{100*n.value/parent.value:.2f}% of {parent.full_name or parent.name} ({parent.value:,})')
    if global_total is not None:
        lines.append(f'{100*n.value/global_total:.2f}% of observed online records ({global_total:,})')
    # Only the verified RF child partition has a generated drill-down.
    drill = drill_href if n.uri == RF and n.kind == 'scope' and n.children else ''
    if drill:
        lines.append('Select to explore observed child scopes. Separate DIMES link in navigation.')
    if url:
        lines.append(('Live DIMES collection: ' if drill else 'Open live DIMES collection: ') + url)
    attrs = {'data-full-name':full, 'data-path':json.dumps(path,ensure_ascii=False),
             'data-count':str(n.value), 'data-unit':unit, 'data-total':str(root.value),
             'data-population':root.name, 'data-uri':n.uri, 'data-url':url,
             'data-kind':n.kind, 'data-drill-href':drill,
             'data-action':'drill' if drill else 'external' if url else 'none'}
    if global_total is not None:
        attrs['data-global-total']=str(global_total)
    if parent is not None:
        attrs['data-parent-count'] = str(parent.value)
        attrs['data-parent-name'] = parent.full_name or parent.name
    target = drill or url
    tag = 'a' if target else 'g'
    if target:
        action = 'Explore observed child scopes.' if drill else 'Open live DIMES collection.'
        attrs.update(href=target, **{'aria-label':f'{full}: {n.value:,} {unit}. {action}'})
    return (f'<{tag} class="archive-node" ' + ' '.join(k+'='+quoteattr(v) for k,v in attrs.items()) + '>'
            + '<title>'+escape('\n'.join(lines))+'</title>'
            + '<desc>Saved observation; '+('the link opens a saved child-scope view.' if drill else 'the link opens a live DIMES description.' if url else 'no verified collection link is available.')+'</desc>'
            + shape + f'</{tag}>')

def text(x,y,s,size=17,fill='#24354a',anchor='start'):
    return f'<text x="{x:.3f}" y="{y:.3f}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" pointer-events="none">{escape(s)}</text>'


def treemap(root, *, unit="observed online records", drill_href="", global_total=None):
    out=[]
    if root.children and root.children[0].children:
        n=root.children[0]
        out.append(text(48,125,f'{n.name}: {n.value:,} ({n.value/root.value:.1%}) · dark outline',17))
    else:out.append(text(48,125,f'{root.name}: {root.value:,}',17))
    def draw(n,x,y,w,h,parents=(),parent=None):
        if n.children:
            for k,a,b,c,d in partition(n.children,x,y,w,h):draw(k,a,b,c,d,parents+(n.full_name or n.name,),n)
            out.append(node_markup(n,root,parents,f'<rect x="{x:.5f}" y="{y:.5f}" width="{w:.5f}" height="{h:.5f}" fill="none" stroke="#183e36" stroke-width="4" pointer-events="stroke"/>',unit=unit,parent=parent,drill_href=drill_href,global_total=global_total))
        else:
            out.append(node_markup(n,root,parents,f'<rect x="{x:.5f}" y="{y:.5f}" width="{w:.5f}" height="{h:.5f}" fill="{n.color}" stroke="white" stroke-width="0.7"/>',unit=unit,parent=parent,drill_href=drill_href,global_total=global_total))
            if w>=95 and h>=54:
                limit=int((w-16)/10); name=n.name if len(n.name)<=limit else n.name[:max(1,limit-1)]+'…'
                rgb=[int(n.color[i:i+2],16)/255 for i in (1,3,5)]
                linear=[v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4 for v in rgb]
                lum=sum(a*b for a,b in zip(linear,(.2126,.7152,.0722)))
                ink='#ffffff' if lum<.179 else '#000000'
                out.extend([text(x+8,y+22,name,17,ink),text(x+8,y+44,f'{n.value:,}',17,ink)])
    for n,x,y,w,h in partition(root.children,48,140,1104,460):draw(n,x,y,w,h,(root.full_name,) if root.full_name else (),root if root.full_name else None)
    hint = ('Select the dark RF outline or Explore RF above to drill down; other scopes open live DIMES.' if drill_href
            else 'Select a collection to open live DIMES. Hover for full names, paths and counts.')
    out.append(text(48,628,hint,17))
    return out,650


def sector(cx,cy,inner,outer,start,end):
    # Full circle split to avoid degenerate SVG arc.
    if end-start>=2*math.pi-1e-10:
        return sector(cx,cy,inner,outer,start,start+math.pi)+' '+sector(cx,cy,inner,outer,start+math.pi,end)
    def p(r,a):return f'{cx+r*math.cos(a):.6f} {cy+r*math.sin(a):.6f}'
    large=int(end-start>math.pi)
    return f'M {p(outer,start)} A {outer} {outer} 0 {large} 1 {p(outer,end)} L {p(inner,end)} A {inner} {inner} 0 {large} 0 {p(inner,start)} Z'


def sunburst(root, *, drill_href="", global_total=None):
    out=[];a=-math.pi/2
    for n in root.children:
        end=a+2*math.pi*n.value/root.value
        def arc(node,lo,hi,r1,r2,parents=(),parent=None):
            out.append(node_markup(node,root,parents,f'<path d="{sector(335,365,r1,r2,lo,hi)}" fill="{node.color}" stroke="white" stroke-width="0.6"/>',unit="observed online records",parent=parent,drill_href=drill_href,global_total=global_total))
        root_path = (root.full_name,) if root.full_name else ()
        arc(n,a,end,95,162 if n.children else 218,root_path,root if root.full_name else None)
        if n.children:
            b=a
            for child in n.children:
                c=b+2*math.pi*child.value/root.value;arc(child,b,c,162,218,root_path+(n.full_name or n.name,),n);b=c
        a=end
    out.extend([text(335,360,f'{root.value:,}',35,anchor='middle'),text(335,386,'online records',17,anchor='middle')])
    for i,n in enumerate(root.children[:4]):
        y=160+i*54
        out.append(f'<rect x="600" y="{y-14}" width="19" height="19" fill="{n.color}"/>')
        name=n.name if len(n.name)<=43 else n.name[:42]+'…'
        out.extend([text(630,y,name,19),text(630,y+22,f'{n.value:,} · {n.value/root.value:.2%}',17)])
    if len(root.children)>4:out.append(text(600,377,f'Plus {len(root.children)-4} smaller scopes; see report tables.',17))
    rf=next((n for n in root.children if n.children),None)
    if rf:
        out.append(text(600,412,'Largest RF child scopes (outer ring)',19))
        for i,n in enumerate(rf.children[:3]):
            y=442+i*32
            out.append(f'<rect x="600" y="{y-13}" width="17" height="17" fill="{n.color}"/>')
            name=n.name if len(n.name)<=36 else n.name[:35]+'…'
            out.append(text(627,y,f'{name} · {n.value:,}',17))
    if root.full_name:
        out.extend([text(600,560,'Ring: observed RF child scopes.',18),text(600,585,'Angle = share of this RF view.',18),text(600,610,'Select a scope to open live DIMES.',17)])
    else:
        out.extend([text(600,560,'Inner ring: collection scopes.',18),text(600,585,'Outer ring: verified RF child scopes.',18),text(600,610,'Select RF inner ring to explore; other scopes open DIMES.' if drill_href else 'Select a scope to open live DIMES.',17)])
    return out,640
