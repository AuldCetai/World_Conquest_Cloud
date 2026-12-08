"""AI concentration, reinforcement and strength-aware offensive planning."""
from core.army_routes import find_route,order_route
from core.army_commands import merge_armies
from core.regiments import army_men
from core.army_presence import physical_armies

def plan_campaign(state,engine,owner,turn,unit_days,max_orders=3):
    actions=[]
    engaged={key for b in engine.battles.values() if b['status']=='active' for key in b['participants']}
    # Merge recruits into field formations, preserving regiment identities.
    hosts=state.hosts
    home=(hosts.grouped_by_owner(state.territories).get(owner,()) if hasattr(hosts,'grouped_by_owner')
          else [p for p,host in hosts.items() if host==owner])
    for province in home:
        keys=state.registry.stationed.get(province,())
        own=[k for k in keys if state.registry.records[k].owner==owner and
             state.registry.records[k].status=='stationed' and state.hosts.get(province)==owner and k not in engaged]
        if len(own)>1:merge_armies(state,own,owner)
    targets={n for p in home for n in state.neighbors.get(p,())
             if state.at_war and state.at_war(owner,state.hosts.get(n))}
    targets.update(p for p,s in engine.sieges.items() if s['owner']==owner)
    if not targets:return actions
    present=physical_armies(state.registry,state.orders)
    own_records=[(key,record) for key,record in state.registry.records.items() if record.owner==owner]
    assigned=set()
    for target in sorted(targets,key=lambda p:(p not in engine.sieges,p)):
        defenders=sum(army_men(state.registry.records[k]) for k in present.get(target,())
                      if state.at_war(owner,state.registry.records[k].owner))
        fort=bool(state.fortified and state.fortified(target))
        required=max(1000 if fort else 1,int(defenders*1.25)+1)
        committed=sum(army_men(state.registry.records[o['army_id']]) for o in state.orders
                      if o['owner']==owner and o.get('destination',o['target'])==target)
        candidates=[]
        for key,record in own_records:
            if key in assigned or key in engaged or record.owner!=owner or record.status!='stationed':continue
            if state.hosts.get(record.province)!=owner:continue
            route=find_route(state,record.province,target,owner)
            if len(route)>1:candidates.append((len(route),key,army_men(record),route))
        candidates.sort()
        if committed>=required:continue
        if committed+sum(c[2] for c in candidates)<required:
            # Insufficient force: rally on a safe border before attempting a fort.
            border=sorted(p for p in state.neighbors.get(target,()) if state.hosts.get(p)==owner)
            if not border:continue
            rally=border[0]
            for _,key,men,route in candidates:
                if len(actions)>=max_orders:break
                if state.registry.records[key].province==rally:continue
                if find_route(state,state.registry.records[key].province,rally,owner,safe=True):
                    ok,result=order_route(state,key,rally,owner,turn,unit_days)
                    if ok:assigned.add(key);actions.append((key,rally,'rally'))
            continue
        # Launch a sufficient group together; prioritize reinforcements for sieges.
        group=[];total=committed
        for _,key,men,route in candidates:
            group.append(key);total+=men
            if total>=required:break
        if not committed and len({state.registry.records[k].province for k in group})>1:
            rally=state.registry.records[group[0]].province
            for key in group[1:]:
                if len(actions)>=max_orders:break
                source=state.registry.records[key].province
                if source!=rally and find_route(state,source,rally,owner,safe=True):
                    ok,result=order_route(state,key,rally,owner,turn,unit_days)
                    if ok:assigned.add(key);actions.append((key,rally,'rally'))
            continue
        # Do not launch only part of an offensive group because of the order budget.
        if len(group)+len(actions)>max_orders:continue
        for key in group:
            ok,result=order_route(state,key,target,owner,turn,unit_days)
            if ok:assigned.add(key);actions.append((key,target,'reinforce' if target in engine.sieges else 'attack'))
    return actions
