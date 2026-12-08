"""Shared daily personnel attrition, supply networks and paid replenishment."""
from collections import deque
import copy,math
from core.regiments import army_men,regiment_counts

def attrition_rate(total,capacity,unsupplied,hostile,days,moving,cost,winter,starving,returning,sieging):
    rate=max(0,(total-capacity)/capacity)*.005
    unsafe=unsupplied or hostile or total>capacity
    if unsafe and days>2:rate+=.003 if unsupplied else 0;rate+=.001 if hostile else 0
    if unsafe or moving:
        rate+=max(0,cost-1)*.001
        if winter:rate+=.0015
    if starving:rate+=.004
    if returning:rate+=.003
    if sieging and days>3:rate+=.001
    return min(.04,rate)

class CampaignAttrition:
    def __init__(self):self.last_turn=0;self.exposure={};self.carries={};self.history=[];self.food_carries={}
    def supplied(self,state,owner,capital):
        if capital not in state.territories or state.hosts.get(capital)!=owner:return set()
        reached={capital};queue=deque([capital])
        while queue:
            for n in state.neighbors.get(queue.popleft(),()):
                host=state.hosts.get(n)
                if n in reached or state.territories[n][2] in ('Sea Zone', 'Ocean'):continue
                if host==owner or (state.military_access and state.military_access(owner,host) and not state.at_war(owner,host)):
                    reached.add(n);queue.append(n)
        return reached
    def apply(self,state,turn,date,capitals,stocks,supply_limit,terrain,food_source=None):
        if self.last_turn==turn:return {}
        self.last_turn=turn;groups={};orders={o['army_id']:o for o in state.orders};losses={}
        for key,r in state.registry.records.items():
            if r.status not in ('stationed','visiting','moving') or not army_men(r):continue
            order=orders.get(key)
            province=(order['target'] if order.get('status') in ('engaged','sieging') else order['source']) if order else r.province
            if province in state.territories:groups.setdefault(province,[]).append((key,r.owner,r.regiments,order))
        if state.campaign:
            for province,g in state.campaign.garrisons.items():
                groups.setdefault(province,[]).append((f'garrison:{province}',g['owner'],g['regiments'],None))
        from core.military_logistics import daily_food,consume_food
        food_groups={};starvation={}
        for province,group in groups.items():
            for key,owner,regiments,order in group:
                bucket,stock=food_source(province,owner) if food_source else (str(owner),stocks.setdefault(str(owner),{}))
                entry=food_groups.setdefault(str(bucket),dict(stock=stock,demand=0.,keys=[]))
                entry['demand']+=daily_food(regiments);entry['keys'].append(key)
        for bucket,entry in food_groups.items():
            carry,starving=consume_food(entry['stock'],entry['demand'],self.food_carries.get(bucket,0.))
            self.food_carries[bucket]=carry
            starvation.update((key,starving) for key in entry['keys'])
        networks={owner:self.supplied(state,owner,capitals.get(owner)) for owner in {r[1] for group in groups.values() for r in group}}
        active_keys=set();active_regiments=set()
        for province,group in groups.items():
            total=sum(r['men'] for _,_,rs,_ in group for r in rs)
            capacity=max(200,int(supply_limit(province))*200)
            for key,owner,regiments,order in group:
                active_keys.add(key)
                ruler=state.owners.get(province)
                hostile=bool(state.at_war and ruler is not None and state.at_war(owner,ruler))
                unsafe=province not in networks[owner] or hostile or total>capacity
                previous=self.exposure.get(key,{})
                days=previous.get('days',0)+1 if previous.get('province')==province and unsafe else int(unsafe)
                self.exposure[key]=dict(province=province,days=days)
                moving=bool(order and order.get('status') not in ('engaged','sieging','blocked'))
                rate=attrition_rate(total,capacity,province not in networks[owner],hostile,days,moving,
                    float(terrain(province).get('movement_cost',1)),date.month in (12,1,2) and state.territories[province][2] in ('Europe','Asia','North America'),
                    starvation.get(key,False),bool(order and order.get('status')=='returning'),bool(order and order.get('status')=='sieging'))
                if state.owners.get(province)==owner:rate=0.  # Temporary homeland immunity, including shortages.
                for r in regiments:
                    active_regiments.add(r['regiment_id'])
                    if r['men']<=0:continue
                    raw=r['men']*rate+self.carries.get(r['regiment_id'],0)
                    loss=min(r['men'],int(raw));self.carries[r['regiment_id']]=raw-loss
                    r['men']-=loss
                    if rate:r['morale']=max(0.,r['morale']-rate*.5)
                    if loss:
                        losses[owner]=losses.get(owner,0)+loss
                        self.history.append(dict(turn=turn,province=province,army_id=key,regiment_id=r['regiment_id'],men_lost=loss,rate=rate))
        for record in state.registry.records.values():
            record.composition=regiment_counts(record.regiments)
            if record.status in ('stationed','visiting','moving') and not army_men(record):state.registry._retire(record)
        remaining=[]
        for order in state.orders:
            record=state.registry.records[order['army_id']]
            if not army_men(record):continue
            order.update(composition=record.composition.copy(),amount=sum(record.composition.values()));remaining.append(order)
        state.orders[:]=remaining
        if state.campaign:
            for siege in state.campaign.sieges.values():
                siege['men']=sum(army_men(state.registry.records[k]) for k in siege.get('army_ids',[]))
                if siege.get('fortified',True) and siege['men']<1000:siege['status']='insufficient_manpower'
        state.registry.project(state.territories,state.armies,state.composition,state.hosts)
        self.exposure={k:v for k,v in self.exposure.items() if k in active_keys}
        self.carries={k:v for k,v in self.carries.items() if k in active_regiments};self.history=self.history[-500:]
        return losses
    def forecast(self,state,key,province,date,capital,stocks,supply_limit,terrain,food_source=None):
        record=state.registry.records[key]
        network=self.supplied(state,record.owner,capital)
        total=army_men(record)+sum(army_men(state.registry.records[k]) for k in state.registry.stationed.get(province,()) if k!=key)
        if state.campaign:total+=state.campaign._garrison_men(province)
        capacity=max(200,int(supply_limit(province))*200)
        hostile=bool(state.at_war and state.at_war(record.owner,state.owners.get(province)))
        stock=food_source(province,record.owner)[1] if food_source else stocks.get(str(record.owner),{})
        rate=attrition_rate(total,capacity,province not in network,hostile,1,True,float(terrain(province).get('movement_cost',1)),
             date.month in (12,1,2) and state.territories[province][2] in ('Europe','Asia','North America'),stock.get('food',0)<=0,False,False)
        if state.owners.get(province)==record.owner:rate=0.
        return dict(rate=rate,supplied=province in network,capacity=capacity,men=total,grace_days=2)
    def to_payload(self):return copy.deepcopy(dict(schema_version=1,last_turn=self.last_turn,exposure=self.exposure,carries=self.carries,history=self.history,food_carries=self.food_carries))
    @classmethod
    def from_payload(cls,data,territories,registry):
        result=cls()
        if data is None:return result
        if not isinstance(data,dict) or data.get('schema_version')!=1 or type(data.get('last_turn')) is not int or data['last_turn']<0:raise ValueError('Invalid attrition clock')
        if not isinstance(data.get('exposure'),dict) or not isinstance(data.get('carries'),dict) or not isinstance(data.get('history'),list):raise ValueError('Invalid attrition state')
        for key,value in data['exposure'].items():
            if not (key in registry.records or key.startswith('garrison:')) or not isinstance(value,dict) or value.get('province') not in territories or type(value.get('days')) is not int or value['days']<0:raise ValueError('Invalid supply exposure')
        for value in data['carries'].values():
            if type(value) not in (int,float) or not math.isfinite(value) or not 0<=value<1:raise ValueError('Invalid attrition fraction')
        for entry in data['history']:
            if not isinstance(entry,dict) or type(entry.get('turn')) is not int or entry.get('province') not in territories or type(entry.get('men_lost')) is not int or not 0<=entry['men_lost']<=200:raise ValueError('Invalid attrition history')
        food=data.get('food_carries',{})
        if not isinstance(food,dict) or any(not isinstance(k,str) or type(v) not in (int,float) or not math.isfinite(v) or not 0<=v<1.00000001 for k,v in food.items()):raise ValueError('Invalid food carries')
        result.food_carries=copy.deepcopy(food)
        result.last_turn=data['last_turn'];result.exposure=copy.deepcopy(data['exposure']);result.carries=copy.deepcopy(data['carries']);result.history=copy.deepcopy(data['history']);return result

def replenish(state,key,owner,reserves,treasury,stocks,require_food=True):
    record=state.registry.records.get(key)
    if not record or record.owner!=owner or record.status!='stationed' or state.owners.get(record.province)!=owner or state.hosts.get(record.province)!=owner:return False,'Replenish in your controlled homeland.'
    if state.campaign and any(b['status']=='active' and key in b['participants'] for b in state.campaign.battles.values()):return False,'Cannot replenish during battle.'
    missing=sum(200-r['men'] for r in record.regiments if r['men']>0)
    if not missing:return False,'Regiments are already full.'
    k=str(owner);gold=math.ceil(missing/100);food=math.ceil(missing/200) if require_food else 0
    if reserves.get(k,0)<missing or treasury.get(k,0)<gold or stocks.get(k,{}).get('food',0)<food:return False,f'Requires {missing} manpower, {gold} gold, {food} food.'
    reserves[k]-=missing;treasury[k]-=gold
    if food:stocks[k]['food']-=food
    for r in record.regiments:
        if r['men']>0:r['men']=200
    state.registry.project(state.territories,state.armies,state.composition,state.hosts)
    return True,f'Replenished {missing} men for {gold} gold and {food} food.'
