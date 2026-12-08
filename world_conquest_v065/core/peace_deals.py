"""Two-sided peace previews and atomic, finite settlement plans."""
import copy
from core.goods_market import PRICES
from core.peace_nations import resolve as resolve_nations

def empty_offer(a,b):
    return dict(parties=[a,b],truce_days=730,concessions={str(p):dict(gold=0,goods={},provinces=[],reparations=0,months=0,liberate=[],return_cores=[]) for p in (a,b)})

def preview(offer,owners,controllers,treasury,stocks,economy,capitals,at_war,score,exhaustion,unconditional=False,force_accept=False,cores=None,core_peace=None):
    if not isinstance(offer,dict) or not isinstance(offer.get('parties'),list) or len(offer['parties'])!=2:raise ValueError('Choose two negotiating countries.')
    a,b=offer['parties']
    if type(a) is not int or type(b) is not int or a==b or not at_war(a,b):raise ValueError('Negotiating countries must be at war.')
    if type(offer.get('truce_days')) is not int or offer['truce_days']!=730:raise ValueError('Every peace treaty requires a 730-day truce.')
    if not isinstance(offer.get('concessions'),dict) or set(offer['concessions'])!={str(a),str(b)}:raise ValueError('Invalid concession sides.')
    values={};costs={};selected=set();nation_plans={}
    for payer,recipient in ((a,b),(b,a)):
        terms=offer['concessions'][str(payer)]
        if not isinstance(terms,dict):raise ValueError('Invalid concessions.')
        for field in ('gold','reparations','months'):
            if type(terms.get(field)) is not int or terms[field]<0:raise ValueError('Amounts must be nonnegative whole numbers.')
        if terms['months']>60 or bool(terms['reparations'])!=bool(terms['months']):raise ValueError('Reparations need1..60 monthly payments.')
        if terms['gold']+terms['reparations']>max(0,treasury.get(str(payer),0)):raise ValueError('Payer cannot afford gold plus the first reparations payment.')
        goods=terms.get('goods');provinces=terms.get('provinces')
        if not isinstance(goods,dict) or any(g not in PRICES or type(n) is not int or n<0 or n>10000 or stocks.get(str(payer),{}).get(g,0)<n for g,n in goods.items()):raise ValueError('Invalid or unavailable goods.')
        if not isinstance(provinces,list) or len(provinces)!=len(set(provinces)):raise ValueError('Duplicate province concession.')
        if str(payer) not in treasury or str(payer) not in stocks:raise ValueError('Missing national accounts.')
        value=terms['gold']/10+terms['reparations']*terms['months']/10+sum(PRICES[g]*n/10 for g,n in goods.items())
        costs[payer]=dict(gold=terms['gold']/10,reparations=terms['reparations']*terms['months']/10,goods={g:PRICES[g]*n/10 for g,n in goods.items()},provinces={})
        for province in provinces:
            if province in selected or owners.get(province)!=payer or (controllers.get(province)!=recipient and not (unconditional and payer==b and controllers.get(province)==payer)):raise ValueError('Only provinces owned by the payer and occupied by the recipient may transfer.')
            cost=10+2*sum(economy.get(province,{}).get('development',{}).values())+1.5*max(0,economy.get(province,{}).get('base_income',0))+3*len(economy.get(province,{}).get('buildings',[]))+20*int(capitals.get(payer)==province)
            selected.add(province);value+=cost;costs[payer]['provinces'][province]=cost
        nations=resolve_nations(terms,payer,owners,cores or {},selected,**(core_peace or {}));nation_plans[payer]=nations;costs[payer]['nations']=nations['cost'];value+=nations['cost']
        values[payer]=round(value,2)
    demand=values[b]-values[a]
    budget=score+10+exhaustion.get(str(b),0)*.4-exhaustion.get(str(a),0)*.15
    return dict(values=values,costs=costs,nation_plans=nation_plans,net_demand=round(demand,2),acceptance_budget=round(budget,2),accepted=unconditional or force_accept or demand<=budget,
        explanation=('Testing override: AI accepts valid player terms. ' if force_accept else '')+('Unconditional surrender: all valid demands are accepted. ' if unconditional else '')+f'Net demand {demand:.1f}; AI budget {budget:.1f} (war score {score:+.1f}, exhaustion and peace tolerance).',
        returns=[p for p,o in owners.items() if o in (a,b) and controllers.get(p) in (a,b) and controllers.get(p)!=o and p not in selected])

def plan_settlement(offer,owners,controllers,treasury,stocks,economy,capitals,at_war,score,exhaustion,unconditional=False,force_accept=False,cores=None,core_peace=None):
    result=preview(offer,owners,controllers,treasury,stocks,economy,capitals,at_war,score,exhaustion,unconditional=unconditional,force_accept=force_accept,cores=cores,core_peace=core_peace)
    if not result['accepted']:raise ValueError(result['explanation'])
    a,b=offer['parties'];new_owners=dict(owners);new_control=dict(controllers);money=copy.deepcopy(treasury);goods=copy.deepcopy(stocks);obligations=[]
    for payer,recipient in ((a,b),(b,a)):
        terms=offer['concessions'][str(payer)]
        money[str(payer)]-=terms['gold'];money[str(recipient)]+=terms['gold']
        for good,n in terms['goods'].items():goods[str(payer)][good]=goods[str(payer)].get(good,0)-n;goods[str(recipient)][good]=goods[str(recipient)].get(good,0)+n
        for province in terms['provinces']:new_owners[province]=recipient
        for province,target in result['nation_plans'][payer]['assignments'].items():
            new_owners[province]=target
            if controllers.get(province) in (a,b):new_control[province]=target
        if terms['reparations']:obligations.append(dict(payer=payer,recipient=recipient,amount=terms['reparations'],remaining=terms['months'],paid=0,arrears=0))
    for province,original in owners.items():
        if original in (a,b) and controllers.get(province) in (a,b):new_control[province]=new_owners[province]
    return dict(owners=new_owners,controllers=new_control,treasury=money,stocks=goods,obligations=obligations,preview=result)

def pay_reparations(obligations,treasury,month):
    payments=[]
    for item in obligations:
        if item['remaining']<=0 or month<item['next_month']:continue
        # One scheduled installment per due month; the saved due month prevents duplicates.
        while item['remaining']>0 and month>=item['next_month']:
            # Installment receipts are integer save fields, like treaty amounts.
            paid=min(int(max(0,treasury.get(str(item['payer']),0))),item['amount'])
            treasury[str(item['payer'])]=round(treasury[str(item['payer'])]-paid,2);treasury[str(item['recipient'])]=round(treasury.get(str(item['recipient']),0)+paid,2)
            item['paid']+=paid;item['arrears']+=item['amount']-paid;item['remaining']-=1;item['next_month']+=1
            payments.append((item['payer'],item['recipient'],paid))
    return payments


def validate_obligations(payload,country_count):
    if payload is None:return []
    if not isinstance(payload,list):raise ValueError('Invalid peace obligations')
    for item in payload:
        if not isinstance(item,dict):raise ValueError('Invalid peace installment')
        for key in ('payer','recipient','amount','remaining','paid','arrears','next_month'):
            if type(item.get(key)) is not int or item[key]<0:raise ValueError('Invalid peace installment')
        if item['payer']==item['recipient'] or max(item['payer'],item['recipient'])>=country_count or item['remaining']>60:raise ValueError('Invalid peace parties or duration')
    return copy.deepcopy(payload)


def prepare_military(state,new_owners,new_controllers,parties,ended_pairs=None):
    """Prepare peace on clones; preserve every regiment and unrelated conflict."""
    from dataclasses import replace
    registry=copy.deepcopy(state.registry);engine=copy.deepcopy(state.campaign);orders=copy.deepcopy(state.orders)
    old_war=state.at_war
    ended={frozenset(pair) for pair in (ended_pairs if ended_pairs is not None else [parties])}
    parties=set(parties)|{p for pair in ended for p in pair}
    def war(a,b):return False if frozenset((a,b)) in ended else bool(old_war and old_war(a,b))
    staged=replace(state,owners=new_owners,controllers=new_controllers,registry=registry,campaign=engine,orders=orders,armies={},composition={},at_war=war)
    for record in registry.records.values():
        if record.status in ('stationed','visiting'):record.status='stationed' if new_controllers.get(record.province)==record.owner else 'visiting'
    if engine:
        for p,siege in list(engine.sieges.items()):
            if frozenset((siege['owner'],state.hosts.get(p))) in ended or (state.owners.get(p)!=new_owners.get(p) and not war(siege['owner'],new_controllers.get(p))):engine.sieges.pop(p)
        for p,garrison in list(engine.garrisons.items()):
            if state.hosts.get(p)!=new_controllers.get(p) and garrison['owner'] in parties and garrison['regiments'] and p not in engine.sieges:
                engine.release_garrison(staged,p,garrison['owner'])
    kept=[]
    for order in orders:
        record=registry.records[order['army_id']]
        if record.owner in parties:
            order.update(waypoints=[],route_cancelled=True,destination=order['target'])
            if order.get('status') in ('engaged','sieging'):
                target=order['target'];others=engine._participants(staged,target,orders) if engine else []
                if not any(war(record.owner,registry.records[k].owner) for k in others) and not war(record.owner,new_controllers.get(target)):
                    registry.land(record.army_id,target,new_controllers.get(target),merge=False,visiting=record.owner!=new_controllers.get(target));continue
        kept.append(order)
    staged.orders[:]=kept
    for record in registry.records.values():
        if record.status in ('stationed','visiting'):record.status='stationed' if new_controllers.get(record.province)==record.owner else 'visiting'
    if engine:
        for province,battle in engine.battles.items():
            if battle['status']=='active' and not engine._opposed(staged,engine._participants(staged,province,staged.orders)):battle['status']='resolved'
    _return_inaccessible_armies(staged,parties)
    registry.project(staged.territories,staged.armies,staged.composition,staged.hosts)
    return staged


def _return_inaccessible_armies(state,parties):
    """Peace repatriation is immediate, preserves identities and never merges stacks.

    Prefer the nearest home by land graph distance, with geometric distance as a
    tie-breaker/fallback for disconnected islands. No owned-and-controlled home
    means the army remains a visitor; never destroy it or occupy neutral land.
    """
    from collections import deque
    from math import hypot
    from core.army_presence import physical_armies
    from core.map_data import is_sea_zone
    from core.movement import entry_permission,friendly
    orders={o['army_id']:o for o in state.orders}
    cancelled=set();home_cache={};distance_cache={}
    def land(p):return p in state.territories and p not in state.impassable and not is_sea_zone(state.territories,p)
    def nearest_home(source,owner):
        if owner not in home_cache:home_cache[owner]=[p for p in state.territories if friendly(state,p,owner)]
        homes=home_cache[owner]
        if not homes:return None
        if source not in distance_cache:
            distances={source:0};queue=deque([source])
            while queue:
                p=queue.popleft()
                for q in sorted(state.neighbors.get(p,())):
                    if q not in distances and land(q):distances[q]=distances[p]+1;queue.append(q)
            distance_cache[source]=distances
        distances=distance_cache[source];x,y=state.territories[source][:2]
        return min(homes,key=lambda p:(distances.get(p,float('inf')),hypot(state.territories[p][0]-x,state.territories[p][1]-y),p))
    for province,keys in physical_armies(state.registry,state.orders).items():
        for key in keys:
            army=state.registry.records[key];order=orders.get(key)
            battle=state.campaign.battles.get(province,{}) if state.campaign else {}
            if battle.get('status')=='active' and state.campaign._opposed(state,state.campaign._participants(state,province,state.orders)):continue
            if not entry_permission(state,province,army.owner):
                target=nearest_home(province,army.owner)
                if target is not None:
                    state.registry.land(key,target,army.owner,merge=False);cancelled.add(key)
            elif order and army.owner in parties and not entry_permission(state,order['target'],army.owner):
                # A departure is still physically at origin. Cancel its now-illegal leg.
                state.registry.land(key,province,state.hosts.get(province),merge=False,visiting=state.hosts.get(province)!=army.owner);cancelled.add(key)
    state.orders[:]=[o for o in state.orders if o['army_id'] not in cancelled]
