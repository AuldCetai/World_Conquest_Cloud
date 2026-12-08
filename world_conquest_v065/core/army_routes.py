"""Shared route orders. Each leg uses the ordinary movement/combat service."""
from collections import deque
from core.movement import dispatch_army,entry_permission,edge_travel_days

def find_route(state,source,target,owner,safe=False):
    if source==target:return [source]
    if source not in state.territories or target not in state.territories:return []
    previous={source:None};queue=deque([source])
    while queue:
        current=queue.popleft()
        for neighbor in sorted(state.neighbors.get(current,())):
            if neighbor in previous or not entry_permission(state,neighbor,owner):continue
            neutral=state.neutral_owner is not None and state.owners.get(neighbor)==state.neutral_owner
            hostile=not neutral and state.at_war and state.at_war(owner,state.hosts.get(neighbor))
            if hostile and (safe or neighbor!=target):continue
            previous[neighbor]=current
            if neighbor==target:
                path=[target]
                while previous[path[-1]] is not None:path.append(previous[path[-1]])
                return path[::-1]
            queue.append(neighbor)
    return []

def order_route(state,key,target,owner,turn,unit_days,progress_turn=None):
    record=state.registry.records.get(key)
    if not record or record.owner!=owner or record.status not in ('stationed','visiting','moving'):
        return False,'Select a stationary army you control.'
    if state.campaign and any(b['status']=='active' and key in b['participants'] for b in state.campaign.battles.values()):
        return False,'Army is fighting. Use Retreat after Dusk to leave the battle.'
    replacing=record.status=='moving'
    if replacing and not can_stop_movement(state,key,owner,turn if progress_turn is None else progress_turn):return False,'Movement is locked from halfway through the current leg.'
    source=record.source if replacing else record.province
    path=find_route(state,source,target,owner)
    if len(path)<2:return False,'No legal route. Intermediate provinces must be peaceful or controlled.'
    if replacing:
        edge_travel_days(state,source,path[1],record.composition,unit_days,key)
        if not stop_movement(state,key,owner,turn if progress_turn is None else progress_turn):return False,'Movement could not be replaced.'
    ok,result=dispatch_army(state,key,path[1],owner=owner,turn=turn,unit_days=unit_days)
    if ok:
        order=next(o for o in state.orders if o['army_id']==key)
        order['waypoints']=path[2:];order['destination']=target
        order['route_cancelled']=False
        result['route']=path;result['total_days']=sum(edge_travel_days(state,a,b,record.composition,unit_days) for a,b in zip(path,path[1:]))
    return ok,result

def advance_routes(state,arrivals,turn,unit_days,notify=None):
    """Returns notifications. Called with saved pre-arrival route metadata."""
    messages=[]
    for key,waypoints,cancelled in arrivals:
        record=state.registry.records.get(key)
        if cancelled or not waypoints or not record or record.status not in ('stationed','visiting'):continue
        target=waypoints[0]
        ok,result=dispatch_army(state,key,target,owner=record.owner,turn=turn,unit_days=unit_days)
        if ok:
            order=next(o for o in state.orders if o['army_id']==key)
            order.update(waypoints=waypoints[1:],destination=waypoints[-1],route_cancelled=False)
        elif notify is None or notify(record):messages.append(f'{record.name}: route stopped at {record.province}: {result}')
    return messages

def cancel_route(state,key,owner):
    record=state.registry.records.get(key)
    if not record or record.owner!=owner:return False
    order=next((o for o in state.orders if o.get('army_id')==key),None)
    if order is None:return False
    order['waypoints']=[];order['route_cancelled']=True;order['destination']=order['target']
    return True

def can_stop_movement(state,key,owner,turn):
    record=state.registry.records.get(key)
    order=next((o for o in state.orders if o.get('army_id')==key),None)
    if not record or record.owner!=owner or record.status!='moving' or order is None:return False
    if order.get('status') in ('engaged','sieging','blocked'):return False
    if state.campaign and any(b.get('status')=='active' and key in b.get('participants',()) for b in state.campaign.battles.values()):return False
    duration=int(order['arrival_turn'])-int(order['departure_turn'])
    elapsed=max(0,float(turn)-int(order['departure_turn']))
    return duration>0 and elapsed*2<duration and order['source'] in state.territories

def stop_movement(state,key,owner,turn):
    """Cancel the current leg at its physical source before halfway.

    Keep army/regiment identities, personnel and movement fatigue. No capture,
    merge, resource refund or route continuation is performed.
    """
    if not can_stop_movement(state,key,owner,turn):return False
    order=next(o for o in state.orders if o.get('army_id')==key)
    source=order['source'];host=state.hosts.get(source,owner)
    state.registry.land(key,source,host,merge=False,visiting=host!=owner)
    state.orders[:]=[o for o in state.orders if o.get('army_id')!=key]
    state.registry.project(state.territories,state.armies,state.composition,state.hosts)
    return True

def validate_route_orders(orders,territories,neighbors):
    for order in orders:
        waypoints=order.get('waypoints',[])
        if not isinstance(waypoints,list) or any(p not in territories for p in waypoints):raise ValueError('Invalid route waypoints')
        path=[order.get('target')]+waypoints
        if any(b not in neighbors.get(a,()) for a,b in zip(path,path[1:])):raise ValueError('Nonadjacent route waypoint')
        if len(set(path))!=len(path):raise ValueError('Route contains a loop')
