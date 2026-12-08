"""Translate live campaign inputs to a monthly value economy, without goods stocks."""
from collections import defaultdict
from copy import deepcopy
import json
import math
from pathlib import Path
from .model import Economy, FORMAT, money

CONFIG = json.loads((Path(__file__).resolve().parents[2]/'data/content/trade_type_1.json').read_text())


class Runtime:
    def __init__(self, env):
        self.e=env;self.preferences={};self.month=None;self.frozen={};self.paid=set()
        self.cache=None;self.cache_key=None;self.food_day=None;self.food={};self.last_build={}

    def invalidate(self):self.cache=None;self.cache_key=None

    def habitable(self,p):
        return (self.e['TERRITORIES'][p][2] not in ('Ocean','Sea Zone') and
                p not in self.e.get('_IMPASSABLE_PROVINCES',()) and p not in self.e.get('_UNINHABITED_PROVINCES',()))

    def seed(self):
        for p,rec in self.e['territory_economy'].items():
            if 'trade_type_1' in rec:continue
            inhabited=self.habitable(p)
            dev=rec.get('development',{})
            urban=CONFIG['initial_urban']+int(dev.get('Commerce',0))*1000 if inhabited else 0
            rural=CONFIG['initial_rural']+int(dev.get('Agriculture',0))*1000 if inhabited else 0
            levels={'Farm':rural//1000,'Smithy':urban//200} if inhabited else {}
            rec['trade_type_1']=dict(urban=urban,rural=rural,levels=levels)
            for b in levels:
                if b not in rec['buildings']:rec['buildings'].append(b)

    def province(self,p):
        rec=self.e['territory_economy'][p]['trade_type_1']
        return dict(name=p,owner=str(self.e['territory_owner'].get(p,0)),region='local',
                    urban=rec['urban'],rural=rec['rural'],buildings=dict(rec['levels']))

    def local(self,p):
        # Pure arithmetic only: no whole-map snapshot for per-province queries.
        v=self.province(p);helper=object.__new__(Economy);helper.data=dict(rules=CONFIG['rules'],buildings=CONFIG['buildings'])
        return helper.province_result(v)

    def workforce_message(self,p,b):
        if not self.habitable(p):return 'Construction requires inhabitable land.'
        rec=self.e['territory_economy'][p]['trade_type_1'];rule=CONFIG['buildings'][b]
        labor=self.local(p)['labor'][rule['workforce']]
        projects=self.e.get('BUILDING_PROJECTS')
        for other in (projects.jobs.get(p,{}) if projects else {}):
            spec=CONFIG['buildings'][other]
            if spec['workforce']==rule['workforce']:labor+=spec['workers']
        if labor+rule['workers']>rec[rule['workforce']]:return 'Insufficient free '+rule['workforce']+' workforce (including construction reservations).'
        return None

    def view(self):
        e=self.e;market=e['ensure_market_state']()
        key=(e['turn_number'],id(e['territory_economy']),getattr(e['territory_owner'],'revision',None),
             getattr(e['territory_controller'],'revision',None),id(market.assignment))
        if self.cache is not None and key==self.cache_key:return self.cache
        self.seed();regions={};centres={};province_regions={}
        for p in e['TERRITORIES']:
            if not self.habitable(p):continue
            account=market.markets.get(market.assignment.get(p),{})
            hub=str(account.get('hub') or ('local:'+str(e['territory_owner'].get(p,0))))
            centre=account.get('centre') or p
            regions.setdefault(hub,dict(name=account.get('name',e.get('location_display_name',str)(centre)),centre=centre,player_controlled=False))
            centres.setdefault(hub,centre);province_regions[p]=hub
        data=dict(format=FORMAT,month=0,rules=deepcopy(CONFIG['rules']),buildings=deepcopy(CONFIG['buildings']),
                  nations={str(i):dict(name=n,treasury=0) for i,n in enumerate(e['PLAYER_NAMES'])},regions=regions,provinces={},routes={})
        owner_totals=defaultdict(lambda:dict(gross=0.,upkeep=0.))
        neutral=e['PLAYER_NAMES'].index('Neutral')
        for p,hub in province_regions.items():
            v=self.province(p);v['region']=hub
            if e['territory_owner'].get(p)==neutral:continue
            # Occupation suppresses output; household obligations remain payable.
            v['active']=e['territory_controller'].get(p)==e['territory_owner'].get(p)
            data['provinces'][p]=v;r=self.local(p)
            owner_totals[v['owner']]['gross']+=r['gross'] if v['active'] else 0
            owner_totals[v['owner']]['upkeep']+=r['upkeep']
        if not data['provinces']:
            self.cache=dict(model=None,forecast=dict(regions={},routes={},income={}),owners={},centres={});self.cache_key=key;return self.cache
        names=list(regions)
        overrides=CONFIG.get('route_overrides',{}).get(e.get('MAP_FILE',Path('unknown')).parent.name,{})
        for source in names:
            p=centres[source];x,y,*_=e['TERRITORIES'][p]
            distances={target:math.hypot(x-e['TERRITORIES'][centres[target]][0],y-e['TERRITORIES'][centres[target]][1]) for target in names if target!=source}
            pref=self.preferences.get(source,{})
            controller=e['territory_owner'].get(p)
            if pref.get('owner')!=controller:pref={}
            regions[source]['player_controlled']=bool(pref.get('manual'))
            destinations=set(sorted(distances,key=distances.get)[:3])|set(pref.get('shares',{}))|{rid.split('>',1)[1] for rid in overrides if rid.startswith(source+'>')}
            for target in sorted(destinations):
                if target not in distances:continue
                d=distances[target];other=e['territory_owner'].get(centres[target]);war=e['at_war'](controller,other)
                disrupted=any(e['territory_controller'].get(q)!=e['territory_owner'].get(q) for q in (p,centres[target]))
                # Direct centre-to-centre routes can skip intermediate markets.
                data['routes'][source+'>'+target]=dict(source=source,target=target,share=pref.get('shares',{}).get(target,0),
                    direction_bonus=CONFIG['default_direction_bonus'],transport_cost=min(.15,d/20000),risk=min(.2,d/15000),blocked=war or disrupted)
                for field in ('direction_bonus','transport_cost','risk'):
                    if field in overrides.get(source+'>'+target,{}):data['routes'][source+'>'+target][field]=overrides[source+'>'+target][field]
        model=Economy(data);forecast=model.forecast()
        # The model's occupied-building suppression also suppresses its operating
        # costs; carry the full owner household/building ledger explicitly here.
        for owner,r in owner_totals.items():
            base=r['gross']-r['upkeep']
            trade=forecast['income'][owner]-base
            r.update(trade=trade,income=r['gross']+max(0,trade),cost=r['upkeep']+max(0,-trade),net=base+trade)
            for field in r:r[field]=money(r[field])
        self.cache=dict(model=model,forecast=forecast,owners=dict(owner_totals),centres=centres)
        self.cache_key=key;return self.cache

    def summary(self,owner,frozen=False):
        rows=self.frozen if frozen else self.view()['owners']
        return rows.get(str(owner),dict(gross=0.,upkeep=0.,trade=0.,income=0.,cost=0.,net=0.))

    def settle(self):
        month=self.e['market_month']()
        if self.month!=month:
            self.frozen=deepcopy(self.view()['owners']);self.month=month;self.paid=set()

    def totals(self,owner,frozen=False):
        from core.military_logistics import monthly_maintenance
        e=self.e;r=self.summary(owner,frozen);budget=e['player_budgets'].get(str(owner),e['BUDGET_DEFAULTS'])
        gross=r['income']*(.55+budget.get('taxation',50)/100)
        gross=gross*float(e['player_government'](owner).get('income_modifier',1))+e['player_technology_effect'](owner,'income_bonus')
        stability=e['player_stability'].get(str(owner),75)
        gross*=.90 if stability<25 else 1.05 if stability>=80 else 1
        regiments=[r for a in e['ARMY_REGISTRY'].records.values() if a.owner==owner and a.status in ('stationed','visiting','moving') for r in a.regiments]
        combat=e.get('COMBAT_ENGINE')
        if combat:regiments+=list(combat.garrison_regiments(owner))
        cost=r['cost']+monthly_maintenance(regiments)*(.25+budget.get('army_maintenance',75)/100)
        cost+=(budget.get('diplomatic',25)+budget.get('cultural',25))*max(1,len(e['owned_by'](owner)))/250
        gross,cost=money(gross),money(cost)
        return gross,cost,money(gross-cost)

    def collect(self,owner):
        self.settle();key=str(owner)
        if key in self.paid:return
        gross,cost,net=self.totals(owner,True);e=self.e
        e['player_treasury'][key]=money(e['player_treasury'].get(key,100)+net)
        self.paid.add(key)
        if e.get('NATION_SYSTEMS'):e['_collect_national_obligations'](owner,gross)
        e['last_economy_report'][key]=dict(income=gross,upkeep=cost,net=net,trade=self.summary(owner,True)['trade'])
        if owner==e['PLAYER']:
            e['finance_history'].setdefault(key,[]).append(dict(turn=e['turn_number'],income=gross,deficit=max(0,cost-gross),total=e['player_treasury'][key]))
            e['finance_history'][key]=e['finance_history'][key][-100:]
            e['log'](f'trade_type_1 monthly: income {gross:.2f}, upkeep {cost:.2f}, net {net:+.2f} ducats.')

    def army_capacity(self,owner):
        e=self.e
        return CONFIG['base_army_capacity']+sum(int(CONFIG['buildings'][b]['army_capacity'])*n for p in e['owned_by'](owner)
            if e['territory_controller'].get(p)==owner for b,n in e['territory_economy'][p]['trade_type_1']['levels'].items())

    def can_recruit(self,owner,additional=200,queued=False):
        extra=sum(o.get('remaining',0)*200 for o in self.e['recruitment_queues'].get(str(owner),[])) if queued else 0
        return self.e['military_men'](owner)+extra+additional<=self.army_capacity(owner)

    def supply(self,p):
        if not self.habitable(p):return 0
        levels=self.e['territory_economy'][p]['trade_type_1']['levels']
        return max(0,levels.get('Farm',0))

    def food_source(self,p,owner):
        day=self.e['turn_number']
        if self.food_day!=day:self.food_day=day;self.food={}
        # Daily provisioning allowance, not a stored/traded good.
        key=str(owner)
        if key not in self.food:
            self.food[key]={'food':sum(self.supply(q) for q in self.e['owned_by'](owner) if self.e['territory_controller'].get(q)==owner)}
        return 'value-provision:'+key,self.food[key]

    def estate_availability(self,owner,kind):
        r=self.summary(owner,True)
        missing=[] if r['gross']>=r['upkeep'] else ['Household provisioning']
        return dict(missing=missing,required=0,penalty=3. if missing else 0.,basis='ducat household upkeep')

    def ai_build(self,owner):
        e=self.e;month=e['market_month']()
        if self.last_build.get(str(owner))==month:return
        self.last_build[str(owner)]=month
        names=sorted(e['owned_by'](owner));jobs=e['BUILDING_PROJECTS']
        choices=['Armory','Smithy','Market','Farm','Mine'] if not self.can_recruit(owner) else ['Smithy','Market','Farm','Mine','Armory']
        for b in choices:
            for p in names:
                if jobs.pending(p,b) or self.workforce_message(p,b):continue
                if e['player_treasury'].get(str(owner),0)<CONFIG['buildings'][b]['cost']+30:continue
                if jobs.start(p,b,owner,e['turn_number'],e['territory_owner'],e['territory_controller'],e['territory_economy'],e['player_treasury'],e['BUILDING_COSTS'])[0]:return

    def payload(self):
        return deepcopy(dict(schema=1,month=self.month,frozen=self.frozen,paid=sorted(self.paid),preferences=self.preferences,
                             food_day=self.food_day,food=self.food,last_build=self.last_build))

    def restore(self,payload):
        self.month=payload['month'];self.frozen=deepcopy(payload['frozen']);self.paid=set(payload['paid']);self.preferences=deepcopy(payload['preferences'])
        self.food_day=payload['food_day'];self.food=deepcopy(payload['food']);self.last_build=deepcopy(payload['last_build']);self.invalidate()

    @staticmethod
    def validate_save(state):
        if state.get('trade_type')!='trade_type_1':raise ValueError('This release requires a trade_type_1 campaign; trade_type_0 saves stay with its preserved version.')
        payload=state.get('trade_type_1')
        required={'schema','month','frozen','paid','preferences','food_day','food','last_build'}
        if not isinstance(payload,dict) or set(payload)!=required or payload['schema']!=1:raise ValueError('Invalid trade_type_1 state')
        players=set(state['player_treasury'])
        def finite(v):return type(v) in (int,float) and math.isfinite(v)
        if any(not finite(v) for v in state['player_treasury'].values()):raise ValueError('Invalid monetary ledger')
        if not isinstance(payload['paid'],list) or not set(payload['paid'])<=players or len(set(payload['paid']))!=len(payload['paid']):raise ValueError('Invalid monthly receipts')
        for clock in ('month','food_day'):
            if payload[clock] is not None and (type(payload[clock]) is not int or payload[clock]<0):raise ValueError('Invalid value-economy clock')
        for key in ('frozen','preferences','food','last_build'):
            if not isinstance(payload[key],dict):raise ValueError('Invalid value-economy ledger')
        if payload['month'] is None and (payload['paid'] or payload['frozen']):raise ValueError('Receipts need a settlement month')
        if payload['food_day'] is not None and payload['food_day']>state['turn_number']:raise ValueError('Provision clock is ahead of the campaign')
        for owner,stock in payload['food'].items():
            if owner not in players or not isinstance(stock,dict) or set(stock)!={'food'} or type(stock['food']) is not int or stock['food']<0:raise ValueError('Invalid daily provision allowance')
        for owner,month in payload['last_build'].items():
            if owner not in players or type(month) is not int or month<0:raise ValueError('Invalid AI construction receipt')
        for key,pref in payload['preferences'].items():
            if not isinstance(key,str) or not isinstance(pref,dict) or set(pref)!={'owner','manual','shares'} or type(pref['owner']) is not int or str(pref['owner']) not in players or type(pref['manual']) is not bool or not isinstance(pref['shares'],dict):raise ValueError('Invalid value trade preferences')
            if any(not isinstance(k,str) or not finite(v) or not 0<=v<=100 for k,v in pref['shares'].items()) or sum(pref['shares'].values())>100.0000001:raise ValueError('Invalid export allocation')
        for owner,row in payload['frozen'].items():
            if owner not in players or set(row)!={'gross','upkeep','trade','income','cost','net'} or any(not finite(v) for v in row.values()):raise ValueError('Invalid frozen settlement')
        for rec in state['territory_economy'].values():
            v=rec.get('trade_type_1')
            if not isinstance(v,dict) or set(v)!={'urban','rural','levels'}:raise ValueError('Missing province population/levels')
            if any(type(v[k]) is not int or v[k]<0 for k in ('urban','rural')) or not isinstance(v['levels'],dict):raise ValueError('Invalid population')
            used=defaultdict(int)
            for b,n in v['levels'].items():
                if b not in CONFIG['buildings'] or type(n) is not int or n<0 or (b=='Fort' and n>1):raise ValueError('Invalid economic building level')
                spec=CONFIG['buildings'][b];used[spec['workforce']]+=n*spec['workers']
            if any(used[k]>v[k] for k in ('urban','rural')):raise ValueError('Overstaffed saved buildings')
        for p,jobs in state.get('building_projects',{}).items():
            if p not in state['territory_economy']:raise ValueError('Unknown construction workforce')
            v=state['territory_economy'][p]['trade_type_1'];used=defaultdict(int)
            for b,n in v['levels'].items():used[CONFIG['buildings'][b]['workforce']]+=CONFIG['buildings'][b]['workers']*n
            for b in jobs:
                if b not in CONFIG['buildings']:raise ValueError('Unknown reserved workforce')
                spec=CONFIG['buildings'][b];used[spec['workforce']]+=spec['workers']
            if any(used[k]>v[k] for k in ('urban','rural')):raise ValueError('Overbooked construction workforce')
        return payload
