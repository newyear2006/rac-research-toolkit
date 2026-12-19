"""Deterministic, area-proportional layouts for reconciled saved observations."""
import math
from dataclasses import dataclass
from xml.sax.saxutils import escape

RF='/collections/WY7fpswEV3oLhyjiArpHES'
COLORS=('#227565','#3e70a0','#a06524','#80578f','#527b39','#a34d4d','#577786','#927b43')
RF_COLORS=('#328474','#479989','#69ab9b','#176958','#8bbdb0','#549589')

@dataclass(frozen=True)
class Node:
    name:str
    value:int
    color:str
    children:tuple=()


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
        nodes=tuple(Node(x['title'].removeprefix('Rockefeller Foundation records, '),count(x,all_records),RF_COLORS[i%len(RF_COLORS)]) for i,x in enumerate(items) if count(x,all_records)>0)
        return nodes
    if all_records:
        if b.get('descendant_totals_match') is not True or sum(count(x,True) for x in children)!=rf['total_descendants'] or rf['total_descendants']<=0:
            return None
        return Node('Rockefeller Foundation descendants',rf['total_descendants'],COLORS[0],rf_nodes(True))
    nodes=[]
    for i,x in enumerate(sorted(scopes,key=lambda x:(-count(x),x['uri']))):
        if count(x)==0: continue
        kids=rf_nodes(False) if x['uri']==RF else ()
        if x['uri']==RF and x['self_online']: kids+=(Node('Online parent record',1,RF_COLORS[-1]),)
        nodes.append(Node(x['title'],count(x),COLORS[0] if x['uri']==RF else COLORS[1+i%7],kids))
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


def label(n):return escape(f'{n.name}: {n.value:,}')
def text(x,y,s,size=17,fill='#24354a',anchor='start'):
    return f'<text x="{x:.3f}" y="{y:.3f}" font-size="{size}" fill="{fill}" text-anchor="{anchor}">{escape(s)}</text>'


def treemap(root):
    out=[]
    if root.children and root.children[0].children:
        n=root.children[0]
        out.append(text(48,125,f'{n.name}: {n.value:,} ({n.value/root.value:.1%}) · dark outline',17))
    else:out.append(text(48,125,f'{root.name}: {root.value:,}',17))
    def draw(n,x,y,w,h):
        if n.children:
            for k,a,b,c,d in partition(n.children,x,y,w,h):draw(k,a,b,c,d)
            out.append(f'<rect x="{x:.5f}" y="{y:.5f}" width="{w:.5f}" height="{h:.5f}" fill="none" stroke="#183e36" stroke-width="4"><title>{label(n)}</title></rect>')
        else:
            out.append(f'<rect x="{x:.5f}" y="{y:.5f}" width="{w:.5f}" height="{h:.5f}" fill="{n.color}" stroke="white" stroke-width="0.7"><title>{label(n)}</title></rect>')
            if w>=95 and h>=54:
                limit=int((w-16)/10); name=n.name if len(n.name)<=limit else n.name[:max(1,limit-1)]+'…'
                rgb=[int(n.color[i:i+2],16)/255 for i in (1,3,5)]
                linear=[v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4 for v in rgb]
                lum=sum(a*b for a,b in zip(linear,(.2126,.7152,.0722)))
                ink='#ffffff' if lum<.179 else '#000000'
                out.extend([text(x+8,y+22,name,17,ink),text(x+8,y+44,f'{n.value:,}',17,ink)])
    for n,x,y,w,h in partition(root.children,48,140,1104,460):draw(n,x,y,w,h)
    out.append(text(48,628,'Dark outlines: expanded parent scopes; exact values and full names in the report tables.',17))
    return out,650


def sector(cx,cy,inner,outer,start,end):
    # Full circle split to avoid degenerate SVG arc.
    if end-start>=2*math.pi-1e-10:
        return sector(cx,cy,inner,outer,start,start+math.pi)+' '+sector(cx,cy,inner,outer,start+math.pi,end)
    def p(r,a):return f'{cx+r*math.cos(a):.6f} {cy+r*math.sin(a):.6f}'
    large=int(end-start>math.pi)
    return f'M {p(outer,start)} A {outer} {outer} 0 {large} 1 {p(outer,end)} L {p(inner,end)} A {inner} {inner} 0 {large} 0 {p(inner,start)} Z'


def sunburst(root):
    out=[];a=-math.pi/2
    for n in root.children:
        end=a+2*math.pi*n.value/root.value
        def arc(node,lo,hi,r1,r2):
            out.append(f'<path d="{sector(335,365,r1,r2,lo,hi)}" fill="{node.color}" stroke="white" stroke-width="0.6"><title>{label(node)}</title></path>')
        arc(n,a,end,95,162 if n.children else 218)
        if n.children:
            b=a
            for child in n.children:
                c=b+2*math.pi*child.value/root.value;arc(child,b,c,162,218);b=c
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
    out.extend([text(600,560,'Inner ring: collection scopes.',18),text(600,585,'Outer ring: verified RF child scopes.',18),text(600,610,'Unexpanded scopes extend to the outer edge.',17)])
    return out,640
