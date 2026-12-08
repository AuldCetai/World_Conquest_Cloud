"""Shared, daily personnel combat, sieges and Dusk-only retreats.

All participants use the same rules. No Tk, clock, network or independent RNG.
"""
import copy,math
from core.battle_reports import split_losses
from core.army_presence import physical_armies
from core.regiments import REGIMENT_SIZE,UNIT_PHASES,FORMATIONS,army_men,army_morale,regiment_counts,movement_fatigue

ROUNDS=('Morning','Noon','Dusk')
PHASES=ROUNDS
SIEGE_MINIMUM=1000


class CampaignCombat:
    def __init__(self):
        self.battles={};self.sieges={};self.garrisons={};self.next_id=1;self.last_turn=0;self.events=[];self.event_locations={};self.losses={};self.regiments_lost={}
        self.statistics={};self.war_scores={};self.totals={}
    def _event(self,text,province):
        self.events.append(text);self.event_locations[text]=province
    def _stat(self,owner,key,amount=1):
        values=self.statistics.setdefault(owner,{})
        values[key]=values.get(key,0)+amount
        total=self.totals.setdefault(str(owner),{});total[key]=total.get(key,0)+amount
    def to_payload(self):
        return copy.deepcopy(dict(schema_version=2,battles=self.battles,sieges=self.sieges,
            garrisons=self.garrisons,totals=self.totals,next_id=self.next_id,last_turn=self.last_turn))
    @classmethod
    def from_payload(cls,payload,registry,territories):
        result=cls()
        if payload is None:return result
        if not isinstance(payload,dict) or payload.get('schema_version')!=2:raise ValueError('Invalid combat state')
        for field in ('battles','sieges','garrisons'):
            value=payload.get(field)
            if not isinstance(value,dict) or any(p not in territories for p in value):raise ValueError('Invalid combat locations')
            setattr(result,field,copy.deepcopy(value))
        for field in ('next_id','last_turn'):
            value=payload.get(field)
            if type(value) is not int or value<(1 if field=='next_id' else 0):raise ValueError('Invalid combat counter')
            setattr(result,field,value)
        for province,battle in result.battles.items():
            if not isinstance(battle,dict) or battle.get('province')!=province or battle.get('status') not in ('active','resolved'):
                raise ValueError('Invalid battle record')
            if not isinstance(battle.get('participants'),list) or any(key not in registry.records for key in battle['participants']):raise ValueError('Unknown battle army')
            if type(battle.get('last_turn')) is not int or battle.get('last_round') not in (*ROUNDS,None):raise ValueError('Invalid battle round')
            if not isinstance(battle.get('initial_men'),dict) or any(key not in registry.records or type(value) is not int or value<0 for key,value in battle['initial_men'].items()):raise ValueError('Invalid battle strength')
            if not isinstance(battle.get('history'),list) or not isinstance(battle.get('retreats'),list):raise ValueError('Invalid battle history')
            seen_phases=set()
            for entry in battle['history']:
                if not isinstance(entry,dict) or type(entry.get('turn')) is not int or entry.get('round') not in ROUNDS or entry.get('phase') not in PHASES or type(entry.get('rolls')) is not int or entry['rolls']<0 or not isinstance(entry.get('casualties'),list):raise ValueError('Invalid battle phase')
                phase_key=(entry['turn'],entry['phase'])
                if entry['round']!=entry['phase'] or phase_key in seen_phases:raise ValueError('Duplicate or inconsistent daily combat phase')
                seen_phases.add(phase_key)
                for loss in entry['casualties']:
                    if not isinstance(loss,dict) or loss.get('army_id') not in registry.records or type(loss.get('men_lost')) is not int or not 0<=loss['men_lost']<=REGIMENT_SIZE:raise ValueError('Invalid battle casualty')
            for field in ('total_losses','total_inflicted'):
                values=battle.get(field,{})
                if not isinstance(values,dict) or any(not isinstance(k,str) or not k.isdigit() or type(n) is not int or n<0 for k,n in values.items()):raise ValueError('Invalid cumulative battle casualties')
            opening=battle.get('day_opening',{})
            if not isinstance(opening,dict) or any(not isinstance(k,str) or not k.isdigit() or not isinstance(v,dict) or type(v.get('men')) is not int or v['men']<0 or type(v.get('morale')) not in (int,float) or not math.isfinite(v['morale']) or not 0<=v['morale']<=1 for k,v in opening.items()):raise ValueError('Invalid opening battle strength')
            outcomes=battle.get('outcomes',{})
            if not isinstance(outcomes,dict) or any(not isinstance(k,str) or not k.isdigit() or v not in ('won','lost','drawn') for k,v in outcomes.items()):raise ValueError('Invalid battle outcome')
            for entry in battle['history']:
                for field in ('losses_by_owner','inflicted_by_owner'):
                    values=entry.get(field,{})
                    if not isinstance(values,dict) or any(not isinstance(k,str) or not k.isdigit() or type(n) is not int or n<0 for k,n in values.items()):raise ValueError('Invalid phase casualty summary')
                rolls=entry.get('rolls_by_owner',{})
                if not isinstance(rolls,dict) or any(not isinstance(k,str) or not k.isdigit() or not isinstance(r,dict) or type(r.get('count')) is not int or r['count']<0 or type(r.get('sum')) is not int or not r['count']<=r['sum']<=r['count']*10 for k,r in rolls.items()):raise ValueError('Invalid dice summary')
            for entry in battle['retreats']:
                if not isinstance(entry,dict) or entry.get('army_id') not in registry.records or type(entry.get('turn')) is not int:raise ValueError('Invalid retreat')
        totals=payload.get('totals',{})
        if not isinstance(totals,dict) or any(not isinstance(k,str) or not k.isdigit() or not isinstance(v,dict) or any(type(n) is not int or n<0 for n in v.values()) for k,v in totals.items()):raise ValueError('Invalid battle statistics')
        result.totals=copy.deepcopy(totals)
        from core.regiments import validate_regiments
        seen={r['regiment_id'] for a in registry.records.values() for r in a.regiments}
        for province,garrison in result.garrisons.items():
            if not isinstance(garrison,dict) or type(garrison.get('owner')) is not int or garrison['owner']<0:raise ValueError('Invalid garrison owner')
            validate_regiments(garrison.get('regiments'),seen)
        if seen:registry.next_regiment_id=max(registry.next_regiment_id,max(int(key[4:]) for key in seen)+1)
        for siege in result.sieges.values():
            if type(siege.get('fortified',True)) is not bool or type(siege.get('elapsed_days',0)) is not int or siege.get('elapsed_days',0)<0:raise ValueError('Invalid siege duration')
            if not isinstance(siege,dict) or type(siege.get('owner')) is not int or siege['owner']<0:raise ValueError('Invalid siege owner')
            if type(siege.get('progress')) not in (int,float) or not math.isfinite(siege['progress']) or not 0<=siege['progress']<=100:raise ValueError('Invalid siege progress')
            if type(siege.get('supply')) not in (int,float) or not 0<=siege['supply']<=100:raise ValueError('Invalid siege supply')
            if type(siege.get('last_turn')) is not int or siege.get('last_round')!='Dusk' or siege.get('status') not in ('active','insufficient_manpower'):raise ValueError('Invalid siege round')
            if not isinstance(siege.get('army_ids'),list) or any(key not in registry.records for key in siege['army_ids']):raise ValueError('Unknown siege army')
            if type(siege.get('men')) is not int or siege['men']<0:raise ValueError('Invalid siege strength')
        return result
    @staticmethod
    def _war(state,a,b):return a!=b and bool(state.at_war and state.at_war(a,b))
    @staticmethod
    def _terrain(state,province):return state.terrain(province) if state.terrain else {}
    @staticmethod
    def _fort(state,province):return bool(state.fortified and state.fortified(province))
    @staticmethod
    def _die(state):return state.roll(1,10) if state.roll else 5
    def _participants(self,state,province,orders):
        return sorted(physical_armies(state.registry,orders,province=province).get(province,()))

    def _opposed(self,state,keys):
        return any(self._war(state,state.registry.records[a].owner,state.registry.records[b].owner)
            for i,a in enumerate(keys) for b in keys[i+1:])
    def _rounds(self,state,province,keys,turn):
        registry=state.registry
        battle=self.battles.get(province)
        if battle is None or battle['status']=='resolved':
            battle=dict(battle_id=f'battle-{self.next_id:06d}',province=province,participants=keys[:],
                initial_men={key:army_men(registry.records[key]) for key in keys},status='active',
                last_turn=0,last_round=None,history=[],retreats=[])
            self.next_id+=1;self.battles[province]=battle
            for owner in {registry.records[key].owner for key in keys}:self._stat(owner,'battles_started')
        battle['participants']=keys[:]
        for key in keys:battle['initial_men'].setdefault(key,army_men(registry.records[key]))
        if battle['last_turn']==turn:return
        battle.setdefault('start_turn',turn);battle.setdefault('total_losses',{});battle.setdefault('total_inflicted',{})
        owners={registry.records[k].owner for k in keys};battle['day_opening']={}
        for owner in owners:
            rs=[r for k in keys if registry.records[k].owner==owner for r in registry.records[k].regiments];men=sum(r['men'] for r in rs)
            battle['day_opening'][str(owner)]=dict(men=men,morale=sum(r['men']*r['morale'] for r in rs)/max(1,men))
        effect=self._terrain(state,province);effect=effect if isinstance(effect,dict) else {}
        for round_name in ROUNDS:
            for owner in {registry.records[key].owner for key in keys if army_men(registry.records[key])>0}:self._stat(owner,'combat_rounds')
            phase=round_name
            active=[key for key in keys if army_men(registry.records[key])>0]
            if not self._opposed(state,active):break
            damage={};targets={};rolls=0;contributions={};rolls_by_owner={};losses_by_owner={};inflicted_by_owner={}
            for key in active:
                source=registry.records[key];formation=FORMATIONS[source.formation]
                enemies=[(enemy,r) for enemy in active if self._war(state,source.owner,registry.records[enemy].owner)
                    for r in registry.records[enemy].regiments if r['men']>0]
                if not enemies:continue
                for r in source.regiments:
                    if r['men']<=0:continue
                    specialty=UNIT_PHASES[r['unit']]
                    target_key,target=enemies[rolls%len(enemies)];defender=registry.records[target_key]
                    terrain_defense=1+float(effect.get('defense_bonus',0)) if defender.owner==state.hosts.get(province) else 1.
                    fort=1.25 if self._fort(state,province) and defender.owner==state.hosts.get(province) else 1.
                    fortitude=target['fortitude']*FORMATIONS[defender.formation]['defense']*terrain_defense*fort
                    charge=(1/max(1.,float(effect.get('movement_cost',1)))) if specialty=='Charge' else 1.
                    die=self._die(state);summary=rolls_by_owner.setdefault(str(source.owner),dict(count=0,sum=0));summary['count']+=1;summary['sum']+=die
                    skills=getattr(self,'leader_for',lambda key:{})(source.army_id)
                    skill=skills.get('fire' if specialty=='Shooting' else 'shock',0)
                    raw=die*10*r['morale']*(r['men']/REGIMENT_SIZE)*formation[specialty]*charge*(1+skill*.03)
                    amount=max(1,round(raw/fortitude)) if raw>0 else 0
                    if amount:
                        self._stat(source.owner,'dice_won');self._stat(defender.owner,'dice_lost')
                    rid=target['regiment_id'];credit=contributions.setdefault(rid,{});credit[source.owner]=credit.get(source.owner,0)+amount
                    damage[rid]=damage.get(rid,0)+amount;targets[rid]=(target_key,target);rolls+=1
            casualties=[]
            for rid,amount in damage.items():
                key,r=targets[rid];before=r['men'];loss=min(before,amount)
                r['men']-=loss;r['morale']=max(0.,r['morale']*(1-.25*loss/max(1,before)))
                owner=registry.records[key].owner;losses_by_owner[str(owner)]=losses_by_owner.get(str(owner),0)+loss
                battle['total_losses'][str(owner)]=battle['total_losses'].get(str(owner),0)+loss
                for attacker,credit in split_losses(loss,contributions[rid]).items():
                    inflicted_by_owner[str(attacker)]=inflicted_by_owner.get(str(attacker),0)+credit
                    battle['total_inflicted'][str(attacker)]=battle['total_inflicted'].get(str(attacker),0)+credit
                    self._stat(attacker,'men_inflicted',credit)
                self.losses[owner]=self.losses.get(owner,0)+loss
                enemies={registry.records[k].owner for k in active if self._war(state,owner,registry.records[k].owner)}
                for enemy in enemies:
                    pair=(enemy,owner);self.war_scores[pair]=self.war_scores.get(pair,0)+loss/REGIMENT_SIZE/max(1,len(enemies))
                if before and not r['men']:self.regiments_lost[owner]=self.regiments_lost.get(owner,0)+1
                casualties.append(dict(army_id=key,regiment_id=rid,men_lost=loss))
            for key in keys:
                record=registry.records[key];record.composition=regiment_counts(record.regiments)
                if not army_men(record) and record.status not in ('disbanded','merged'):
                    self._stat(record.owner,'armies_lost');registry._retire(record)
            battle['history'].append(dict(turn=turn,round=round_name,phase=phase,rolls=rolls,casualties=casualties,rolls_by_owner=rolls_by_owner,losses_by_owner=losses_by_owner,inflicted_by_owner=inflicted_by_owner))
            battle['last_round']=round_name
            if not self._opposed(state,[k for k in keys if army_men(registry.records[k])>0]):break
        battle['history']=battle['history'][-180:];battle['last_turn']=turn
        battle['status']='active' if self._opposed(state,[k for k in keys if army_men(registry.records[k])>0]) else 'resolved'
        if battle['status']=='resolved' and not battle.get('result_recorded'):
            participants={registry.records[k].owner for k in battle['initial_men'] if k in registry.records}
            survivors={registry.records[k].owner for k in keys if army_men(registry.records[k])>0};battle['outcomes']={}
            for owner in participants:
                result='won' if owner in survivors else ('lost' if survivors else 'drawn')
                battle['outcomes'][str(owner)]=result;self._stat(owner,'battles_'+result)
            battle['result_recorded']=True
        self._event(f"{battle['battle_id']} at {province}: {battle['last_round']}, {battle['status']}.",province)
    def _garrison_men(self,province):return sum(r['men'] for r in self.garrisons.get(province,{}).get('regiments',[]))
    def garrison_regiments(self,owner):
        return [r for g in self.garrisons.values() if g['owner']==owner for r in g['regiments'] if r['men']>0]
    def assign_garrison(self,state,key):
        record=state.registry.records.get(key)
        if not record or record.status!='stationed' or state.hosts.get(record.province)!=record.owner or not self._fort(state,record.province):
            raise ValueError('Select a stationary army in your controlled fort')
        if record.province in self.sieges:raise ValueError('Cannot change a garrison during a siege')
        regiment=next((r for r in record.regiments if r['unit']=='infantry' and r['men']>0),None)
        if regiment is None:raise ValueError('An infantry regiment is required')
        province=record.province
        garrison=self.garrisons.get(province,dict(owner=record.owner,regiments=[]))
        if garrison['owner']!=record.owner and self._garrison_men(province):raise ValueError('Enemy fort garrison remains')
        self.garrisons[province]=garrison
        record.regiments.remove(regiment);record.composition=regiment_counts(record.regiments)
        garrison['owner']=record.owner;garrison['regiments'].append(regiment)
        state.registry.project(state.territories,state.armies,state.composition,state.hosts)
        return regiment['regiment_id']
    def release_garrison(self,state,province,owner):
        garrison=self.garrisons.get(province)
        if province in self.sieges or not garrison or garrison['owner']!=owner:
            raise ValueError('No releasable controlled garrison')
        records=[r for r in garrison['regiments'] if r['men']>0]
        if not records:raise ValueError('Garrison is empty')
        if state.hosts.get(province)==owner:
            key=state.registry.create_army(owner,regiment_counts(records),province,name='Fort detachment')
        else:
            army=state.registry._new(owner,regiment_counts(records),'visiting',province=province)
            army.name='Fort detachment';key=army.army_id
        state.registry.records[key].regiments=records;garrison['regiments']=[]
        state.registry.project(state.territories,state.armies,state.composition,state.hosts)
        return key
    def _siege(self,state,province,owner,keys,turn):
        men=sum(army_men(state.registry.records[key]) for key in keys if state.registry.records[key].owner==owner)
        siege=self.sieges.get(province)
        if not siege or siege['owner']!=owner:
            siege=dict(owner=owner,progress=0.,supply=100.,last_turn=0,status='active');self.sieges[province]=siege
        siege['men']=men
        siege['army_ids']=[key for key in keys if state.registry.records[key].owner==owner]
        siege['fortified']=bool(self._fort(state,province))
        if siege['last_turn']==turn:return siege['progress']>=100
        siege['last_turn']=turn
        siege['last_round']='Dusk'
        if not siege['fortified']:
            from core.military_logistics import RULES
            siege['elapsed_days']=siege.get('elapsed_days',0)+1
            siege['progress']=min(100.,100*siege['elapsed_days']/RULES['unfortified_capture_days'])
            siege['status']='active'
            return siege['progress']>=100
        if men<SIEGE_MINIMUM:
            siege['status']='insufficient_manpower';self._event(f'Siege at {province} paused: {men}/1000 men.',province);return False
        siege['status']='active'
        defender=state.hosts.get(province)
        supplied=any(state.hosts.get(n)==defender for n in state.neighbors.get(province,())
            if state.territories[n][2] not in ('Sea Zone', 'Ocean'))
        siege['blockaded']=not supplied
        siege['supply']=min(100.,siege['supply']+5) if supplied else max(0.,siege['supply']-10)
        artillery=[r for key in keys if state.registry.records[key].owner==owner
            for r in state.registry.records[key].regiments if r['unit']=='artillery' and r['men']>0]
        garrison=self.garrisons.get(province,dict(owner=defender,regiments=[]))
        # Daily bombardment is separate from the nine field-battle phases.
        for source in artillery:
            targets=[r for r in garrison['regiments'] if r['men']>0]
            if targets:
                target=targets[0];loss=round(self._die(state)*10*source['morale']*(source['men']/REGIMENT_SIZE)/max(.01,target['fortitude']*1.5))
                before=target['men'];target['men']=max(0,before-loss)
                self.losses[defender]=self.losses.get(defender,0)+before-target['men']
                if before and not target['men']:self.regiments_lost[defender]=self.regiments_lost.get(defender,0)+1
        if siege['supply']==0:
            for r in garrison['regiments']:
                if r['men']>0:
                    before=r['men'];r['men']=max(0,before-5);r['morale']=max(0.,r['morale']-.03)
                    self.losses[defender]=self.losses.get(defender,0)+before-r['men']
                    if not r['men']:self.regiments_lost[defender]=self.regiments_lost.get(defender,0)+1
        leadership=max((getattr(self,'leader_for',lambda key:{})(key).get('siege',0) for key in keys),default=0)
        siege['progress']=min(100.,siege['progress']+(10+2*sum(r['men']/REGIMENT_SIZE for r in artillery)+(3 if not supplied else 0))*(1+leadership*.05))
        if siege['progress']>=100:
            for r in garrison['regiments']:
                if r['men']>0:
                    self.losses[defender]=self.losses.get(defender,0)+r['men']
                    self.regiments_lost[defender]=self.regiments_lost.get(defender,0)+1
                r['men']=0;r['morale']=0.
            return True
        return False
    def _return(self,state,order,turn,unit_days):
        from core.movement import entry_permission,apply_movement_fatigue,edge_travel_days
        source,target=order['source'],order['target']
        order.update(waypoints=[],route_cancelled=True)
        if source in state.territories and source!=target and entry_permission(state,source,order['owner']):
            duration=edge_travel_days(state,target,source,state.registry.records[order['army_id']].composition,unit_days,order['army_id'])
            order.update(source=target,target=source,status='returning',departure_turn=turn,travel_days=duration,
                arrival_turn=turn+duration)
            record=state.registry.records[order['army_id']];record.source,record.target=target,source
            apply_movement_fatigue(state,record.army_id,source)
        else:order['status']='blocked'
    def process(self,state,*,turn,unit_days,default_owner):
        from core.movement import Arrival,entry_permission
        registry=state.registry;self.events=[];self.event_locations={};self.losses={};self.regiments_lost={};arrivals=[];arrived_today=set()
        self.statistics={};self.war_scores={}
        registry.reconcile(state.territories,state.hosts,state.composition,state.orders,default_owner,armies=state.armies)
        orders=list(state.orders)
        from core.due_queue import DueQueue
        if not hasattr(self,'_arrival_queue'):self._arrival_queue=DueQueue()
        for order in self._arrival_queue.ready(orders,turn):
            key=order['army_id'];record=registry.records[key]
            if not army_men(record):continue
            if not entry_permission(state,order['target'],order['owner']):self._return(state,order,turn,unit_days);continue
            order['status']='engaged';arrived_today.add(key)
        provinces={r.province for r in registry.records.values() if r.status in ('stationed','visiting')}
        provinces.update(o['target'] if o.get('status') in ('engaged','sieging') else o['source'] for o in orders)
        for p in list(self.sieges):
            if p not in provinces:self.sieges.pop(p)
        presence=physical_armies(registry,orders)
        def participants(province):
            return sorted(k for k in presence.get(province,()) if army_men(registry.records[k])>0)
        for province in sorted(provinces):
            keys=participants(province)
            opposed=self._opposed(state,keys)
            neutral=state.neutral_owner is not None and state.owners.get(province)==state.neutral_owner
            hostile_origin=not neutral and any(o['source']==province and o.get('status') not in ('engaged','sieging','returning') and self._war(state,o['owner'],state.hosts.get(province)) for o in orders)
            if opposed or hostile_origin:
                # Pending departures still occupy their origin. Contact cancels that
                # leg before combat, preserving wounds and preventing escape by order.
                for order in list(orders):
                    if order['source']==province and order.get('status') not in ('engaged','sieging','returning') and order['army_id'] in keys:
                        key=order['army_id'];record=registry.records[key]
                        registry.land(key,province,state.hosts.get(province),merge=False,visiting=record.owner!=state.hosts.get(province))
                        orders.remove(order);order['route_cancelled']=True
                        self._event(f'{record.name}: departure cancelled by battle at {province}.',province)
                if opposed:self._rounds(state,province,keys,turn)
            elif province in self.battles:self.battles[province]['status']='resolved'
            keys=[key for key in keys if army_men(registry.records[key])>0]
            if self._opposed(state,keys):continue
            host=state.hosts.get(province)
            withdrawing={o['army_id'] for o in orders if o.get('status')=='returning'}
            neutral=state.neutral_owner is not None and state.owners.get(province)==state.neutral_owner
            eligible=[] if neutral else [key for key in keys if key not in withdrawing and self._war(state,registry.records[key].owner,host)]
            if eligible:
                owner=registry.records[eligible[0]].owner
                if not self._siege(state,province,owner,keys,turn):
                    for order in orders:
                        if order['army_id'] in eligible:order['status']='sieging'
                    continue
                if state.controllers is None:continue
                state.controllers[province]=owner
                for key in keys:
                    if registry.records[key].owner==owner and registry.records[key].status=='visiting':registry.records[key].status='stationed'
                arrivals.append(Arrival(province,owner,sum(sum(registry.records[k].composition.values()) for k in eligible),
                    0,eligible[0],eligible[0],host))
                self.sieges.pop(province,None)
            else:self.sieges.pop(province,None)
        remaining=[]
        for order in orders:
            key=order['army_id'];record=registry.records[key]
            order['composition']=record.composition.copy();order['amount']=sum(record.composition.values())
            if not army_men(record):continue
            if order.get('status') in ('engaged','sieging'):
                target=order['target'];keys=participants(target)
                neutral=state.neutral_owner is not None and state.owners.get(target)==state.neutral_owner
                hostile=self._opposed(state,keys) or (not neutral and self._war(state,record.owner,state.hosts.get(target)))
                if not hostile:
                    registry.land(key,target,state.hosts.get(target),merge=False,visiting=state.hosts.get(target)!=record.owner)
                    arrivals.append(Arrival(target,record.owner,order['amount'],order['travel_days'],key,key));continue
            remaining.append(order)
        state.orders[:]=remaining
        if self.last_turn!=turn:
            engaged={key for b in self.battles.values() if b['status']=='active' for key in b['participants']}
            for key,record in registry.records.items():
                if record.status in ('stationed','visiting') and key not in engaged and key not in arrived_today:
                    for r in record.regiments:
                        if r['men']>0:r['morale']=min(1.,r['morale']+.02)
            self.last_turn=turn
        registry.project(state.territories,state.armies,state.composition,state.hosts)
        return arrivals
    def can_retreat(self,key,turn):
        return any(b['status']=='active' and key in b['participants'] and b['last_turn']==turn
            and b['last_round']=='Dusk' and not any(r['army_id']==key and r['turn']==turn for r in b['retreats']) for b in self.battles.values()) or any(
            key in s.get('army_ids',[]) and s['last_turn']==turn and s.get('last_round')=='Dusk' for s in self.sieges.values())
    def retreat(self,state,key,owner,turn,unit_days):
        from core.movement import entry_permission,edge_travel_days,apply_movement_fatigue
        record=state.registry.records.get(key)
        if not record or record.owner!=owner or not self.can_retreat(key,turn):return False,'Retreat is available only after Dusk in an active battle.'
        order=next((o for o in state.orders if o.get('army_id')==key),None)
        if order and order.get('status')=='returning':return False,'Army is already withdrawing.'
        province=order['target'] if order else record.province
        choices=[n for n in state.neighbors.get(province,()) if entry_permission(state,n,owner)
            and not self._war(state,owner,state.hosts.get(n))]
        if not choices:return False,'No safe adjacent retreat destination.'
        target=order['source'] if order and order['source'] in choices else sorted(choices)[0]
        duration=edge_travel_days(state,province,target,record.composition,unit_days,key)
        if order is None:
            state.registry.depart(province,target,owner,record.composition.copy(),True,army_id=key)
            order=dict(army_id=key,owner=owner,composition=record.composition.copy(),amount=sum(record.composition.values()))
            state.orders.append(order)
        order.update(source=province,target=target,status='returning',departure_turn=turn,arrival_turn=turn+duration,travel_days=duration)
        order.update(waypoints=[],route_cancelled=True)
        record.source,record.target=province,target
        apply_movement_fatigue(state,key,target)
        for battle in self.battles.values():
            if key in battle['participants']:battle['retreats'].append(dict(army_id=key,turn=turn))
        for siege in self.sieges.values():
            if key in siege.get('army_ids',[]):
                siege['army_ids'].remove(key)
                siege['men']=sum(army_men(state.registry.records[k]) for k in siege['army_ids'])
                if siege.get('fortified',True) and siege['men']<SIEGE_MINIMUM:siege['status']='insufficient_manpower'
        state.registry.project(state.territories,state.armies,state.composition,state.hosts)
        self._stat(owner,'retreats')
        return True,f'Retreating to {target}; {duration} days.'
