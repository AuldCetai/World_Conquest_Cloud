"""Moddable subdivisions of Regions; independent of ownership and movement."""
import re
class AreaCatalog:
    def __init__(self,payload,regions,territories):
        self.areas=payload.get('areas',{});self.assignment={}
        for key,area in self.areas.items():
            provinces=area.get('provinces',[]);region=area.get('region')
            if region not in regions.regions or not re.fullmatch(r'#[0-9a-fA-F]{6}',area.get('color','')):raise ValueError('Invalid area metadata: '+key)
            if not 3<=len(provinces)<=5 and not (1<=len(provinces)<3 and area.get('exception')):raise ValueError('Areas need3-5 provinces or an isolated-component exception')
            for p in provinces:
                if p not in territories or p in self.assignment or regions.assignment.get(p)!=region:raise ValueError('Unknown, duplicate or cross-region area province: '+p)
                self.assignment[p]=key
            graph={p:set() for p in provinces}
            for a,b in area.get('links',[]):
                if a not in graph or b not in graph:raise ValueError('Area link outside area')
                graph[a].add(b);graph[b].add(a)
            seen={provinces[0]};todo=list(seen)
            while todo:
                for p in graph[todo.pop()]-seen:seen.add(p);todo.append(p)
            if seen!=set(provinces):raise ValueError('Disconnected area: '+key)
        land={p for p,r in territories.items() if r[2] not in ('Sea Zone','Ocean')}
        if self.assignment.keys()!=land:raise ValueError('Areas must cover all land exactly once')
    def color(self,p):return self.areas.get(self.assignment.get(p),{}).get('color','#596579')
    def name(self,p):return self.areas.get(self.assignment.get(p),{}).get('name','Open water')

def _partition(nodes,graph,seed):
    import random
    rng=random.Random(seed);rank={p:rng.random() for p in sorted(nodes)}
    # Tree DP minimizes undersized groups; all members retain a real graph path.
    remaining=set(nodes);out=[]
    while remaining:
        root=min(remaining,key=rank.get);parent={root:None};order=[root]
        for p in order:
            for q in sorted(graph[p]&remaining,key=rank.get):
                if q not in parent:parent[q]=p;order.append(q)
        remaining.difference_update(parent);states={}
        for p in reversed(order):
            state={1:(0,[],[p])}
            for q in sorted((n for n in graph[p] if parent.get(n)==p),key=rank.get):
                options={}
                for size,(cost,closed,opened) in state.items():
                    for n,(cc,groups,op) in states[q].items():
                        candidates=[(size,(cost+cc+(1000 if n<3 else abs(n-4)),closed+groups+[op],opened))]
                        if size+n<=5:candidates.append((size+n,(cost+cc,closed+groups,opened+op)))
                        for k,value in candidates:
                            if k not in options or value[0]<options[k][0]:options[k]=value
                state=options
            states[p]=state
        n,(cost,groups,opened)=min(states[root].items(),key=lambda kv:kv[1][0]+(1000 if kv[0]<3 else abs(kv[0]-4)))
        out.extend(groups+[opened])
    return out

def partition(nodes,graph):
    candidates=[_partition(nodes,graph,seed) for seed in range(12)]
    groups=min(candidates,key=lambda groups:(sum(len(g)<3 for g in groups),sum(abs(len(g)-4) for g in groups)))
    from itertools import combinations
    def connected(group):
        seen={min(group)};todo=list(seen)
        while todo:
            for p in graph[todo.pop()]&group-seen:seen.add(p);todo.append(p)
        return seen==group
    changed=True
    while changed:
        changed=False
        membership={p:i for i,g in enumerate(groups) for p in g}
        for i,group in enumerate(groups):
            if len(group)>=3:continue
            neighbors=sorted({membership[q] for p in group for q in graph[p] if q in membership and membership[q]!=i})
            for j in neighbors:
                union=set(group)|set(groups[j]);replacement=None
                if len(union)<=5:replacement=[sorted(union)]
                else:
                    anchor=min(union);others=sorted(union-{anchor})
                    for size in range(3,6):
                        if not 3<=len(union)-size<=5:continue
                        for rest in combinations(others,size-1):
                            a={anchor,*rest};b=union-a
                            if connected(a) and connected(b):replacement=[sorted(a),sorted(b)];break
                        if replacement:break
                if replacement:
                    groups=[g for k,g in enumerate(groups) if k not in (i,j)]+replacement;changed=True;break
            if changed:break
    return groups


def repair_document_areas(document,geographic_edges=(),preserve_links=True):
    payload=document.catalogs.get('areas.json')
    if not payload:return
    regions=document.catalogs['regions.json']['maps'][document.map_id]['regions']
    land={p for p,r in document.rows.items() if r[1] not in ('Sea Zone','Ocean')}
    graph={p:set(filter(None,document.rows[p][5].split(';')))&land for p in land}
    for a,b in geographic_edges:
        if a in land and b in land:graph[a].add(b);graph[b].add(a)
    for area in (payload.get('maps',{}).get(document.map_id,{}).get('areas',{}).values() if preserve_links else ()):
        for a,b in area.get('links',[]):
            if a in land and b in land:graph[a].add(b);graph[b].add(a)
    for r in document.rows.values():
        if r[1]!='Sea Zone':continue
        neighbors=set(r[5].split(';'))&land
        for p in neighbors:graph[p].update(neighbors-{p})
    from core.editor_map_modes import market_color
    areas={}
    for key,region in regions.items():
        nodes=set(region['provinces'])&land
        for i,group in enumerate(partition(nodes,{p:graph[p]&nodes for p in nodes}),1):
            aid=f'{key}-{i:03d}';seen={group[0]};todo=list(seen);links=[]
            while todo:
                for q in sorted(graph[todo.pop()]&set(group)-seen):links.append([next(p for p in seen if q in graph[p]),q]);seen.add(q);todo.append(q)
            a=dict(name=f"{region['name']} {i:03d}",region=key,color=market_color(aid),provinces=sorted(group),links=links)
            if len(group)<3:a['exception']='Isolated or graph-constrained remainder within this Region'
            areas[aid]=a
    payload.setdefault('maps',{})[document.map_id]={'areas':areas}
