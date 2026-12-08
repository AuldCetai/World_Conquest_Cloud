"""Historical hub catchments. Pure graph traversal; no runtime GIS dependency."""
import heapq,math

def catchments(definitions,territories,neighbors,blocked):
    if len({d['id'] for d in definitions})!=len(definitions):raise ValueError('Each Market must have exactly one centre definition')
    if len({d['province'] for d in definitions})!=len(definitions):raise ValueError('Market centres must occupy distinct provinces')
    hubs={d['id']:dict(d) for d in definitions if d.get('province') in territories and d['province'] not in blocked and territories[d['province']][2] not in ('Sea Zone','Ocean')}
    distance={};assignment={};queue=[]
    for key,hub in sorted(hubs.items()):
        p=hub['province'];candidate=(0.,key)
        if p not in distance or candidate<distance[p]:distance[p]=candidate;heapq.heappush(queue,(0.,key,p))
    while queue:
        cost,key,p=heapq.heappop(queue)
        if distance.get(p)!=(cost,key):continue
        assignment[p]=key
        for n in neighbors.get(p,()):
            if n in blocked or n not in territories or territories[n][2]=='Ocean':continue
            a,b=territories[p],territories[n]
            water=a[2]=='Sea Zone' or b[2]=='Sea Zone'
            step=max(1.,math.hypot(a[0]-b[0],a[1]-b[1]))*(2. if water else 1.)
            candidate=(cost+step,key)
            if candidate[0]>hubs[key].get('reach',float('inf')):continue
            if n not in distance or candidate<distance[n]:distance[n]=candidate;heapq.heappush(queue,(*candidate,n))
    return hubs,{p:key for p,key in assignment.items() if territories[p][2] not in ('Sea Zone','Ocean')}
